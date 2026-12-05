from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0027_person_merge"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="MinistryAssignment", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),
            ("kind",models.CharField(max_length=12,choices=[("pastor","Quản nhiệm"),("assistant","Phụ tá"),("staff","Nhân sự")])),
            ("title",models.CharField(max_length=250,blank=True,default="")),
            ("duty",models.TextField(blank=True,default="")),
            ("service_form",models.CharField(max_length=12,blank=True,default="",choices=[("","Chưa khai báo"),("full_time","Toàn thời gian"),("part_time","Bán thời gian"),("volunteer","Tình nguyện")])),
            ("valid_from",models.DateField()),
            ("from_sequence",models.PositiveIntegerField(default=1)),
            ("valid_to",models.DateField(null=True,blank=True)),
            ("to_sequence",models.PositiveIntegerField(null=True,blank=True)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="ministry_assignment_tenant_id"),
            models.UniqueConstraint(fields=["tenant"],condition=models.Q(kind="pastor",valid_to__isnull=True),name="ministry_one_current_pastor"),
            models.CheckConstraint(condition=models.Q(kind__in=["pastor","assistant","staff"]),name="ministry_assignment_kind"),
            models.CheckConstraint(condition=models.Q(service_form__in=["","full_time","part_time","volunteer"]),name="ministry_assignment_service_form"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))),name="ministry_assignment_interval"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_ministryassignment ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_ministryassignment FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_ministryassignment
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_ministryassignment ADD CONSTRAINT ministry_person_same_tenant
                FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_ministryassignment DROP CONSTRAINT ministry_person_same_tenant;
            DROP POLICY tenant_context ON tenancy_ministryassignment;
            ALTER TABLE tenancy_ministryassignment NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_ministryassignment DISABLE ROW LEVEL SECURITY;
            """),
    ]
