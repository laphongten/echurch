"""Fixed fund bootstrap only. Ledger operations follow DEV-04."""
from django.db import models

from tenancy.models import Tenant


class Fund(models.Model):
    class Kind(models.TextChoices):
        SELF_SUPPORT = "self_support", "Tự Trị"
        CONSTRUCTION = "construction", "Xây Dựng"

    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    name = models.TextField()
    # Initial empty fund; posting cannot be enabled until management starts.
    start_date = models.DateField(null=True, blank=True)
    opening_amount = models.PositiveBigIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="fund_tenant_id_unique"),
            models.UniqueConstraint(fields=["tenant", "kind"], name="fund_fixed_kind_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["self_support", "construction"]), name="fund_initial_kind_valid"),
        ]
