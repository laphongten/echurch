from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models
import django.db.models.deletion
import tenancy.models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0009_organization"), ("finance", "0002_fund_scope")]
    operations = [
        migrations.AddField(model_name="permissiongroup", name="scope_types", field=ArrayField(base_field=models.CharField(choices=[("church", "Hội Thánh"),("unit", "Đơn vị"),("fund", "Quỹ")], max_length=8), default=tenancy.models.default_scope_types, size=None)),
        migrations.AddConstraint(model_name="permissiongroup", constraint=models.CheckConstraint(condition=models.Q(scope_types__contained_by=["church", "unit", "fund"]) & ~models.Q(scope_types=[]), name="permission_group_scope_valid")),
        migrations.AddConstraint(model_name="permissiongroup", constraint=models.CheckConstraint(condition=models.Q(church_admin=False) | models.Q(scope_types=["church"]), name="permission_group_admin_scope")),
        migrations.AddField(model_name="accessgrant", name="scope_type", field=models.CharField(choices=[("church", "Hội Thánh"),("unit", "Đơn vị"),("fund", "Quỹ")], default="church", max_length=8)),
        migrations.AddField(model_name="accessgrant", name="scope_unit", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
        migrations.AddField(model_name="accessgrant", name="scope_fund", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="finance.fund")),
        migrations.AddConstraint(model_name="accessgrant", constraint=models.CheckConstraint(condition=(models.Q(scope_type="church", scope_unit__isnull=True, scope_fund__isnull=True) | models.Q(scope_type="unit", scope_unit__isnull=False, scope_fund__isnull=True) | models.Q(scope_type="fund", scope_unit__isnull=True, scope_fund__isnull=False)), name="access_grant_scope_valid")),
        migrations.AddConstraint(model_name="groupchangepreview", constraint=models.UniqueConstraint(fields=("tenant", "id"), name="group_preview_tenant_id_unique")),
        migrations.RunSQL(
            """ALTER TABLE tenancy_accessgrant ADD CONSTRAINT grant_unit_same_tenant FOREIGN KEY (tenant_id, scope_unit_id) REFERENCES tenancy_organizationunit(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_accessgrant ADD CONSTRAINT grant_fund_same_tenant FOREIGN KEY (tenant_id, scope_fund_id) REFERENCES finance_fund(tenant_id, id) ON DELETE RESTRICT;""",
            """ALTER TABLE tenancy_accessgrant DROP CONSTRAINT grant_fund_same_tenant;
            ALTER TABLE tenancy_accessgrant DROP CONSTRAINT grant_unit_same_tenant;""",
        ),
    ]
