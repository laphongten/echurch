from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0003_registration_access"), ("accounts", "0005_platform_security_event")]
    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(max_length=100)),
                ("object_kind", models.CharField(max_length=100)),
                ("object_id", models.CharField(max_length=100)),
                ("result", models.CharField(max_length=16)),
                ("reason", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="audit_event_tenant_id_unique"),
            ]},
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_auditevent ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_auditevent FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_auditevent
            USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
            CREATE TRIGGER audit_event_append_only BEFORE UPDATE OR DELETE ON tenancy_auditevent
            FOR EACH ROW EXECUTE FUNCTION echurch_reject_audit_mutation();""",
            """DROP TRIGGER audit_event_append_only ON tenancy_auditevent;
            DROP POLICY tenant_context ON tenancy_auditevent;
            ALTER TABLE tenancy_auditevent NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_auditevent DISABLE ROW LEVEL SECURITY;""",
        ),
    ]
