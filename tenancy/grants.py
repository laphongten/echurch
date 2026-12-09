"""Tenant administration for existing members and scoped grants.

Every mutation rechecks the actor's live permission and the complete permission
tuple. Tenant row lock serializes administrator mutations in this service.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from datetime import datetime, timedelta
from accounts.security import new_token, token_digest
from django.utils import timezone

from accounts.models import TotpDevice
from .access import tenant_access, effective_grants, platform_admin
from .models import AccessGrant, AuditEvent, GroupChangePreview, GroupPermission, PermissionGroup, Tenant, TenantAccount, OrganizationUnit
from finance.models import Fund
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
        raise PermissionDenied("Nhóm này phải được phân loại là nhóm quản trị.")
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
        if set(ADMIN_ACTIONS).issubset(actions) and (not platform_admin(account, now) or TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()):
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
        return _create_grant_locked(principal, member_id, group_id, expires_at=expires_at, reason=reason, scope=scope)


def _create_grant_locked(principal, member_id, group_id, *, expires_at=None, reason="", scope=None, preview=False, expected=None):
    reason = reason.strip()
    if len(reason) > 500:
        raise ValidationError("Ghi chú quá dài.")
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
    state = _grant_preview_state(member, group, scope, now) if preview or expected is not None else None
    if preview:
        return _store_grant_preview(principal, "grant", group, member, scope, state, {
            "member_id": member.pk, "group_id": group.pk, "expires_at": _date_value(expires_at),
            "reason": reason, "scope": [scope.kind, scope.object_id],
        }, now)
    _check_grant_preview(expected, state)
    grant = AccessGrant.objects.create(
        tenant_id=principal.tenant_id, member=member, group=group,
        issuer_id=principal.account_id, starts_at=now, expires_at=expires_at, reason=reason, **scope_values,
    )
    record(principal, "access.grant", grant, {}, reason)
    return grant.pk


def revoke_grant(raw, grant_id, reason):
    with tenant_access(raw, "access.revoke") as principal:
        return _revoke_grant_locked(principal, grant_id, reason)


def _revoke_grant_locked(principal, grant_id, reason, *, preview=False, expected=None):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do thu hồi.")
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
    scope = scope_of_grant(grant)
    state = _grant_preview_state(grant.member, grant.group, scope, now, grant) if preview or expected is not None else None
    if preview:
        return _store_grant_preview(principal, "revoke", grant.group, grant.member, scope, state,
                                    {"grant_id": grant.pk, "reason": reason}, now)
    _check_grant_preview(expected, state)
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
        if data.get("operation") is not None:
            raise ValidationError("Xem trước không thuộc thao tác này.")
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
    with tenant_access(raw, "access.edit") as principal:
        return _edit_grant_locked(principal, grant_id, expires_at=expires_at, reason=reason)


def _edit_grant_locked(principal, grant_id, *, expires_at, reason, preview=False, expected=None):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do sửa quyền.")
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
    scope = scope_of_grant(grant)
    state = _grant_preview_state(grant.member, grant.group, scope, now, grant) if preview or expected is not None else None
    if preview:
        return _store_grant_preview(principal, "edit", grant.group, grant.member, scope, state,
                                    {"grant_id": grant.pk, "expires_at": _date_value(expires_at), "reason": reason}, now)
    _check_grant_preview(expected, state)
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


# Grant previews reuse the existing tenant-owned, one-use group preview store.
# Only fixed server-selected operations are accepted. No mutation is made
# during preview, and confirmation revalidates all permissions under the
# same tenant lock as the mutation.
_GRANT_OPERATIONS = {
    "grant": ("access.grant", _create_grant_locked),
    "edit": ("access.edit", _edit_grant_locked),
    "revoke": ("access.revoke", _revoke_grant_locked),
}


def _date_value(value):
    return value.isoformat() if value else None


def _scope_name(scope):
    if scope.kind == "church":
        return Tenant.objects.get(pk=scope.object_id).name
    model = OrganizationUnit if scope.kind == "unit" else Fund
    return model.objects.get(pk=scope.object_id).name


def _grant_preview_state(member, group, scope, now, grant=None):
    account = member.account
    sources = AccessGrant.objects.filter(member=member, revoked_at__isnull=True).order_by("pk")
    return {
        "group": group_state(group),
        "member": [member.pk, member.active, account.pk, account.active_tenant_id,
                   account.can_use_account, account.session_epoch],
        "scope": [scope.kind, scope.object_id, _scope_name(scope)],
        "sources": [{"id": source.pk, **snapshot(source),
                     "effective": source.starts_at <= now and (source.expires_at is None or source.expires_at > now)
                     and source.group.active}
                    for source in sources.select_related("group")],
        "target": snapshot(grant) if grant else None,
    }


def _check_grant_preview(expected, state):
    if expected is not None and expected != state:
        raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")


def _store_grant_preview(principal, operation, group, member, scope, state, data, now):
    token, digest = new_token()
    GroupChangePreview.objects.create(
        tenant_id=principal.tenant_id, group=group, actor_id=principal.account_id,
        digest=digest, payload={"operation": operation, "state": state, "data": data},
        created_at=now, expires_at=now + timedelta(minutes=30),
    )
    return token, {
        "operation": operation, "member": member.account.display_name or member.account.email,
        "group": group.name, "scope": _scope_name(scope),
        "permissions": group_state(group)["permissions"],
        "old_expiry": state["target"]["expires_at"] if state["target"] else None,
        "new_expiry": data.get("expires_at"), "reason": data["reason"],
        "other_sources": sum(source["effective"] for source in state["sources"]
                             if source["id"] != data.get("grant_id")),
    }


def preview_grant_change(raw, operation, **data):
    if operation not in _GRANT_OPERATIONS:
        raise PermissionDenied()
    action, service = _GRANT_OPERATIONS[operation]
    with tenant_access(raw, action) as principal:
        return service(principal, preview=True, **data)


def confirm_grant_change(raw, operation, token, *, grant_id=None):
    if operation not in _GRANT_OPERATIONS:
        raise PermissionDenied()
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        raise ValidationError("Xem trước đã hết hạn hoặc không hợp lệ.")
    action, service = _GRANT_OPERATIONS[operation]
    with tenant_access(raw, action) as principal:
        locked_tenant(principal)
        now = timezone.now()
        preview = GroupChangePreview.objects.select_for_update().filter(
            tenant_id=principal.tenant_id, actor_id=principal.account_id,
            digest=token_digest(token), consumed_at__isnull=True, expires_at__gt=now,
        ).first()
        if not preview or preview.payload.get("operation") != operation:
            raise ValidationError("Xem trước đã hết hạn hoặc không hợp lệ.")
        data = dict(preview.payload["data"])
        if data.get("grant_id") != grant_id:
            raise ValidationError("Xem trước không thuộc đối tượng này.")
        if "expires_at" in data and data["expires_at"]:
            data["expires_at"] = datetime.fromisoformat(data["expires_at"])
        if "scope" in data:
            data["scope"] = Scope(*data["scope"])
        result = service(principal, expected=preview.payload["state"], **data)
        preview.consumed_at = now
        preview.save(update_fields=["consumed_at"])
        return result


def _handover_target(principal, grant_id, successor_id, reason, now):
    """Confirm a prepared successor; never copy a credential or invent a grant."""
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do chuyển giao.")
    locked_tenant(principal)
    for action in ("access.transfer", "access.grant", "access.revoke"):
        recheck_admin(principal, action, now)
    old = AccessGrant.objects.filter(tenant_id=principal.tenant_id, pk=grant_id,
        revoked_at__isnull=True, starts_at__lte=now, group__active=True,
        member__active=True).select_related("group", "member__account").first()
    if not old or (old.expires_at and old.expires_at <= now):
        raise PermissionDenied()
    scope = scope_of_grant(old)
    tuples = allowed_group(principal, old.group, now, scope=scope)
    if scope.kind == "fund":
        raise ValidationError("Chuyển giao tài chính cần đối chiếu sổ và chứng từ trong phân hệ tài chính.")
    successor = TenantAccount.objects.filter(tenant_id=principal.tenant_id,
        pk=successor_id, active=True).select_related("account").first()
    if not successor or successor.pk == old.member_id or successor.account_id == principal.account_id:
        raise PermissionDenied()
    account = successor.account
    if not account.can_use_account or account.active_tenant_id != principal.tenant_id:
        raise ValidationError("Người nhận chưa có tài khoản hoạt động trong Hội Thánh.")
    enrolled = TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()
    if old.group.church_admin and platform_admin(account, now) and not enrolled:
        raise ValidationError("Người nhận quản trị phải thiết lập 2FA trước.")
    replacement = effective_grants(principal.tenant_id, successor.pk, now).filter(
        group_id=old.group_id, **grant_scope_values(scope)).order_by("pk")
    # Do not transfer a permanent responsibility to a time-limited source,
    # or truncate the effective lifetime of an existing responsibility.
    if old.expires_at is None or old.group.church_admin:
        replacement = replacement.filter(expires_at__isnull=True)
    else:
        from django.db.models import Q
        replacement = replacement.filter(Q(expires_at__isnull=True) | Q(expires_at__gte=old.expires_at))
    target = replacement.first()
    if not target:
        raise ValidationError("Cần cấp và kiểm tra nguồn quyền tương ứng của người nhận trước khi chuyển giao.")
    if old.group.church_admin and not permanent_admin_exists(principal.tenant_id, now, exclude=old.pk):
        raise ValidationError("Không thể làm mất quản trị viên cuối cùng.")
    state = {"old": _grant_preview_state(old.member, old.group, scope, now, old),
        "successor": _grant_preview_state(successor, old.group, scope, now, target),
        "successor_factor": enrolled, "successor_grant": target.pk}
    impact = {"old_member": old.member.account.display_name or old.member.account.email,
        "new_member": account.display_name or account.email, "group": old.group.name,
        "scope": _scope_name(scope), "permissions": sorted([list(pair) for pair in tuples]),
        "old_expiry": old.expires_at, "new_expiry": target.expires_at, "reason": reason,
        "other_sources": sum(source["effective"] for source in state["old"]["sources"] if source["id"] != old.pk)}
    return old, target, state, impact


def preview_handover(raw, grant_id, successor_id, reason):
    with tenant_access(raw, "access.transfer") as principal:
        locked_tenant(principal)
        now = timezone.now()
        old, _, state, impact = _handover_target(principal, grant_id, successor_id, reason, now)
        token, digest = new_token()
        GroupChangePreview.objects.create(tenant_id=principal.tenant_id, group=old.group,
            actor_id=principal.account_id, digest=digest, created_at=now, expires_at=now + timedelta(minutes=30),
            payload={"operation": "handover", "state": state, "data": {
                "grant_id": old.pk, "successor_id": int(successor_id), "reason": reason.strip()}})
        return token, impact


def confirm_handover(raw, grant_id, token):
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.")
    with tenant_access(raw, "access.transfer") as principal:
        locked_tenant(principal)
        now = timezone.now()
        preview = GroupChangePreview.objects.select_for_update().filter(tenant_id=principal.tenant_id,
            actor_id=principal.account_id, digest=token_digest(token), consumed_at__isnull=True,
            expires_at__gt=now).first()
        if not preview or preview.payload.get("operation") != "handover":
            raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.")
        data = preview.payload["data"]
        if data["grant_id"] != grant_id:
            raise ValidationError("Xem trước không thuộc nguồn quyền này.")
        old, target, state, _ = _handover_target(principal, now=now, **data)
        _check_grant_preview(preview.payload["state"], state)
        before = snapshot(old)
        old.revoked_at = now
        old.save(update_fields=["revoked_at"])
        record(principal, "access.revoke", old, before, data["reason"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="access.handover", object_kind="access_grant", object_id=str(old.pk),
            result="success", reason=data["reason"], before=before,
            after={**snapshot(old), "successor_grant_id": target.pk, "successor_member_id": target.member_id})
        preview.consumed_at = now
        preview.save(update_fields=["consumed_at"])
        return target.pk
