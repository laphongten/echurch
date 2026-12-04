"""Explicit tenant account suspension/reactivation; preserve historical grants.

Only church-scope authority implemented in this checkpoint. Scope-aware
business grant administration and cross-church transfer remain separate.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import AuthChallenge, AuthSession, PlatformGrant, User
from django.db.models import Q

from .access import tenant_access, effective_grants
from .grants import allowed_group, locked_tenant, permanent_admin_exists, recheck_admin, record, snapshot, scope_of_grant, group_state
from .invitations import _save_preview, _load_preview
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
    with tenant_access(raw, "access.revoke") as principal:
        return _disable_locked(principal, member_id, reason)


def _disable_locked(principal, member_id, reason, *, preview=False, expected=None):
    reason = reason_text(reason)
    locked_tenant(principal)
    now = timezone.now()
    recheck_admin(principal, "access.revoke", now)
    member, account = target_account(principal, member_id, now)
    if not account.can_use_account:
        raise ValidationError("Tài khoản không ở trạng thái hoạt động.")
    # Disabling revokes all sources, including future grants and pending
    # invitations. Check authority over every still-usable source, not
    # just grants effective at this instant.
    sources = AccessGrant.objects.filter(member=member, revoked_at__isnull=True, group__active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now))
    for grant in sources.select_related("group"):
        allowed_group(principal, grant.group, now, scope=scope_of_grant(grant), allow_inactive_scope=True)
    invitations = Invitation.objects.filter(email=account.email_normalized, consumed_at__isnull=True,
        revoked_at__isnull=True, expires_at__gt=now, group__active=True).filter(
        Q(grant_expires_at__isnull=True) | Q(grant_expires_at__gt=now))
    for invite in invitations.select_related("group"):
        allowed_group(principal, invite.group, now, scope=scope_of_grant(invite), allow_inactive_scope=True)
    if not permanent_admin_exists(principal.tenant_id, now, exclude_member=member.pk):
        raise ValidationError("Không thể vô hiệu hóa quản trị viên cuối cùng.")
    if preview or expected is not None:
        state = _lifecycle_state(member, account)
        if preview:
            return _preview_lifecycle(principal, "disable", member, account, state, {"member_id": member.pk, "reason": reason}, now)
        if state != expected:
            raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")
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
    with tenant_access(raw, "access.edit") as principal:
        return _reactivate_locked(principal, member_id, group_ids, reason)


def _reactivate_locked(principal, member_id, group_ids, reason, *, preview=False, expected=None):
    reason = reason_text(reason)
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
    groups = list(PermissionGroup.objects.filter(pk__in=ids, active=True).order_by("pk"))
    if len(groups) != len(ids):
        raise PermissionDenied()
    for group in groups:
        allowed_group(principal, group, now)
    if preview or expected is not None:
        state = _lifecycle_state(member, account)
        state["new_groups"] = [group_state(group) for group in groups]
        if preview:
            return _preview_lifecycle(principal, "reactivate", member, account, state,
                {"member_id": member.pk, "group_ids": sorted(ids), "reason": reason}, now)
        if state != expected:
            raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")
    old = account.account_state
    account.account_state = User.State.ACTIVE
    account.is_active = True
    invalidate(account, now)
    for group in groups:
        grant = AccessGrant.objects.create(tenant_id=principal.tenant_id, member=member, group=group,
            issuer_id=principal.account_id, starts_at=now, reason=reason)
        record(principal, "access.grant", grant, {}, reason)
    log_state(principal, member, old, account.account_state, reason)


def _lifecycle_state(member, account):
    return {
        "account": [account.pk, account.account_state, account.is_active, account.email_is_verified,
                    account.active_tenant_id, account.session_epoch],
        "member": member.pk,
        "sources": [{"id": g.pk, **snapshot(g), "group": group_state(g.group)}
                    for g in AccessGrant.objects.filter(member=member, revoked_at__isnull=True)
                        .select_related("group").order_by("pk")],
        "invites": list(Invitation.objects.filter(email=account.email_normalized,
            consumed_at__isnull=True, revoked_at__isnull=True).order_by("pk").values_list("pk", flat=True)),
    }


def _preview_lifecycle(principal, operation, member, account, state, data, now):
    token = _save_preview(principal.tenant_id, principal.account_id, None, operation, state, data, now)
    return token, {
        "operation": operation, "member": account.display_name or account.email,
        "groups": [g["group"]["name"] for g in state["sources"]],
        "invites": len(state["invites"]), "new_groups": state.get("new_groups", []),
        "reason": data["reason"],
    }


_LIFECYCLE = {"disable": ("access.revoke", _disable_locked),
              "reactivate": ("access.edit", _reactivate_locked)}


def preview_account_lifecycle(raw, operation, **data):
    if operation not in _LIFECYCLE:
        raise PermissionDenied()
    action, handler = _LIFECYCLE[operation]
    with tenant_access(raw, action) as principal:
        return handler(principal, preview=True, **data)


def confirm_account_lifecycle(raw, operation, member_id, token):
    if operation not in _LIFECYCLE:
        raise PermissionDenied()
    action, handler = _LIFECYCLE[operation]
    with tenant_access(raw, action) as principal:
        locked_tenant(principal)
        now = timezone.now()
        row = _load_preview(principal.tenant_id, principal.account_id, operation, token, now)
        data = row.payload["data"]
        if data["member_id"] != member_id or row.group_id is not None:
            raise ValidationError("Xem trước không thuộc tài khoản này.")
        handler(principal, expected=row.payload["state"], **data)
        row.consumed_at = now
        row.save(update_fields=["consumed_at"])
