"""Global platform sessions are not tenant sessions. No business queries here."""
from contextlib import contextmanager

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from tenancy.context import require_runtime_role
from .models import PlatformGrant, TotpDevice
from .sessions import locked_session

PLATFORM_ACTIONS = ("platform.registration.review", "recovery.review", "tenant.suspend")


def effective_platform_actions(account, now):
    return set(PlatformGrant.objects.filter(
        account=account, action_code__in=PLATFORM_ACTIONS,
        starts_at__lte=now, revoked_at__isnull=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now)).values_list("action_code", flat=True))


@contextmanager
def platform_access(raw, action=None, *, require_factor=True):
    require_runtime_role()
    with transaction.atomic():
        pair = locked_session(raw, admin=True)
        if not pair:
            raise PermissionDenied()
        account, session = pair
        now = timezone.now()
        actions = effective_platform_actions(account, now)
        if not actions or (action is not None and action not in actions):
            raise PermissionDenied()
        enrolled = TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()
        if require_factor and (not enrolled or not session.second_factor_at):
            raise PermissionDenied()
        if require_factor:
            session.last_seen = now
            session.save(update_fields=["last_seen"])
        yield account, session, actions, enrolled


def platform_state(raw):
    with platform_access(raw, require_factor=False) as (_, session, _, enrolled):
        if not enrolled:
            return "setup"
        return "ready" if session.second_factor_at else "otp"
