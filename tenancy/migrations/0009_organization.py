from django.db import migrations, models
import django.db.models.deletion


def initialize_existing(apps, schema_editor):
    # Registration is global routing metadata. Do not turn off RLS to backfill.
    alias = schema_editor.connection.alias
    Registration = apps.get_model("tenancy", "Registration")
    Structure = apps.get_model("tenancy", "ChurchStructure")
    tenant_ids = list(Registration.objects.using(alias).filter(state="activated")
                      .values_list("activated_tenant_id", flat=True))
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('echurch.tenant_id', true)")
        if cursor.fetchone()[0]:
            raise RuntimeError("Unexpected tenant context during migration")
        for tenant_id in tenant_ids:
            cursor.execute("SELECT set_config('echurch.tenant_id', %s, true)", [str(tenant_id)])
            for kind in ("ministry", "bcs", "bts"):
                Structure.objects.using(alias).get_or_create(tenant_id=tenant_id, kind=kind)
        cursor.execute("SELECT set_config('echurch.tenant_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0008_registration_review")]
    operations = [
        migrations.CreateModel(
            name="OrganizationUnit",
            fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")), ("kind", models.CharField(choices=[("cp", "Chi Phái"),("bn", "Ban Ngành"),("hn", "Hội Nhánh"),("dn", "Điểm Nhóm")], max_length=4)),
                    ("name", models.TextField()), ("active", models.BooleanField(default=True))],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="org_unit_tenant_id_unique"),
                models.CheckConstraint(condition=models.Q(kind__in=["cp", "bn", "hn", "dn"]), name="org_unit_kind_valid"),
            ]},
        ),
        migrations.CreateModel(
            name="ChurchStructure",
            fields=[("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")), ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")), ("kind", models.CharField(choices=[("ministry", "Mục vụ"),("bcs", "Ban Chấp Sự"),("bts", "Ban Trị Sự")], max_length=8))],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="church_structure_tenant_id_unique"),
                models.UniqueConstraint(fields=("tenant", "kind"), name="church_structure_kind_unique"),
                models.CheckConstraint(condition=models.Q(kind__in=["ministry", "bcs", "bts"]), name="church_structure_kind_valid"),
            ]},
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_organizationunit ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_organizationunit FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_organizationunit USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON tenancy_organizationunit; ALTER TABLE tenancy_organizationunit NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_organizationunit DISABLE ROW LEVEL SECURITY;""",
        ),
        migrations.RunSQL(
            """ALTER TABLE tenancy_churchstructure ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_churchstructure FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_churchstructure USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON tenancy_churchstructure; ALTER TABLE tenancy_churchstructure NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_churchstructure DISABLE ROW LEVEL SECURITY;""",
        ),
        migrations.RunPython(initialize_existing, migrations.RunPython.noop),
    ]
