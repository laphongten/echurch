from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("tenancy","0023_women_supplement"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="BaseAttendance",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),
            ("unit",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.organizationunit")),
            ("valid_from",models.DateField()),
            ("from_sequence",models.PositiveIntegerField(default=1)),
            ("valid_to",models.DateField(null=True,blank=True)),
            ("to_sequence",models.PositiveIntegerField(null=True,blank=True)),
            ("start_note",models.CharField(max_length=1000,blank=True,default="")),
            ("end_note",models.CharField(max_length=1000,blank=True,default="")),
            ("end_name",models.CharField(max_length=250,blank=True,default="")),
            ("end_code",models.CharField(max_length=40,blank=True,default="")),
            ("end_capacity",models.CharField(max_length=12,blank=True,default="")),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="base_attendance_tenant_id"),
            models.UniqueConstraint(fields=["person","unit"],name="base_attendance_current",condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","unit","valid_from","from_sequence"],name="base_attendance_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True,to_sequence__isnull=True)|(models.Q(valid_to__isnull=False,to_sequence__isnull=False)&(models.Q(valid_to__gt=models.F("valid_from"))|models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence"))))),name="base_attendance_interval"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_baseattendance ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_baseattendance FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_baseattendance
                USING (tenant_id::text = current_setting('echurch.tenant_id', true))
                WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
            ALTER TABLE tenancy_baseattendance ADD CONSTRAINT attendance_person_same_tenant
                FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_baseattendance ADD CONSTRAINT attendance_unit_same_tenant
                FOREIGN KEY (tenant_id,unit_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_baseattendance DROP CONSTRAINT attendance_unit_same_tenant;
            ALTER TABLE tenancy_baseattendance DROP CONSTRAINT attendance_person_same_tenant;
            DROP POLICY tenant_context ON tenancy_baseattendance;
            ALTER TABLE tenancy_baseattendance NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_baseattendance DISABLE ROW LEVEL SECURITY;
            """),
    ]
