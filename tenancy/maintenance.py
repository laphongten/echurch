"""D-104 retention inventory, grant-expiry audit and terminal token redaction.

No source rows, documents, audit logs or backup data are deleted here.
Actual redaction is disabled unless separately authorized by configuration.
Evidence and security-log retention remain review-only.
"""
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from accounts.models import AuthChallenge, SecurityEvent
from .context import require_runtime_role, tenant_transaction
from .grants import snapshot
from .models import (AccessGrant, AuditEvent, GroupChangePreview, Invitation,
                     RecoveryEvidence, RecoveryEnrollment, Registration, RegistrationEvidence, Tenant, InvitationRoute)


def expired_grant_events(tenant_id, *, now=None):
    now = now or timezone.now()
    with tenant_transaction(tenant_id):
        Tenant.objects.select_for_update().get(pk=tenant_id)
        count = 0
        for grant in AccessGrant.objects.filter(expires_at__lte=now, revoked_at__isnull=True).order_by("pk"):
            if AuditEvent.objects.filter(action="access.expired", object_kind="access_grant", object_id=str(grant.pk)).exists():
                continue
            AuditEvent.objects.create(tenant_id=tenant_id, actor=None, action="access.expired",
                object_kind="access_grant", object_id=str(grant.pk), result="success",
                before=snapshot(grant), after={**snapshot(grant), "effective": False})
            count += 1
        return count


def terminal_tokens(query, cutoff):
    return query.filter(Q(consumed_at__lte=cutoff, revoked_at__isnull=True)
        | Q(revoked_at__lte=cutoff, consumed_at__isnull=True)
        | Q(consumed_at__lte=cutoff, revoked_at__lte=cutoff)
        | Q(consumed_at__isnull=True, revoked_at__isnull=True, expires_at__lte=cutoff))


def retention_inventory(*, now=None):
    require_runtime_role()
    now = now or timezone.now()
    tokens = now - timedelta(days=7)
    evidence = now - timedelta(days=90)
    try:
        security = now.replace(year=now.year - 1)
    except ValueError:  # Feb 29
        security = now.replace(year=now.year - 1, day=28)
    from .evidence import orphan_inventory
    from .private_files import storage_inventory
    result = {
        "private_file_review": storage_inventory(now=now),
        "evidence_orphan_review": orphan_inventory(now=now),
        "auth_challenge_review": terminal_tokens(AuthChallenge.objects.filter(digest__isnull=False), tokens).count(),
        "recovery_enrollment_review": terminal_tokens(RecoveryEnrollment.objects.filter(digest__isnull=False), tokens).count(),
        "security_log_review": SecurityEvent.objects.filter(created_at__lte=security).count(),
        "registration_evidence_review": RegistrationEvidence.objects.filter(
            closed_at__lte=evidence, hold=False).count(),
        # Closure is explicit; legacy outcomes alone never start retention.
        "recovery_evidence_review": RecoveryEvidence.objects.filter(
            closed_at__lte=evidence, hold=False).count(),
        "invite_review": 0, "group_preview_review": 0,
    }
    for tid in Registration.objects.filter(state=Registration.State.ACTIVATED).values_list("activated_tenant_id", flat=True):
        with tenant_transaction(tid):
            result["invite_review"] += terminal_tokens(Invitation.objects.filter(route__digest__isnull=False), tokens).count()
            result["group_preview_review"] += GroupChangePreview.objects.filter(digest__isnull=False).filter(
                Q(consumed_at__lte=tokens) | Q(consumed_at__isnull=True, expires_at__lte=tokens)
            ).count()
    return result


def redact_terminal_tokens(*, now=None):
    """Retain audit/source rows; clear unusable digests and temporary payloads.

    Uses the approved seven-day cutoff. Never removes a live credential,
    evidence, business history, audit row or security log. No scheduler is
    installed by this code. Deployment/configuration requires separate scope.
    """
    require_runtime_role()
    if not getattr(settings, "ECHURCH_ALLOW_TOKEN_REDACTION", False):
        raise PermissionDenied("Token redaction has not been authorized for this environment.")
    now = now or timezone.now()
    cutoff = now - timedelta(days=7)
    result = {"auth_challenge": 0, "recovery_enrollment": 0, "invitation": 0, "preview": 0}
    with transaction.atomic():
        result["auth_challenge"] = terminal_tokens(
            AuthChallenge.objects.filter(digest__isnull=False), cutoff).update(digest=None, email_snapshot="")
    # Use the same tenant lock as invitation acceptance and recovery.
    for tid in Registration.objects.filter(state=Registration.State.ACTIVATED).values_list("activated_tenant_id", flat=True):
        with tenant_transaction(tid):
            Tenant.objects.select_for_update().get(pk=tid)
            result["recovery_enrollment"] += terminal_tokens(
                RecoveryEnrollment.objects.filter(case__registration__activated_tenant_id=tid, digest__isnull=False),
                cutoff).update(digest=None)
            route_ids = terminal_tokens(Invitation.objects.filter(route__digest__isnull=False), cutoff).values("route_id")
            result["invitation"] += InvitationRoute.objects.filter(
                tenant_id=tid, pk__in=route_ids, digest__isnull=False).update(digest=None)
            result["preview"] += GroupChangePreview.objects.filter(digest__isnull=False).filter(
                Q(consumed_at__lte=cutoff) | Q(consumed_at__isnull=True, expires_at__lte=cutoff)
            ).update(digest=None, payload={})
    return result


def record_all_expired_grants(*, now=None):
    require_runtime_role()
    now = now or timezone.now()
    return sum(expired_grant_events(tid, now=now) for tid in
        Registration.objects.filter(state=Registration.State.ACTIVATED).values_list("activated_tenant_id", flat=True))
