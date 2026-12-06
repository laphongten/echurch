from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("finance","0006_donor_receipt"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="FundTransfer",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("source",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT,related_name="outgoing_transfers")),
            ("target",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT,related_name="incoming_transfers")),
            ("event_date",models.DateField()),
            ("amount",models.PositiveBigIntegerField()),
            ("reason",models.TextField()),
            ("actor",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("request_id",models.UUIDField()),
            ("request_digest",models.CharField(max_length=64)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","actor","request_id"],name="fund_transfer_request_unique"),
            models.CheckConstraint(condition=models.Q(amount__gt=0) & ~models.Q(source=models.F("target")) & ~models.Q(reason=""),name="fund_transfer_valid"),
        ],"indexes":[models.Index(fields=["tenant","source","event_date"],name="fund_transfer_out_idx"),models.Index(fields=["tenant","target","event_date"],name="fund_transfer_in_idx")]}),
        migrations.RunSQL("""
            ALTER TABLE finance_fundtransfer ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundtransfer FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fundtransfer USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_fundtransfer ADD CONSTRAINT fundtransfer_source_scope FOREIGN KEY (tenant_id,source_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_fundtransfer ADD CONSTRAINT fundtransfer_target_scope FOREIGN KEY (tenant_id,target_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            CREATE TRIGGER finance_transfer_immutable BEFORE UPDATE OR DELETE ON finance_fundtransfer
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        ""","""
            DROP TRIGGER finance_transfer_immutable ON finance_fundtransfer;
            ALTER TABLE finance_fundtransfer DROP CONSTRAINT fundtransfer_source_scope;
            ALTER TABLE finance_fundtransfer DROP CONSTRAINT fundtransfer_target_scope;
            DROP POLICY tenant_context ON finance_fundtransfer;
            ALTER TABLE finance_fundtransfer NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundtransfer DISABLE ROW LEVEL SECURITY;
        """),
    ]
