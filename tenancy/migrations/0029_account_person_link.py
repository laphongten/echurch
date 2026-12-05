from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0028_ministry_assignment"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="AccountPersonLink", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("member", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenantaccount")),
            ("person", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person")),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("reason", models.CharField(max_length=500)),
            ("recorded_at", models.DateTimeField(auto_now_add=True)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","person"], name="account_person_one_link"),
            models.CheckConstraint(condition=~models.Q(reason=""), name="account_person_reason_required"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_accountpersonlink ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_accountpersonlink FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_accountpersonlink
                USING (tenant_id::text=current_setting('echurch.tenant_id',true))
                WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE tenancy_accountpersonlink ADD CONSTRAINT link_member_same_tenant
                FOREIGN KEY (tenant_id,member_id) REFERENCES tenancy_tenantaccount(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_accountpersonlink ADD CONSTRAINT link_person_same_tenant
                FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_accountpersonlink DROP CONSTRAINT link_person_same_tenant;
            ALTER TABLE tenancy_accountpersonlink DROP CONSTRAINT link_member_same_tenant;
            DROP POLICY tenant_context ON tenancy_accountpersonlink;
            ALTER TABLE tenancy_accountpersonlink NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_accountpersonlink DISABLE ROW LEVEL SECURITY;
            """),
    ]
