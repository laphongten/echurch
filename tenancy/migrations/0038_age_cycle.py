from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0037_subgroup_office_role"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="AgeCycle", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(to="tenancy.tenant", on_delete=django.db.models.deletion.PROTECT)),
            ("notice_date", models.DateField()),
            ("cutoff_date", models.DateField()),
            ("recurring", models.BooleanField(default=False)),
            ("state", models.CharField(max_length=12, choices=[("scheduled","Đã lập lịch"),("running","Đang xử lý"),("completed","Đã kết thúc")], default="scheduled")),
            ("rule_version", models.ForeignKey(to="tenancy.ageruleversion", on_delete=django.db.models.deletion.PROTECT, null=True, blank=True)),
            ("actor", models.ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=django.db.models.deletion.PROTECT)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
        ], options={"constraints": [
            models.UniqueConstraint(fields=["tenant","id"], name="age_cycle_tenant_id"),
            models.UniqueConstraint(fields=["tenant","cutoff_date"], name="age_cycle_cutoff_unique"),
            models.UniqueConstraint(fields=["tenant"], condition=models.Q(state__in=["scheduled","running"]), name="age_cycle_one_pending"),
            models.CheckConstraint(condition=models.Q(notice_date__lte=models.F("cutoff_date")), name="age_cycle_notice_cutoff"),
            models.CheckConstraint(condition=models.Q(state="scheduled",rule_version__isnull=True) | models.Q(state__in=["running","completed"],rule_version__isnull=False), name="age_cycle_state_version"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_agecycle ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agecycle FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_agecycle USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_agecycle ADD CONSTRAINT age_cycle_version_scope FOREIGN KEY (tenant_id,rule_version_id) REFERENCES tenancy_ageruleversion(tenant_id,id) ON DELETE RESTRICT;
        """, """
            ALTER TABLE tenancy_agecycle DROP CONSTRAINT age_cycle_version_scope;
            DROP POLICY tenant_context ON tenancy_agecycle;
            ALTER TABLE tenancy_agecycle NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agecycle DISABLE ROW LEVEL SECURITY;
        """),
    ]
