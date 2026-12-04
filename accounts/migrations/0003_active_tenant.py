from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_identity"), ("tenancy", "0002_row_security")]
    operations = [
        migrations.AddField(
            model_name="user", name="active_tenant",
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant"),
        ),
    ]
