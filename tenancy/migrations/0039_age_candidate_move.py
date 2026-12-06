from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy","0038_age_cycle")]
    operations = [
        migrations.CreateModel(name="AgeCandidate",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("cycle",models.ForeignKey(to="tenancy.agecycle",on_delete=django.db.models.deletion.PROTECT)),
            ("person",models.ForeignKey(to="tenancy.person",on_delete=django.db.models.deletion.PROTECT)),
            ("kind",models.CharField(max_length=12,choices=[("primary","Ban chính"),("supplement","Phụ Nữ bổ sung")])),
            ("source_department",models.ForeignKey(to="tenancy.organizationunit",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True,related_name="+")),
            ("target_department",models.ForeignKey(to="tenancy.organizationunit",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True,related_name="+")),
            ("source_subgroup",models.ForeignKey(to="tenancy.subgroup",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True,related_name="+")),
            ("target_subgroup",models.ForeignKey(to="tenancy.subgroup",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True,related_name="+")),
            ("warning",models.CharField(max_length=250,blank=True,default="")),
            ("refreshed_at",models.DateTimeField(auto_now=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","id"],name="age_candidate_tenant_id"),
            models.UniqueConstraint(fields=["tenant","cycle","person","kind"],name="age_candidate_unique"),
            models.CheckConstraint(condition=models.Q(kind__in=["primary","supplement"]),name="age_candidate_kind"),
            models.CheckConstraint(condition=models.Q(source_subgroup__isnull=True)|models.Q(source_department__isnull=False),name="age_candidate_source_parent"),
            models.CheckConstraint(condition=models.Q(target_subgroup__isnull=True)|models.Q(target_department__isnull=False),name="age_candidate_target_parent"),
            models.CheckConstraint(condition=models.Q(kind="primary")|(models.Q(source_department__isnull=False,target_department__isnull=False)&models.Q(source_department=models.F("target_department"))),name="age_candidate_supplement_stays"),
        ]}),
        migrations.CreateModel(name="AgeMove",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("candidate",models.OneToOneField(to="tenancy.agecandidate",on_delete=django.db.models.deletion.PROTECT)),
            ("result",models.CharField(max_length=12,choices=[("success","Đã chuyển"),("unchanged","Không đổi"),("exception","Ngoại lệ"),("error","Lỗi")])),
            ("event",models.ForeignKey(to="tenancy.personversion",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True)),
            ("reason",models.CharField(max_length=250,blank=True,default="")),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
            ("updated_at",models.DateTimeField(auto_now=True)),
        ],options={"constraints":[
            models.CheckConstraint(condition=models.Q(result__in=["success","unchanged","exception","error"]),name="age_move_result_valid"),
            models.CheckConstraint(condition=models.Q(result="success",event__isnull=False)|(~models.Q(result="success")&models.Q(event__isnull=True)),name="age_move_event_required"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_agecandidate ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agecandidate FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_agecandidate USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_agemove ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agemove FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_agemove USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_cycle_scope FOREIGN KEY (tenant_id,cycle_id) REFERENCES tenancy_agecycle(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_person_scope FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_source_scope FOREIGN KEY (tenant_id,source_department_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_target_scope FOREIGN KEY (tenant_id,target_department_id) REFERENCES tenancy_organizationunit(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_source_group_scope FOREIGN KEY (tenant_id,source_department_id,source_subgroup_id) REFERENCES tenancy_subgroup(tenant_id,department_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agecandidate ADD CONSTRAINT age_candidate_target_group_scope FOREIGN KEY (tenant_id,target_department_id,target_subgroup_id) REFERENCES tenancy_subgroup(tenant_id,department_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agemove ADD CONSTRAINT age_move_candidate_scope FOREIGN KEY (tenant_id,candidate_id) REFERENCES tenancy_agecandidate(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_agemove ADD CONSTRAINT age_move_event_scope FOREIGN KEY (tenant_id,event_id) REFERENCES tenancy_personversion(tenant_id,id) ON DELETE RESTRICT;
        ""","""
            ALTER TABLE tenancy_agemove DROP CONSTRAINT age_move_event_scope;
            ALTER TABLE tenancy_agemove DROP CONSTRAINT age_move_candidate_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_target_group_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_source_group_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_target_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_source_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_person_scope;
            ALTER TABLE tenancy_agecandidate DROP CONSTRAINT age_candidate_cycle_scope;
            DROP POLICY tenant_context ON tenancy_agemove;
            ALTER TABLE tenancy_agemove NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agemove DISABLE ROW LEVEL SECURITY;
            DROP POLICY tenant_context ON tenancy_agecandidate;
            ALTER TABLE tenancy_agecandidate NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_agecandidate DISABLE ROW LEVEL SECURITY;
        """),
    ]
