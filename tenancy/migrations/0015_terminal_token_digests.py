from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0014_recovery_enrollment")]

    operations = [
        migrations.AlterField(model_name="invitationroute", name="digest",
            field=models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)),
        migrations.AlterField(model_name="groupchangepreview", name="digest",
            field=models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)),
    ]
