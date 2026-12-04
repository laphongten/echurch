from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0017_private_evidence")]

    operations = [
        *[migrations.AddField(model_name="tenant", name=name, field=models.TextField(blank=True, default=""))
          for name in ("short_name", "denomination", "phone", "introduction")],
        migrations.AddField(model_name="tenant", name="email", field=models.EmailField(blank=True, default="", max_length=254)),
        migrations.AddField(model_name="tenant", name="website", field=models.URLField(blank=True, default="")),
        migrations.AddField(model_name="tenant", name="founded_on", field=models.DateField(blank=True, null=True)),
        *[migrations.AddField(model_name="organizationunit", name=name, field=models.TextField(blank=True, default=""))
          for name in ("introduction", "address", "contact")],
        migrations.AddField(model_name="organizationunit", name="founded_on", field=models.DateField(blank=True, null=True)),
        migrations.AddConstraint(model_name="organizationunit", constraint=models.CheckConstraint(
            condition=models.Q(kind__in=["hn", "dn"]) | models.Q(founded_on__isnull=True, introduction="", address="", contact=""),
            name="org_unit_base_fields_only")),
    ]
