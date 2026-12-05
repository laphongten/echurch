from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("tenancy","0026_private_file"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="PersonMerge",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("canonical",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="merged_aliases",to="tenancy.person")),
            ("duplicate",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="merge_alias",to="tenancy.person")),
            ("actor",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("effective_on",models.DateField()),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("decision",models.JSONField(default=dict)),
        ],options={"constraints":[models.CheckConstraint(condition=~models.Q(canonical=models.F("duplicate")),name="person_merge_distinct")]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_personmerge ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_personmerge FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_personmerge
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_personmerge ADD CONSTRAINT merge_canonical_same_tenant
                FOREIGN KEY (tenant_id,canonical_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_personmerge ADD CONSTRAINT merge_duplicate_same_tenant
                FOREIGN KEY (tenant_id,duplicate_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            CREATE FUNCTION person_merge_append_only() RETURNS trigger LANGUAGE plpgsql AS $merge$ BEGIN RAISE EXCEPTION 'Merge history is append-only'; END; $merge$;
            CREATE TRIGGER person_merge_immutable BEFORE UPDATE OR DELETE ON tenancy_personmerge FOR EACH ROW EXECUTE FUNCTION person_merge_append_only();
            ""","""
            DROP TRIGGER person_merge_immutable ON tenancy_personmerge;
            DROP FUNCTION person_merge_append_only();
            ALTER TABLE tenancy_personmerge DROP CONSTRAINT merge_duplicate_same_tenant;
            ALTER TABLE tenancy_personmerge DROP CONSTRAINT merge_canonical_same_tenant;
            DROP POLICY tenant_context ON tenancy_personmerge;
            ALTER TABLE tenancy_personmerge NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_personmerge DISABLE ROW LEVEL SECURITY;
            """),
    ]
