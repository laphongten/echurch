from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("finance","0004_ledger_foundation"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="FundAdjustment",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("event_date",models.DateField()),
            ("amount",models.BigIntegerField()),
            ("reason",models.TextField()),
            ("actor",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("request_id",models.UUIDField()),
            ("request_digest",models.CharField(max_length=64)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","actor","request_id"],name="fund_adjustment_request_unique"),
            models.CheckConstraint(condition=~models.Q(amount=0) & ~models.Q(reason=""),name="fund_adjustment_valid"),
        ],"indexes":[models.Index(fields=["tenant","fund","event_date"],name="fund_adjustment_day_idx")]}),
        migrations.RunSQL("""
            ALTER TABLE finance_fundadjustment ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundadjustment FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fundadjustment USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_fundadjustment ADD CONSTRAINT fundadjustment_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            CREATE TRIGGER finance_adjustment_immutable BEFORE UPDATE OR DELETE ON finance_fundadjustment
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        ""","""
            DROP TRIGGER finance_adjustment_immutable ON finance_fundadjustment;
            ALTER TABLE finance_fundadjustment DROP CONSTRAINT fundadjustment_fund_scope;
            DROP POLICY tenant_context ON finance_fundadjustment;
            ALTER TABLE finance_fundadjustment NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundadjustment DISABLE ROW LEVEL SECURITY;
        """),
    ]
