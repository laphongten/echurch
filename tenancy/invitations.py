"""One-time email invitations. The opaque routing table contains only digests.

A token proves mailbox possession for a new account. Existing accounts must
also have a fully authenticated session in the same tenant. A transfer or
recovery from another tenant is deliberately not performed by this operation.
"""
from datetime import timedelta
import uuid

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.limits import request_limit
from accounts.models import TotpDevice, User
from accounts.security import new_token, normalize_email, token_digest

from .access import Principal, account_access, effective_grants, tenant_access
from .context import require_runtime_role, tenant_transaction
from .grants import allowed_group, locked_tenant, recheck_admin, record
from .models import AccessGrant, AuditEvent, Invitation, InvitationRoute, PermissionGroup, Tenant, TenantAccount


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


def issue_invitation(raw, email, group_id, source):
    email = normalize_email(email)
    if not source:
        raise PermissionDenied()
    with tenant_access(raw, "access.invite") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.invite", now)
        recheck_admin(principal, "access.grant", now)
        if User.objects.filter(pk=principal.account_id, email_normalized=email).exists():
            raise PermissionDenied("Không tự cấp quyền qua lời mời.")
        group = PermissionGroup.objects.filter(pk=group_id, active=True).first()
        if not group:
            raise PermissionDenied()
        tuples = allowed_group(principal, group, now)

        def operation():
            # Reissue revokes the previous source for the same recipient/group.
            previous = Invitation.objects.filter(email=email, group=group,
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
                created_at=now, expires_at=now + timedelta(hours=48),
            )
            event(invite, principal.account_id, "access.invite")
            return token

        return request_limit("invite", email, source, operation)


def revoke_invitation(raw, invite_id, reason):
    if not reason.strip():
        raise ValidationError("Cần ghi lý do thu hồi.")
    with tenant_access(raw, "access.revoke") as principal:
        locked_tenant(principal)
        now = timezone.now()
        recheck_admin(principal, "access.revoke", now)
        invite = Invitation.objects.filter(pk=invite_id, consumed_at__isnull=True,
                                           revoked_at__isnull=True).select_related("group").first()
        if not invite:
            raise PermissionDenied()
        allowed_group(principal, invite.group, now)
        invite.revoked_at = now
        invite.save(update_fields=["revoked_at"])
        event(invite, principal.account_id, "access.invite_revoke", reason)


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
    if not TotpDevice.objects.filter(account=issuer, confirmed_at__isnull=False).exists():
        raise invalid()
    grants = effective_grants(tenant.pk, member, now)
    actor = Principal(issuer.pk, tenant.pk, member.pk, grants.filter(scope_type="church", group__scope_types__contains=["church"], group__church_admin=True).exists())
    try:
        recheck_admin(actor, "access.invite", now)
        recheck_admin(actor, "access.grant", now)
        tuples = allowed_group(actor, invite.group, now)
    except PermissionDenied as exc:
        raise invalid() from exc
    if snapshot(tuples) != invite.permission_snapshot or invite.group.church_admin != invite.admin_snapshot:
        raise invalid()
    return invite, actor, now


def complete(invite, actor, now, account, member):
    if account.email_normalized != invite.email or not account.can_use_account:
        raise invalid()
    if account.active_tenant_id != invite.tenant_id or not member.active:
        raise invalid()
    if not effective_grants(invite.tenant_id, member, now).filter(group=invite.group, scope_type="church").exists():
        grant = AccessGrant.objects.create(
            tenant_id=invite.tenant_id, member=member, group=invite.group,
            issuer_id=actor.account_id, starts_at=now,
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
