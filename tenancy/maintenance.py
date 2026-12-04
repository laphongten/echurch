"""D-104 retention inventory and grant-expiry audit.

These are internal maintenance functions, not public routes or a scheduler.
Never delete source rows, documents, audit logs or backup data here. Counts
are for review; legal holds and closure must be resolved before any cleanup.
"""
from datetime import timedelta
from django.db.models import Q
from django.utils import timezone
from accounts.models import AuthChallenge, SecurityEvent
from .context import require_runtime_role, tenant_transaction
from .grants import snapshot
from .models import (AccessGrant, AuditEvent, GroupChangePreview, Invitation,
                     RecoveryEvidence, RecoveryEnrollment, Registration, RegistrationEvidence, Tenant)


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
    return query.filter(Q(consumed_at__lte=cutoff) | Q(revoked_at__lte=cutoff)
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
    result = {
        "auth_challenge_review": terminal_tokens(AuthChallenge.objects, tokens).count(),
        "recovery_enrollment_review": terminal_tokens(RecoveryEnrollment.objects.filter(digest__isnull=False), tokens).count(),
        "security_log_review": SecurityEvent.objects.filter(created_at__lte=security).count(),
        "registration_evidence_review": RegistrationEvidence.objects.filter(
            review__outcome="approved", review__created_at__lte=evidence, hold=False).count(),
        # Blocked incidents may still be open. Only restored outcomes are
        # candidates; hold and any linked unresolved incident require review.
        "recovery_evidence_review": RecoveryEvidence.objects.filter(
            case__outcome="restored", case__created_at__lte=evidence, hold=False).count(),
        "invite_review": 0, "group_preview_review": 0,
    }
    for tid in Registration.objects.filter(state=Registration.State.ACTIVATED).values_list("activated_tenant_id", flat=True):
        with tenant_transaction(tid):
            result["invite_review"] += terminal_tokens(Invitation.objects, tokens).count()
            result["group_preview_review"] += GroupChangePreview.objects.filter(
                Q(consumed_at__lte=tokens) | Q(consumed_at__isnull=True, expires_at__lte=tokens)
            ).count()
    return result
