"""Internal tenant bootstrap after email verification. No public endpoint.

The caller must establish the account identity using the authenticated
verification/registration flow, not a client-supplied account ID.
"""
import json
from dataclasses import dataclass

from django.core.exceptions import ValidationError, PermissionDenied
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import SecurityEvent, User
from accounts.security import normalize_identity
from finance.models import Fund

from .context import require_runtime_role, tenant_transaction
from .models import AccessGrant, AuditEvent, ChurchStructure, GroupPermission, PermissionGroup, Registration, Tenant, TenantAccount

ADMIN_ACTIONS = ("access.view", "access.invite", "access.grant", "access.edit",
                 "access.revoke", "access.transfer", "access.group")


@dataclass(frozen=True)
class Activation:
    state: str
    tenant_id: int | None = None


@transaction.atomic
def begin_registration(account_id, name, address, *, security_flag=False):
    account = User.objects.select_for_update().get(pk=account_id)
    name, address = name.strip(), address.strip()
    if not name or not address:
        raise ValidationError("Tên và địa chỉ Hội Thánh là bắt buộc.")
    if account.active_tenant_id or account.account_state == User.State.DISABLED:
        raise PermissionDenied("Không thể đăng ký.")
    existing = Registration.objects.filter(account=account, state__in=["pending", "review"]).first()
    if existing:
        if existing.name != name or existing.address != address:
            raise ValidationError("Yêu cầu đang chờ xử lý.")
        if security_flag and not existing.security_flag:
            existing.security_flag = True
            existing.save(update_fields=["security_flag"])
        return existing
    return Registration.objects.create(
        account=account, name=name, address=address,
        normalized_name=normalize_identity(name), normalized_address=normalize_identity(address),
        security_flag=security_flag,
    )


def reserve_tenant_id():
    require_runtime_role()
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(pg_get_serial_sequence('tenancy_tenant', 'id'))")
        return cursor.fetchone()[0]


def activate_registration(request_id, account_id):
    new_tenant_id = reserve_tenant_id()
    with tenant_transaction(new_tenant_id):
        return activate_in_scope(request_id, account_id, new_tenant_id)


def verify_and_activate(raw):
    from accounts.challenges import verify_email
    new_tenant_id = reserve_tenant_id()
    # Verification and bootstrap commit together, so a failed bootstrap does
    # not consume the only email token.
    with tenant_transaction(new_tenant_id):
        account_id = verify_email(raw)
        request_id = Registration.objects.filter(
            account_id=account_id, state__in=["pending", "review"]
        ).values_list("request_id", flat=True).first()
        if request_id is None:
            raise PermissionDenied("Không thể kích hoạt.")
        return activate_in_scope(request_id, account_id, new_tenant_id)


def lock_identity_pairs(*pairs):
    # Shared lock protocol for activation and an authorized profile rename.
    keys = sorted({json.dumps(list(pair), ensure_ascii=False) for pair in pairs})
    with connection.cursor() as cursor:
        for key in keys:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])


def activate_in_scope(request_id, account_id, new_tenant_id):
    account = User.objects.select_for_update().get(pk=account_id)
    registration = Registration.objects.select_for_update().filter(
        request_id=request_id, account=account,
    ).first()
    if not registration or not account.email_is_verified or account.account_state == User.State.DISABLED:
        raise PermissionDenied("Không thể kích hoạt.")
    if registration.state == Registration.State.ACTIVATED:
        if account.active_tenant_id != registration.activated_tenant_id or not account.can_use_account:
            raise PermissionDenied("Không thể kích hoạt.")
        return Activation(registration.state, registration.activated_tenant_id)
    if account.active_tenant_id:
        raise PermissionDenied("Không thể kích hoạt.")
    if registration.state == Registration.State.REVIEW:
        return Activation(registration.state)
    # Serialize identical normalized name/address pairs across accounts.
    lock_identity_pairs((registration.normalized_name, registration.normalized_address))
    duplicate = Registration.objects.filter(
        state=Registration.State.ACTIVATED,
        current_normalized_name=registration.normalized_name,
        current_normalized_address=registration.normalized_address,
    ).exists()
    if duplicate or registration.security_flag:
        registration.state = Registration.State.REVIEW
        registration.save(update_fields=["state"])
        SecurityEvent.objects.create(account=account, action="registration.review", result="pending")
        return Activation(registration.state)
    return _bootstrap(registration, account, new_tenant_id)


def _bootstrap(registration, account, new_tenant_id):
    tenant = Tenant.objects.create(
        id=new_tenant_id, name=registration.name, address=registration.address,
    )
    member = TenantAccount.objects.create(tenant=tenant, account=account, active=True)
    group = PermissionGroup.objects.create(tenant=tenant, name="Quản trị Hội Thánh", church_admin=True)
    GroupPermission.objects.bulk_create([
        GroupPermission(tenant=tenant, group=group, action_code=action) for action in ADMIN_ACTIONS
    ])
    AccessGrant.objects.create(
        tenant=tenant, member=member, group=group, issuer=account, starts_at=timezone.now(),
    )
    ChurchStructure.objects.bulk_create([ChurchStructure(tenant=tenant, kind=kind) for kind in ChurchStructure.Kind.values])
    Fund.objects.bulk_create([
        Fund(tenant=tenant, kind=kind, name=kind.label)
        for kind in (Fund.Kind.SELF_SUPPORT, Fund.Kind.CONSTRUCTION)
    ])
    AuditEvent.objects.create(tenant=tenant, actor=account, action='tenant.activate', object_kind='tenant', object_id=str(tenant.pk), result='success')
    tenant.state = Tenant.State.ACTIVE
    tenant.save(update_fields=["state"])
    account.active_tenant = tenant
    account.account_state = User.State.ACTIVE
    account.is_active = True
    account.save(update_fields=["active_tenant", "account_state", "is_active"])
    registration.state = Registration.State.ACTIVATED
    registration.activated_tenant = tenant
    registration.current_normalized_name = registration.normalized_name
    registration.current_normalized_address = registration.normalized_address
    registration.save(update_fields=["state", "activated_tenant", "current_normalized_name", "current_normalized_address"])
    # No other business permissions, no sample units or people. No entry
    # routes exist until authorization/2FA/audit and dependent modules.
    return Activation(registration.state, tenant.pk)
