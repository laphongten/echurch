from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("tenancy","0043_member_catalogs"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.RemoveConstraint(model_name="familymember",name="family_member_relationship"),
        migrations.AddConstraint(model_name="familymember",constraint=models.CheckConstraint(condition=models.Q(relationship__in=["representative","wife","husband","child","grandchild","grandfather","grandmother","father","mother","sibling","other"]),name="family_member_relationship")),
        migrations.CreateModel(name="MemberMovement",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("event",models.CharField(max_length=16)),("occurred_on",models.DateField()),
            ("status",models.CharField(max_length=10,default="draft")),("payload",models.JSONField(default=dict)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person",null=True,blank=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"indexes":[models.Index(fields=["tenant","event","occurred_on"],name="member_move_tenant_event")],
                   "constraints":[models.CheckConstraint(condition=models.Q(event__in=["prayer","baptism","baby","marriage","in","pause","transfer","deceased"]),name="member_move_event_valid"),
                    models.CheckConstraint(condition=models.Q(status="draft")|models.Q(status="recorded",person__isnull=False),name="member_move_status_valid")]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_membermovement ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_membermovement FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_membermovement USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_membermovement ADD CONSTRAINT member_move_person_tenant FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_membermovement DROP CONSTRAINT member_move_person_tenant;
            DROP POLICY tenant_context ON tenancy_membermovement;
            ALTER TABLE tenancy_membermovement NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_membermovement DISABLE ROW LEVEL SECURITY;
            """),
    ]
