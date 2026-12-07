"""Exact permission tuple matching. NOT a complete business authorization.

Only server-side services may resolve a target and call this helper within
resolved_session. The caller must still apply the relevant row/field/business
restrictions in SRS, including Quản nhiệm, closed funds, historical scopes.
No business endpoint is enabled by this module.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from finance.models import Fund
from .models import GroupPermission, OrganizationUnit, Tenant
from .access import effective_grants, resolved_session
from .registration import ADMIN_ACTIONS
from accounts.models import SecurityEvent


@dataclass(frozen=True)
class Scope:
    kind: str
    object_id: int


def resolve_scope(principal, scope):
    if not isinstance(scope, Scope) or type(scope.object_id) is not int or scope.object_id <= 0:
        raise PermissionDenied()
    if scope.kind == "church":
        obj = Tenant.objects.filter(pk=scope.object_id, pk__exact=principal.tenant_id, state=Tenant.State.ACTIVE).first()
    elif scope.kind == "unit":
        obj = OrganizationUnit.objects.filter(pk=scope.object_id, tenant_id=principal.tenant_id, active=True).first()
    elif scope.kind == "fund":
        obj = Fund.objects.filter(pk=scope.object_id, tenant_id=principal.tenant_id).first()
    else:
        raise PermissionDenied()
    if obj is None:
        raise PermissionDenied()
    return obj


def permission_tuple_exists(principal, scope, action, field_group="", *, now=None):
    """A tuple match is necessary but not sufficient for business access."""
    resolve_scope(principal, scope)
    return _resolved_tuple_exists(principal, scope, action, field_group, now=now)


def permission_any_action_exists(principal, scope, actions, field_group="", *, now=None):
    """Match any complete action tuple for one resolved scope and field group."""
    resolve_scope(principal, scope)
    return _resolved_permissions(principal, scope, field_group, now=now).filter(
        action_code__in=actions).exists()


def _resolved_tuple_exists(principal, scope, action, field_group="", *, now=None):
    """Internal only: target already resolved in the same locked transaction."""
    return _resolved_permissions(principal, scope, field_group, now=now).filter(
        action_code=action).exists()


def _resolved_permissions(principal, scope, field_group, *, now=None):
    grants = effective_grants(principal.tenant_id, principal.member_id, now or timezone.now()).filter(
        scope_type=scope.kind, group__scope_types__contains=[scope.kind],
    )
    if scope.kind == "unit":
        grants = grants.filter(scope_unit_id=scope.object_id)
    elif scope.kind == "fund":
        grants = grants.filter(scope_fund_id=scope.object_id)
    return GroupPermission.objects.filter(tenant_id=principal.tenant_id,
        group_id__in=grants.values("group_id"), field_group=field_group)


FINANCE_WRITE_ACTIONS = frozenset({
    "finance.fund_create", "finance.create", "finance.edit", "finance.cancel", "finance.category",
    "finance.opening_adjust", "finance.lock", "finance.reopen",
    "finance.transfer", "finance.settle",
})


def require_finance_identity(principal, fund, action):
    """Mandatory FR-FIN-03 guard, under the same tenant lock as grants.

    A currently unlinked pastor makes an unlinked actor ambiguous. Until
    identity is verified, fail closed on church-fund writes only. Read
    rights and independent unit funds still use their normal permission
    checks. Does not by itself authorize any ledger action.
    """
    if action not in FINANCE_WRITE_ACTIONS:
        return
    if fund.tenant_id != principal.tenant_id:
        raise PermissionDenied()
    if fund.kind == Fund.Kind.UNIT:
        return
    require_church_finance_writer(principal)


def require_church_finance_writer(principal):
    """D-078 applies also before a new church fund has an ID."""
    from .models import AccountPersonLink, MinistryAssignment
    from .account_person_link import canonical_id, links_for_person
    pastor = MinistryAssignment.objects.filter(tenant_id=principal.tenant_id,
        kind="pastor", valid_to__isnull=True).values_list("person_id",flat=True).first()
    if pastor is None:
        return
    actor_link = AccountPersonLink.objects.filter(tenant_id=principal.tenant_id,
        member_id=principal.member_id).first()
    if actor_link:
        if canonical_id(principal.tenant_id, actor_link.person_id) == pastor:
            raise PermissionDenied()
    elif not links_for_person(principal.tenant_id,pastor).exists():
        raise PermissionDenied()


def require_scoped_permission(principal, scope, action, field_group="", *, business_guard):
    """Mandatory business guard supplied by the service, never by the client."""
    target = resolve_scope(principal, scope)
    if scope.kind == "fund":
        require_finance_identity(principal,target,action)
    if action == "finance.fund_create":
        if scope.kind != "church":
            raise PermissionDenied()
        require_church_finance_writer(principal)
    # The target was resolved above under the same tenant lock. Do not
    # fetch it twice; the effective grant and business guard remain mandatory.
    if not _resolved_tuple_exists(principal, scope, action, field_group) or not business_guard(target):
        raise PermissionDenied()
    return target

@contextmanager
def scoped_access(raw, scope, action, field_group="", *, business_guard):
    """Authenticate, lock tenant, resolve target, check exact tuple and rule.

    Use from a server-side business service only. The guard must check its
    own row permissions and required business conditions. This wrapper does
    not grant access by itself and deliberately excludes account admin actions.
    """
    actor_id = None
    try:
        if action in ADMIN_ACTIONS or action.startswith("platform.") or action in {"recovery.review", "tenant.suspend"}:
            raise PermissionDenied()
        with resolved_session(raw) as (principal, session, _, _):
            actor_id = principal.account_id
            target = require_scoped_permission(principal, scope, action, field_group,
                                               business_guard=business_guard)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            yield principal, target
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor_id, action="access.denied", result="denied")
        raise
