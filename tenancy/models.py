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
    member_catalogs = models.JSONField(default=dict, blank=True)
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
    # Internal discriminator, selected through the existing classification field.
    women_supplement = models.BooleanField(default=False)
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
            models.CheckConstraint(condition=models.Q(women_supplement=False) | models.Q(kind="bn", department_mode="manual"), name="org_women_supplement_valid"),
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
    # Explicit exclusions from this age configuration, not a unit state change.
    retiring_department_ids = models.JSONField(default=list, blank=True)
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


class AgeCycle(models.Model):
    """One church-wide scheduled cutoff; historical cycles are retained."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    notice_date = models.DateField()
    cutoff_date = models.DateField()
    recurring = models.BooleanField(default=False)
    state = models.CharField(max_length=12, choices=[("scheduled","Đã lập lịch"),("running","Đang xử lý"),("completed","Đã kết thúc")], default="scheduled")
    rule_version = models.ForeignKey(AgeRuleVersion, on_delete=models.PROTECT, null=True, blank=True)
    preview_digest = models.CharField(max_length=64, blank=True, default="")
    previewed_on = models.DateField(null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="age_cycle_tenant_id"),
            models.UniqueConstraint(fields=["tenant","cutoff_date"], name="age_cycle_cutoff_unique"),
            models.UniqueConstraint(fields=["tenant"], condition=models.Q(state__in=["scheduled","running"]), name="age_cycle_one_pending"),
            models.CheckConstraint(condition=models.Q(notice_date__lte=models.F("cutoff_date")), name="age_cycle_notice_cutoff"),
            models.CheckConstraint(condition=models.Q(state="scheduled",rule_version__isnull=True) | models.Q(state__in=["running","completed"],rule_version__isnull=False), name="age_cycle_state_version"),
        ]


class Person(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    member_code = models.CharField(max_length=40, blank=True, null=True)
    full_name = models.CharField(max_length=250)
    normalized_name = models.CharField(max_length=250, db_index=True)
    gender = models.CharField(max_length=8, blank=True, default="")
    birth_date = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=500, blank=True, default="")
    normalized_address = models.CharField(max_length=500, blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    normalized_phone = models.CharField(max_length=50, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    marital = models.CharField(max_length=100, blank=True, default="")
    occupation = models.CharField(max_length=100, blank=True, default="")
    family_condition = models.CharField(max_length=100, blank=True, default="")
    baptism_status = models.CharField(max_length=8, blank=True, default="")
    elderly_alone = models.BooleanField(default=False)
    hardship = models.BooleanField(default=False)
    chronic_illness = models.BooleanField(default=False)
    inherit_family_address = models.BooleanField(default=False)
    belief_date = models.DateField(null=True, blank=True)
    baptism_date = models.DateField(null=True, blank=True)
    baptism_place = models.CharField(max_length=250, blank=True, default="")
    external_church = models.CharField(max_length=250, blank=True, default="")
    note = models.CharField(max_length=1000, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="person_tenant_id"),
            models.UniqueConstraint(fields=["tenant","member_code"], name="person_member_code_unique"),
            models.CheckConstraint(condition=~models.Q(full_name="") & models.Q(gender__in=["", "male", "female"]), name="person_identity_valid"),
            models.CheckConstraint(condition=models.Q(baptism_status__in=["","yes","no","unknown"]) & (~models.Q(baptism_status="no") | models.Q(baptism_date__isnull=True)),name="person_baptism_status_valid"),
            models.CheckConstraint(condition=models.Q(member_code__isnull=True) | (~models.Q(member_code="") & ~models.Q(address="") & models.Q(gender__in=["male", "female"])), name="person_official_fields"),
        ]


class AccountPersonLink(models.Model):
    """Explicitly verified identity link; never a grant or a name match."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    member = models.OneToOneField(TenantAccount, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","person"], name="account_person_one_link"),
            models.CheckConstraint(condition=~models.Q(reason=""), name="account_person_reason_required"),
        ]


class PersonMerge(models.Model):
    """Immutable alias: the original duplicate and its history remain intact."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    canonical = models.ForeignKey(Person,on_delete=models.PROTECT,related_name="merged_aliases")
    duplicate = models.OneToOneField(Person,on_delete=models.PROTECT,related_name="merge_alias")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    effective_on = models.DateField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    decision = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(canonical=models.F("duplicate")),name="person_merge_distinct"),
        ]


class PersonCapacity(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("official", "Tín Hữu"), ("external", "Hồ sơ bổ sung")])
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="person_capacity_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="person_capacity_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="person_capacity_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="person_capacity_interval"),
            models.CheckConstraint(condition=models.Q(kind__in=["official","external"]), name="person_capacity_kind"),
        ]


class MemberState(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    state = models.CharField(max_length=12, choices=[("active", "Đang sinh hoạt"), ("inactive", "Ngưng sinh hoạt"), ("deceased", "Qua đời")])
    reason = models.CharField(max_length=500, blank=True, default="")
    note = models.CharField(max_length=1000, blank=True, default="")
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="member_state_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="member_state_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="member_state_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="member_state_interval"),
            models.CheckConstraint(condition=models.Q(state__in=["active","inactive","deceased"]) & (~models.Q(state="inactive") | ~models.Q(reason="")), name="member_state_valid"),
        ]


class PersonVersion(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    action = models.CharField(max_length=50, blank=True, default="")
    effective_on = models.DateField()
    sequence = models.PositiveIntegerField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="person_version_tenant_id"),
            models.UniqueConstraint(fields=["person","effective_on","sequence"], name="person_version_sequence"),
        ]


class AgeCandidate(models.Model):
    """Cutoff projection, separate from actual membership history."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    cycle = models.ForeignKey(AgeCycle, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("primary","Ban chính"),("supplement","Phụ Nữ bổ sung")])
    source_department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    target_department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    source_subgroup = models.ForeignKey(Subgroup, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    target_subgroup = models.ForeignKey(Subgroup, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    warning = models.CharField(max_length=250, blank=True, default="")
    refreshed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="age_candidate_tenant_id"),
            models.UniqueConstraint(fields=["tenant","cycle","person","kind"], name="age_candidate_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["primary","supplement"]), name="age_candidate_kind"),
            models.CheckConstraint(condition=models.Q(source_subgroup__isnull=True)|models.Q(source_department__isnull=False), name="age_candidate_source_parent"),
            models.CheckConstraint(condition=models.Q(target_subgroup__isnull=True)|models.Q(target_department__isnull=False), name="age_candidate_target_parent"),
            models.CheckConstraint(condition=models.Q(kind="primary")|(models.Q(source_department__isnull=False,target_department__isnull=False)&models.Q(source_department=models.F("target_department"))), name="age_candidate_supplement_stays"),
        ]


class AgeMove(models.Model):
    """One durable execution outcome per candidate; retries update failures only."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    candidate = models.OneToOneField(AgeCandidate, on_delete=models.PROTECT)
    result = models.CharField(max_length=12, choices=[("success","Đã chuyển"),("unchanged","Không đổi"),("exception","Ngoại lệ"),("error","Lỗi")])
    event = models.ForeignKey(PersonVersion, on_delete=models.PROTECT, null=True, blank=True)
    reason = models.CharField(max_length=250, blank=True, default="")
    recorded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(result__in=["success","unchanged","exception","error"]), name="age_move_result_valid"),
            models.CheckConstraint(condition=models.Q(result="success",event__isnull=False)|(~models.Q(result="success")&models.Q(event__isnull=True)), name="age_move_event_required"),
        ]



class NewBelieverPeriod(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="new_believer_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="new_believer_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="new_believer_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="new_believer_interval"),
        ]


class BnMembership(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("primary","Ban chính"),("supplement","Phụ Nữ bổ sung")])
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="bn_membership_tenant_id"),
            models.UniqueConstraint(fields=["person","kind"], name="bn_membership_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","kind","valid_from","from_sequence"], name="bn_membership_start"),
            models.CheckConstraint(condition=models.Q(kind__in=["primary","supplement"]), name="bn_membership_kind"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="bn_membership_interval"),
        ]


class SubgroupMembership(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    department = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    subgroup = models.ForeignKey(Subgroup, on_delete=models.PROTECT)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="subgroup_membership_tenant_id"),
            models.UniqueConstraint(fields=["person","department"], name="subgroup_membership_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","department","valid_from","from_sequence"], name="subgroup_membership_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="subgroup_membership_interval"),
        ]


class CpMembership(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    branch = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="cp_membership_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="cp_membership_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="cp_membership_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="cp_membership_interval"),
        ]


class BaseAttendance(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    start_note = models.CharField(max_length=1000, blank=True, default="")
    end_note = models.CharField(max_length=1000, blank=True, default="")
    end_name = models.CharField(max_length=250, blank=True, default="")
    end_code = models.CharField(max_length=40, blank=True, default="")
    end_capacity = models.CharField(max_length=12, blank=True, default="")
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="base_attendance_tenant_id"),
            models.UniqueConstraint(fields=["person","unit"], name="base_attendance_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","unit","valid_from","from_sequence"], name="base_attendance_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="base_attendance_interval"),
        ]


class Family(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=250)
    address = models.CharField(max_length=500, blank=True, default="")
    declaration = models.CharField(max_length=8, default="unknown")
    unbelieving_count = models.PositiveIntegerField(null=True, blank=True)
    closed_on = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"],name="family_tenant_id"),
            models.UniqueConstraint(fields=["tenant","code"],name="family_code_unique"),
            models.CheckConstraint(condition=~models.Q(name="") & (models.Q(declaration="unknown",unbelieving_count__isnull=True) | models.Q(declaration="no",unbelieving_count=0,unbelieving_count__isnull=False) | (models.Q(declaration="yes") & (models.Q(unbelieving_count__isnull=True) | models.Q(unbelieving_count__gt=0)))),name="family_declaration_valid"),
        ]


class FamilyMember(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    family = models.ForeignKey(Family,on_delete=models.PROTECT)
    person = models.ForeignKey(Person,on_delete=models.PROTECT)
    relationship = models.CharField(max_length=16)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","family","id"],name="family_member_tenant_family_id"),
            models.UniqueConstraint(fields=["person"],condition=models.Q(valid_to__isnull=True),name="family_member_current"),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"],name="family_member_start"),
            models.CheckConstraint(condition=models.Q(relationship__in=["representative","wife","husband","child","grandchild","grandfather","grandmother","father","mother","sibling","other"]),name="family_member_relationship"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence"))))),name="family_member_interval"),
        ]


class FamilyRepresentative(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    family = models.ForeignKey(Family,on_delete=models.PROTECT)
    member = models.ForeignKey(FamilyMember,on_delete=models.PROTECT)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["family"],condition=models.Q(valid_to__isnull=True),name="family_rep_current"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence"))))),name="family_rep_interval"),
        ]


class FamilyVersion(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    family = models.ForeignKey(Family,on_delete=models.PROTECT)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    action = models.CharField(max_length=50)
    effective_on = models.DateField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)


class PrivateFile(models.Model):
    """Private image versions, immutable bytes; only current links are served."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    person = models.ForeignKey(Person,on_delete=models.PROTECT,null=True,blank=True)
    member = models.ForeignKey(TenantAccount,on_delete=models.PROTECT,null=True,blank=True)
    kind = models.CharField(max_length=16)
    storage_key = models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    media_type = models.CharField(max_length=30,default="image/png")
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    retired_at = models.DateTimeField(null=True,blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(models.Q(kind__in=["church_logo","church_image"],person__isnull=True,member__isnull=True) |
                models.Q(kind="person_photo",person__isnull=False,member__isnull=True) |
                models.Q(kind="avatar",person__isnull=True,member__isnull=False)),name="private_file_owner_kind"),
            models.CheckConstraint(condition=models.Q(size__gt=0,size__lte=5242880,media_type="image/png"),name="private_file_image_valid"),
            models.UniqueConstraint(fields=["tenant","kind"],condition=models.Q(retired_at__isnull=True,person__isnull=True,member__isnull=True),name="private_church_image_current"),
            models.UniqueConstraint(fields=["person","kind"],condition=models.Q(retired_at__isnull=True,person__isnull=False),name="private_person_image_current"),
            models.UniqueConstraint(fields=["member","kind"],condition=models.Q(retired_at__isnull=True,member__isnull=False),name="private_avatar_current"),
        ]


class MinistryAssignment(models.Model):
    """Effective ministry role on the existing tenant-owned person source."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("pastor","Quản nhiệm"),("assistant","Phụ tá"),("staff","Nhân sự")])
    title = models.CharField(max_length=250, blank=True, default="")
    duty = models.TextField(blank=True, default="")
    service_form = models.CharField(max_length=12, blank=True, default="", choices=[
        ("","Chưa khai báo"),("full_time","Toàn thời gian"),("part_time","Bán thời gian"),("volunteer","Tình nguyện")])
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"], name="ministry_assignment_tenant_id"),
            models.UniqueConstraint(fields=["tenant"], condition=models.Q(kind="pastor", valid_to__isnull=True), name="ministry_one_current_pastor"),
            models.CheckConstraint(condition=models.Q(kind__in=["pastor","assistant","staff"]), name="ministry_assignment_kind"),
            models.CheckConstraint(condition=models.Q(service_form__in=["","full_time","part_time","volunteer"]), name="ministry_assignment_service_form"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))), name="ministry_assignment_interval"),
        ]



class MinistryWarning(models.Model):
    """Durable D-038 review event, independent of assignment validity."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    assignment = models.ForeignKey(MinistryAssignment, on_delete=models.PROTECT)
    cause_event = models.ForeignKey(PersonVersion, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời")])
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assignment","cause_event","kind"], name="ministry_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased"]), name="ministry_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") |
                (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),
                name="ministry_warning_resolution"),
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

class LeadershipTerm(models.Model):
    """Optional term; expected dates do not close actual assignments."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    name = models.CharField(max_length=250)
    starts_on = models.DateField()
    expected_end = models.DateField(null=True, blank=True)
    notice_on = models.DateField(null=True, blank=True)
    note = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"],name="leadership_term_tenant_id"),
            models.CheckConstraint(condition=~models.Q(name=""),name="leadership_term_name"),
            models.CheckConstraint(condition=models.Q(expected_end__isnull=True) | models.Q(expected_end__gte=models.F("starts_on")),name="leadership_term_expected_end"),
            models.CheckConstraint(condition=models.Q(notice_on__isnull=True) | (models.Q(expected_end__isnull=False) & models.Q(notice_on__lte=models.F("expected_end"))),name="leadership_term_notice"),
        ]


class DeaconMembership(models.Model):
    """BCS membership interval on the source person, independent of CP and BN."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    term = models.ForeignKey(LeadershipTerm, on_delete=models.PROTECT, null=True, blank=True)
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"],name="deacon_membership_tenant_id"),
            models.UniqueConstraint(fields=["tenant","person"],condition=models.Q(valid_to__isnull=True),name="deacon_one_current_membership"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))), name="deacon_membership_interval"),
        ]


class BtsAssignment(models.Model):
    """BTS derives from a specific BCS interval, not a second person record."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    deacon = models.ForeignKey(DeaconMembership, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("secretary","Thư ký Hội Thánh"),("treasurer","Thủ quỹ Hội Thánh"),("additional","Chức danh bổ sung")])
    title = models.CharField(max_length=250, blank=True, default="")
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"],name="bts_assignment_tenant_id"),
            models.UniqueConstraint(fields=["tenant","kind"],condition=models.Q(valid_to__isnull=True,kind__in=["secretary","treasurer"]),name="bts_one_fixed_role"),
            models.UniqueConstraint(fields=["deacon"],condition=models.Q(valid_to__isnull=True,kind__in=["secretary","treasurer"]),name="bts_no_fixed_pair"),
            models.UniqueConstraint(fields=["deacon","title"],condition=models.Q(valid_to__isnull=True,kind="additional"),name="bts_no_duplicate_additional"),
            models.CheckConstraint(condition=(models.Q(kind__in=["secretary","treasurer"],title="") | (models.Q(kind="additional") & ~models.Q(title=""))),name="bts_role_kind_title"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))), name="bts_assignment_interval"),
        ]

class BtsRole(models.Model):
    """Church-defined additional title; assignments retain their title snapshot."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    name = models.CharField(max_length=250)
    normalized_name = models.CharField(max_length=250)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","normalized_name"],name="bts_role_unique_name"),
            models.CheckConstraint(condition=~models.Q(name="") & ~models.Q(normalized_name=""),name="bts_role_name_required"),
        ]

class DeaconWarning(models.Model):
    """Durable BCS review event with affected BTS interval snapshots."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    deacon = models.ForeignKey(DeaconMembership, on_delete=models.PROTECT)
    cause_event = models.ForeignKey(PersonVersion, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("capacity","Mất tư cách Tín Hữu")])
    affected_offices = models.JSONField(default=list)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["deacon","cause_event","kind"],name="deacon_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased","capacity"]),name="deacon_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") | (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),name="deacon_warning_resolution"),
        ]

class UnitOfficeRole(models.Model):
    """Unit-scoped role catalog; fixed roles may remain vacant."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    subgroup = models.ForeignKey(Subgroup, on_delete=models.PROTECT, null=True, blank=True)
    kind = models.CharField(max_length=12, choices=[("head","Trưởng / Người phụ trách"),("treasurer","Thủ quỹ"),("additional","Chức danh bổ sung")])
    name = models.CharField(max_length=250)
    normalized_name = models.CharField(max_length=250)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","unit","id","kind"],name="unit_office_role_scope_kind"),
            models.UniqueConstraint(fields=["tenant","unit","normalized_name"],condition=models.Q(subgroup__isnull=True),name="unit_office_role_name_unique"),
            models.UniqueConstraint(fields=["tenant","unit","subgroup"],condition=models.Q(subgroup__isnull=False),name="unit_office_role_subgroup_unique"),
            models.CheckConstraint(condition=models.Q(subgroup__isnull=True) | models.Q(kind="additional"),name="unit_office_subgroup_additional"),
            models.UniqueConstraint(fields=["unit","kind"],condition=models.Q(kind__in=["head","treasurer"]),name="unit_office_role_fixed_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["head","treasurer","additional"]) & ~models.Q(name="") & ~models.Q(normalized_name=""),name="unit_office_role_valid"),
        ]


class UnitOfficeAssignment(models.Model):
    """Actual office interval, separate from membership and access grants."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT)
    role = models.ForeignKey(UnitOfficeRole, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("head","Trưởng / Người phụ trách"),("treasurer","Thủ quỹ"),("additional","Chức danh bổ sung")])
    valid_from = models.DateField()
    from_sequence = models.PositiveIntegerField(default=1)
    valid_to = models.DateField(null=True, blank=True)
    to_sequence = models.PositiveIntegerField(null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","id"],name="unit_office_assignment_tenant_id"),
            models.UniqueConstraint(fields=["unit","kind"],condition=models.Q(valid_to__isnull=True,kind__in=["head","treasurer"]),name="unit_office_one_fixed"),
            models.UniqueConstraint(fields=["unit","person"],condition=models.Q(valid_to__isnull=True,kind__in=["head","treasurer"]),name="unit_office_no_fixed_pair"),
            models.UniqueConstraint(fields=["role","person"],condition=models.Q(valid_to__isnull=True),name="unit_office_no_duplicate"),
            models.CheckConstraint(condition=models.Q(kind__in=["head","treasurer","additional"]),name="unit_office_assignment_kind"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))),name="unit_office_interval"),
        ]


class UnitOfficeWarning(models.Model):
    """Durable review event; does not change an assignment interval."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    assignment = models.ForeignKey(UnitOfficeAssignment, on_delete=models.PROTECT)
    cause_event = models.ForeignKey(PersonVersion, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("capacity","Mất tư cách Tín Hữu"),("cp_move","Chuyển Chi Phái"),("bn_move","Rời Ban Ngành"),("service_end","Kết thúc phục vụ")])
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assignment","cause_event","kind"],name="unit_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased","capacity","cp_move","bn_move","service_end"]),name="unit_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") | (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),name="unit_warning_resolution"),
        ]


class MemberMovement(models.Model):
    """Explicit record/draft, independent of generic person update history."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    event = models.CharField(max_length=16)
    occurred_on = models.DateField()
    status = models.CharField(max_length=10, default="draft")
    payload = models.JSONField(default=dict)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "event", "occurred_on"], name="member_move_tenant_event")]
        constraints = [
            models.CheckConstraint(condition=models.Q(event__in=["prayer","baptism","baby","marriage","in","pause","transfer","deceased"]), name="member_move_event_valid"),
            models.CheckConstraint(condition=models.Q(status="draft") | models.Q(status="recorded", person__isnull=False), name="member_move_status_valid"),
        ]
