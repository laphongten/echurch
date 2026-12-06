from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("finance","0005_opening_adjustment"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.AddField(model_name="finentry",name="donor_kind",field=models.CharField(max_length=12,choices=[("", "Không khai báo"),("person","Tín Hữu"),("external","Người ngoài"),("anonymous","Ẩn danh"),("collective","Dâng chung")],blank=True,default="")),
        migrations.AddField(model_name="finentry",name="donor_person",field=models.ForeignKey(to="tenancy.person",on_delete=django.db.models.deletion.PROTECT,null=True,blank=True)),
        migrations.AddField(model_name="finentry",name="donor_name",field=models.CharField(max_length=250,blank=True,default="")),
        migrations.AddConstraint(model_name="finentry",constraint=models.CheckConstraint(condition=(models.Q(donor_kind__in=["","anonymous","collective"],donor_person__isnull=True,donor_name="") | (models.Q(donor_kind="external",donor_person__isnull=True) & ~models.Q(donor_name="")) | (models.Q(donor_kind="person",donor_person__isnull=False) & ~models.Q(donor_name=""))),name="fin_entry_donor_valid")),
        migrations.CreateModel(name="EntryReceipt",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("entry",models.ForeignKey(to="finance.finentry",on_delete=django.db.models.deletion.PROTECT)),
            ("storage_key",models.UUIDField(unique=True,editable=False)),
            ("media_type",models.CharField(max_length=30)),
            ("size",models.PositiveIntegerField()),
            ("digest",models.CharField(max_length=64)),
            ("uploader",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(size__gt=0,size__lte=10485760,media_type="image/png"),name="entry_receipt_valid")]}),
        migrations.RunSQL("""
            ALTER TABLE finance_finentry ADD CONSTRAINT finentry_donor_tenant FOREIGN KEY (tenant_id,donor_person_id) REFERENCES tenancy_person(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_entryreceipt ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_entryreceipt FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_entryreceipt USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_entryreceipt ADD CONSTRAINT entryreceipt_entry_scope FOREIGN KEY (tenant_id,fund_id,entry_id) REFERENCES finance_finentry(tenant_id,fund_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_entryreceipt ADD CONSTRAINT entryreceipt_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            CREATE TRIGGER finance_receipt_immutable BEFORE UPDATE OR DELETE ON finance_entryreceipt
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        ""","""
            DROP TRIGGER finance_receipt_immutable ON finance_entryreceipt;
            ALTER TABLE finance_entryreceipt DROP CONSTRAINT entryreceipt_entry_scope;
            ALTER TABLE finance_entryreceipt DROP CONSTRAINT entryreceipt_fund_scope;
            DROP POLICY tenant_context ON finance_entryreceipt;
            ALTER TABLE finance_entryreceipt NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_entryreceipt DISABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentry DROP CONSTRAINT finentry_donor_tenant;
        """),
    ]
