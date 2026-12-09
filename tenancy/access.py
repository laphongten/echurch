"""Account authentication and tenant-scope administration; business scope policy is separate."""
from contextlib import contextmanager
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.utils import timezone

from accounts.models import AuthSession, PlatformGrant, SecurityEvent, TotpDevice, User
from accounts.sessions import digest_session, valid_session

from .context import tenant_transaction
from .models import AccessGrant, GroupPermission, Tenant, TenantAccount
from .registration import ADMIN_ACTIONS


@dataclass(frozen=True)
class Principal:
    account_id: int
    tenant_id: int
    member_id: int
    admin: bool


def deny():
    raise PermissionDenied("Không có quyền truy cập.")


def effective_grants(tenant_id, member, now):
    return AccessGrant.objects.filter(
        tenant_id=tenant_id, member=member, group__active=True,
        revoked_at__isnull=True, starts_at__lte=now,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))


def platform_admin(account, now):
    return PlatformGrant.objects.filter(
        account=account, starts_at__lte=now, revoked_at__isnull=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now)).exists()


@contextmanager
def resolved_session(raw, *, require_factor=True):
    digest = digest_session(raw)
    hint = AuthSession.objects.filter(digest=digest).values_list("account_id", "account__active_tenant_id").first() if digest else None
    if not hint or not hint[1]:
        deny()
    account_id, tenant_id = hint
    with tenant_transaction(tenant_id):
        # Serialize tenant authorization and grant mutations before account locks.
        # Recheck membership and account state after acquiring the lock.
        tenant = Tenant.objects.select_for_update().filter(pk=tenant_id, state=Tenant.State.ACTIVE).first()
        if not tenant:
            deny()
        account = User.objects.select_for_update().get(pk=account_id)
        session = AuthSession.objects.select_for_update().filter(account=account, digest=digest).first()
        if not session or account.active_tenant_id != tenant_id:
            deny()
        now = timezone.now()
        member = TenantAccount.objects.filter(tenant_id=tenant_id, account=account, active=True).first()
        if not member:
            deny()
        grants = effective_grants(tenant_id, member, now)
        platform = platform_admin(account, now)
        admin = grants.filter(scope_type="church", group__scope_types__contains=["church"], group__church_admin=True).exists() or platform
        if not valid_session(session, account, admin=admin, now=now):
            deny()
        enrolled = TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()
        if require_factor and ((platform and not enrolled) or ((platform or enrolled) and not session.second_factor_at)):
            deny()
        yield Principal(account.pk, tenant_id, member.pk, admin), session, grants, enrolled


def session_state(raw):
    with resolved_session(raw, require_factor=False) as (principal, session, _, enrolled):
        platform = platform_admin(session.account, timezone.now())
        if platform and not enrolled:
            return "setup"
        if (platform or enrolled) and not session.second_factor_at:
            return "otp"
        return "ready"


@contextmanager
def tenant_access(raw, action, *, field_group=""):
    actor_id = None
    try:
        # Fail closed until the actual business scope/policy is implemented.
        if action not in ADMIN_ACTIONS or field_group:
            deny()
        with resolved_session(raw) as (principal, session, grants, _):
            actor_id = principal.account_id
            allowed = GroupPermission.objects.filter(
                tenant_id=principal.tenant_id, group_id__in=grants.filter(scope_type="church", group__scope_types__contains=["church"]).values("group_id"),
                action_code=action, field_group=field_group,
            ).exists()
            if not allowed:
                deny()
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            yield principal
    except PermissionDenied:
        # Only fixed event labels; never persist raw session token, request
        # payload or unauthorized object metadata.
        SecurityEvent.objects.create(account_id=actor_id, action="access.denied", result="denied")
        raise

@contextmanager
def account_access(raw):
    """Self-service requires a valid session, not a business permission."""
    with resolved_session(raw) as (principal, session, _, _):
        session.last_seen = timezone.now()
        session.save(update_fields=["last_seen"])
        yield principal
