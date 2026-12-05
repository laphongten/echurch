from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0032_bts_role"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="DeaconWarning",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("deacon",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.deaconmembership")),
            ("cause_event",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.personversion")),
            ("kind",models.CharField(max_length=16, choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("capacity","Mất tư cách Tín Hữu")])),
            ("affected_offices",models.JSONField(default=list)),
            ("resolved_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL,null=True,blank=True)),
            ("resolved_at",models.DateTimeField(null=True, blank=True)),
            ("resolution",models.CharField(max_length=500, blank=True, default="")),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["deacon","cause_event","kind"],name="deacon_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased","capacity"]),name="deacon_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") | (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),name="deacon_warning_resolution"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_deaconwarning ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_deaconwarning FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_deaconwarning
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_deaconwarning ADD CONSTRAINT deacon_warning_deacon_tenant
                FOREIGN KEY (tenant_id,deacon_id) REFERENCES tenancy_deaconmembership(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_deaconwarning ADD CONSTRAINT deacon_warning_event_tenant
                FOREIGN KEY (tenant_id,cause_event_id) REFERENCES tenancy_personversion(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_deaconwarning DROP CONSTRAINT deacon_warning_event_tenant;
            ALTER TABLE tenancy_deaconwarning DROP CONSTRAINT deacon_warning_deacon_tenant;
            DROP POLICY tenant_context ON tenancy_deaconwarning;
            ALTER TABLE tenancy_deaconwarning NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_deaconwarning DISABLE ROW LEVEL SECURITY;
            """),
    ]
