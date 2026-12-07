"""D-102 private image storage; current owner links and authorization on every read."""
from contextlib import contextmanager
from datetime import timedelta
import hashlib
import io
import os
from pathlib import Path
import stat
import uuid
import warnings

from django.conf import settings
from django.core.exceptions import PermissionDenied,ValidationError
from django.db.models import Sum
from django.utils import timezone
from PIL import Image,ImageOps,UnidentifiedImageError

from .models import AuditEvent,PrivateFile,OrganizationUnit
from .organization import authorized
from .people import allowed,official_query,current_cp_id,current_bn_ids,base_scope_ids
from .scope_policy import Scope,permission_tuple_exists

MAX_BYTES=5*1024*1024
MAX_PIXELS=20_000_000
QUOTA_BYTES=5*1024*1024*1024
KINDS={"church_logo":"Logo Hội Thánh","church_image":"Hình ảnh Hội Thánh",
       "person_photo":"Ảnh Tín Hữu","avatar":"Ảnh tài khoản"}


@contextmanager
def private_dir():
    configured=getattr(settings,"ECHURCH_PRIVATE_ROOT","")
    if not configured:
        raise ValidationError("Kho ảnh riêng tư chưa được cấu hình.")
    root=Path(configured)
    if not root.is_absolute() or root.resolve()!=root:
        raise ValidationError("Kho ảnh riêng tư không hợp lệ.")
    forbidden=[Path(settings.BASE_DIR).resolve(),Path(settings.STATIC_ROOT).resolve()]
    evidence=getattr(settings,"ECHURCH_EVIDENCE_ROOT","")
    if evidence:
        forbidden.append(Path(evidence).resolve())
    if any(root==p or p in root.parents or root in p.parents for p in forbidden):
        raise ValidationError("Kho ảnh phải tách khỏi mã nguồn, static và kho chứng cứ.")
    try:
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    except OSError as exc:
        raise ValidationError("Kho ảnh riêng tư không sẵn sàng.") from exc
    try:
        st=os.fstat(fd)
        if st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o077:
            raise ValidationError("Kho ảnh phải thuộc service user và không cấp quyền nhóm/khác.")
        yield fd
    finally:
        os.close(fd)


def canonical_image(upload, *, max_bytes=MAX_BYTES):
    expected={".png":"PNG",".jpg":"JPEG",".jpeg":"JPEG"}.get(Path(upload.name).suffix.lower())
    types={"PNG":"image/png","JPEG":"image/jpeg"}
    if not expected or not 0<upload.size<=max_bytes or upload.content_type not in (types[expected],"application/octet-stream"):
        limit = f"{max_bytes//1048576} MiB" if max_bytes % 1048576 == 0 else f"{max_bytes} byte"
        raise ValidationError(f"Chỉ nhận ảnh PNG/JPEG tối đa {limit}.")
    source=io.BytesIO()
    for chunk in upload.chunks():
        if source.tell()+len(chunk)>max_bytes:
            raise ValidationError("Ảnh vượt giới hạn dung lượng.")
        source.write(chunk)
    source.seek(0)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(source,formats=["PNG","JPEG"]) as image:
                if image.format!=expected or image.width*image.height>MAX_PIXELS or getattr(image,"n_frames",1)!=1:
                    raise ValidationError("Định dạng hoặc kích thước ảnh không hợp lệ.")
                image.verify()
            source.seek(0)
            with Image.open(source,formats=["PNG","JPEG"]) as image:
                image=ImageOps.exif_transpose(image)
                # Preserve logo transparency while stripping metadata and extra content.
                mode="RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
                clean=Image.new(mode,image.size)
                clean.paste(image.convert(mode))
                output=io.BytesIO()
                clean.save(output,format="PNG")
    except (OSError,ValueError,SyntaxError,UnidentifiedImageError,Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        raise ValidationError("Không đọc được ảnh an toàn.") from exc
    if not 0<output.tell()<=max_bytes:
        raise ValidationError("Ảnh sau chuẩn hóa vượt giới hạn dung lượng.")
    return output.getvalue()


def can_read_person(p,person):
    required=[("person.view","identity"),("file.download","")]
    if all(allowed(p,a,f) for a,f in required):
        return True
    ids=current_bn_ids(person)
    cp=current_cp_id(person)
    if cp:
        ids.add(cp)
    if any(all(permission_tuple_exists(p,Scope("unit",uid),a,f) for a,f in [*required,("org.view",""),("person.view","state")]) for uid in ids):
        return True
    return bool(base_scope_ids(p,person,[("file.download","")]))


def owner(p,kind,person_id=None,*,write=False):
    if kind not in KINDS or (kind=="person_photo")!=(person_id is not None):
        raise PermissionDenied()
    if kind=="avatar":
        return {"tenant_id":p.tenant_id,"kind":kind,"member_id":p.member_id,"person_id":None}
    if kind.startswith("church_"):
        if not allowed(p,"org.view") or not allowed(p,"org.update" if write else "file.download"):
            raise PermissionDenied()
        return {"tenant_id":p.tenant_id,"kind":kind,"member_id":None,"person_id":None}
    person=official_query(p).filter(pk=person_id).first()
    if not person:
        raise PermissionDenied()
    if write:
        if not (allowed(p,"person.view","identity") and allowed(p,"person.edit_identity","identity")):
            raise PermissionDenied()
    elif not can_read_person(p,person):
        raise PermissionDenied()
    return {"tenant_id":p.tenant_id,"kind":kind,"member_id":None,"person_id":person.pk}


def image_meta(p,kind,person_id=None):
    can_edit=False
    has_current=False
    row=None
    try:
        edit_key=owner(p,kind,person_id,write=True)
        can_edit=True
        has_current=PrivateFile.objects.filter(**edit_key,retired_at__isnull=True).exists()
    except PermissionDenied:
        pass
    try:
        key=owner(p,kind,person_id)
        row=PrivateFile.objects.filter(**key,retired_at__isnull=True).values("storage_key").first()
    except PermissionDenied:
        pass
    return {"kind":kind,"label":KINDS[kind],"person_id":person_id,"can_edit":can_edit,
            "has_current":has_current,"key":row["storage_key"] if row else None}


def quota(p):
    # Retired versions still occupy space and count until authorized retention.
    used=PrivateFile.objects.filter(tenant_id=p.tenant_id).aggregate(total=Sum("size"))["total"] or 0
    from finance.models import EntryReceipt, TransferReceipt
    used+=EntryReceipt.objects.filter(tenant_id=p.tenant_id).aggregate(total=Sum("size"))["total"] or 0
    used+=TransferReceipt.objects.filter(tenant_id=p.tenant_id).aggregate(total=Sum("size"))["total"] or 0
    percent=used*100//QUOTA_BYTES
    return {"used":used,"limit":QUOTA_BYTES,"percent":percent,
            "warning":90 if percent>=90 else 80 if percent>=80 else None}


def meta(raw,kind,person_id=None):
    with authorized(raw,[]) as (p,_):
        key=owner(p,kind,person_id,write=True)
        return {"image":image_meta(p,kind,person_id),"quota":quota(p) if kind.startswith("church_") else None,
                "return_route":"profile" if kind=="avatar" else "church_profile" if kind.startswith("church_") else "person_detail"}


def filename(key):
    return key.hex+".png"


def put(raw,kind,person_id,upload):
    # Authorization + tenant lock from resolved_session serialize quota/owner changes.
    # Write immutable bytes before linking; on ambiguous commit leave orphan for inventory.
    with authorized(raw,[]) as (p,_):
        fields=owner(p,kind,person_id,write=True)
        if upload is None:
            raise ValidationError("Cần chọn ảnh.")
        content=canonical_image(upload)
        if quota(p)["used"]+len(content)>QUOTA_BYTES:
            raise ValidationError("Kho riêng tư đã đầy (5 GiB). Không xóa dữ liệu cũ.")
        key=uuid.uuid4()
        with private_dir() as directory:
            try:
                fd=os.open(filename(key),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
                with os.fdopen(fd,"wb") as output:
                    output.write(content)
                    output.flush()
                    os.fsync(output.fileno())
                os.fsync(directory)
            except OSError as exc:
                raise ValidationError("Không lưu được ảnh vào kho riêng tư.") from exc
        old=PrivateFile.objects.filter(**fields,retired_at__isnull=True).first()
        if old:
            old.retired_at=timezone.now()
            old.save(update_fields=["retired_at"])
        row=PrivateFile.objects.create(**fields,storage_key=key,size=len(content),
            digest=hashlib.sha256(content).hexdigest(),uploader_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="file.image_upload",
            object_kind="private_file",object_id=str(row.pk),result="success",after={"kind":kind,"size":row.size})
        return key


def remove(raw,kind,person_id):
    with authorized(raw,[]) as (p,_):
        fields=owner(p,kind,person_id,write=True)
        row=PrivateFile.objects.filter(**fields,retired_at__isnull=True).first()
        if not row:
            raise ValidationError("Không có ảnh hiện hành.")
        row.retired_at=timezone.now()
        row.save(update_fields=["retired_at"])
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="file.image_remove",
            object_kind="private_file",object_id=str(row.pk),result="success",after={"kind":kind})


def download(raw,key):
    with authorized(raw,[]) as (p,_):
        row=PrivateFile.objects.filter(tenant_id=p.tenant_id,storage_key=key,retired_at__isnull=True).first()
        if not row:
            raise PermissionDenied()
        fields=owner(p,row.kind,row.person_id)
        if fields["member_id"]!=row.member_id:
            raise PermissionDenied()
        try:
            with private_dir() as directory:
                fd=os.open(filename(row.storage_key),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
                with os.fdopen(fd,"rb") as source:
                    st=os.fstat(source.fileno())
                    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)&0o077 or st.st_size!=row.size:
                        raise PermissionDenied()
                    content=source.read(MAX_BYTES+1)
        except (OSError,ValidationError) as exc:
            raise PermissionDenied() from exc
        if len(content)!=row.size or hashlib.sha256(content).hexdigest()!=row.digest:
            raise PermissionDenied()
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="file.image_download",
            object_kind="private_file",object_id=str(row.pk),result="success",after={"kind":row.kind})
        return content


def storage_inventory(*, now=None):
    """Internal read-only D-104 review; never authorize deletion from a count.

    Scan all registered tenants (including inactive tenants and retired links)
    under their own RLS context. No cross-tenant bypass or filenames in output.
    Snapshot is advisory, not an atomic backup or proof of orphan eligibility.
    """
    from .context import require_runtime_role,tenant_transaction
    from .models import Registration,Tenant
    from finance.models import EntryReceipt, TransferReceipt
    from finance.receipts import receipt_filename
    require_runtime_role()
    if not getattr(settings,"ECHURCH_PRIVATE_ROOT",""):
        return None
    now=now or timezone.now()
    cutoff=(now-timedelta(days=7)).timestamp()
    result={"old_unlinked_review":0,"missing_linked_review":0,"unsafe_linked_review":0}
    with private_dir() as directory:
        candidates=set()
        for name in os.listdir(directory):
            if not name.endswith((".png",".pdf")):
                continue
            try:
                key=uuid.UUID(hex=name[8:-4] if name.startswith("receipt-") else name[:-4])
                if name not in (filename(key),receipt_filename(key),receipt_filename(key,"application/pdf")):
                    continue
                info=os.stat(name,dir_fd=directory,follow_symlinks=False)
            except (ValueError,FileNotFoundError):
                continue
            if stat.S_ISREG(info.st_mode) and info.st_uid==os.geteuid() and not stat.S_IMODE(info.st_mode)&0o077 and info.st_mtime<=cutoff:
                candidates.add(name)
        tenant_ids=list(Registration.objects.filter(state=Registration.State.ACTIVATED)
                        .order_by().values_list("activated_tenant_id",flat=True).distinct())
        for tid in tenant_ids:
            with tenant_transaction(tid):
                if not Tenant.objects.select_for_update().filter(pk=tid).exists():
                    raise PermissionDenied("Private-file inventory registry mismatch.")
                for model,namer in ((PrivateFile,filename),(EntryReceipt,receipt_filename),(TransferReceipt,receipt_filename)):
                    for key,size,media_type in model.objects.filter(tenant_id=tid).values_list("storage_key","size","media_type").iterator(chunk_size=1000):
                        name=namer(key) if model is PrivateFile else namer(key,media_type)
                        candidates.discard(name)
                        try:
                            info=os.stat(name,dir_fd=directory,follow_symlinks=False)
                        except FileNotFoundError:
                            result["missing_linked_review"]+=1
                            continue
                        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or stat.S_IMODE(info.st_mode)&0o077 or info.st_size!=size:
                            result["unsafe_linked_review"]+=1
        result["old_unlinked_review"]=len(candidates)
    return result
