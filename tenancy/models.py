"""Initial tenant-owned tables; registration and authorization services follow."""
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
