from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0005_audit_snapshots")]
    operations = [
        migrations.CreateModel(
            name="InvitationRoute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("digest", models.CharField(editable=False, max_length=64, unique=True)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("tenant", "id"), name="invitation_route_tenant_id_unique")]},
        ),
        migrations.CreateModel(
            name="Invitation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("email", models.CharField(max_length=254)),
                ("permission_snapshot", models.JSONField(default=list)),
                ("admin_snapshot", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.permissiongroup")),
                ("issuer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("route", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="tenancy.invitationroute")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("tenant", "id"), name="invitation_tenant_id_unique"),
                    models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")), name="invitation_valid_interval"),
                ],
                "indexes": [models.Index(fields=["tenant", "email"], name="invitation_tenant_email_idx")],
            },
        ),
        migrations.RunSQL(
            """
            ALTER TABLE tenancy_invitation ADD CONSTRAINT invitation_route_same_tenant
                FOREIGN KEY (tenant_id, route_id) REFERENCES tenancy_invitationroute(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_invitation ADD CONSTRAINT invitation_group_same_tenant
                FOREIGN KEY (tenant_id, group_id) REFERENCES tenancy_permissiongroup(tenant_id, id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_invitation ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_invitation FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_invitation
                USING (tenant_id::text = current_setting('echurch.tenant_id', true))
                WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
            """,
            """
            DROP POLICY tenant_context ON tenancy_invitation;
            ALTER TABLE tenancy_invitation NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_invitation DISABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_invitation DROP CONSTRAINT invitation_group_same_tenant;
            ALTER TABLE tenancy_invitation DROP CONSTRAINT invitation_route_same_tenant;
            """,
        ),
    ]
