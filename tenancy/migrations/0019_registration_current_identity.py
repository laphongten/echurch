from django.db import migrations, models
import unicodedata


def normalize(value):
    return unicodedata.normalize("NFC", " ".join(unicodedata.normalize("NFC", value).split()).casefold())


def populate(apps, schema_editor):
    Registration = apps.get_model("tenancy", "Registration")
    Tenant = apps.get_model("tenancy", "Tenant")
    db = schema_editor.connection.alias
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('echurch.tenant_id', true)")
        if cursor.fetchone()[0]:
            raise RuntimeError("Unexpected tenant context during migration")
        try:
            for row in Registration.objects.using(db).filter(state="activated").iterator():
                cursor.execute("SELECT set_config('echurch.tenant_id', %s, true)", [str(row.activated_tenant_id)])
                tenant = Tenant.objects.using(db).get(pk=row.activated_tenant_id)
                name, address = normalize(tenant.name), normalize(tenant.address)
                if not name or not address:
                    raise RuntimeError("Activated tenant identity missing; manual review required")
                Registration.objects.using(db).filter(pk=row.pk).update(
                    current_normalized_name=name, current_normalized_address=address)
        finally:
            cursor.execute("SELECT set_config('echurch.tenant_id', '', true)")


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0018_church_unit_profiles")]
    operations = [
        migrations.AddField(model_name="registration", name="current_normalized_name", field=models.TextField(blank=True, default="")),
        migrations.AddField(model_name="registration", name="current_normalized_address", field=models.TextField(blank=True, default="")),
        migrations.RunPython(populate, migrations.RunPython.noop),
    ]
