from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0034_unit_office_foundation"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="UnitOfficeWarning",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("assignment",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.unitofficeassignment")),
            ("cause_event",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.personversion")),
            ("kind",models.CharField(max_length=16, choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("capacity","Mất tư cách Tín Hữu"),("cp_move","Chuyển Chi Phái"),("bn_move","Rời Ban Ngành")])),
            ("resolved_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL,null=True,blank=True)),
            ("resolved_at",models.DateTimeField(null=True, blank=True)),
            ("resolution",models.CharField(max_length=500, blank=True, default="")),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["assignment","cause_event","kind"],name="unit_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased","capacity","cp_move","bn_move"]),name="unit_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") | (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),name="unit_warning_resolution"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_unitofficewarning ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficewarning FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_unitofficewarning
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_unitofficewarning ADD CONSTRAINT unit_warning_assignment_tenant
                FOREIGN KEY (tenant_id,assignment_id) REFERENCES tenancy_unitofficeassignment(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_unitofficewarning ADD CONSTRAINT unit_warning_event_tenant
                FOREIGN KEY (tenant_id,cause_event_id) REFERENCES tenancy_personversion(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_unitofficewarning DROP CONSTRAINT unit_warning_event_tenant;
            ALTER TABLE tenancy_unitofficewarning DROP CONSTRAINT unit_warning_assignment_tenant;
            DROP POLICY tenant_context ON tenancy_unitofficewarning;
            ALTER TABLE tenancy_unitofficewarning NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficewarning DISABLE ROW LEVEL SECURITY;
            """),
    ]
