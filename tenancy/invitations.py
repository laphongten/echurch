"""One-time email invitations. The opaque routing table contains only digests.

A token proves mailbox possession for a new account. Existing accounts must
also have a fully authenticated session in the same tenant. A transfer requires a separate, explicit, authenticated operation.
"""
from datetime import datetime, timedelta
import uuid

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from accounts.limits import request_limit
from accounts.models import AuthChallenge, AuthSession, TotpDevice, User
from accounts.sessions import digest_session, valid_session
from accounts.security import new_token, normalize_email, token_digest

from .access import Principal, account_access, effective_grants, tenant_access, platform_admin
from .context import require_runtime_role, tenant_transaction
from .grants import allowed_group, locked_tenant, recheck_admin, record, permanent_admin_exists, snapshot as grant_snapshot, scope_of_grant, grant_scope_values, group_state
from .scope_policy import Scope, resolve_scope
from .models import AccessGrant, AuditEvent, Invitation, InvitationRoute, PermissionGroup, Tenant, TenantAccount, GroupChangePreview


INVALID = "Lời mời không hợp lệ, hết hạn hoặc tài khoản chưa đủ điều kiện."


def invalid():
    return ValidationError(INVALID)


def snapshot(tuples):
    return [list(item) for item in sorted(tuples)]


def event(invite, actor_id, action, reason=""):
    AuditEvent.objects.create(
        tenant_id=invite.tenant_id, actor_id=actor_id, action=action,
        object_kind="invitation", object_id=str(invite.pk), result="success", reason=reason,
    )


def issue_invitation(raw, email, group_id, source, *, scope=None, grant_expires_at=None):
    with tenant_access(raw, "access.invite") as principal:
        return _issue_locked(principal, email, group_id, source, scope=scope, grant_expires_at=grant_expires_at)


def _issue_locked(principal, email, group_id, source, *, scope=None, grant_expires_at=None, preview=False, expected=None):
    email = normalize_email(email)
    if not source:
        raise PermissionDenied()
    locked_tenant(principal)
    now = timezone.now()
    recheck_admin(principal, "access.invite", now)
    recheck_admin(principal, "access.grant", now)
    if User.objects.filter(pk=principal.account_id, email_normalized=email).exists():
        raise PermissionDenied("Không tự cấp quyền qua lời mời.")
    group = PermissionGroup.objects.filter(pk=group_id, active=True).first()
    if not group:
        raise PermissionDenied()
    scope = scope or Scope('church', principal.tenant_id)
    target = resolve_scope(principal, scope)
    tuples = allowed_group(principal, group, now, scope=scope)
    if grant_expires_at is not None and (timezone.is_naive(grant_expires_at) or grant_expires_at <= now):
        raise ValidationError('Thời hạn không hợp lệ.')
    if group.church_admin and grant_expires_at and not permanent_admin_exists(principal.tenant_id, now):
        raise ValidationError('Cần quản trị viên không hết hạn.')
    scope_values = grant_scope_values(scope)
    if preview or expected is not None:
        state = {
            "group": group_state(group), "scope": [scope.kind, scope.object_id, target.name],
            "pending": list(Invitation.objects.filter(email=email, group=group, **scope_values,
                revoked_at__isnull=True, consumed_at__isnull=True).order_by("pk").values_list("pk", flat=True)),
        }
        if preview:
            token = _save_preview(principal.tenant_id, principal.account_id, group, "invite", state, {
                "email": email, "group_id": group.pk, "scope": [scope.kind, scope.object_id],
                "grant_expires_at": grant_expires_at.isoformat() if grant_expires_at else None,
            }, now)
            return token, {"email": email, "group": group.name, "scope": target.name,
                "permissions": snapshot(tuples), "expiry": grant_expires_at, "reissued": len(state["pending"])}
        if state != expected:
            raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")

    def operation():
        # Reissue revokes the previous source for the same recipient/group.
        previous = Invitation.objects.filter(email=email, group=group, **scope_values,
            revoked_at__isnull=True, consumed_at__isnull=True)
        for old in previous:
            old.revoked_at = now
            old.save(update_fields=["revoked_at"])
            event(old, principal.account_id, "access.invite_revoke", "Cấp lại lời mời")
        token, digest = new_token()
        route = InvitationRoute.objects.create(tenant_id=principal.tenant_id, digest=digest)
        invite = Invitation.objects.create(
            tenant_id=principal.tenant_id, route=route, group=group,
            issuer_id=principal.account_id, email=email,
            permission_snapshot=snapshot(tuples), admin_snapshot=group.church_admin,
            grant_expires_at=grant_expires_at, **scope_values,
            created_at=now, expires_at=now + timedelta(hours=48),
        )
        event(invite, principal.account_id, "access.invite")
        return token

    return request_limit("invite", email, source, operation)


def revoke_invitation(raw, invite_id, reason):
    with tenant_access(raw, "access.revoke") as principal:
        return _revoke_invitation_locked(principal, invite_id, reason)


def _revoke_invitation_locked(principal, invite_id, reason, *, preview=False, expected=None):
    reason = reason.strip()
    if not reason or len(reason) > 500:
        raise ValidationError("Cần ghi lý do thu hồi.")
    locked_tenant(principal)
    now = timezone.now()
    recheck_admin(principal, "access.revoke", now)
    invite = Invitation.objects.filter(pk=invite_id, consumed_at__isnull=True,
        revoked_at__isnull=True).select_related("group").first()
    if not invite:
        raise PermissionDenied()
    scope = scope_of_grant(invite)
    allowed_group(principal, invite.group, now, scope=scope, allow_inactive_scope=True)
    if preview or expected is not None:
        state = {"id": invite.pk, "email": invite.email, "group": group_state(invite.group),
            "scope": [scope.kind, scope.object_id], "issuer": invite.issuer_id,
            "expires_at": invite.expires_at.isoformat(),
            "grant_expiry": invite.grant_expires_at.isoformat() if invite.grant_expires_at else None,
            "permission_snapshot": invite.permission_snapshot}
        if preview:
            token = _save_preview(principal.tenant_id, principal.account_id, invite.group,
                "invite_revoke", state, {"invite_id": invite.pk, "reason": reason}, now)
            return token, {"email": invite.email, "group": invite.group.name,
                "scope": scope.kind, "scope_id": scope.object_id, "expiry": invite.expires_at,
                "permissions": invite.permission_snapshot, "reason": reason}
        if state != expected:
            raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")
    invite.revoked_at = now
    invite.save(update_fields=["revoked_at"])
    event(invite, principal.account_id, "access.invite_revoke", reason)


def preview_invite_revocation(raw, invite_id, reason):
    with tenant_access(raw, "access.revoke") as principal:
        return _revoke_invitation_locked(principal, invite_id, reason, preview=True)


def confirm_invite_revocation(raw, invite_id, token):
    with tenant_access(raw, "access.revoke") as principal:
        locked_tenant(principal)
        now = timezone.now()
        row = _load_preview(principal.tenant_id, principal.account_id, "invite_revoke", token, now)
        data = row.payload["data"]
        if data["invite_id"] != invite_id:
            raise ValidationError("Xem trước không thuộc lời mời này.")
        _revoke_invitation_locked(principal, expected=row.payload["state"], **data)
        row.consumed_at = now
        row.save(update_fields=["consumed_at"])


def route_for(raw):
    if not isinstance(raw, str) or len(raw) != 43 or not raw.isascii():
        raise invalid()
    route = InvitationRoute.objects.filter(digest=token_digest(raw)).first()
    if not route:
        raise invalid()
    return route


def validate_invitation(route):
    # Caller has already entered the server-resolved tenant transaction.
    tenant = Tenant.objects.select_for_update().filter(pk=route.tenant_id, state=Tenant.State.ACTIVE).first()
    now = timezone.now()
    invite = Invitation.objects.select_related("group", "issuer").filter(route_id=route.pk).first()
    if not tenant or not invite or invite.revoked_at or invite.consumed_at or invite.expires_at <= now:
        raise invalid()
    issuer = invite.issuer
    member = TenantAccount.objects.filter(account=issuer, active=True).first()
    if not member or not issuer.can_use_account or issuer.active_tenant_id != tenant.pk:
        raise invalid()
    if platform_admin(issuer, now) and not TotpDevice.objects.filter(account=issuer, confirmed_at__isnull=False).exists():
        raise invalid()
    grants = effective_grants(tenant.pk, member, now)
    actor = Principal(issuer.pk, tenant.pk, member.pk, grants.filter(scope_type="church", group__scope_types__contains=["church"], group__church_admin=True).exists())
    try:
        recheck_admin(actor, "access.invite", now)
        recheck_admin(actor, "access.grant", now)
        tuples = allowed_group(actor, invite.group, now, scope=scope_of_grant(invite))
    except PermissionDenied as exc:
        raise invalid() from exc
    if invite.grant_expires_at and invite.grant_expires_at <= now:
        raise invalid()
    if snapshot(tuples) != invite.permission_snapshot or invite.group.church_admin != invite.admin_snapshot:
        raise invalid()
    return invite, actor, now


def complete(invite, actor, now, account, member):
    if account.email_normalized != invite.email or not account.can_use_account:
        raise invalid()
    if account.active_tenant_id != invite.tenant_id or not member.active:
        raise invalid()
    scope_values = grant_scope_values(scope_of_grant(invite))
    if not effective_grants(invite.tenant_id, member, now).filter(group=invite.group, **scope_values).exists():
        grant = AccessGrant.objects.create(
            tenant_id=invite.tenant_id, member=member, group=invite.group,
            issuer_id=actor.account_id, starts_at=now, expires_at=invite.grant_expires_at, **scope_values,
        )
        record(actor, "access.grant", grant, {}, "Chấp nhận lời mời")
    invite.consumed_at = now
    invite.save(update_fields=["consumed_at"])
    event(invite, account.pk, "access.invite_accept")


def accept_invitation(raw, *, name="", password="", session_token=None):
    require_runtime_role()
    route = route_for(raw)
    if session_token:
        with account_access(session_token) as principal:
            if principal.tenant_id != route.tenant_id:
                raise invalid()
            invite, actor, now = validate_invitation(route)
            account = User.objects.get(pk=principal.account_id)
            member = TenantAccount.objects.get(pk=principal.member_id)
            complete(invite, actor, now, account, member)
            return
    with tenant_transaction(route.tenant_id):
        invite, actor, now = validate_invitation(route)
        # Never overwrite or automatically transfer an existing identity.
        if User.objects.filter(email_normalized=invite.email).exists():
            raise invalid()
        if not name.strip() or not password:
            raise invalid()
        account = User(username=uuid.uuid4().hex, email=invite.email, display_name=name.strip(),
                       is_active=True, account_state=User.State.ACTIVE,
                       verified_email=invite.email, verified_at=now, active_tenant_id=route.tenant_id)
        validate_password(password, account)
        account.set_password(password)
        try:
            with transaction.atomic():
                account.save()
        except IntegrityError as exc:
            raise invalid() from exc
        member = TenantAccount.objects.create(tenant_id=route.tenant_id, account=account, active=True)
        complete(invite, actor, now, account, member)

def transfer_invitation(raw, session_token, *, confirmed, preview=False, preview_token=None):
    """D-079: authenticated user explicitly accepts a new church invitation.

    Both contexts are derived from server records, not request IDs. Lock both
    tenant rows in ascending ID order, then account/session; use only these two
    RLS contexts in this transaction. No business data is copied or read.
    """
    if not preview and confirmed is not True:
        raise invalid()
    require_runtime_role()
    route = route_for(raw)
    digest = digest_session(session_token)
    hint = AuthSession.objects.filter(digest=digest).values_list(
        "account_id", "account__active_tenant_id"
    ).first() if digest else None
    if not hint or not hint[1] or hint[1] == route.tenant_id:
        raise invalid()
    account_id, old_id = hint
    new_id = route.tenant_id
    if connection.in_atomic_block or not connection.get_autocommit():
        raise PermissionDenied()

    def select_context(tenant_id):
        if tenant_id not in (old_id, new_id):
            raise PermissionDenied()
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('echurch.tenant_id', %s, true)", [str(tenant_id)])

    with transaction.atomic():
        require_runtime_role()
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('echurch.tenant_id', true)")
            if cursor.fetchone()[0]:
                raise PermissionDenied()
        for tenant_id in sorted((old_id, new_id)):
            select_context(tenant_id)
            if not Tenant.objects.select_for_update().filter(pk=tenant_id, state=Tenant.State.ACTIVE).first():
                raise invalid()
        select_context(old_id)
        account = User.objects.select_for_update().get(pk=account_id)
        session = AuthSession.objects.select_for_update().filter(account=account, digest=digest).first()
        member = TenantAccount.objects.filter(tenant_id=old_id, account=account, active=True).first()
        if not session or not member or account.active_tenant_id != old_id:
            raise invalid()
        now = timezone.now()
        grants = effective_grants(old_id, member, now)
        admin = grants.filter(scope_type="church", group__scope_types__contains=["church"],
                              group__church_admin=True).exists()
        platform = platform_admin(account, now)
        is_admin = admin or platform
        enrolled = TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()
        if not valid_session(session, account, admin=is_admin, now=now):
            raise invalid()
        if (platform and not enrolled) or ((platform or enrolled) and not session.second_factor_at):
            raise invalid()
        if admin and not permanent_admin_exists(old_id, now, exclude_member=member.pk):
            raise ValidationError("Cần chuyển giao quản trị Hội Thánh cũ trước khi chuyển.")
        old_name = Tenant.objects.get(pk=old_id).name
        old_sources = [{"id": grant.pk, **grant_snapshot(grant),
                        "group": group_state(grant.group)}
                       for grant in AccessGrant.objects.filter(member=member, revoked_at__isnull=True)
                           .select_related("group").order_by("pk")]
        old_pending = list(Invitation.objects.filter(email=account.email_normalized,
            revoked_at__isnull=True, consumed_at__isnull=True).order_by("pk").values_list("pk", flat=True))
        # Validate the new invitation and issuer before changing anything.
        select_context(new_id)
        invite, issuer, now = validate_invitation(route)
        if invite.email != account.email_normalized:
            raise invalid()
        new_member = TenantAccount.objects.filter(account=account, tenant_id=new_id).first()
        if new_member and (new_member.active or AccessGrant.objects.filter(member=new_member,
                                        revoked_at__isnull=True).exists()):
            raise invalid()
        if preview or preview_token is not None:
            new_name = Tenant.objects.get(pk=new_id).name
            state = {"old": old_id, "new": new_id, "old_name": old_name, "new_name": new_name,
                "account_epoch": account.session_epoch, "old_member": member.pk, "old_sources": old_sources,
                "old_pending": old_pending, "invite": invite.pk, "new_member": new_member.pk if new_member else None,
                "new_group": group_state(invite.group), "new_scope": [invite.scope_type, invite.scope_unit_id, invite.scope_fund_id],
                "grant_expiry": invite.grant_expires_at.isoformat() if invite.grant_expires_at else None}
            if preview:
                token = _save_preview(new_id, account.pk, invite.group, "transfer", state, {}, now)
                return token, {"old_church": old_name, "new_church": new_name,
                    "old_groups": [source["group"]["name"] for source in old_sources],
                    "pending": len(old_pending), "new_group": invite.group.name,
                    "new_scope": resolve_scope(issuer, scope_of_grant(invite)).name,
                    "permissions": invite.permission_snapshot, "expiry": invite.grant_expires_at}
            confirmation = _load_preview(new_id, account.pk, "transfer", preview_token, now)
            if confirmation.payload["state"] != state:
                raise ValidationError("Dữ liệu đã thay đổi. Vui lòng xem trước lại.")
            confirmation.consumed_at = now
            confirmation.save(update_fields=["consumed_at"])
        select_context(old_id)
        principal = Principal(account.pk, old_id, member.pk, admin)
        for grant in AccessGrant.objects.filter(member=member, revoked_at__isnull=True):
            before = grant_snapshot(grant)
            grant.revoked_at = now
            grant.save(update_fields=["revoked_at"])
            record(principal, "access.revoke", grant, before, "Người dùng xác nhận chuyển Hội Thánh")
        for old_invite in Invitation.objects.filter(email=account.email_normalized,
                revoked_at__isnull=True, consumed_at__isnull=True):
            old_invite.revoked_at = now
            old_invite.save(update_fields=["revoked_at"])
            event(old_invite, account.pk, "access.invite_revoke", "Chuyển Hội Thánh")
        member.active = False
        member.save(update_fields=["active"])
        AuditEvent.objects.create(tenant_id=old_id, actor=account, action="access.transfer_out",
            object_kind="tenant_account", object_id=str(member.pk), result="success",
            reason="Người dùng xác nhận chuyển Hội Thánh", before={"active": True}, after={"active": False})
        select_context(new_id)
        if new_member:
            new_member.active = True
            new_member.save(update_fields=["active"])
        else:
            new_member = TenantAccount.objects.create(tenant_id=new_id, account=account, active=True)
        account.active_tenant_id = new_id
        account.session_epoch += 1
        account.save(update_fields=["active_tenant", "session_epoch"])
        AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=now)
        AuthChallenge.objects.filter(account=account, revoked_at__isnull=True,
                                    consumed_at__isnull=True).update(revoked_at=now)
        complete(invite, issuer, now, account, new_member)
        AuditEvent.objects.create(tenant_id=new_id, actor=account, action="access.transfer_in",
            object_kind="tenant_account", object_id=str(new_member.pk), result="success",
            reason="Người dùng xác nhận chuyển Hội Thánh", after={"active": True})
        # Context is transaction-local; clear it explicitly at end as well.
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('echurch.tenant_id', '', true)")


def _save_preview(tenant_id, account_id, group, operation, state, data, now):
    token, digest = new_token()
    GroupChangePreview.objects.create(tenant_id=tenant_id, actor_id=account_id, group=group,
        digest=digest, payload={"operation": operation, "state": state, "data": data},
        created_at=now, expires_at=now + timedelta(minutes=30))
    return token


def _load_preview(tenant_id, account_id, operation, token, now):
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.")
    preview = GroupChangePreview.objects.select_for_update().filter(
        tenant_id=tenant_id, actor_id=account_id, digest=token_digest(token),
        consumed_at__isnull=True, expires_at__gt=now).first()
    if not preview or preview.payload.get("operation") != operation:
        raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.")
    return preview


def preview_invitation(raw, email, group_id, source, *, scope=None, grant_expires_at=None):
    with tenant_access(raw, "access.invite") as principal:
        return _issue_locked(principal, email, group_id, source, scope=scope,
                             grant_expires_at=grant_expires_at, preview=True)


def confirm_invitation(raw, token, source):
    with tenant_access(raw, "access.invite") as principal:
        locked_tenant(principal)
        now = timezone.now()
        preview = _load_preview(principal.tenant_id, principal.account_id, "invite", token, now)
        data = dict(preview.payload["data"])
        email = data["email"]
        data["scope"] = Scope(*data["scope"])
        if data["grant_expires_at"]:
            data["grant_expires_at"] = datetime.fromisoformat(data["grant_expires_at"])
        result = _issue_locked(principal, source=source, expected=preview.payload["state"], **data)
        preview.consumed_at = now
        preview.save(update_fields=["consumed_at"])
        return result, email
