"""Private transfer receipts; both fund scopes are always required."""
import hashlib
import os
import stat
import uuid

from django.conf import settings
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max
from django.utils import timezone

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.private_files import canonical_image, private_dir, quota, QUOTA_BYTES
from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access
from .ledger import digest, check_date_and_period
from .models import FundTransfer, TransferReceipt
from .privacy import receipt_read_allowed
from .receipts import AttachForm, MAX_BYTES, MAX_FILES, receipt_filename, receipt_metadata, canonical_receipt, receipt_media_type, PDF_MAX_BYTES
from .services import writable
from .transfers import pair

SALT = "finance-transfer-receipt"


def resolve_transfer(p, fund, transfer_id, *, lock=False):
    if type(transfer_id) is not int or transfer_id <= 0:
        raise PermissionDenied()
    rows = FundTransfer.objects.filter(tenant_id=p.tenant_id, pk=transfer_id, source=fund)
    if lock:
        rows = rows.select_for_update()
    row = rows.first()
    if not row:
        raise PermissionDenied()
    return row


def can_read(p, row, *, history=False):
    for fid in (row.source_id, row.target_id):
        scope = Scope("fund", fid)
        if not receipt_read_allowed(p, scope):
            return False
        if history and not all(permission_tuple_exists(p, scope, "audit.view", field)
                               for field in ("history", "receipt", "donor")):
            return False
    return True


def initial_allowed(p, fund):
    from tenancy.scope_policy import require_finance_identity
    try:
        require_finance_identity(p, fund, "finance.edit")
        scope = Scope("fund", fund.pk)
        return (writable(fund) and permission_tuple_exists(p, scope, "finance.edit")
                and permission_tuple_exists(p, scope, "finance.edit", "receipt"))
    except PermissionDenied:
        return False


def prepare_initial(p, source, target, uploads):
    if not uploads:
        return []
    if source is None or target is None:
        raise ValidationError("Không có giao dịch chuyển quỹ để đính kèm chứng từ.")
    if not all(initial_allowed(p, fund) for fund in (source, target)):
        raise PermissionDenied()
    if not isinstance(uploads, (list, tuple)) or len(uploads) > MAX_FILES:
        raise ValidationError("Tối đa 5 chứng từ mỗi giao dịch.")
    blobs = [canonical_receipt(upload) for upload in uploads]
    if quota(p)["used"] + sum(map(len, blobs)) > QUOTA_BYTES:
        raise ValidationError("Kho riêng tư đã đầy (5 GiB).")
    return blobs


def prepare(p, fund, transfer_id, data, uploads):
    row = resolve_transfer(p, fund, transfer_id)
    source, target = pair(p, row.source_id, row.target_id, action="finance.edit")
    for f in (source, target):
        if not permission_tuple_exists(p, Scope("fund", f.pk), "finance.edit", "receipt"):
            raise PermissionDenied()
        check_date_and_period(f, row.event_date)
    row = resolve_transfer(p, fund, transfer_id, lock=True)
    cleaned = clean_fields(AttachForm(data), data)
    if row.status != "effective" or row.version != cleaned["expected_version"] or row.version >= 2**31-1:
        raise ValidationError("Chuyển quỹ đã thay đổi hoặc đã hủy.")
    remove = cleaned["remove_ids"]
    if remove is None:
        remove = []
    if not isinstance(remove, list) or len(remove) > MAX_FILES or any(type(i) is not int or i <= 0 for i in remove) or len(set(remove)) != len(remove):
        raise ValidationError("Danh sách chứng từ không hợp lệ.")
    current = TransferReceipt.objects.filter(tenant_id=p.tenant_id, transfer=row, retired_at__isnull=True)
    if remove and (not can_read(p, row) or current.filter(pk__in=remove).count() != len(remove)):
        raise PermissionDenied()
    if not isinstance(uploads, (list, tuple)) or len(uploads) > MAX_FILES-current.count()+len(remove) or (not uploads and not remove):
        raise ValidationError("Tối đa 5 chứng từ mỗi giao dịch.")
    blobs = [canonical_receipt(upload) for upload in uploads]
    if blobs and quota(p)["used"] + sum(map(len, blobs)) > QUOTA_BYTES:
        raise ValidationError("Kho riêng tư đã đầy (5 GiB).")
    proof = {"tenant":p.tenant_id, "actor":p.account_id, "transfer":row.pk,
             "source":row.source_id, "target":row.target_id, "version":row.version,
             "reason_digest":digest(cleaned["reason"]), "remove_ids":sorted(remove),
             "files":receipt_metadata(blobs),
             "audit_marker":AuditEvent.objects.filter(tenant_id=p.tenant_id).aggregate(last=Max("pk"))["last"]}
    return row, cleaned["reason"], blobs, proof


def store(p, row, blobs):
    if blobs and not settings.ECHURCH_FINANCE_RECEIPT_UPLOAD:
        raise PermissionDenied()
    ids = []
    if not blobs:
        return ids
    with private_dir() as directory:
        for blob, meta in zip(blobs, receipt_metadata(blobs)):
            key = uuid.uuid4()
            try:
                fd = os.open(receipt_filename(key,meta.get('media_type','image/png')), os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600, dir_fd=directory)
                with os.fdopen(fd, "wb") as output:
                    output.write(blob)
                    output.flush()
                    os.fsync(output.fileno())
                os.fsync(directory)
            except OSError as exc:
                raise ValidationError("Không lưu được chứng từ vào kho riêng tư.") from exc
            record = TransferReceipt.objects.create(tenant_id=p.tenant_id, transfer=row, storage_key=key,
                media_type=meta.get("media_type","image/png"), size=meta["size"], digest=meta["digest"], uploader_id=p.account_id)
            ids.append(record.pk)
    return ids


def preview_attach(raw, source_id, transfer_id, data, uploads):
    with scoped_access(raw, Scope("fund", source_id), "finance.edit", business_guard=writable) as (p, fund):
        _, _, _, proof = prepare(p, fund, transfer_id, data, uploads)
        return {"count":len(proof["files"]), "token":signing.dumps(proof, salt=SALT)}


def confirm_attach(raw, source_id, transfer_id, data, uploads, token):
    with scoped_access(raw, Scope("fund", source_id), "finance.edit", business_guard=writable) as (p, fund):
        row, reason, blobs, proof = prepare(p, fund, transfer_id, data, uploads)
        check_token(token, SALT, proof)
        ids = store(p, row, blobs)
        if proof["remove_ids"]:
            TransferReceipt.objects.filter(tenant_id=p.tenant_id, transfer=row, pk__in=proof["remove_ids"],
                                           retired_at__isnull=True).update(retired_at=timezone.now())
        version = row.version
        row.version += 1
        row.save(update_fields=["version"])
        AuditEvent.objects.create(tenant_id=p.tenant_id, actor_id=p.account_id, action="finance.transfer_receipt_attach",
            object_kind="fund_transfer", object_id=str(row.pk), result="success", reason=reason,
            before={"version":version}, after={"version":row.version, "added_ids":ids, "retired_ids":proof["remove_ids"]})
        return ids


def list_receipts(raw, source_id, transfer_id, *, history=False):
    with scoped_access(raw, Scope("fund", source_id), "finance.detail", business_guard=lambda f:True) as (p, fund):
        row = resolve_transfer(p, fund, transfer_id)
        if not can_read(p, row, history=history):
            raise PermissionDenied()
        rows = TransferReceipt.objects.filter(tenant_id=p.tenant_id, transfer=row).order_by("pk")
        if not history:
            rows = rows.filter(retired_at__isnull=True)
        return list(rows.values("id", "media_type", "size", "retired_at"))


def download_receipt(raw, source_id, transfer_id, receipt_id, *, history=False):
    with scoped_access(raw, Scope("fund", source_id), "finance.detail", business_guard=lambda f:True) as (p, fund):
        row = resolve_transfer(p, fund, transfer_id)
        if not can_read(p, row, history=history):
            raise PermissionDenied()
        record = TransferReceipt.objects.filter(tenant_id=p.tenant_id, transfer=row, pk=receipt_id).first()
        if not record or (record.retired_at and not history):
            raise PermissionDenied()
        try:
            with private_dir() as directory:
                fd = os.open(receipt_filename(record.storage_key,record.media_type), os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK, dir_fd=directory)
                with os.fdopen(fd, "rb") as source:
                    info = os.fstat(source.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode)&0o077 or info.st_size != record.size or not 0 < record.size <= (PDF_MAX_BYTES if record.media_type=='application/pdf' else MAX_BYTES):
                        raise PermissionDenied()
                    blob = source.read(PDF_MAX_BYTES+1)
        except (OSError, ValidationError) as exc:
            raise PermissionDenied() from exc
        if len(blob) != record.size or hashlib.sha256(blob).hexdigest() != record.digest or receipt_media_type(blob)!=record.media_type:
            raise PermissionDenied()
        AuditEvent.objects.create(tenant_id=p.tenant_id, actor_id=p.account_id, action="finance.transfer_receipt_download",
            object_kind="transfer_receipt", object_id=str(record.pk), result="success",
            after={"transfer_id":row.pk})
        return {"content":blob,"media_type":record.media_type,"filename":"chung-tu-chuyen-quy.pdf" if record.media_type=="application/pdf" else "chung-tu-chuyen-quy.png"}
