"""Explicit tenant account suspension/reactivation; preserve historical grants.

Only church-scope authority implemented in this checkpoint. Scope-aware
business grant administration and cross-church transfer remain separate.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import AuthChallenge, AuthSession, PlatformGrant, User
from django.db.models import Q

from .access import tenant_access, effective_grants
from .grants import allowed_group, locked_tenant, permanent_admin_exists, recheck_admin, record, snapshot
from .models import AccessGrant, AuditEvent, Invitation, PermissionGroup, TenantAccount


def reason_text(reason):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do.")
    return reason


def target_account(principal, member_id, now):
    member = TenantAccount.objects.filter(tenant_id=principal.tenant_id, pk=member_id, active=True).first()
    if not member or member.account_id == principal.account_id:
        raise PermissionDenied()
    account = User.objects.select_for_update().get(pk=member.account_id)
    if account.active_tenant_id != principal.tenant_id:
        raise PermissionDenied()
    # A tenant administrator cannot disable global platform privileges.
    if PlatformGrant.objects.filter(account=account, starts_at__lte=now, revoked_at__isnull=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    ).exists():
        raise PermissionDenied()
    return member, account


def invalidate(account, now):
    account.session_epoch += 1
    account.save(update_fields=["is_active", "account_state", "session_epoch"])
    AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=now)
    AuthChallenge.objects.filter(account=account, consumed_at__isnull=True, revoked_at__isnull=True).update(revoked_at=now)


def log_state(principal, member, old, new, reason):
    AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
        action="access.account_disable" if new == User.State.DISABLED else "access.account_reactivate",
        object_kind="tenant_account", object_id=str(member.pk), result="success", reason=reason,
        before={"state": old}, after={"state": new})


def disable_account(raw, member_id, reason):
    reason = reason_text(reason)
    with tenant_access(raw, "access.revoke") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.revoke", now)
        member, account = target_account(principal, member_id, now)
        if not account.can_use_account:
            raise ValidationError("Tài khoản không ở trạng thái hoạt động.")
        for grant in effective_grants(principal.tenant_id, member, now).select_related("group"):
            if grant.scope_type != "church":
                raise PermissionDenied("Chưa hỗ trợ thu hồi nguồn quyền đơn vị/quỹ tại thao tác này.")
            allowed_group(principal, grant.group, now)
        if not permanent_admin_exists(principal.tenant_id, now, exclude_member=member.pk):
            raise ValidationError("Không thể vô hiệu hóa quản trị viên cuối cùng.")
        for grant in AccessGrant.objects.filter(member=member, revoked_at__isnull=True):
            old = snapshot(grant)
            grant.revoked_at = now
            grant.save(update_fields=["revoked_at"])
            record(principal, "access.revoke", grant, old, reason)
        # Pending invitations cannot silently restore access.
        for invite in Invitation.objects.filter(email=account.email_normalized,
                consumed_at__isnull=True, revoked_at__isnull=True):
            invite.revoked_at = now
            invite.save(update_fields=["revoked_at"])
            AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
                action="access.invite_revoke", object_kind="invitation", object_id=str(invite.pk),
                result="success", reason=reason)
        old = account.account_state
        account.account_state = User.State.DISABLED
        account.is_active = False
        invalidate(account, now)
        log_state(principal, member, old, account.account_state, reason)


def reactivate_account(raw, member_id, group_ids, reason):
    reason = reason_text(reason)
    with tenant_access(raw, "access.edit") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.edit", now)
        recheck_admin(principal, "access.grant", now)
        member, account = target_account(principal, member_id, now)
        if account.account_state != User.State.DISABLED or not account.email_is_verified:
            raise ValidationError("Tài khoản chưa đủ điều kiện kích hoạt lại.")
        if AccessGrant.objects.filter(member=member, revoked_at__isnull=True).exists():
            raise ValidationError("Cần xử lý nguồn quyền cũ trước khi kích hoạt lại.")
        try:
            ids = {int(gid) for gid in group_ids}
        except (TypeError, ValueError):
            raise ValidationError("Nhóm quyền không hợp lệ.") from None
        if not ids:
            raise ValidationError("Chọn quyền mới đã rà soát.")
        groups = list(PermissionGroup.objects.filter(pk__in=ids, active=True))
        if len(groups) != len(ids):
            raise PermissionDenied()
        for group in groups:
            allowed_group(principal, group, now)
        old = account.account_state
        account.account_state = User.State.ACTIVE
        account.is_active = True
        invalidate(account, now)
        for group in groups:
            grant = AccessGrant.objects.create(tenant_id=principal.tenant_id, member=member, group=group,
                issuer_id=principal.account_id, starts_at=now, reason=reason)
            record(principal, "access.grant", grant, {}, reason)
        log_state(principal, member, old, account.account_state, reason)
