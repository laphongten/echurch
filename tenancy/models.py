"""Initial tenant-owned tables; registration and authorization services follow."""
import uuid

from django.conf import settings
from django.db import models


class Tenant(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Chờ kích hoạt"
        ACTIVE = "active", "Đang hoạt động"
        SUSPENDED = "suspended", "Tạm ngừng"

    name = models.TextField()
    address = models.TextField()
    state = models.CharField(max_length=12, choices=State.choices, default=State.PENDING)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(state__in=["pending", "active", "suspended"]), name="tenant_state_valid"),
        ]


class TenantAccount(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    active = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="tenant_account_tenant_id_unique"),
            models.UniqueConstraint(fields=["tenant", "account"], name="tenant_account_pair_unique"),
            models.UniqueConstraint(fields=["account"], condition=models.Q(active=True), name="tenant_account_one_active"),
        ]

class Registration(models.Model):
    """Global registration metadata; never contains congregant or ledger data."""
    class State(models.TextChoices):
        PENDING = "pending", "Chờ kích hoạt"
        REVIEW = "review", "Chờ xác minh"
        ACTIVATED = "activated", "Đã kích hoạt"

    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.TextField()
    address = models.TextField()
    normalized_name = models.TextField()
    normalized_address = models.TextField()
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    security_flag = models.BooleanField(default=False)
    activated_tenant = models.OneToOneField(Tenant, null=True, blank=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(state__in=["pending", "review", "activated"]), name="registration_state_valid"),
            models.CheckConstraint(condition=(
                models.Q(state="activated", activated_tenant__isnull=False)
                | models.Q(state__in=["pending", "review"], activated_tenant__isnull=True)
            ), name="registration_activation_consistent"),
            models.UniqueConstraint(fields=["account"], condition=models.Q(state__in=["pending", "review"]), name="registration_one_open"),
        ]


class PermissionGroup(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    name = models.TextField()
    active = models.BooleanField(default=True)
    church_admin = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="permission_group_tenant_id_unique"),
        ]


class GroupPermission(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT)
    action_code = models.CharField(max_length=100)
    field_group = models.CharField(max_length=100, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="group_permission_tenant_id_unique"),
            models.UniqueConstraint(fields=["group", "action_code", "field_group"], name="group_permission_tuple_unique"),
        ]


class AccessGrant(models.Model):
    """Initial tenant-scope group grant; unit/fund grants are not yet exposed."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    member = models.ForeignKey(TenantAccount, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT)
    issuer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="access_grant_tenant_id_unique"),
            models.CheckConstraint(condition=models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=models.F("starts_at")), name="access_grant_valid_interval"),
        ]

class AuditEvent(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    action = models.CharField(max_length=100)
    object_kind = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    result = models.CharField(max_length=16)
    reason = models.TextField(blank=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="audit_event_tenant_id_unique"),
        ]

class InvitationRoute(models.Model):
    """Global opaque token routing only; no recipient or grant data."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="invitation_route_tenant_id_unique"),
        ]


class Invitation(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    route = models.OneToOneField(InvitationRoute, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT)
    issuer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    email = models.CharField(max_length=254)
    permission_snapshot = models.JSONField(default=list)
    admin_snapshot = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="invitation_tenant_id_unique"),
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="invitation_valid_interval"),
        ]
        indexes = [
            models.Index(fields=["tenant", "email"], name="invitation_tenant_email_idx"),
        ]

class GroupChangePreview(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True, editable=False)
    payload = models.JSONField()
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="group_preview_valid_interval"),
        ]

class RegistrationReview(models.Model):
    """Global platform case audit. No tenant business data or evidence contents."""
    registration = models.ForeignKey(Registration, on_delete=models.PROTECT)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    outcome = models.CharField(max_length=16, choices=[("pending", "Chưa đủ căn cứ"), ("approved", "HT mới hợp lệ")])
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(outcome__in=["pending", "approved"]), name="registration_review_outcome_valid"),
        ]


class RegistrationEvidence(models.Model):
    """Private verification reference, separate from the append-only audit."""
    review = models.OneToOneField(RegistrationReview, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=[("appointment", "Văn bản bổ nhiệm/ủy quyền"), ("confirmation", "Xác nhận chính thức HT/giáo hội")])
    reference = models.TextField()
    independent_channel = models.TextField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(kind__in=["appointment", "confirmation"]), name="registration_evidence_kind_valid"),
        ]
