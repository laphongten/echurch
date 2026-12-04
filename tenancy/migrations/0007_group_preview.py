from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0006_invitation")]
    operations = [
        migrations.CreateModel(
            name="GroupChangePreview",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("digest", models.CharField(editable=False, max_length=64, unique=True)),
                ("payload", models.JSONField()),
                ("created_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.permissiongroup")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="group_preview_valid_interval")]},
        ),
        migrations.RunSQL(
            """
            ALTER TABLE tenancy_groupchangepreview ADD CONSTRAINT group_preview_same_tenant
                FOREIGN KEY (tenant_id, group_id) REFERENCES tenancy_permissiongroup(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_groupchangepreview ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_groupchangepreview FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_groupchangepreview
                USING (tenant_id::text = current_setting('echurch.tenant_id', true))
                WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
            """,
            """
            DROP POLICY tenant_context ON tenancy_groupchangepreview;
            ALTER TABLE tenancy_groupchangepreview NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_groupchangepreview DISABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_groupchangepreview DROP CONSTRAINT group_preview_same_tenant;
            """,
        ),
    ]
