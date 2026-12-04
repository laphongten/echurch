from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0012_recovery")]
    operations = [
        migrations.AddField(model_name="registrationevidence", name="hold", field=models.BooleanField(default=False)),
    ]
