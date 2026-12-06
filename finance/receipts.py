"""Private image receipt attachments under exact fund/entry authorization.

PDF is deliberately rejected until a safe PDF parser/validation pipeline exists.
Images are canonicalized, and immutable bytes are written before the DB link.
An uncertain commit leaves a private orphan for inventory, never public media.
"""
import hashlib
import os
import stat
import uuid

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.private_files import canonical_image, private_dir, quota, QUOTA_BYTES
from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access

from .ledger import digest, entry_state, locked_fund
from .models import EntryReceipt, FinEntry, FinEntryRevision, FundPeriod
from .privacy import receipt_read_allowed
from .services import writable

MAX_BYTES=10*1024*1024
MAX_FILES=5
SALT="finance-receipt-attach"


class AttachForm(forms.Form):
    expected_version=forms.IntegerField(min_value=1,max_value=2**31-2)
    reason=forms.CharField(max_length=10000)


def receipt_filename(key):
    return "receipt-"+key.hex+".png"


def prepare(principal,fund,entry_id,data,uploads):
    scope=Scope("fund",fund.pk)
    if not permission_tuple_exists(principal,scope,"finance.edit","receipt"):
        raise PermissionDenied()
    if type(entry_id) is not int or entry_id<=0:
        raise PermissionDenied()
    entry=FinEntry.objects.select_for_update().filter(tenant_id=principal.tenant_id,
        fund=fund,pk=entry_id).first()
    if entry is None:
        raise PermissionDenied()
    cleaned=clean_fields(AttachForm(data),data)
    if entry.status!="effective" or entry.version!=cleaned["expected_version"]:
        raise ValidationError("Giao dịch đã thay đổi hoặc đã hủy.")
    if not fund.start_date or entry.event_date<fund.start_date or FundPeriod.objects.filter(
            tenant_id=fund.tenant_id,fund=fund,month=entry.event_date.replace(day=1),locked=True).exists():
        raise ValidationError("Giao dịch không thuộc kỳ mở hợp lệ.")
    existing=EntryReceipt.objects.filter(tenant_id=fund.tenant_id,fund=fund,entry=entry).count()
    if not isinstance(uploads,(list,tuple)) or not 1<=len(uploads)<=MAX_FILES-existing:
        raise ValidationError("Tối đa 5 chứng từ mỗi giao dịch.")
    blobs=[canonical_image(upload,max_bytes=MAX_BYTES) for upload in uploads]
    if quota(principal)["used"]+sum(map(len,blobs))>QUOTA_BYTES:
        raise ValidationError("Kho riêng tư đã đầy (5 GiB).")
    marker=AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
           "entry":entry.pk,"version":entry.version,"reason_digest":digest(cleaned["reason"]),
           "files":[{"size":len(blob),"digest":hashlib.sha256(blob).hexdigest()} for blob in blobs],
           "audit_marker":marker}
    return entry,cleaned["reason"],blobs,proof


def preview_attach(raw,fund_id,entry_id,data,uploads):
    with scoped_access(raw,Scope("fund",fund_id),"finance.edit",business_guard=writable) as (principal,fund):
        fund=locked_fund(principal,fund)
        _,_,_,proof=prepare(principal,fund,entry_id,data,uploads)
        return {"count":len(proof["files"]),"token":signing.dumps(proof,salt=SALT)}


def confirm_attach(raw,fund_id,entry_id,data,uploads,token):
    with scoped_access(raw,Scope("fund",fund_id),"finance.edit",business_guard=writable) as (principal,fund):
        fund=locked_fund(principal,fund)
        entry,reason,blobs,proof=prepare(principal,fund,entry_id,data,uploads)
        check_token(token,SALT,proof)
        before=entry_state(entry)
        ids=[]
        with private_dir() as directory:
            for blob,meta in zip(blobs,proof["files"]):
                key=uuid.uuid4()
                try:
                    fd=os.open(receipt_filename(key),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
                    with os.fdopen(fd,"wb") as output:
                        output.write(blob)
                        output.flush()
                        os.fsync(output.fileno())
                    os.fsync(directory)
                except OSError as exc:
                    raise ValidationError("Không lưu được chứng từ vào kho riêng tư.") from exc
                row=EntryReceipt.objects.create(tenant_id=fund.tenant_id,fund=fund,entry=entry,
                    storage_key=key,media_type="image/png",size=meta["size"],digest=meta["digest"],
                    uploader_id=principal.account_id)
                ids.append(row.pk)
        entry.version+=1
        entry.save(update_fields=["version"])
        after=entry_state(entry)
        after["receipt_added_ids"]=ids
        FinEntryRevision.objects.create(tenant_id=fund.tenant_id,fund=fund,entry=entry,
            category_id=entry.category_id,sequence=entry.version,action="edit",before=before,
            after=after,reason=reason,actor_id=principal.account_id)
        AuditEvent.objects.create(tenant_id=fund.tenant_id,actor_id=principal.account_id,
            action="finance.receipt_attach",object_kind="fin_entry",object_id=str(entry.pk),
            result="success",after={"fund_id":fund.pk,"version":entry.version,"count":len(ids)})
        return ids


def list_receipts(raw,fund_id,entry_id):
    scope=Scope("fund",fund_id)
    with scoped_access(raw,scope,"finance.detail",business_guard=lambda fund:True) as (principal,fund):
        if not receipt_read_allowed(principal,scope):
            raise PermissionDenied()
        if not FinEntry.objects.filter(tenant_id=fund.tenant_id,fund=fund,pk=entry_id).exists():
            raise PermissionDenied()
        return list(EntryReceipt.objects.filter(tenant_id=fund.tenant_id,fund=fund,entry_id=entry_id)
                    .order_by("pk").values("id","media_type","size"))


def download_receipt(raw,fund_id,entry_id,receipt_id):
    scope=Scope("fund",fund_id)
    with scoped_access(raw,scope,"finance.detail",business_guard=lambda fund:True) as (principal,fund):
        if not receipt_read_allowed(principal,scope):
            raise PermissionDenied()
        row=EntryReceipt.objects.filter(tenant_id=fund.tenant_id,fund=fund,entry_id=entry_id,pk=receipt_id).first()
        if row is None:
            raise PermissionDenied()
        try:
            with private_dir() as directory:
                fd=os.open(receipt_filename(row.storage_key),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
                with os.fdopen(fd,"rb") as source:
                    info=os.fstat(source.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or stat.S_IMODE(info.st_mode)&0o077 or info.st_size!=row.size:
                        raise PermissionDenied()
                    blob=source.read(MAX_BYTES+1)
        except (OSError,ValidationError) as exc:
            raise PermissionDenied() from exc
        if len(blob)!=row.size or hashlib.sha256(blob).hexdigest()!=row.digest:
            raise PermissionDenied()
        AuditEvent.objects.create(tenant_id=fund.tenant_id,actor_id=principal.account_id,
            action="finance.receipt_download",object_kind="entry_receipt",object_id=str(row.pk),
            result="success",after={"fund_id":fund.pk,"entry_id":entry_id})
        return {"content":blob,"media_type":row.media_type,"filename":"chung-tu.png"}
