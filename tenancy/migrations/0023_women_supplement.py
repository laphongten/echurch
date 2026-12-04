from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0022_chi_phai_membership")]
    operations = [
        migrations.AddField(model_name="organizationunit", name="women_supplement", field=models.BooleanField(default=False)),
        migrations.AddConstraint(model_name="organizationunit", constraint=models.CheckConstraint(
            condition=models.Q(women_supplement=False) | models.Q(kind="bn", department_mode="manual"),
            name="org_women_supplement_valid")),
    ]
