from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0041_age_version_retirement")]
    operations = [
        migrations.AddField(model_name="person", name=name, field=models.BooleanField(default=False))
        for name in ("elderly_alone", "hardship", "chronic_illness", "inherit_family_address")
    ]
