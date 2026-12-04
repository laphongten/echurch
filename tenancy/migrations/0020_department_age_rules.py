from django.db import migrations, models
import django.db.models.deletion


TABLES = ("tenancy_subgroup", "tenancy_ageruleversion", "tenancy_agerule")
RLS = "\n".join(
    f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY; ALTER TABLE {table} FORCE ROW LEVEL SECURITY; "
    f"CREATE POLICY tenant_context ON {table} USING (tenant_id::text = current_setting('echurch.tenant_id', true)) "
    f"WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));"
    for table in TABLES
)
UNRLS = "\n".join(f"DROP POLICY tenant_context ON {table}; ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY; ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;" for table in TABLES)


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0019_registration_current_identity")]
    operations = [
        migrations.AddField(model_name="organizationunit", name="department_mode",
            field=models.CharField(blank=True, default="", max_length=8, choices=[("age", "Theo tuổi"), ("manual", "Không theo tuổi")])),
        migrations.AddConstraint(model_name="organizationunit", constraint=models.CheckConstraint(
            condition=models.Q(department_mode="") | models.Q(kind="bn", department_mode__in=["age", "manual"]), name="org_department_mode_valid")),
        migrations.CreateModel(name="Subgroup", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("department", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
            ("name", models.CharField(max_length=250)),
            ("mode", models.CharField(max_length=8, choices=[("age", "Theo tuổi"), ("manual", "Thủ công")])),
            ("active", models.BooleanField(default=True)),
        ], options={"constraints":[models.UniqueConstraint(fields=["tenant", "department", "id"], name="subgroup_tenant_parent_id"),
            models.CheckConstraint(condition=models.Q(mode__in=["age", "manual"]), name="subgroup_mode_valid")]}),
        migrations.CreateModel(name="AgeRuleVersion", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("number", models.PositiveIntegerField()),
            ("state", models.CharField(max_length=8, choices=[("draft", "Dự kiến"), ("current", "Hiện hành"), ("retired", "Lịch sử")])),
            ("effective_on", models.DateField(null=True, blank=True)),
        ], options={"constraints":[models.UniqueConstraint(fields=["tenant", "id"], name="age_version_tenant_id"),
            models.UniqueConstraint(fields=["tenant", "number"], name="age_version_number_unique"),
            models.UniqueConstraint(fields=["tenant", "state"], condition=models.Q(state__in=["draft", "current"]), name="age_version_single_live_state"),
            models.CheckConstraint(condition=models.Q(state="draft", effective_on__isnull=True) | models.Q(state__in=["current", "retired"], effective_on__isnull=False), name="age_version_state_valid")]}),
        migrations.CreateModel(name="AgeRule", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.ageruleversion")),
            ("department", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
            ("subgroup", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.subgroup")),
            ("min_age", models.PositiveIntegerField()),
            ("max_age", models.PositiveIntegerField(blank=True, null=True)),
        ], options={"constraints":[models.UniqueConstraint(fields=["version", "department"], condition=models.Q(subgroup__isnull=True), name="age_rule_department_unique"),
            models.UniqueConstraint(fields=["version", "subgroup"], condition=models.Q(subgroup__isnull=False), name="age_rule_subgroup_unique"),
            models.CheckConstraint(condition=models.Q(max_age__isnull=True) | models.Q(max_age__gte=models.F("min_age")), name="age_rule_interval_valid")]}),
        migrations.RunSQL(RLS, UNRLS),
        migrations.RunSQL("""
            ALTER TABLE tenancy_subgroup ADD CONSTRAINT subgroup_department_same_tenant FOREIGN KEY (tenant_id, department_id) REFERENCES tenancy_organizationunit(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agerule ADD CONSTRAINT age_rule_version_same_tenant FOREIGN KEY (tenant_id, version_id) REFERENCES tenancy_ageruleversion(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agerule ADD CONSTRAINT age_rule_department_same_tenant FOREIGN KEY (tenant_id, department_id) REFERENCES tenancy_organizationunit(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agerule ADD CONSTRAINT age_rule_subgroup_same_parent FOREIGN KEY (tenant_id, department_id, subgroup_id) REFERENCES tenancy_subgroup(tenant_id, department_id, id) ON DELETE RESTRICT;
        """, """
            ALTER TABLE tenancy_agerule DROP CONSTRAINT age_rule_subgroup_same_parent;
            ALTER TABLE tenancy_agerule DROP CONSTRAINT age_rule_department_same_tenant;
            ALTER TABLE tenancy_agerule DROP CONSTRAINT age_rule_version_same_tenant;
            ALTER TABLE tenancy_subgroup DROP CONSTRAINT subgroup_department_same_tenant;
        """),
    ]
