from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0010_grant_scope")]
    operations = [
        migrations.AddField(model_name="invitation", name="scope_type", field=models.CharField(max_length=8, choices=[("church", "Hội Thánh"), ("unit", "Đơn vị"), ("fund", "Quỹ")], default="church")),
        migrations.AddField(model_name="invitation", name="scope_unit", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
        migrations.AddField(model_name="invitation", name="scope_fund", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="finance.fund")),
        migrations.AddField(model_name="invitation", name="grant_expires_at", field=models.DateTimeField(blank=True, null=True)),
        migrations.AddConstraint(model_name="invitation", constraint=models.CheckConstraint(condition=(models.Q(scope_type="church", scope_unit__isnull=True, scope_fund__isnull=True) | models.Q(scope_type="unit", scope_unit__isnull=False, scope_fund__isnull=True) | models.Q(scope_type="fund", scope_unit__isnull=True, scope_fund__isnull=False)), name="invitation_scope_valid")),
        migrations.RunSQL(
            """ALTER TABLE tenancy_invitation ADD CONSTRAINT invitation_unit_same_tenant FOREIGN KEY (tenant_id, scope_unit_id) REFERENCES tenancy_organizationunit(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_invitation ADD CONSTRAINT invitation_fund_same_tenant FOREIGN KEY (tenant_id, scope_fund_id) REFERENCES finance_fund(tenant_id, id) ON DELETE RESTRICT;""",
            """ALTER TABLE tenancy_invitation DROP CONSTRAINT invitation_fund_same_tenant;
            ALTER TABLE tenancy_invitation DROP CONSTRAINT invitation_unit_same_tenant;""",
        ),
    ]
