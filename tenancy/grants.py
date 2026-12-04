"""Tenant administration for existing members; no business-scope grant yet.

Every mutation rechecks the actor's live permission and the complete permission
tuple. Tenant row lock serializes administrator mutations in this service.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from datetime import timedelta
from accounts.security import new_token, token_digest
from django.utils import timezone

from accounts.models import TotpDevice
from .access import tenant_access, effective_grants
from .models import AccessGrant, AuditEvent, GroupChangePreview, GroupPermission, PermissionGroup, Tenant, TenantAccount
from .registration import ADMIN_ACTIONS
from .scope_policy import Scope, resolve_scope
from .business_permissions import validated_tuples


def locked_tenant(principal):
    return Tenant.objects.select_for_update().get(pk=principal.tenant_id)


def actor_actions(principal, now):
    grants = effective_grants(principal.tenant_id, principal.member_id, now).filter(scope_type="church", group__scope_types__contains=["church"])
    return set(GroupPermission.objects.filter(
        tenant_id=principal.tenant_id, group_id__in=grants.values("group_id"),
        field_group="",
    ).values_list("action_code", flat=True))


def recheck_admin(principal, action, now):
    grants = effective_grants(principal.tenant_id, principal.member_id, now).filter(scope_type="church", group__scope_types__contains=["church"])
    if not grants.filter(group__church_admin=True).exists() or action not in actor_actions(principal, now):
        raise PermissionDenied("Không đủ thẩm quyền.")


def allowed_group(principal, group, now, *, scope=None, allow_inactive_scope=False):
    tuples = set(GroupPermission.objects.filter(group=group).values_list("action_code", "field_group"))
    actions = actor_actions(principal, now)
    if scope is not None and not group.church_admin and tuples and all(action not in ADMIN_ACTIONS for action, _ in tuples):
        # Full account administration authority is distinct from business use.
        # Partial account administrators cannot delegate these business tuples.
        if not principal.admin or not group.active or not set(ADMIN_ACTIONS).issubset(actions) or scope.kind not in group.scope_types:
            raise PermissionDenied("Không đủ thẩm quyền cấp quyền nghiệp vụ.")
        if not allow_inactive_scope:
            resolve_scope(principal, scope)
        return validated_tuples(scope.kind, tuples)
    if scope is not None and scope.kind != "church":
        raise PermissionDenied()
    if not principal.admin or not group.active or group.scope_types != ["church"] or not tuples or any(
        field or action not in ADMIN_ACTIONS or action not in actions for action, field in tuples
    ):
        raise PermissionDenied("Không đủ thẩm quyền cấp nhóm quyền này.")
    if any(action != "access.view" for action, field in tuples) and not group.church_admin:
        raise PermissionDenied("Nhóm quản trị cần xác thực hai bước.")
    if group.church_admin and not set(ADMIN_ACTIONS).issubset(actions):
        raise PermissionDenied("Không đủ thẩm quyền quản trị.")
    return tuples


def permanent_admin_exists(tenant_id, now, *, exclude=None, exclude_member=None):
    grants = AccessGrant.objects.filter(
        tenant_id=tenant_id, group__active=True, group__church_admin=True, scope_type="church",
        group__scope_types__contains=["church"],
        member__active=True, revoked_at__isnull=True, starts_at__lte=now,
        expires_at__isnull=True,
    ).select_related("member__account", "group")
    if exclude is not None:
        grants = grants.exclude(pk=exclude)
    if exclude_member is not None:
        grants = grants.exclude(member_id=exclude_member)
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
        "scope_type": grant.scope_type, "scope_unit_id": grant.scope_unit_id, "scope_fund_id": grant.scope_fund_id,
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


def create_grant(raw, member_id, group_id, *, expires_at=None, reason="", scope=None):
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
        scope = scope or Scope("church", principal.tenant_id)
        resolve_scope(principal, scope)
        allowed_group(principal, group, now, scope=scope)
        if expires_at is not None and (timezone.is_naive(expires_at) or expires_at <= now):
            raise ValidationError("Thời hạn cấp quyền không hợp lệ.")
        if group.church_admin and expires_at and not permanent_admin_exists(principal.tenant_id, now):
            raise ValidationError("Phải duy trì quản trị viên không hết hạn.")
        scope_values = grant_scope_values(scope)
        existing = effective_grants(principal.tenant_id, member.pk, now).filter(group=group, **scope_values)
        if existing.exists():
            raise ValidationError("Nhóm quyền này đang có hiệu lực.")
        grant = AccessGrant.objects.create(
            tenant_id=principal.tenant_id, member=member, group=group,
            issuer_id=principal.account_id, starts_at=now, expires_at=expires_at, reason=reason, **scope_values,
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
        allowed_group(principal, grant.group, now, scope=scope_of_grant(grant), allow_inactive_scope=True)
        if grant.group.church_admin and not permanent_admin_exists(principal.tenant_id, now, exclude=grant.pk):
            raise ValidationError("Không thể thu hồi quản trị viên cuối cùng.")
        before = snapshot(grant)
        grant.revoked_at = now
        grant.save(update_fields=["revoked_at"])
        record(principal, "access.revoke", grant, before, reason)
        return grant.pk

def group_state(group):
    return {
        "name": group.name,
        "active": group.active,
        "admin": group.church_admin,
        "scope_types": group.scope_types,
        "permissions": [list(p) for p in GroupPermission.objects.filter(group=group)
                        .order_by("action_code", "field_group").values_list("action_code", "field_group")],
    }


def group_actions_allowed(principal, actions, now):
    if not actions or not set(actions).issubset(ADMIN_ACTIONS) or not set(actions).issubset(actor_actions(principal, now)):
        raise PermissionDenied("Không đủ thẩm quyền thiết lập quyền.")
    admin = bool(set(actions) - {"access.view"})
    if admin and not set(ADMIN_ACTIONS).issubset(actor_actions(principal, now)):
        raise PermissionDenied("Không đủ thẩm quyền thiết lập nhóm quản trị.")
    return admin


def validate_name(name):
    name = name.strip()
    if not name or len(name) > 200:
        raise ValidationError("Tên nhóm quyền không hợp lệ.")
    return name


def create_group(raw, name, actions):
    name = validate_name(name)
    with tenant_access(raw, "access.group") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.group", now)
        admin = group_actions_allowed(principal, actions, now)
        if PermissionGroup.objects.filter(name__iexact=name, active=True).exists():
            raise ValidationError("Tên nhóm quyền đã tồn tại.")
        group = PermissionGroup.objects.create(tenant_id=principal.tenant_id, name=name, church_admin=admin)
        GroupPermission.objects.bulk_create([
            GroupPermission(tenant_id=principal.tenant_id, group=group, action_code=action)
            for action in sorted(set(actions))
        ])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="access.group_create", object_kind="permission_group", object_id=str(group.pk),
            result="success", after=group_state(group))
        return group.pk


def editable_group(principal, group_id, now):
    group = PermissionGroup.objects.filter(pk=group_id, active=True).first()
    if not group:
        raise PermissionDenied()
    tuples = set(GroupPermission.objects.filter(group=group).values_list("action_code", "field_group"))
    if tuples and all(action not in ADMIN_ACTIONS for action, _ in tuples):
        if not principal.admin or not set(ADMIN_ACTIONS).issubset(actor_actions(principal, now)) or group.church_admin or len(group.scope_types) != 1:
            raise PermissionDenied()
        validated_tuples(group.scope_types[0], tuples)
    else:
        allowed_group(principal, group, now)
    if AccessGrant.objects.filter(tenant_id=principal.tenant_id, member_id=principal.member_id, group=group, revoked_at__isnull=True).exists():
        # Do not let a user modify a source of their own effective rights.
        raise PermissionDenied("Không sửa nhóm quyền đang cấp cho chính mình.")
    return group


def impact(group):
    return AccessGrant.objects.filter(group=group, revoked_at__isnull=True).order_by("pk")


def grant_state_list(group):
    return [{"id": grant.pk, **snapshot(grant)} for grant in impact(group)]


def preview_group(raw, group_id, *, name, actions, disable=False, reason, pairs=None):
    name = validate_name(name)
    reason = reason.strip()
    if not reason:
        raise ValidationError("Cần ghi lý do thay đổi.")
    with tenant_access(raw, "access.group") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.group", now)
        group = editable_group(principal, group_id, now)
        business = all(p[0] not in ADMIN_ACTIONS for p in group_state(group)["permissions"])
        if business != (pairs is not None):
            raise PermissionDenied()
        proposed = sorted(set(actions))
        proposed_pairs = []
        if not disable:
            if business:
                proposed_pairs = [list(p) for p in sorted(validated_tuples(group.scope_types[0], pairs))]
            else:
                group_actions_allowed(principal, proposed, now)
        payload = {
            "tenant": principal.tenant_id, "actor": principal.account_id, "group": group.pk,
            "before": group_state(group), "grants": grant_state_list(group),
            "name": name, "actions": proposed, "disable": bool(disable), "reason": reason,
            "business": business, "pairs": proposed_pairs,
        }
        token, digest = new_token()
        GroupChangePreview.objects.create(tenant_id=principal.tenant_id, group=group, actor_id=principal.account_id,
            digest=digest, payload=payload, created_at=now, expires_at=now + timedelta(minutes=30))
        labels = [g.member.account.display_name or g.member.account.email
                  for g in impact(group).select_related("member__account")]
        return token, labels


def confirm_group(raw, group_id, token):
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        raise ValidationError("Xem trước đã hết hạn hoặc không hợp lệ.")
    with tenant_access(raw, "access.group") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.group", now)
        preview = GroupChangePreview.objects.select_for_update().filter(
            tenant_id=principal.tenant_id, group_id=group_id, actor_id=principal.account_id,
            digest=token_digest(token), consumed_at__isnull=True, expires_at__gt=now,
        ).first()
        if not preview:
            raise ValidationError("Xem trước đã hết hạn hoặc không hợp lệ.")
        data = preview.payload
        if (data["tenant"], data["actor"], data["group"]) != (principal.tenant_id, principal.account_id, group_id):
            raise PermissionDenied()
        group = editable_group(principal, group_id, now)
        before = group_state(group)
        if data["before"] != before or data["grants"] != grant_state_list(group):
            raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")
        if data["disable"]:
            group.active = False
            group.save(update_fields=["active"])
            for grant in impact(group):
                old = snapshot(grant)
                grant.revoked_at = now
                grant.save(update_fields=["revoked_at"])
                record(principal, "access.revoke", grant, old, data["reason"])
        else:
            if data.get("business"):
                tuples = validated_tuples(group.scope_types[0], data["pairs"])
                group.church_admin = False
            else:
                group.church_admin = group_actions_allowed(principal, data["actions"], now)
                tuples = {(action, "") for action in data["actions"]}
            group.name = validate_name(data["name"])
            if PermissionGroup.objects.filter(name__iexact=group.name, active=True).exclude(pk=group.pk).exists():
                raise ValidationError("Tên nhóm quyền đã tồn tại.")
            group.save(update_fields=["name", "church_admin"])
            GroupPermission.objects.filter(group=group).delete()
            GroupPermission.objects.bulk_create([
                GroupPermission(tenant_id=principal.tenant_id, group=group, action_code=action, field_group=field)
                for action, field in sorted(tuples)
            ])
        if not permanent_admin_exists(principal.tenant_id, now):
            raise ValidationError("Không thể làm mất quản trị viên cuối cùng.")
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="access.group_disable" if data["disable"] else "access.group_edit",
            object_kind="permission_group", object_id=str(group.pk), result="success",
            reason=data["reason"], before=before, after=group_state(group))
        preview.consumed_at = now
        preview.save(update_fields=["consumed_at"])

def edit_grant_expiry(raw, grant_id, *, expires_at, reason):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do sửa quyền.")
    with tenant_access(raw, "access.edit") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.edit", now)
        recheck_admin(principal, "access.grant", now)
        # Only currently effective grants may be edited.
        grant = AccessGrant.objects.filter(tenant_id=principal.tenant_id, pk=grant_id,
            member__active=True, group__active=True,
            starts_at__lte=now, revoked_at__isnull=True).select_related("group", "member__account").first()
        if not grant or (grant.expires_at and grant.expires_at <= now):
            raise ValidationError("Quyền không còn hiệu lực; phải cấp mới.")
        if grant.member.account_id == principal.account_id or not grant.member.account.can_use_account:
            raise PermissionDenied()
        allowed_group(principal, grant.group, now, scope=scope_of_grant(grant))
        if expires_at is not None and (timezone.is_naive(expires_at) or expires_at <= now):
            raise ValidationError("Thời hạn không hợp lệ.")
        if grant.group.church_admin and expires_at is not None and not permanent_admin_exists(principal.tenant_id, now, exclude=grant.pk):
            raise ValidationError("Không thể đặt hạn làm mất quản trị viên cuối cùng.")
        before = snapshot(grant)
        grant.expires_at = expires_at
        grant.save(update_fields=["expires_at"])
        record(principal, "access.edit", grant, before, reason)
        return grant.pk

def scope_of_grant(grant):
    return Scope(grant.scope_type, grant.scope_unit_id if grant.scope_type == "unit"
                 else grant.scope_fund_id if grant.scope_type == "fund" else grant.tenant_id)


def grant_scope_values(scope):
    return {"scope_type": scope.kind, "scope_unit_id": scope.object_id if scope.kind == "unit" else None,
            "scope_fund_id": scope.object_id if scope.kind == "fund" else None}


def create_business_group(raw, name, scope_kind, pairs):
    name = validate_name(name)
    tuples = validated_tuples(scope_kind, pairs)
    with tenant_access(raw, "access.group") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.group", now)
        if not set(ADMIN_ACTIONS).issubset(actor_actions(principal, now)):
            raise PermissionDenied("Không đủ thẩm quyền cấu hình quyền nghiệp vụ.")
        if PermissionGroup.objects.filter(name__iexact=name, active=True).exists():
            raise ValidationError("Tên nhóm quyền đã tồn tại.")
        group = PermissionGroup.objects.create(tenant_id=principal.tenant_id, name=name, scope_types=[scope_kind])
        GroupPermission.objects.bulk_create([GroupPermission(tenant_id=principal.tenant_id,
            group=group, action_code=action, field_group=field) for action, field in sorted(tuples)])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="access.group_create", object_kind="permission_group", object_id=str(group.pk),
            result="success", after=group_state(group))
        return group.pk
