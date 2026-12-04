from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0015_terminal_token_digests")]

    operations = [
        migrations.AlterField(model_name="groupchangepreview", name="group",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                to="tenancy.permissiongroup")),
    ]
