"""Exceptional administrator recovery under D-075/D-100.

Platform operators use registration metadata and minimal account/authority
records, never person or ledger data. No credential or TOTP reset is performed.
A previously compromised account is not restored automatically.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from accounts.models import User, TotpDevice, AuthChallenge, AuthSession
from accounts.platform import platform_access
from accounts.security import normalize_email
from .context import tenant_transaction, require_runtime_role
from .access import effective_grants, platform_admin
from .grants import snapshot
from .models import (Registration, Tenant, TenantAccount, PermissionGroup,
    GroupPermission, AccessGrant, Invitation, AuditEvent, RecoveryCase, RecoveryEvidence)
from .registration import ADMIN_ACTIONS


def available_admin_exists(tid, now):
    # Do not treat an active administrator awaiting TOTP enrollment, or one
    # with a live time-limited grant, as a lost administrator automatically.
    members = TenantAccount.objects.filter(tenant_id=tid, active=True).select_related('account')
    for member in members:
        if not member.account.can_use_account or member.account.active_tenant_id != tid:
            continue
        grants = effective_grants(tid, member, now).filter(scope_type='church', group__scope_types__contains=['church'])
        if not grants.filter(group__church_admin=True).exists():
            continue
        actions = set(GroupPermission.objects.filter(group_id__in=grants.values('group_id'), field_group='').values_list('action_code', flat=True))
        if set(ADMIN_ACTIONS).issubset(actions):
            return True
    return False


def process_recovery(raw, registration_id, *, email, operation, reason, evidence_kind,
                     evidence_reference, independent_channel, verified, unresolved_dispute=False, hold=False):
    reason, evidence_reference, independent_channel = (value.strip() for value in (reason, evidence_reference, independent_channel))
    if operation not in {"block", "restore"} or not reason or len(reason) > 1000:
        raise ValidationError("Cần thao tác và lý do hợp lệ.")
    if not verified or unresolved_dispute or evidence_kind not in {"appointment", "confirmation"} or not evidence_reference or not independent_channel:
        raise ValidationError("Chưa đủ căn cứ xác minh hoặc còn tranh chấp.")
    if len(evidence_reference) > 500 or len(independent_channel) > 500:
        raise ValidationError("Chỉ ghi tham chiếu tối thiểu cần thiết.")
    email = normalize_email(email)
    action = "tenant.suspend" if operation == "block" else "recovery.review"
    # Check platform authority before looking up registration routing metadata.
    with platform_access(raw, action):
        reg = Registration.objects.filter(request_id=registration_id, state=Registration.State.ACTIVATED).first()
        if not reg:
            raise PermissionDenied()
        tid = reg.activated_tenant_id
    with tenant_transaction(tid):
        tenant = Tenant.objects.select_for_update().filter(pk=tid).first()
        if not tenant or tenant.state != Tenant.State.ACTIVE:
            raise PermissionDenied()
        # Recheck the live platform session after acquiring the tenant lock.
        with platform_access(raw, action) as (reviewer, _, _, _):
            account = User.objects.select_for_update().filter(email_normalized=email, active_tenant_id=tid).first()
            if not account or account.pk == reviewer.pk or platform_admin(account, timezone.now()):
                raise PermissionDenied()
            member = TenantAccount.objects.filter(account=account, active=True).first()
            if not member:
                raise PermissionDenied()
            now = timezone.now()
            if operation == "block":
                if not effective_grants(tid, member, now).filter(group__church_admin=True, scope_type="church").exists():
                    raise PermissionDenied("Chỉ xử lý tài khoản quản trị bị ảnh hưởng.")
                for grant in AccessGrant.objects.filter(member=member, revoked_at__isnull=True):
                    old = snapshot(grant)
                    grant.revoked_at = now
                    grant.save(update_fields=["revoked_at"])
                    AuditEvent.objects.create(tenant_id=tid, actor=reviewer, action="access.recovery_revoke",
                        object_kind="access_grant", object_id=str(grant.pk), result="success",
                        reason="Xử lý sự cố quản trị", before=old, after=snapshot(grant))
                account.account_state = User.State.DISABLED
                account.is_active = False
                outcome = "blocked"
            else:
                if available_admin_exists(tid, now):
                    raise ValidationError("Hội Thánh còn quản trị viên đủ điều kiện; dùng chuyển giao thông thường.")
                if not account.can_use_account or not TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists():
                    raise ValidationError("Người nhận phải có tài khoản đã xác minh và 2FA hoạt động.")
                # Only account management privileges; not even an audit or business grant.
                group = PermissionGroup.objects.create(tenant_id=tid, name="Quản trị Hội Thánh (khôi phục)", church_admin=True)
                GroupPermission.objects.bulk_create([GroupPermission(tenant_id=tid, group=group, action_code=code)
                                                      for code in ADMIN_ACTIONS])
                grant = AccessGrant.objects.create(tenant_id=tid, member=member, group=group,
                    issuer=reviewer, starts_at=now, reason="Khôi phục đặc biệt đã xác minh")
                AuditEvent.objects.create(tenant_id=tid, actor=reviewer, action="access.recovery_grant",
                    object_kind="access_grant", object_id=str(grant.pk), result="success", after=snapshot(grant))
                outcome = "restored"
            # Existing sessions and pending tokens are never reused after recovery.
            account.session_epoch += 1
            account.save(update_fields=["session_epoch", "account_state", "is_active"])
            AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=now)
            AuthChallenge.objects.filter(account=account, revoked_at__isnull=True, consumed_at__isnull=True).update(revoked_at=now)
            for invite in Invitation.objects.filter(email=account.email_normalized, revoked_at__isnull=True, consumed_at__isnull=True):
                invite.revoked_at = now
                invite.save(update_fields=["revoked_at"])
                AuditEvent.objects.create(tenant_id=tid, actor=reviewer, action="access.invite_revoke", object_kind="invitation", object_id=str(invite.pk), result="success", reason="Khôi phục quản trị")
            case = RecoveryCase.objects.create(registration=reg, reviewer=reviewer, target=account,
                                               outcome=outcome, reason=reason)
            RecoveryEvidence.objects.create(case=case, kind=evidence_kind, reference=evidence_reference,
                                            independent_channel=independent_channel, hold=hold)
            AuditEvent.objects.create(tenant_id=tid, actor=reviewer, action="access.recovery_" + outcome,
                object_kind="tenant_account", object_id=str(member.pk), result="success")
            return case.pk
