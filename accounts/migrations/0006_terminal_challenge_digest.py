from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_platform_security_event")]

    operations = [
        migrations.AlterField(model_name="authchallenge", name="digest",
            field=models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)),
    ]
