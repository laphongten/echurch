from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Tenant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.TextField()),
                ("address", models.TextField()),
                ("state", models.CharField(choices=[("pending", "Chờ kích hoạt"), ("active", "Đang hoạt động"), ("suspended", "Tạm ngừng")], default="pending", max_length=12)),
            ],
            options={"constraints": [models.CheckConstraint(condition=models.Q(state__in=["pending", "active", "suspended"]), name="tenant_state_valid")]},
        ),
        migrations.CreateModel(
            name="TenantAccount",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("active", models.BooleanField(default=False)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="tenant_account_tenant_id_unique"),
                models.UniqueConstraint(fields=("tenant", "account"), name="tenant_account_pair_unique"),
                models.UniqueConstraint(fields=("account",), condition=models.Q(active=True), name="tenant_account_one_active"),
            ]},
        ),
    ]
