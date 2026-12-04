"""Password-authenticated sessions; tenant permission checks remain separate."""
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .limits import attempt
from .models import AuthSession, SecurityEvent, User
from .security import normalize_email, new_token, token_digest


def digest_session(raw):
    if not isinstance(raw, str) or len(raw) != 43 or not raw.isascii():
        return None
    return token_digest(raw)


def login_password(email, password, source):
    # Source must be resolved by the server; never use an unchecked proxy header.
    if not isinstance(email, str) or not isinstance(password, str) or not source:
        return None
    try:
        normalized = normalize_email(email)
    except ValidationError:
        normalized = ""
    rate_key = normalized or email.strip().casefold()[:254]

    def operation():
        account = User.objects.select_for_update().filter(email_normalized=normalized).first() if normalized else None
        if len(password) > 128:
            return None
        if account is None:
            make_password(password)
            return None
        correct = account.check_password(password)
        if not correct or not account.can_use_account:
            return None
        now = timezone.now()
        raw, digest = new_token()
        AuthSession.objects.create(
            account=account, digest=digest, epoch=account.session_epoch,
            created_at=now, last_seen=now,
        )
        return raw

    return attempt("login", [("account", rate_key, 5), ("source", source, 30)],
                   900, 900, operation)


def session_account_id(raw):
    digest = digest_session(raw)
    if not digest:
        return None
    return AuthSession.objects.filter(digest=digest).values_list("account_id", flat=True).first()


def valid_session(session, account, *, admin, now=None):
    now = now or timezone.now()
    idle = timedelta(minutes=30) if admin else timedelta(hours=2)
    absolute = timedelta(hours=12 if admin else 24)
    return bool(
        account.can_use_account and session.account_id == account.pk
        and session.epoch == account.session_epoch and not session.revoked_at
        and session.last_seen + idle > now and session.created_at + absolute > now
    )


def locked_session(raw, *, admin):
    """Call within transaction; lock account before session."""
    account_id = session_account_id(raw)
    if not account_id:
        return None
    account = User.objects.select_for_update().get(pk=account_id)
    session = AuthSession.objects.select_for_update().filter(
        digest=digest_session(raw), account=account
    ).first()
    if not session or not valid_session(session, account, admin=admin):
        return None
    return account, session


@transaction.atomic
def logout(raw):
    pair = locked_session(raw, admin=False)
    if pair:
        account, session = pair
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
        SecurityEvent.objects.create(account=account, action="auth.logout", result="success")


@transaction.atomic
def logout_all(raw):
    pair = locked_session(raw, admin=False)
    if not pair:
        return False
    account, _ = pair
    account.session_epoch += 1
    account.save(update_fields=["session_epoch"])
    AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=timezone.now())
    SecurityEvent.objects.create(account=account, action="auth.logout_all", result="success")
    return True
