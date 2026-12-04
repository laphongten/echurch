from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0004_audit")]
    operations = [
        migrations.AddField(model_name="auditevent", name="before", field=models.JSONField(default=dict)),
        migrations.AddField(model_name="auditevent", name="after", field=models.JSONField(default=dict)),
    ]
