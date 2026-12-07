from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("finance","0009_receipt_retirement"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.AddConstraint(model_name="fundtransfer",constraint=models.UniqueConstraint(fields=["tenant","id"],name="fund_transfer_tenant_id")),
        migrations.CreateModel(name="TransferReceipt",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("transfer",models.ForeignKey(to="finance.fundtransfer",on_delete=django.db.models.deletion.PROTECT)),
            ("storage_key",models.UUIDField(unique=True,editable=False)),
            ("media_type",models.CharField(max_length=30)),
            ("size",models.PositiveIntegerField()),
            ("digest",models.CharField(max_length=64)),
            ("uploader",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("retired_at",models.DateTimeField(null=True,blank=True)),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(size__gt=0,size__lte=999999,media_type="image/png"),name="transfer_receipt_valid")]}),
        migrations.RunSQL("""
            ALTER TABLE finance_transferreceipt ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_transferreceipt FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_transferreceipt USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_transferreceipt ADD CONSTRAINT transferreceipt_transfer_scope FOREIGN KEY (tenant_id,transfer_id) REFERENCES finance_fundtransfer(tenant_id,id) ON DELETE RESTRICT;
            CREATE TRIGGER finance_transfer_receipt_retire BEFORE UPDATE OR DELETE ON finance_transferreceipt
            FOR EACH ROW EXECUTE FUNCTION finance_receipt_retirement_guard();
        ""","""
            DROP TRIGGER finance_transfer_receipt_retire ON finance_transferreceipt;
            ALTER TABLE finance_transferreceipt DROP CONSTRAINT transferreceipt_transfer_scope;
            DROP POLICY tenant_context ON finance_transferreceipt;
            ALTER TABLE finance_transferreceipt NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_transferreceipt DISABLE ROW LEVEL SECURITY;
        """),
    ]
