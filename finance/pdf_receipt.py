"""Conservative PDF receipt validation; no execution or rendering of PDF input.

The parser runs in a resource-bounded child. Only a static, unencrypted
subset is accepted. This is defense in depth, not an antivirus guarantee.
Original accepted bytes remain intact for evidence; download only as attachment.
"""
from pathlib import Path
import re
import subprocess
import sys

from django.core.exceptions import ValidationError

PDF_MAX_BYTES = 10 * 1024 * 1024
WORKER = Path(__file__).with_name("pdf_receipt_worker.py")


def validate_pdf(upload):
    if (Path(upload.name).suffix.lower() != ".pdf" or
            upload.content_type not in ("application/pdf", "application/octet-stream") or
            not 0 < upload.size <= PDF_MAX_BYTES):
        raise ValidationError("Chỉ nhận PDF tối đa 10 MiB.")
    data = bytearray()
    for chunk in upload.chunks():
        if len(data) + len(chunk) > PDF_MAX_BYTES:
            raise ValidationError("PDF vượt 10 MiB.")
        data.extend(chunk)
    blob = bytes(data)
    if not re.match(rb"%PDF-1\.[0-7](?:\r\n|\r|\n)", blob) or not blob.rstrip(b"\t\r\n ").endswith(b"%%EOF"):
        raise ValidationError("Cấu trúc PDF không hợp lệ.")
    try:
        result = subprocess.run([sys.executable, "-I", str(WORKER)], input=blob,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
            env={"LANG":"C.UTF-8"}, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValidationError("Không thể kiểm tra PDF an toàn.") from exc
    if result.returncode != 0:
        raise ValidationError("PDF không được hỗ trợ hoặc chứa nội dung không an toàn.")
    return blob
