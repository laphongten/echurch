from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0036_base_office_service_warning")]
    operations = [
        migrations.AddField(model_name="unitofficerole", name="subgroup",
            field=models.ForeignKey(to="tenancy.subgroup", on_delete=django.db.models.deletion.PROTECT,
                null=True, blank=True)),
        migrations.RemoveConstraint(model_name="unitofficerole", name="unit_office_role_name_unique"),
        migrations.AddConstraint(model_name="unitofficerole",
            constraint=models.UniqueConstraint(fields=["tenant","unit","normalized_name"],
                condition=models.Q(subgroup__isnull=True), name="unit_office_role_name_unique")),
        migrations.AddConstraint(model_name="unitofficerole",
            constraint=models.UniqueConstraint(fields=["tenant","unit","subgroup"],
                condition=models.Q(subgroup__isnull=False), name="unit_office_role_subgroup_unique")),
        migrations.AddConstraint(model_name="unitofficerole",
            constraint=models.CheckConstraint(condition=models.Q(subgroup__isnull=True) | models.Q(kind="additional"),
                name="unit_office_subgroup_additional")),
        migrations.RunSQL(
            "ALTER TABLE tenancy_unitofficerole ADD CONSTRAINT unit_office_role_subgroup_scope "
            "FOREIGN KEY (tenant_id,unit_id,subgroup_id) REFERENCES tenancy_subgroup(tenant_id,department_id,id) ON DELETE RESTRICT",
            "ALTER TABLE tenancy_unitofficerole DROP CONSTRAINT unit_office_role_subgroup_scope"),
    ]
