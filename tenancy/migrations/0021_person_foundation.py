from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

TABLES = ["tenancy_person","tenancy_personcapacity","tenancy_memberstate","tenancy_personversion","tenancy_newbelieverperiod","tenancy_bnmembership","tenancy_subgroupmembership"]
RLS = "\n".join(
    f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY; ALTER TABLE {table} FORCE ROW LEVEL SECURITY; "
    f"CREATE POLICY tenant_context ON {table} USING (tenant_id::text = current_setting('echurch.tenant_id', true)) "
    f"WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));"
    for table in TABLES
)
UNRLS = "\n".join(f"DROP POLICY tenant_context ON {table}; ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY; ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;" for table in TABLES)

class Migration(migrations.Migration):
    dependencies = [("tenancy", "0020_department_age_rules"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Person", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("member_code", models.CharField(max_length=40, blank=True, null=True)),
            ("full_name", models.CharField(max_length=250)),
            ("normalized_name", models.CharField(max_length=250, db_index=True)),
            ("gender", models.CharField(max_length=8, blank=True, default="")),
            ("birth_date", models.DateField(null=True, blank=True)),
            ("address", models.CharField(max_length=500, blank=True, default="")),
            ("normalized_address", models.CharField(max_length=500, blank=True, default="")),
            ("phone", models.CharField(max_length=50, blank=True, default="")),
            ("normalized_phone", models.CharField(max_length=50, blank=True, default="")),
            ("email", models.EmailField(blank=True, default="")),
            ("marital", models.CharField(max_length=100, blank=True, default="")),
            ("belief_date", models.DateField(null=True, blank=True)),
            ("baptism_date", models.DateField(null=True, blank=True)),
            ("baptism_place", models.CharField(max_length=250, blank=True, default="")),
            ("external_church", models.CharField(max_length=250, blank=True, default="")),
            ("note", models.CharField(max_length=1000, blank=True, default="")),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="person_tenant_id"),
            models.UniqueConstraint(fields=["tenant","member_code"], name="person_member_code_unique"),
            models.CheckConstraint(condition=~models.Q(full_name="") & models.Q(gender__in=["", "male", "female"]), name="person_identity_valid"),
            models.CheckConstraint(condition=models.Q(member_code__isnull=True) | (~models.Q(member_code="") & ~models.Q(address="") & models.Q(gender__in=["male", "female"])), name="person_official_fields"),
        ]}),
        migrations.CreateModel(name="PersonCapacity", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("kind", models.CharField(max_length=12, choices=[("official", "Tín Hữu"), ("external", "Hồ sơ bổ sung")])),
            ("valid_from", models.DateField()),
            ("from_sequence", models.PositiveIntegerField(default=1)),
            ("valid_to", models.DateField(null=True, blank=True)),
            ("to_sequence", models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="person_capacity_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="person_capacity_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="person_capacity_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="person_capacity_interval"),
            models.CheckConstraint(condition=models.Q(kind__in=["official","external"]), name="person_capacity_kind"),
        ]}),
        migrations.CreateModel(name="MemberState", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("state", models.CharField(max_length=12, choices=[("active", "Đang sinh hoạt"), ("inactive", "Ngưng sinh hoạt"), ("deceased", "Qua đời")])),
            ("reason", models.CharField(max_length=500, blank=True, default="")),
            ("note", models.CharField(max_length=1000, blank=True, default="")),
            ("valid_from", models.DateField()),
            ("from_sequence", models.PositiveIntegerField(default=1)),
            ("valid_to", models.DateField(null=True, blank=True)),
            ("to_sequence", models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="member_state_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="member_state_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="member_state_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="member_state_interval"),
            models.CheckConstraint(condition=models.Q(state__in=["active","inactive","deceased"]) & (~models.Q(state="inactive") | ~models.Q(reason="")), name="member_state_valid"),
        ]}),
        migrations.CreateModel(name="PersonVersion", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("before", models.JSONField(default=dict)),
            ("after", models.JSONField(default=dict)),
            ("action", models.CharField(max_length=50, blank=True, default="")),
            ("effective_on", models.DateField()),
            ("sequence", models.PositiveIntegerField()),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="person_version_tenant_id"),
            models.UniqueConstraint(fields=["person","effective_on","sequence"], name="person_version_sequence"),
        ]}),
        migrations.CreateModel(name="NewBelieverPeriod", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("valid_from", models.DateField()),
            ("from_sequence", models.PositiveIntegerField(default=1)),
            ("valid_to", models.DateField(null=True, blank=True)),
            ("to_sequence", models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="new_believer_tenant_id"),
            models.UniqueConstraint(fields=["person"], name="new_believer_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","valid_from","from_sequence"], name="new_believer_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="new_believer_interval"),
        ]}),
        migrations.CreateModel(name="BnMembership", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("department", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
            ("kind", models.CharField(max_length=12, choices=[("primary","Ban chính"),("supplement","Phụ Nữ bổ sung")])),
            ("valid_from", models.DateField()),
            ("from_sequence", models.PositiveIntegerField(default=1)),
            ("valid_to", models.DateField(null=True, blank=True)),
            ("to_sequence", models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="bn_membership_tenant_id"),
            models.UniqueConstraint(fields=["person","kind"], name="bn_membership_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","kind","valid_from","from_sequence"], name="bn_membership_start"),
            models.CheckConstraint(condition=models.Q(kind__in=["primary","supplement"]), name="bn_membership_kind"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="bn_membership_interval"),
        ]}),
        migrations.CreateModel(name="SubgroupMembership", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.person")),
            ("department", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.organizationunit")),
            ("subgroup", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.subgroup")),
            ("valid_from", models.DateField()),
            ("from_sequence", models.PositiveIntegerField(default=1)),
            ("valid_to", models.DateField(null=True, blank=True)),
            ("to_sequence", models.PositiveIntegerField(null=True, blank=True)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"], name="subgroup_membership_tenant_id"),
            models.UniqueConstraint(fields=["person","department"], name="subgroup_membership_current", condition=models.Q(valid_to__isnull=True)),
            models.UniqueConstraint(fields=["person","department","valid_from","from_sequence"], name="subgroup_membership_start"),
            models.CheckConstraint(condition=(models.Q(valid_to__isnull=True, to_sequence__isnull=True) | (models.Q(valid_to__isnull=False, to_sequence__isnull=False) & (models.Q(valid_to__gt=models.F("valid_from")) | models.Q(valid_to=models.F("valid_from"), to_sequence__gt=models.F("from_sequence"))))), name="subgroup_membership_interval"),
        ]}),
        migrations.RunSQL(RLS, UNRLS),
        migrations.RunSQL("""ALTER TABLE tenancy_personcapacity ADD CONSTRAINT personcapacity_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_memberstate ADD CONSTRAINT memberstate_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_personversion ADD CONSTRAINT personversion_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_newbelieverperiod ADD CONSTRAINT newbelieverperiod_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_bnmembership ADD CONSTRAINT bnmembership_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_bnmembership ADD CONSTRAINT bnmembership_department_same_tenant FOREIGN KEY (tenant_id, department_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_subgroupmembership ADD CONSTRAINT subgroupmembership_person_same_tenant FOREIGN KEY (tenant_id, person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_subgroupmembership ADD CONSTRAINT subgroupmembership_department_same_tenant FOREIGN KEY (tenant_id, department_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
ALTER TABLE tenancy_subgroupmembership ADD CONSTRAINT subgroupmembership_same_parent FOREIGN KEY (tenant_id, department_id, subgroup_id) REFERENCES tenancy_subgroup(tenant_id,department_id,id) ON DELETE RESTRICT;""",
            """ALTER TABLE tenancy_subgroupmembership DROP CONSTRAINT subgroupmembership_same_parent;
ALTER TABLE tenancy_subgroupmembership DROP CONSTRAINT subgroupmembership_department_same_tenant;
ALTER TABLE tenancy_subgroupmembership DROP CONSTRAINT subgroupmembership_person_same_tenant;
ALTER TABLE tenancy_bnmembership DROP CONSTRAINT bnmembership_department_same_tenant;
ALTER TABLE tenancy_bnmembership DROP CONSTRAINT bnmembership_person_same_tenant;
ALTER TABLE tenancy_newbelieverperiod DROP CONSTRAINT newbelieverperiod_person_same_tenant;
ALTER TABLE tenancy_personversion DROP CONSTRAINT personversion_person_same_tenant;
ALTER TABLE tenancy_memberstate DROP CONSTRAINT memberstate_person_same_tenant;
ALTER TABLE tenancy_personcapacity DROP CONSTRAINT personcapacity_person_same_tenant;"""),
        migrations.RunSQL("""
            CREATE FUNCTION tenancy_person_version_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Person history is append-only'; END; $$;
            CREATE TRIGGER person_version_immutable BEFORE UPDATE OR DELETE ON tenancy_personversion
            FOR EACH ROW EXECUTE FUNCTION tenancy_person_version_immutable();
        """, """DROP TRIGGER person_version_immutable ON tenancy_personversion; DROP FUNCTION tenancy_person_version_immutable();"""),
    ]
