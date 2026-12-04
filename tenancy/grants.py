"""Tenant administration for existing members; no business-scope grant yet.

Every mutation rechecks the actor's live permission and the complete permission
tuple. Tenant row lock serializes administrator mutations in this service.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import TotpDevice
from .access import tenant_access, effective_grants
from .models import AccessGrant, AuditEvent, GroupPermission, PermissionGroup, Tenant, TenantAccount
from .registration import ADMIN_ACTIONS


def locked_tenant(principal):
    return Tenant.objects.select_for_update().get(pk=principal.tenant_id)


def actor_actions(principal, now):
    grants = effective_grants(principal.tenant_id, principal.member_id, now)
    return set(GroupPermission.objects.filter(
        tenant_id=principal.tenant_id, group_id__in=grants.values("group_id"),
        field_group="",
    ).values_list("action_code", flat=True))


def recheck_admin(principal, action, now):
    grants = effective_grants(principal.tenant_id, principal.member_id, now)
    if not grants.filter(group__church_admin=True).exists() or action not in actor_actions(principal, now):
        raise PermissionDenied("Không đủ thẩm quyền.")


def allowed_group(principal, group, now):
    tuples = set(GroupPermission.objects.filter(group=group).values_list("action_code", "field_group"))
    actions = actor_actions(principal, now)
    if not principal.admin or not group.active or not tuples or any(
        field or action not in ADMIN_ACTIONS or action not in actions for action, field in tuples
    ):
        raise PermissionDenied("Không đủ thẩm quyền cấp nhóm quyền này.")
    if group.church_admin and not set(ADMIN_ACTIONS).issubset(actions):
        raise PermissionDenied("Không đủ thẩm quyền quản trị.")
    return tuples


def permanent_admin_exists(tenant_id, now, *, exclude=None):
    grants = AccessGrant.objects.filter(
        tenant_id=tenant_id, group__active=True, group__church_admin=True,
        member__active=True, revoked_at__isnull=True, starts_at__lte=now,
        expires_at__isnull=True,
    ).select_related("member__account", "group")
    if exclude is not None:
        grants = grants.exclude(pk=exclude)
    for grant in grants:
        account = grant.member.account
        if account.active_tenant_id != tenant_id or not account.can_use_account:
            continue
        actions = set(GroupPermission.objects.filter(group=grant.group, field_group="")
                      .values_list("action_code", flat=True))
        if set(ADMIN_ACTIONS).issubset(actions) and TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists():
            return True
    return False


def snapshot(grant):
    return {
        "member_id": grant.member_id, "group_id": grant.group_id,
        "starts_at": grant.starts_at.isoformat(),
        "expires_at": grant.expires_at.isoformat() if grant.expires_at else None,
        "revoked_at": grant.revoked_at.isoformat() if grant.revoked_at else None,
    }


def record(principal, action, grant, before, reason):
    AuditEvent.objects.create(
        tenant_id=principal.tenant_id, actor_id=principal.account_id, action=action,
        object_kind="access_grant", object_id=str(grant.pk), result="success",
        reason=reason, before=before, after=snapshot(grant),
    )


def create_grant(raw, member_id, group_id, *, expires_at=None, reason=""):
    with tenant_access(raw, "access.grant") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.grant", now)
        member = TenantAccount.objects.filter(pk=member_id, tenant_id=principal.tenant_id,
                                               active=True).select_related("account").first()
        group = PermissionGroup.objects.filter(pk=group_id, tenant_id=principal.tenant_id,
                                                active=True).first()
        if not member or not group or member.account_id == principal.account_id:
            raise PermissionDenied("Không thể cấp quyền.")
        if not member.account.can_use_account or member.account.active_tenant_id != principal.tenant_id:
            raise PermissionDenied("Tài khoản chưa đủ điều kiện.")
        allowed_group(principal, group, now)
        if expires_at is not None and (timezone.is_naive(expires_at) or expires_at <= now):
            raise ValidationError("Thời hạn cấp quyền không hợp lệ.")
        if group.church_admin and expires_at and not permanent_admin_exists(principal.tenant_id, now):
            raise ValidationError("Phải duy trì quản trị viên không hết hạn.")
        existing = effective_grants(principal.tenant_id, member.pk, now).filter(group=group)
        if existing.exists():
            raise ValidationError("Nhóm quyền này đang có hiệu lực.")
        grant = AccessGrant.objects.create(
            tenant_id=principal.tenant_id, member=member, group=group,
            issuer_id=principal.account_id, starts_at=now, expires_at=expires_at, reason=reason,
        )
        record(principal, "access.grant", grant, {}, reason)
        return grant.pk


def revoke_grant(raw, grant_id, reason):
    reason = reason.strip()
    if not reason:
        raise ValidationError("Cần ghi lý do thu hồi.")
    with tenant_access(raw, "access.revoke") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.revoke", now)
        grant = AccessGrant.objects.select_related("group").filter(
            pk=grant_id, tenant_id=principal.tenant_id, revoked_at__isnull=True,
        ).first()
        if not grant:
            raise PermissionDenied("Không thể thu hồi quyền.")
        allowed_group(principal, grant.group, now)
        if grant.group.church_admin and not permanent_admin_exists(principal.tenant_id, now, exclude=grant.pk):
            raise ValidationError("Không thể thu hồi quản trị viên cuối cùng.")
        before = snapshot(grant)
        grant.revoked_at = now
        grant.save(update_fields=["revoked_at"])
        record(principal, "access.revoke", grant, before, reason)
        return grant.pk
