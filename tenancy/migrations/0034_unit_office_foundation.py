from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0033_deacon_warning"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="UnitOfficeRole",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("unit",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.organizationunit")),
            ("kind",models.CharField(max_length=12, choices=[("head","Trưởng / Người phụ trách"),("treasurer","Thủ quỹ"),("additional","Chức danh bổ sung")])),
            ("name",models.CharField(max_length=250)),
            ("normalized_name",models.CharField(max_length=250)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","unit","id","kind"],name="unit_office_role_scope_kind"),
            models.UniqueConstraint(fields=["tenant","unit","normalized_name"],name="unit_office_role_name_unique"),
            models.UniqueConstraint(fields=["unit","kind"],condition=models.Q(kind__in=["head","treasurer"]),name="unit_office_role_fixed_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["head","treasurer","additional"]) & ~models.Q(name="") & ~models.Q(normalized_name=""),name="unit_office_role_valid"),
        ]}),
        migrations.CreateModel(name="UnitOfficeAssignment",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("unit",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.organizationunit")),
            ("role",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.unitofficerole")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),
            ("kind",models.CharField(max_length=12, choices=[("head","Trưởng / Người phụ trách"),("treasurer","Thủ quỹ"),("additional","Chức danh bổ sung")])),
            ("valid_from",models.DateField()),
            ("from_sequence",models.PositiveIntegerField(default=1)),
            ("valid_to",models.DateField(null=True, blank=True)),
            ("to_sequence",models.PositiveIntegerField(null=True, blank=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="unit_office_assignment_tenant_id"),
            models.UniqueConstraint(fields=["unit","kind"],condition=models.Q(valid_to__isnull=True,kind__in=["head","treasurer"]),name="unit_office_one_fixed"),
            models.UniqueConstraint(fields=["unit","person"],condition=models.Q(valid_to__isnull=True,kind__in=["head","treasurer"]),name="unit_office_no_fixed_pair"),
            models.UniqueConstraint(fields=["role","person"],condition=models.Q(valid_to__isnull=True),name="unit_office_no_duplicate"),
            models.CheckConstraint(condition=models.Q(kind__in=["head","treasurer","additional"]),name="unit_office_assignment_kind"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))),name="unit_office_interval"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_unitofficerole ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficerole FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_unitofficerole USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_unitofficeassignment ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficeassignment FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_unitofficeassignment USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_unitofficerole ADD CONSTRAINT unit_office_role_unit_tenant FOREIGN KEY (tenant_id,unit_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_unitofficeassignment ADD CONSTRAINT unit_office_assignment_unit_tenant FOREIGN KEY (tenant_id,unit_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_unitofficeassignment ADD CONSTRAINT unit_office_assignment_person_tenant FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_unitofficeassignment ADD CONSTRAINT unit_office_assignment_role_scope FOREIGN KEY (tenant_id,unit_id,role_id,kind) REFERENCES tenancy_unitofficerole(tenant_id,unit_id,id,kind) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_unitofficeassignment DROP CONSTRAINT unit_office_assignment_role_scope;
            ALTER TABLE tenancy_unitofficeassignment DROP CONSTRAINT unit_office_assignment_person_tenant;
            ALTER TABLE tenancy_unitofficeassignment DROP CONSTRAINT unit_office_assignment_unit_tenant;
            ALTER TABLE tenancy_unitofficerole DROP CONSTRAINT unit_office_role_unit_tenant;
            DROP POLICY tenant_context ON tenancy_unitofficeassignment;
            ALTER TABLE tenancy_unitofficeassignment NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficeassignment DISABLE ROW LEVEL SECURITY;
            DROP POLICY tenant_context ON tenancy_unitofficerole;
            ALTER TABLE tenancy_unitofficerole NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_unitofficerole DISABLE ROW LEVEL SECURITY;
            """),
    ]
