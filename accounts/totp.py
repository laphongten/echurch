"""D-101 TOTP with encrypted seed and one-time hashed recovery codes.

Only internal password-session callers may use these functions. No email-only
re-enrollment, no reset of an already confirmed device.
"""
from dataclasses import dataclass, field
import hmac
import secrets

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone
import pyotp

from .limits import attempt
from .models import RecoveryCode, TotpDevice
from .security import new_token, token_digest
from .sessions import locked_session, session_account_id


@dataclass(frozen=True)
class FactorResult:
    session_token: str = field(repr=False)
    recovery_codes: tuple = field(default=(), repr=False)


def rotate_after_factor(session, now, recovery=()):
    raw, digest = new_token()
    session.digest = digest
    session.second_factor_at = now
    session.last_seen = now
    session.save(update_fields=["digest", "second_factor_at", "last_seen"])
    return FactorResult(raw, tuple(recovery))


def cipher():
    try:
        return Fernet(settings.ECHURCH_TOTP_KEY.encode("ascii"))
    except (ValueError, AttributeError, UnicodeError) as exc:
        raise ImproperlyConfigured("TOTP encryption key is unavailable") from exc


def encrypt(secret):
    return cipher().encrypt(secret.encode("ascii")).decode("ascii")


def decrypt(device):
    try:
        return cipher().decrypt(device.encrypted_secret.encode("ascii")).decode("ascii")
    except InvalidToken as exc:
        raise ImproperlyConfigured("TOTP secret could not be decrypted") from exc


@transaction.atomic
def begin_enrollment(raw_session):
    pair = locked_session(raw_session, admin=True)
    if not pair:
        return None
    account, session = pair
    device = TotpDevice.objects.select_for_update().filter(account=account).first()
    if device and device.confirmed_at:
        return None
    secret = pyotp.random_base32()
    if device:
        device.encrypted_secret = encrypt(secret)
        device.last_used_step = None
        device.save(update_fields=["encrypted_secret", "last_used_step"])
    else:
        TotpDevice.objects.create(account=account, encrypted_secret=encrypt(secret))
    # Render on the authorized enrollment screen only; never log the seed.
    return secret


def accepted_step(device, code, now):
    if not isinstance(code, str) or len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    otp = pyotp.TOTP(decrypt(device))
    current = int(now.timestamp()) // 30
    for step in (current, current - 1, current + 1):
        if device.last_used_step is not None and step <= device.last_used_step:
            continue
        if hmac.compare_digest(otp.at(step * 30), code):
            return step
    return None


def confirm_enrollment(raw_session, code):
    account_id = session_account_id(raw_session)
    if not account_id:
        return None

    def operation():
        pair = locked_session(raw_session, admin=True)
        if not pair:
            return None
        account, session = pair
        device = TotpDevice.objects.select_for_update().filter(account=account, confirmed_at__isnull=True).first()
        if not device:
            return None
        now = timezone.now()
        step = accepted_step(device, code, now)
        if step is None:
            return None
        device.confirmed_at = now
        device.last_used_step = step
        device.save(update_fields=["confirmed_at", "last_used_step"])
        recovery = [secrets.token_hex(16) for _ in range(10)]
        RecoveryCode.objects.bulk_create([
            RecoveryCode(device=device, digest=token_digest(raw)) for raw in recovery
        ])
        return rotate_after_factor(session, now, recovery)

    return attempt("otp", [("account", account_id, 5)], 300, 300, operation)


def verify_second_factor(raw_session, code):
    account_id = session_account_id(raw_session)
    if not account_id:
        return None

    def operation():
        pair = locked_session(raw_session, admin=True)
        if not pair:
            return None
        account, session = pair
        if session.second_factor_at:
            return None
        device = TotpDevice.objects.select_for_update().filter(account=account, confirmed_at__isnull=False).first()
        if not device:
            return None
        now = timezone.now()
        step = accepted_step(device, code, now)
        if step is not None:
            device.last_used_step = step
            device.save(update_fields=["last_used_step"])
        else:
            if not isinstance(code, str) or len(code) != 32 or not code.isascii():
                return None
            recovery = RecoveryCode.objects.select_for_update().filter(
                device=device, digest=token_digest(code), used_at__isnull=True,
            ).first()
            if not recovery:
                return None
            recovery.used_at = now
            recovery.save(update_fields=["used_at"])
        return rotate_after_factor(session, now)

    return attempt("otp", [("account", account_id, 5)], 300, 300, operation)
