"""Tenant-owned finance foundations; ledger operations use dedicated services."""
from django.conf import settings
from django.db import models

from tenancy.models import OrganizationUnit, Tenant


class Fund(models.Model):
    class Kind(models.TextChoices):
        SELF_SUPPORT = "self_support", "Tự Trị"
        CONSTRUCTION = "construction", "Xây Dựng"
        SEASON = "season", "Quỹ phát sinh"
        UNIT = "unit", "Quỹ đơn vị"

    class State(models.TextChoices):
        ACTIVE = "active", "Hoạt động"
        CLOSED = "closed", "Đã kết thúc"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    unit = models.ForeignKey(OrganizationUnit, on_delete=models.PROTECT, null=True, blank=True)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    name = models.TextField()
    # Initial empty fund; posting cannot be enabled until management starts.
    start_date = models.DateField(null=True, blank=True)
    opening_amount = models.PositiveBigIntegerField(default=0)
    state = models.CharField(max_length=8, choices=State.choices, default=State.ACTIVE)
    expected_end = models.DateField(null=True, blank=True)
    close_date = models.DateField(null=True, blank=True)
    opening_note = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="fund_tenant_id_unique"),
            models.UniqueConstraint(fields=["tenant", "kind"], condition=models.Q(kind__in=["self_support", "construction"]), name="fund_fixed_kind_unique"),
            models.UniqueConstraint(fields=["tenant", "unit"], condition=models.Q(kind="unit"), name="fund_one_per_unit"),
            models.CheckConstraint(condition=models.Q(kind__in=["self_support", "construction", "season"], unit__isnull=True) | models.Q(kind="unit", unit__isnull=False), name="fund_owner_kind_valid"),
            models.CheckConstraint(condition=~models.Q(kind="season") | models.Q(start_date__isnull=False), name="fund_season_start_required"),
            models.CheckConstraint(condition=models.Q(expected_end__isnull=True) | models.Q(kind="season", start_date__isnull=False, expected_end__gte=models.F("start_date")), name="fund_expected_end_valid"),
            models.CheckConstraint(condition=models.Q(state="active", close_date__isnull=True) | models.Q(state="closed", kind__in=["season","unit"], start_date__isnull=False, close_date__isnull=False, close_date__gte=models.F("start_date")), name="fund_state_close_valid"),
        ]


class FundVersion(models.Model):
    """Recorded fund setup or lifecycle mutation; opening is not a receipt."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    sequence = models.PositiveIntegerField()
    action = models.CharField(max_length=50)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","fund","sequence"], name="fund_version_sequence"),
            models.CheckConstraint(condition=models.Q(sequence__gt=0) & ~models.Q(action=""), name="fund_version_valid"),
        ]


class FinCategory(models.Model):
    class Kind(models.TextChoices):
        INCOME = "income", "Thu"
        EXPENSE = "expense", "Chi"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    name = models.CharField(max_length=250)
    position = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","fund","id"], name="fin_category_scope_id"),
            models.CheckConstraint(condition=models.Q(kind__in=["income","expense"]) & ~models.Q(name=""), name="fin_category_valid"),
        ]
