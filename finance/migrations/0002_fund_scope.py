from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial"), ("tenancy", "0009_organization")]
    operations = [
        migrations.AddField(model_name="fund", name="unit", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
        migrations.AlterField(model_name="fund", name="kind", field=models.CharField(choices=[("self_support", "Tự Trị"), ("construction", "Xây Dựng"), ("season", "Quỹ phát sinh"), ("unit", "Quỹ đơn vị")], max_length=16)),
        migrations.RemoveConstraint(model_name="fund", name="fund_fixed_kind_unique"),
        migrations.RemoveConstraint(model_name="fund", name="fund_initial_kind_valid"),
        migrations.AddConstraint(model_name="fund", constraint=models.UniqueConstraint(fields=("tenant", "kind"), condition=models.Q(kind__in=["self_support", "construction"]), name="fund_fixed_kind_unique")),
        migrations.AddConstraint(model_name="fund", constraint=models.UniqueConstraint(fields=("tenant", "unit"), condition=models.Q(kind="unit"), name="fund_one_per_unit")),
        migrations.AddConstraint(model_name="fund", constraint=models.CheckConstraint(condition=models.Q(kind__in=["self_support", "construction", "season"], unit__isnull=True) | models.Q(kind="unit", unit__isnull=False), name="fund_owner_kind_valid")),
        migrations.RunSQL(
            "ALTER TABLE finance_fund ADD CONSTRAINT fund_unit_same_tenant FOREIGN KEY (tenant_id, unit_id) REFERENCES tenancy_organizationunit(tenant_id, id) ON DELETE RESTRICT;",
            "ALTER TABLE finance_fund DROP CONSTRAINT fund_unit_same_tenant;",
        ),
    ]
