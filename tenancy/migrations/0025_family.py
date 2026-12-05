from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("tenancy","0024_base_attendance"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="Family",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("code",models.CharField(max_length=40)),("name",models.CharField(max_length=250)),
            ("address",models.CharField(max_length=500,blank=True,default="")),
            ("declaration",models.CharField(max_length=8,default="unknown")),
            ("unbelieving_count",models.PositiveIntegerField(null=True,blank=True)),
            ("closed_on",models.DateField(null=True,blank=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="family_tenant_id"),
            models.UniqueConstraint(fields=["tenant","code"],name="family_code_unique"),
            models.CheckConstraint(condition=~models.Q(name="") & (models.Q(declaration="unknown",unbelieving_count__isnull=True) | models.Q(declaration="no",unbelieving_count=0,unbelieving_count__isnull=False) | (models.Q(declaration="yes") & (models.Q(unbelieving_count__isnull=True) | models.Q(unbelieving_count__gt=0)))),name="family_declaration_valid"),
        ]}),
        migrations.CreateModel(name="FamilyMember",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),("family",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.family")),("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),("relationship",models.CharField(max_length=16)),("valid_from",models.DateField()),("from_sequence",models.PositiveIntegerField(default=1)),("valid_to",models.DateField(null=True,blank=True)),("to_sequence",models.PositiveIntegerField(null=True,blank=True)),("recorded_at",models.DateTimeField(auto_now_add=True)),("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL))],
        options={"constraints":[
            models.UniqueConstraint(fields=["tenant","family","id"],name="family_member_tenant_family_id"),
            models.UniqueConstraint(fields=["person"],condition=models.Q(valid_to__isnull=True),name="family_member_current"),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"],name="family_member_start"),
            models.CheckConstraint(condition=models.Q(relationship__in=["representative","wife","husband","child","grandchild","grandfather","grandmother","father","mother","other"]),name="family_member_relationship"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence"))))),name="family_member_interval"),
        ]}),
        migrations.CreateModel(name="FamilyRepresentative",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),("family",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.family")),("member",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.familymember")),("valid_from",models.DateField()),("from_sequence",models.PositiveIntegerField(default=1)),("valid_to",models.DateField(null=True,blank=True)),("to_sequence",models.PositiveIntegerField(null=True,blank=True)),("recorded_at",models.DateTimeField(auto_now_add=True)),("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL))],options={"constraints":[
            models.UniqueConstraint(fields=["family"],condition=models.Q(valid_to__isnull=True),name="family_rep_current"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True,to_sequence__isnull=True) | (models.Q(valid_to__isnull=False,to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"),to_sequence__gt=models.F("from_sequence"))))),name="family_rep_interval"),
        ]}),
        migrations.CreateModel(name="FamilyVersion",fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),("family",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.family")),("before",models.JSONField(default=dict)),("after",models.JSONField(default=dict)),("action",models.CharField(max_length=50)),("effective_on",models.DateField()),("recorded_at",models.DateTimeField(auto_now_add=True)),("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL))]),
        migrations.RunSQL("""ALTER TABLE tenancy_family ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_family FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_family USING (tenant_id::text = current_setting('echurch.tenant_id', true)) WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
ALTER TABLE tenancy_familymember ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_familymember FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_familymember USING (tenant_id::text = current_setting('echurch.tenant_id', true)) WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
ALTER TABLE tenancy_familyrepresentative ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_familyrepresentative FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_familyrepresentative USING (tenant_id::text = current_setting('echurch.tenant_id', true)) WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
ALTER TABLE tenancy_familyversion ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_familyversion FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_familyversion USING (tenant_id::text = current_setting('echurch.tenant_id', true)) WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
ALTER TABLE tenancy_familymember ADD CONSTRAINT family_member_same_tenant FOREIGN KEY (tenant_id,family_id) REFERENCES tenancy_family(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_familymember ADD CONSTRAINT family_person_same_tenant FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_familyrepresentative ADD CONSTRAINT family_rep_same_tenant FOREIGN KEY (tenant_id,family_id) REFERENCES tenancy_family(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_familyrepresentative ADD CONSTRAINT family_rep_member_same_family FOREIGN KEY (tenant_id,family_id,member_id) REFERENCES tenancy_familymember(tenant_id,family_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_familyversion ADD CONSTRAINT family_version_same_tenant FOREIGN KEY (tenant_id,family_id) REFERENCES tenancy_family(tenant_id,id) ON DELETE RESTRICT;
CREATE FUNCTION family_version_append_only() RETURNS trigger LANGUAGE plpgsql AS $family$ BEGIN RAISE EXCEPTION 'Family history is append-only'; END; $family$;
CREATE TRIGGER family_version_immutable BEFORE UPDATE OR DELETE ON tenancy_familyversion FOR EACH ROW EXECUTE FUNCTION family_version_append_only();""","""DROP TRIGGER family_version_immutable ON tenancy_familyversion;
DROP FUNCTION family_version_append_only();
ALTER TABLE tenancy_familyversion DROP CONSTRAINT family_version_same_tenant;
ALTER TABLE tenancy_familyrepresentative DROP CONSTRAINT family_rep_member_same_family;
ALTER TABLE tenancy_familyrepresentative DROP CONSTRAINT family_rep_same_tenant;
ALTER TABLE tenancy_familymember DROP CONSTRAINT family_person_same_tenant;
ALTER TABLE tenancy_familymember DROP CONSTRAINT family_member_same_tenant;
DROP POLICY tenant_context ON tenancy_family; ALTER TABLE tenancy_family NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_family DISABLE ROW LEVEL SECURITY;
DROP POLICY tenant_context ON tenancy_familymember; ALTER TABLE tenancy_familymember NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_familymember DISABLE ROW LEVEL SECURITY;
DROP POLICY tenant_context ON tenancy_familyrepresentative; ALTER TABLE tenancy_familyrepresentative NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_familyrepresentative DISABLE ROW LEVEL SECURITY;
DROP POLICY tenant_context ON tenancy_familyversion; ALTER TABLE tenancy_familyversion NO FORCE ROW LEVEL SECURITY; ALTER TABLE tenancy_familyversion DISABLE ROW LEVEL SECURITY;"""),
    ]
