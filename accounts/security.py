"""Authentication primitives for D-100/D-101; no authentication endpoint."""
import hashlib
import secrets
import unicodedata

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils.translation import gettext_lazy as _


def normalize_identity(value):
    return unicodedata.normalize("NFC", " ".join(
        unicodedata.normalize("NFC", value).split()
    ).casefold())


def normalize_email(value):
    email = unicodedata.normalize("NFC", value.strip()).casefold()
    if len(email) > 254:
        raise ValidationError(_("Email không hợp lệ."))
    validate_email(email)
    return email


def new_token():
    raw = secrets.token_urlsafe(32)
    return raw, token_digest(raw)


def token_digest(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class MaximumLengthValidator:
    def validate(self, password, user=None):
        if len(password) > 128:
            raise ValidationError(_("Mật khẩu không được dài quá 128 ký tự."), code="password_too_long")

    def get_help_text(self):
        return _("Mật khẩu không được dài quá 128 ký tự.")
