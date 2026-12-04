"""Internal challenge operations. Delivery, rate limits and UI are separate.

The raw token is returned once to the delivery caller, never persisted.
Account locks serialize issue/consume/reset. All rejected tokens use one error.
"""
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import AuthChallenge, AuthSession, SecurityEvent, User
from .security import new_token, token_digest, normalize_email


INVALID = "Yêu cầu không hợp lệ hoặc đã hết hạn."
LIFETIME = {
    AuthChallenge.Purpose.VERIFY: timedelta(hours=48),
    AuthChallenge.Purpose.RESET: timedelta(minutes=30),
}


def invalid():
    return ValidationError(INVALID, code="invalid_challenge")


def account_email_valid(account):
    if not account.email_normalized:
        return False
    try:
        return normalize_email(account.email) == account.email_normalized
    except ValidationError:
        return False


@transaction.atomic
def issue(account_id, purpose):
    if purpose not in LIFETIME:
        raise invalid()
    account = User.objects.select_for_update().get(pk=account_id)
    if (
        account.account_state == User.State.DISABLED
        or not account_email_valid(account)
        or (purpose == AuthChallenge.Purpose.RESET and not account.can_use_account)
    ):
        raise invalid()
    now = timezone.now()
    AuthChallenge.objects.filter(
        account=account, purpose=purpose, consumed_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=now)
    raw, digest = new_token()
    AuthChallenge.objects.create(
        account=account, purpose=purpose, digest=digest,
        email_snapshot=account.email_normalized, expires_at=now + LIFETIME[purpose],
    )
    return raw


def locked_challenge(raw, purpose):
    # Bound input before hashing; avoid account enumeration and lock order inversion.
    if not isinstance(raw, str) or len(raw) != 43 or not raw.isascii():
        raise invalid()
    digest = token_digest(raw)
    account_id = AuthChallenge.objects.filter(digest=digest, purpose=purpose).values_list("account_id", flat=True).first()
    if account_id is None:
        raise invalid()
    account = User.objects.select_for_update().get(pk=account_id)
    challenge = AuthChallenge.objects.select_for_update().filter(digest=digest, purpose=purpose, account=account).first()
    if challenge is None:
        raise invalid()
    now = timezone.now()
    if (
        challenge.consumed_at or challenge.revoked_at or challenge.expires_at <= now
        or account.account_state == User.State.DISABLED
        or not account_email_valid(account)
        or challenge.email_snapshot != account.email_normalized
    ):
        raise invalid()
    return account, challenge, now


@transaction.atomic
def verify_email(raw):
    account, challenge, now = locked_challenge(raw, AuthChallenge.Purpose.VERIFY)
    account.verified_email = account.email_normalized
    account.verified_at = now
    account.save(update_fields=["verified_email", "verified_at"])
    challenge.consumed_at = now
    challenge.save(update_fields=["consumed_at"])
    SecurityEvent.objects.create(account=account, action="auth.verify", result="success")
    # Email verification alone does not grant access or activate a tenant.
    return account.pk


@transaction.atomic
def reset_password(raw, password):
    account, challenge, now = locked_challenge(raw, AuthChallenge.Purpose.RESET)
    if not account.can_use_account:
        raise invalid()
    validate_password(password, account)
    account.set_password(password)
    account.session_epoch += 1
    account.save(update_fields=["password", "session_epoch"])
    challenge.consumed_at = now
    challenge.save(update_fields=["consumed_at"])
    AuthChallenge.objects.filter(
        account=account, purpose=AuthChallenge.Purpose.RESET,
        consumed_at__isnull=True, revoked_at__isnull=True,
    ).update(revoked_at=now)
    AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=now)
    SecurityEvent.objects.create(account=account, action='auth.reset', result='success')
    # TOTP and recovery enrollment are not modified by a password reset.
    return account.pk
