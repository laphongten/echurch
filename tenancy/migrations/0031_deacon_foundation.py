from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0030_ministry_warning"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="LeadershipTerm",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("name",models.CharField(max_length=250)),
            ("starts_on",models.DateField()),
            ("expected_end",models.DateField(null=True, blank=True)),
            ("notice_on",models.DateField(null=True, blank=True)),
            ("note",models.TextField(blank=True, default="")),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="leadership_term_tenant_id"),
            models.CheckConstraint(condition=~models.Q(name=""),name="leadership_term_name"),
            models.CheckConstraint(condition=models.Q(expected_end__isnull=True) | models.Q(expected_end__gte=models.F("starts_on")),name="leadership_term_expected_end"),
            models.CheckConstraint(condition=models.Q(notice_on__isnull=True) | (models.Q(expected_end__isnull=False) & models.Q(notice_on__lte=models.F("expected_end"))),name="leadership_term_notice"),
        ]}),
        migrations.CreateModel(name="DeaconMembership",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),
            ("term",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.leadershipterm",null=True,blank=True)),
            ("valid_from",models.DateField()),
            ("from_sequence",models.PositiveIntegerField(default=1)),
            ("valid_to",models.DateField(null=True, blank=True)),
            ("to_sequence",models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="deacon_membership_tenant_id"),
            models.UniqueConstraint(fields=["tenant","person"],condition=models.Q(valid_to__isnull=True),name="deacon_one_current_membership"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))), name="deacon_membership_interval"),
        ]}),
        migrations.CreateModel(name="BtsAssignment",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("deacon",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.deaconmembership")),
            ("kind",models.CharField(max_length=12, choices=[("secretary","Thư ký Hội Thánh"),("treasurer","Thủ quỹ Hội Thánh"),("additional","Chức danh bổ sung")])),
            ("title",models.CharField(max_length=250, blank=True, default="")),
            ("valid_from",models.DateField()),
            ("from_sequence",models.PositiveIntegerField(default=1)),
            ("valid_to",models.DateField(null=True, blank=True)),
            ("to_sequence",models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="bts_assignment_tenant_id"),
            models.UniqueConstraint(fields=["tenant","kind"],condition=models.Q(valid_to__isnull=True,kind__in=["secretary","treasurer"]),name="bts_one_fixed_role"),
            models.UniqueConstraint(fields=["deacon"],condition=models.Q(valid_to__isnull=True,kind__in=["secretary","treasurer"]),name="bts_no_fixed_pair"),
            models.UniqueConstraint(fields=["deacon","title"],condition=models.Q(valid_to__isnull=True,kind="additional"),name="bts_no_duplicate_additional"),
            models.CheckConstraint(condition=(models.Q(kind__in=["secretary","treasurer"],title="") | (models.Q(kind="additional") & ~models.Q(title=""))),name="bts_role_kind_title"),
            models.CheckConstraint(condition=(models.Q(from_sequence__gt=0) & (models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence")))))), name="bts_assignment_interval"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_leadershipterm ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_leadershipterm FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_leadershipterm USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_deaconmembership ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_deaconmembership FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_deaconmembership USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_deaconmembership ADD CONSTRAINT deaconmembership_person_tenant FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_deaconmembership ADD CONSTRAINT deaconmembership_term_tenant FOREIGN KEY (tenant_id,term_id) REFERENCES tenancy_leadershipterm(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_btsassignment ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_btsassignment FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_btsassignment USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_btsassignment ADD CONSTRAINT btsassignment_deacon_tenant FOREIGN KEY (tenant_id,deacon_id) REFERENCES tenancy_deaconmembership(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_btsassignment DROP CONSTRAINT btsassignment_deacon_tenant;
            DROP POLICY tenant_context ON tenancy_btsassignment;
            ALTER TABLE tenancy_btsassignment NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_btsassignment DISABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_deaconmembership DROP CONSTRAINT deaconmembership_person_tenant;
            ALTER TABLE tenancy_deaconmembership DROP CONSTRAINT deaconmembership_term_tenant;
            DROP POLICY tenant_context ON tenancy_deaconmembership;
            ALTER TABLE tenancy_deaconmembership NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_deaconmembership DISABLE ROW LEVEL SECURITY;
            DROP POLICY tenant_context ON tenancy_leadershipterm;
            ALTER TABLE tenancy_leadershipterm NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_leadershipterm DISABLE ROW LEVEL SECURITY;
            """),
    ]
