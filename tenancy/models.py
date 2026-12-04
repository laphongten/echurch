"""Initial tenant-owned tables; registration and authorization services follow."""
import uuid

from django.conf import settings
from django.db import models
from django.contrib.postgres.fields import ArrayField


class Tenant(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Chờ kích hoạt"
        ACTIVE = "active", "Đang hoạt động"
        SUSPENDED = "suspended", "Tạm ngừng"

    name = models.TextField()
    address = models.TextField()
    short_name = models.TextField(blank=True, default="")
    denomination = models.TextField(blank=True, default="")
    phone = models.TextField(blank=True, default="")
    email = models.EmailField(blank=True, default="")
    website = models.URLField(blank=True, default="")
    founded_on = models.DateField(null=True, blank=True)
    introduction = models.TextField(blank=True, default="")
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


class OrganizationUnit(models.Model):
    """Only actual CP/BN/HN/DN; no parent or virtual unit."""
    class Kind(models.TextChoices):
        CP = "cp", "Chi Phái"
        BN = "bn", "Ban Ngành"
        HN = "hn", "Hội Nhánh"
        DN = "dn", "Điểm Nhóm"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    kind = models.CharField(max_length=4, choices=Kind.choices)
    department_mode = models.CharField(max_length=8, choices=[("age", "Theo tuổi"), ("manual", "Không theo tuổi")], blank=True, default="")
    name = models.TextField()
    founded_on = models.DateField(null=True, blank=True)
    introduction = models.TextField(blank=True, default="")
    address = models.TextField(blank=True, default="")
    contact = models.TextField(blank=True, default="")
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="org_unit_tenant_id_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["cp", "bn", "hn", "dn"]), name="org_unit_kind_valid"),
            models.CheckConstraint(condition=models.Q(department_mode="") | models.Q(kind="bn", department_mode__in=["age", "manual"]), name="org_department_mode_valid"),
            models.CheckConstraint(condition=models.Q(kind__in=["hn", "dn"]) | models.Q(founded_on__isnull=True, introduction="", address="", contact=""), name="org_unit_base_fields_only"),
        ]


class Subgroup(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    name = models.CharField(max_length=250)
    mode = models.CharField(max_length=8, choices=[("age", "Theo tuổi"), ("manual", "Thủ công")])
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "department", "id"], name="subgroup_tenant_parent_id"),
            models.CheckConstraint(condition=models.Q(mode__in=["age", "manual"]), name="subgroup_mode_valid"),
        ]


class AgeRuleVersion(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    state = models.CharField(max_length=8, choices=[("draft", "Dự kiến"), ("current", "Hiện hành"), ("retired", "Lịch sử")])
    effective_on = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="age_version_tenant_id"),
            models.UniqueConstraint(fields=["tenant", "number"], name="age_version_number_unique"),
            models.UniqueConstraint(fields=["tenant", "state"], condition=models.Q(state__in=["draft", "current"]), name="age_version_single_live_state"),
            models.CheckConstraint(condition=models.Q(state="draft", effective_on__isnull=True) | models.Q(state__in=["current", "retired"], effective_on__isnull=False), name="age_version_state_valid"),
        ]


class AgeRule(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    version = models.ForeignKey(AgeRuleVersion, on_delete=models.PROTECT)
    department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    subgroup = models.ForeignKey(Subgroup, null=True, blank=True, on_delete=models.PROTECT)
    min_age = models.PositiveIntegerField()
    max_age = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["version", "department"], condition=models.Q(subgroup__isnull=True), name="age_rule_department_unique"),
            models.UniqueConstraint(fields=["version", "subgroup"], condition=models.Q(subgroup__isnull=False), name="age_rule_subgroup_unique"),
            models.CheckConstraint(condition=models.Q(max_age__isnull=True) | models.Q(max_age__gte=models.F("min_age")), name="age_rule_interval_valid"),
        ]


class ChurchStructure(models.Model):
    """Empty institutional containers; office holders are separate."""
    class Kind(models.TextChoices):
        MINISTRY = "ministry", "Mục vụ"
        BCS = "bcs", "Ban Chấp Sự"
        BTS = "bts", "Ban Trị Sự"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    kind = models.CharField(max_length=8, choices=Kind.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="church_structure_tenant_id_unique"),
            models.UniqueConstraint(fields=["tenant", "kind"], name="church_structure_kind_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["ministry", "bcs", "bts"]), name="church_structure_kind_valid"),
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
    # Current normalized identity is separate from the original application.
    current_normalized_name = models.TextField(blank=True, default="")
    current_normalized_address = models.TextField(blank=True, default="")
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


def default_scope_types():
    return ['church']


class PermissionGroup(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    name = models.TextField()
    active = models.BooleanField(default=True)
    church_admin = models.BooleanField(default=False)
    scope_types = ArrayField(models.CharField(max_length=8, choices=[("church", "Hội Thánh"),("unit", "Đơn vị"),("fund", "Quỹ")]), default=default_scope_types)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="permission_group_tenant_id_unique"),
            models.CheckConstraint(condition=models.Q(scope_types__contained_by=["church", "unit", "fund"]) & ~models.Q(scope_types=[]), name="permission_group_scope_valid"),
            models.CheckConstraint(condition=models.Q(church_admin=False) | models.Q(scope_types=["church"]), name="permission_group_admin_scope"),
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
    """One independent grant source with an exact, typed scope."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    member = models.ForeignKey(TenantAccount, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT)
    scope_type = models.CharField(max_length=8, choices=[("church", "Hội Thánh"),("unit", "Đơn vị"),("fund", "Quỹ")], default="church")
    scope_unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT, null=True, blank=True)
    scope_fund = models.ForeignKey("finance.Fund", on_delete=models.PROTECT, null=True, blank=True)
    issuer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="access_grant_tenant_id_unique"),
            models.CheckConstraint(condition=(models.Q(scope_type="church", scope_unit__isnull=True, scope_fund__isnull=True) | models.Q(scope_type="unit", scope_unit__isnull=False, scope_fund__isnull=True) | models.Q(scope_type="fund", scope_unit__isnull=True, scope_fund__isnull=False)), name="access_grant_scope_valid"),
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
    digest = models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)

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
    scope_type = models.CharField(max_length=8, choices=[("church", "Hội Thánh"), ("unit", "Đơn vị"), ("fund", "Quỹ")], default="church")
    scope_unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT, null=True, blank=True)
    scope_fund = models.ForeignKey("finance.Fund", on_delete=models.PROTECT, null=True, blank=True)
    grant_expires_at = models.DateTimeField(null=True, blank=True)
    permission_snapshot = models.JSONField(default=list)
    admin_snapshot = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="invitation_tenant_id_unique"),
            models.CheckConstraint(condition=(models.Q(scope_type="church", scope_unit__isnull=True, scope_fund__isnull=True) | models.Q(scope_type="unit", scope_unit__isnull=False, scope_fund__isnull=True) | models.Q(scope_type="fund", scope_unit__isnull=True, scope_fund__isnull=False)), name="invitation_scope_valid"),
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="invitation_valid_interval"),
        ]
        indexes = [
            models.Index(fields=["tenant", "email"], name="invitation_tenant_email_idx"),
        ]

class GroupChangePreview(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    group = models.ForeignKey(PermissionGroup, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)
    payload = models.JSONField()
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="group_preview_valid_interval"),
            models.UniqueConstraint(fields=["tenant", "id"], name="group_preview_tenant_id_unique"),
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
    hold = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)
    storage_key = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    file_digest = models.CharField(max_length=64, blank=True, editable=False)
    file_size = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(kind__in=["appointment", "confirmation"]), name="registration_evidence_kind_valid"),
        ]

class RecoveryCase(models.Model):
    """Platform incident/outcome metadata, not a business record."""
    registration = models.ForeignKey(Registration, on_delete=models.PROTECT)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    target = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    outcome = models.CharField(max_length=16, choices=[("blocked", "Đã chặn truy cập"), ("restored", "Đã cấp lại quản trị"),
        ("onboarding", "Đã mời người nhận mới"), ("onboarded", "Đã xác minh tài khoản mới")])
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(outcome="onboarding", target__isnull=True) |
                models.Q(outcome__in=["blocked", "restored", "onboarded"], target__isnull=False), name="recovery_outcome_valid"),
        ]


class RecoveryEvidence(models.Model):
    case = models.OneToOneField(RecoveryCase, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=[("appointment", "Văn bản bổ nhiệm/ủy quyền"), ("confirmation", "Xác nhận HT/giáo hội")])
    reference = models.TextField()
    independent_channel = models.TextField()
    hold = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)
    storage_key = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    file_digest = models.CharField(max_length=64, blank=True, editable=False)
    file_size = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(kind__in=["appointment", "confirmation"]), name="recovery_evidence_kind_valid"),
        ]


class RecoveryEnrollment(models.Model):
    """Platform recovery routing, never a grant or a business record."""
    case = models.OneToOneField(RecoveryCase, on_delete=models.PROTECT)
    email = models.CharField(max_length=254)
    digest = models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    account = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")),
                name="recovery_enrollment_valid_interval"),
            models.CheckConstraint(condition=models.Q(consumed_at__isnull=True, account__isnull=True) |
                models.Q(consumed_at__isnull=False, account__isnull=False, revoked_at__isnull=True),
                name="recovery_enrollment_consumption_valid"),
        ]


class EvidenceAction(models.Model):
    """Append-only platform evidence audit; never stores file bytes or credentials."""
    registration_evidence = models.ForeignKey(RegistrationEvidence, null=True, blank=True, on_delete=models.PROTECT)
    recovery_evidence = models.ForeignKey(RecoveryEvidence, null=True, blank=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=16, choices=[("upload", "Lưu tệp"), ("download", "Tải tệp"),
        ("hold", "Giữ chứng cứ"), ("release", "Bỏ giữ chứng cứ"), ("close", "Đóng hồ sơ")])
    reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(
                models.Q(registration_evidence__isnull=False, recovery_evidence__isnull=True) |
                models.Q(registration_evidence__isnull=True, recovery_evidence__isnull=False)),
                name="evidence_action_one_owner"),
            models.CheckConstraint(condition=models.Q(action__in=["upload", "download", "hold", "release", "close"]),
                name="evidence_action_valid"),
        ]
