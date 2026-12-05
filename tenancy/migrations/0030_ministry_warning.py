from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0029_account_person_link"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="MinistryWarning",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("assignment",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.ministryassignment")),
            ("cause_event",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.personversion")),
            ("kind",models.CharField(max_length=12,choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời")])),
            ("resolved_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL,null=True,blank=True)),
            ("resolved_at",models.DateTimeField(null=True,blank=True)),
            ("resolution",models.CharField(max_length=500,blank=True,default="")),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["assignment","cause_event","kind"],name="ministry_warning_event_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased"]),name="ministry_warning_kind"),
            models.CheckConstraint(condition=(models.Q(resolved_by__isnull=True,resolved_at__isnull=True,resolution="") |
                (models.Q(resolved_by__isnull=False,resolved_at__isnull=False) & ~models.Q(resolution=""))),
                name="ministry_warning_resolution"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_ministrywarning ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_ministrywarning FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_ministrywarning
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_ministrywarning ADD CONSTRAINT ministry_warning_assignment_tenant
                FOREIGN KEY (tenant_id,assignment_id) REFERENCES tenancy_ministryassignment(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_ministrywarning ADD CONSTRAINT ministry_warning_event_tenant
                FOREIGN KEY (tenant_id,cause_event_id) REFERENCES tenancy_personversion(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_ministrywarning DROP CONSTRAINT ministry_warning_event_tenant;
            ALTER TABLE tenancy_ministrywarning DROP CONSTRAINT ministry_warning_assignment_tenant;
            DROP POLICY tenant_context ON tenancy_ministrywarning;
            ALTER TABLE tenancy_ministrywarning NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_ministrywarning DISABLE ROW LEVEL SECURITY;
            """),
    ]
