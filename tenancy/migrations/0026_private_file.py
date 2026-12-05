import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("tenancy","0025_family"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="PrivateFile",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenant")),
            ("person",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.person",null=True,blank=True)),
            ("member",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="tenancy.tenantaccount",null=True,blank=True)),
            ("kind",models.CharField(max_length=16)),
            ("storage_key",models.UUIDField(default=uuid.uuid4,unique=True,editable=False)),
            ("media_type",models.CharField(max_length=30,default="image/png")),
            ("size",models.PositiveIntegerField()),
            ("digest",models.CharField(max_length=64)),
            ("uploader",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("retired_at",models.DateTimeField(null=True,blank=True)),
        ],options={"constraints":[
            models.CheckConstraint(condition=(models.Q(kind__in=["church_logo","church_image"],person__isnull=True,member__isnull=True) |
                models.Q(kind="person_photo",person__isnull=False,member__isnull=True) |
                models.Q(kind="avatar",person__isnull=True,member__isnull=False)),name="private_file_owner_kind"),
            models.CheckConstraint(condition=models.Q(size__gt=0,size__lte=5242880,media_type="image/png"),name="private_file_image_valid"),
            models.UniqueConstraint(fields=["tenant","kind"],condition=models.Q(retired_at__isnull=True,person__isnull=True,member__isnull=True),name="private_church_image_current"),
            models.UniqueConstraint(fields=["person","kind"],condition=models.Q(retired_at__isnull=True,person__isnull=False),name="private_person_image_current"),
            models.UniqueConstraint(fields=["member","kind"],condition=models.Q(retired_at__isnull=True,member__isnull=False),name="private_avatar_current"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE tenancy_privatefile ENABLE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_privatefile FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON tenancy_privatefile
                USING (tenant_id::text = current_setting('echurch.tenant_id', true))
                WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
            ALTER TABLE tenancy_privatefile ADD CONSTRAINT private_file_person_same_tenant
                FOREIGN KEY (tenant_id,person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE tenancy_privatefile ADD CONSTRAINT private_file_member_same_tenant
                FOREIGN KEY (tenant_id,member_id) REFERENCES tenancy_tenantaccount(tenant_id,id) ON DELETE RESTRICT;
            ""","""
            ALTER TABLE tenancy_privatefile DROP CONSTRAINT private_file_member_same_tenant;
            ALTER TABLE tenancy_privatefile DROP CONSTRAINT private_file_person_same_tenant;
            DROP POLICY tenant_context ON tenancy_privatefile;
            ALTER TABLE tenancy_privatefile NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE tenancy_privatefile DISABLE ROW LEVEL SECURITY;
            """),
    ]
