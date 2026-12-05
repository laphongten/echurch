from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0031_deacon_foundation"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="BtsRole",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("name",models.CharField(max_length=250)),
            ("normalized_name",models.CharField(max_length=250)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","normalized_name"],name="bts_role_unique_name"),
            models.CheckConstraint(condition=~models.Q(name="") & ~models.Q(normalized_name=""),name="bts_role_name_required"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_btsrole ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_btsrole FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_btsrole
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ""","""
            DROP POLICY tenant_context ON tenancy_btsrole;
            ALTER TABLE tenancy_btsrole NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_btsrole DISABLE ROW LEVEL SECURITY;
            """),
    ]
