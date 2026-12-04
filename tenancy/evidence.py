"""Private D-100 evidence attachment and D-104 closure/hold.

Only the relevant platform review action can access the evidence. A file is
an optional supplementary image, never proof of authorization by itself.
No production path is configured or created automatically.
"""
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
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from accounts.platform import platform_access
from .models import EvidenceAction, Registration, RegistrationEvidence, RecoveryEvidence, RecoveryCase, RecoveryEnrollment

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
KINDS = {
    "registration": ("platform.registration.review", RegistrationEvidence, "review__registration__request_id"),
    "recovery": ("recovery.review", RecoveryEvidence, "case__registration__request_id"),
}


@contextmanager
def _private_dir():
    configured = getattr(settings, "ECHURCH_EVIDENCE_ROOT", "")
    if not configured:
        raise ValidationError("Kho chứng cứ riêng tư chưa được cấu hình.")
    root = Path(configured)
    if not root.is_absolute() or root.resolve() != root:
        raise ValidationError("Kho chứng cứ không hợp lệ.")
    for public in (Path(settings.BASE_DIR).resolve(), Path(settings.STATIC_ROOT).resolve()):
        if root == public or public in root.parents or root in public.parents:
            raise ValidationError("Kho chứng cứ phải tách khỏi mã nguồn và static.")
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise ValidationError("Kho chứng cứ không sẵn sàng.") from exc
    try:
        st = os.fstat(fd)
        if st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o077:
            raise ValidationError("Kho chứng cứ phải thuộc service user và không cấp quyền nhóm/khác.")
        yield fd
    finally:
        os.close(fd)


def _canonical_image(upload):
    suffix = Path(upload.name).suffix.lower()
    expected = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(suffix)
    if not expected or upload.size > MAX_BYTES or upload.size <= 0:
        raise ValidationError("Chỉ nhận PNG/JPEG tối đa 10 MiB.")
    source = io.BytesIO()
    for chunk in upload.chunks():
        if source.tell() + len(chunk) > MAX_BYTES:
            raise ValidationError("Tệp vượt 10 MiB.")
        source.write(chunk)
    source.seek(0)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(source, formats=["PNG", "JPEG"]) as image:
                if image.format != expected or image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
                    raise ValidationError("Định dạng hoặc kích thước ảnh không hợp lệ.")
                image.verify()
            source.seek(0)
            with Image.open(source, formats=["PNG", "JPEG"]) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                # New raster strips EXIF, ICC, text chunks and trailing data.
                clean = Image.new("RGB", image.size)
                clean.paste(image)
                result = io.BytesIO()
                clean.save(result, format="PNG")
    except (OSError, ValueError, SyntaxError, UnidentifiedImageError,
            Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValidationError("Không đọc được ảnh chứng cứ an toàn.") from exc
    if not 0 < result.tell() <= MAX_BYTES:
        raise ValidationError("Ảnh sau chuẩn hóa vượt 10 MiB.")
    return result.getvalue()


@contextmanager
def _authorized(raw, kind, request_id, evidence_id):
    if kind not in KINDS:
        raise PermissionDenied()
    action, model, lookup = KINDS[kind]
    with platform_access(raw, action) as (actor, _, _, _):
        row = model.objects.select_for_update().filter(pk=evidence_id, **{lookup: request_id}).first()
        if not row:
            raise PermissionDenied()
        reg = row.review.registration if kind == "registration" else row.case.registration
        if reg.account_id == actor.pk or (kind == "recovery" and row.case.target_id == actor.pk):
            raise PermissionDenied()
        yield actor, row, reg


def _event(actor, row, action, reason=""):
    target = {"registration_evidence": row} if isinstance(row, RegistrationEvidence) else {"recovery_evidence": row}
    EvidenceAction.objects.create(actor=actor, action=action, reason=reason, **target)


def evidence_summary(raw, kind, request_id, evidence_id):
    with _authorized(raw, kind, request_id, evidence_id) as (_, row, _):
        return {"id": row.pk, "kind": kind, "request_id": request_id, "hold": row.hold,
            "closed_at": row.closed_at, "has_file": row.storage_key is not None, "size": row.file_size,
            "history": list(EvidenceAction.objects.filter(**(
                {"registration_evidence": row} if kind == "registration" else {"recovery_evidence": row}
            )).order_by("-created_at", "-pk").values("action", "actor_id", "reason", "created_at")[:50])}


def upload_evidence(raw, kind, request_id, evidence_id, upload):
    # Write under a random immutable name before linking the DB record.
    # On an uncertain commit keep the file; inventory flags old orphans.
    # Never risk removing a file whose DB commit may have succeeded.
    with _private_dir() as directory:
        key = uuid.uuid4()
        filename = key.hex + ".png"
        with _authorized(raw, kind, request_id, evidence_id) as (actor, row, _):
            if row.storage_key or row.closed_at:
                raise ValidationError("Không thay thế chứng cứ đã lưu hoặc hồ sơ đã đóng.")
            content = _canonical_image(upload)
            fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, "wb") as output:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            os.fsync(directory)
            row.storage_key = key
            row.file_digest = hashlib.sha256(content).hexdigest()
            row.file_size = len(content)
            row.save(update_fields=["storage_key", "file_digest", "file_size"])
            _event(actor, row, "upload")


def download_evidence(raw, kind, request_id, evidence_id):
    with _authorized(raw, kind, request_id, evidence_id) as (actor, row, _):
        if not row.storage_key or not 0 < row.file_size <= MAX_BYTES:
            raise PermissionDenied()
        with _private_dir() as directory:
            try:
                fd = os.open(row.storage_key.hex + ".png", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                with os.fdopen(fd, "rb") as source:
                    st = os.fstat(source.fileno())
                    if not stat.S_ISREG(st.st_mode) or st.st_size != row.file_size or st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) & 0o077:
                        raise PermissionDenied()
                    content = source.read(MAX_BYTES + 1)
            except OSError as exc:
                raise PermissionDenied() from exc
        if len(content) != row.file_size or hashlib.sha256(content).hexdigest() != row.file_digest:
            raise PermissionDenied()
        _event(actor, row, "download")
        return content


def set_disposition(raw, kind, request_id, evidence_id, *, operation, reason, resolved=False):
    reason = reason.strip()
    if operation not in ("hold", "release", "close") or not reason or len(reason) > 500:
        raise ValidationError("Cần chọn thao tác và ghi lý do.")
    with _authorized(raw, kind, request_id, evidence_id) as (actor, row, reg):
        if operation == "hold":
            if row.hold:
                raise ValidationError("Chứng cứ đang được giữ.")
            row.hold = True
            fields = ["hold"]
        elif operation == "release":
            if not row.hold or not resolved:
                raise ValidationError("Chỉ bỏ giữ khi đã rà soát và giải quyết tranh chấp.")
            row.hold = False
            fields = ["hold"]
        else:
            if row.closed_at or row.hold or not resolved:
                raise ValidationError("Chỉ đóng hồ sơ đã giải quyết, không còn giữ chứng cứ.")
            if kind == "registration":
                if reg.state != Registration.State.ACTIVATED:
                    raise ValidationError("Đăng ký vẫn chưa được giải quyết.")
            else:
                if not RecoveryCase.objects.filter(registration=reg, outcome="restored",
                        created_at__gte=row.case.created_at).exists():
                    raise ValidationError("Chưa có kết quả khôi phục tương ứng.")
                if RecoveryEnrollment.objects.filter(case__registration=reg, consumed_at__isnull=True,
                        revoked_at__isnull=True, expires_at__gt=timezone.now()).exists():
                    raise ValidationError("Còn lời mời khôi phục đang hiệu lực.")
            row.closed_at = timezone.now()
            fields = ["closed_at"]
        row.save(update_fields=fields)
        _event(actor, row, operation, reason)


def orphan_inventory(*, now=None):
    """Read-only: old unlinked UUID files; do not report names or delete."""
    if not getattr(settings, "ECHURCH_EVIDENCE_ROOT", ""):
        return None
    now = now or timezone.now()
    cutoff = (now - timedelta(days=7)).timestamp()
    count = 0
    with _private_dir() as directory:
        for filename in os.listdir(directory):
            if len(filename) != 36 or not filename.endswith(".png"):
                continue
            try:
                key = uuid.UUID(hex=filename[:-4])
                if key.hex + ".png" != filename:
                    continue
                st = os.stat(filename, dir_fd=directory, follow_symlinks=False)
            except (ValueError, FileNotFoundError):
                continue
            if not stat.S_ISREG(st.st_mode) or st.st_mtime > cutoff:
                continue
            if not (RegistrationEvidence.objects.filter(storage_key=key).exists() or
                    RecoveryEvidence.objects.filter(storage_key=key).exists()):
                count += 1
    return count
