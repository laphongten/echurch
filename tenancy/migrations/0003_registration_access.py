import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0002_row_security"), ("accounts", "0003_active_tenant")]
    operations = [
        migrations.CreateModel(
            name="Registration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("request_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("name", models.TextField()),
                ("address", models.TextField()),
                ("normalized_name", models.TextField()),
                ("normalized_address", models.TextField()),
                ("state", models.CharField(choices=[("pending", "Chờ kích hoạt"), ("review", "Chờ xác minh"), ("activated", "Đã kích hoạt")], default="pending", max_length=10)),
                ("security_flag", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("activated_tenant", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(state__in=["pending", "review", "activated"]), name="registration_state_valid"),
                models.CheckConstraint(condition=(
                    models.Q(state="activated", activated_tenant__isnull=False)
                    | models.Q(state__in=["pending", "review"], activated_tenant__isnull=True)
                ), name="registration_activation_consistent"),
                models.UniqueConstraint(fields=("account",), condition=models.Q(state__in=["pending", "review"]), name="registration_one_open"),
            ]},
        ),
        migrations.CreateModel(
            name="PermissionGroup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.TextField()),
                ("active", models.BooleanField(default=True)),
                ("church_admin", models.BooleanField(default=False)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="permission_group_tenant_id_unique"),
            ]},
        ),
        migrations.CreateModel(
            name="GroupPermission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action_code", models.CharField(max_length=100)),
                ("field_group", models.CharField(blank=True, max_length=100)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.permissiongroup")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="group_permission_tenant_id_unique"),
                models.UniqueConstraint(fields=("group", "action_code", "field_group"), name="group_permission_tuple_unique"),
            ]},
        ),
        migrations.CreateModel(
            name="AccessGrant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("starts_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("reason", models.TextField(blank=True)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.permissiongroup")),
                ("issuer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("member", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenantaccount")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="access_grant_tenant_id_unique"),
                models.CheckConstraint(condition=models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=models.F("starts_at")), name="access_grant_valid_interval"),
            ]},
        ),
        migrations.RunSQL(
            """
            ALTER TABLE tenancy_grouppermission ADD CONSTRAINT group_permission_same_tenant_fk
                FOREIGN KEY (tenant_id, group_id) REFERENCES tenancy_permissiongroup (tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_accessgrant ADD CONSTRAINT access_grant_group_same_tenant_fk
                FOREIGN KEY (tenant_id, group_id) REFERENCES tenancy_permissiongroup (tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_accessgrant ADD CONSTRAINT access_grant_member_same_tenant_fk
                FOREIGN KEY (tenant_id, member_id) REFERENCES tenancy_tenantaccount (tenant_id, id) ON DELETE RESTRICT;
            """,
            """
            ALTER TABLE tenancy_accessgrant DROP CONSTRAINT access_grant_member_same_tenant_fk;
            ALTER TABLE tenancy_accessgrant DROP CONSTRAINT access_grant_group_same_tenant_fk;
            ALTER TABLE tenancy_grouppermission DROP CONSTRAINT group_permission_same_tenant_fk;
            """,
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_permissiongroup ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_permissiongroup FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_permissiongroup USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON tenancy_permissiongroup; ALTER TABLE tenancy_permissiongroup NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_permissiongroup DISABLE ROW LEVEL SECURITY;""",
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_grouppermission ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_grouppermission FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_grouppermission USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON tenancy_grouppermission; ALTER TABLE tenancy_grouppermission NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_grouppermission DISABLE ROW LEVEL SECURITY;""",
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_accessgrant ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_accessgrant FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_accessgrant USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON tenancy_accessgrant; ALTER TABLE tenancy_accessgrant NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_accessgrant DISABLE ROW LEVEL SECURITY;""",
        ),
    ]
