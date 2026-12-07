"""Tenant-owned finance foundations; ledger operations use dedicated services."""
from django.conf import settings
from django.db import models

from tenancy.models import OrganizationUnit, Person, Tenant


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

class FinEntry(models.Model):
    """Ordinary receipts/payments only; no opening or transfer masquerading as income."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    category = models.ForeignKey(FinCategory, on_delete=models.PROTECT)
    code = models.CharField(max_length=64)
    event_date = models.DateField()
    kind = models.CharField(max_length=8, choices=FinCategory.Kind.choices)
    amount = models.PositiveBigIntegerField()
    method = models.CharField(max_length=8, choices=[("cash","Tiền mặt"),("bank","Chuyển khoản")])
    content = models.TextField()
    note = models.TextField(blank=True, default="")
    donor_kind = models.CharField(max_length=12, choices=[("", "Không khai báo"), ("person","Tín Hữu"), ("external","Người ngoài"), ("anonymous","Ẩn danh"), ("collective","Dâng chung")], blank=True, default="")
    donor_person = models.ForeignKey(Person, on_delete=models.PROTECT, null=True, blank=True)
    donor_name = models.CharField(max_length=250, blank=True, default="")
    status = models.CharField(max_length=9, choices=[("effective","Có hiệu lực"),("cancelled","Đã hủy")], default="effective")
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","fund","id"], name="fin_entry_scope_id"),
            models.UniqueConstraint(fields=["tenant","fund","code"], name="fin_entry_code_unique"),
            models.CheckConstraint(condition=(models.Q(donor_kind__in=["","anonymous","collective"],donor_person__isnull=True,donor_name="") | (models.Q(donor_kind="external",donor_person__isnull=True) & ~models.Q(donor_name="")) | (models.Q(donor_kind="person",donor_person__isnull=False) & ~models.Q(donor_name=""))),name="fin_entry_donor_valid"),
            models.CheckConstraint(condition=models.Q(amount__gt=0, kind__in=["income","expense"],
                method__in=["cash","bank"], status__in=["effective","cancelled"], version__gt=0)
                & ~models.Q(code="") & ~models.Q(content=""), name="fin_entry_valid"),
        ]
        indexes = [models.Index(fields=["tenant","fund","event_date","id"], name="fin_entry_fund_day_idx")]


class FinEntryRevision(models.Model):
    """Append-only history; retain category references even after reclassification."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    entry = models.ForeignKey(FinEntry, on_delete=models.PROTECT)
    category = models.ForeignKey(FinCategory, on_delete=models.PROTECT)
    sequence = models.PositiveIntegerField()
    action = models.CharField(max_length=8, choices=[("create","Tạo"),("edit","Sửa"),("cancel","Hủy")])
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    reason = models.TextField(blank=True, default="")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","fund","entry","sequence"], name="fin_revision_sequence"),
            models.CheckConstraint(condition=models.Q(sequence__gt=0) &
                (models.Q(action="create", sequence=1) |
                 (models.Q(action__in=["edit","cancel"], sequence__gt=1) & ~models.Q(reason=""))), name="fin_revision_valid"),
        ]


class FundPeriod(models.Model):
    """Monthly lock foundation; period snapshots are not ledger source."""
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    month = models.DateField()
    locked = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","fund","month"], name="fund_period_month_unique"),
            models.CheckConstraint(condition=models.Q(month__day=1, version__gt=0), name="fund_period_valid"),
        ]

class FundAdjustment(models.Model):
    """Signed opening correction; retained as a separate effective ledger movement."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund,on_delete=models.PROTECT)
    event_date = models.DateField()
    amount = models.BigIntegerField()
    reason = models.TextField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","actor","request_id"],name="fund_adjustment_request_unique"),
            models.CheckConstraint(condition=~models.Q(amount=0) & ~models.Q(reason=""),name="fund_adjustment_valid"),
        ]
        indexes = [models.Index(fields=["tenant","fund","event_date"],name="fund_adjustment_day_idx")]


class EntryReceipt(models.Model):
    """Private immutable attachment metadata; never a public URL."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund,on_delete=models.PROTECT)
    entry = models.ForeignKey(FinEntry,on_delete=models.PROTECT)
    storage_key = models.UUIDField(unique=True,editable=False)
    media_type = models.CharField(max_length=30)
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    retired_at = models.DateTimeField(null=True,blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(size__gt=0) & (models.Q(size__lte=10485760,media_type="image/png") | models.Q(size__lte=10485760,media_type="application/pdf")),name="entry_receipt_valid"),
        ]

class FundTransfer(models.Model):
    """One atomic source row represents two equal and opposite fund movements."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    source = models.ForeignKey(Fund,on_delete=models.PROTECT,related_name="outgoing_transfers")
    target = models.ForeignKey(Fund,on_delete=models.PROTECT,related_name="incoming_transfers")
    event_date = models.DateField()
    amount = models.PositiveBigIntegerField()
    reason = models.TextField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    request_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    recorded_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=9,choices=[("effective","Có hiệu lực"),("cancelled","Đã hủy")],default="effective")
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant","actor","request_id"],name="fund_transfer_request_unique"),
            models.UniqueConstraint(fields=["tenant","id"],name="fund_transfer_tenant_id"),
            models.CheckConstraint(condition=models.Q(status__in=["effective","cancelled"],version__gt=0),name="fund_transfer_state_valid"),
            models.CheckConstraint(condition=models.Q(amount__gt=0) & ~models.Q(source=models.F("target")) & ~models.Q(reason=""),name="fund_transfer_valid"),
        ]
        indexes = [
            models.Index(fields=["tenant","source","event_date"],name="fund_transfer_out_idx"),
            models.Index(fields=["tenant","target","event_date"],name="fund_transfer_in_idx"),
        ]


class TransferReceipt(models.Model):
    """Private evidence linked to exactly one atomic internal transfer."""
    tenant = models.ForeignKey(Tenant,on_delete=models.PROTECT)
    transfer = models.ForeignKey(FundTransfer,on_delete=models.PROTECT)
    storage_key = models.UUIDField(unique=True,editable=False)
    media_type = models.CharField(max_length=30)
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    retired_at = models.DateTimeField(null=True,blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(size__gt=0) & (models.Q(size__lte=999999,media_type="image/png") | models.Q(size__lte=10485760,media_type="application/pdf")),name="transfer_receipt_valid"),
        ]
