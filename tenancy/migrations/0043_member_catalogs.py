from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("tenancy", "0042_person_family_intake")]
    operations = [migrations.AddField(model_name="tenant", name="member_catalogs",
                                     field=models.JSONField(default=dict, blank=True))]
