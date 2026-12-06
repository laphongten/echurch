from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("finance","0003_fund_foundation"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="FinEntry", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("category",models.ForeignKey(to="finance.fincategory",on_delete=django.db.models.deletion.PROTECT)),
            ("code",models.CharField(max_length=64)),
            ("event_date",models.DateField()),
            ("kind",models.CharField(max_length=8,choices=[("income","Thu"),("expense","Chi")])),
            ("amount",models.PositiveBigIntegerField()),
            ("method",models.CharField(max_length=8,choices=[("cash","Tiền mặt"),("bank","Chuyển khoản")])),
            ("content",models.TextField()),
            ("note",models.TextField(blank=True,default="")),
            ("status",models.CharField(max_length=9,choices=[("effective","Có hiệu lực"),("cancelled","Đã hủy")],default="effective")),
            ("creator",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("version",models.PositiveIntegerField(default=1)),
        ], options={"constraints":[
            models.UniqueConstraint(fields=["tenant","fund","id"],name="fin_entry_scope_id"),
            models.UniqueConstraint(fields=["tenant","fund","code"],name="fin_entry_code_unique"),
            models.CheckConstraint(condition=models.Q(amount__gt=0,kind__in=["income","expense"],
                method__in=["cash","bank"],status__in=["effective","cancelled"],version__gt=0)
                & ~models.Q(code="") & ~models.Q(content=""),name="fin_entry_valid"),
        ],"indexes":[models.Index(fields=["tenant","fund","event_date","id"],name="fin_entry_fund_day_idx")]}),
        migrations.CreateModel(name="FinEntryRevision", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("entry",models.ForeignKey(to="finance.finentry",on_delete=django.db.models.deletion.PROTECT)),
            ("category",models.ForeignKey(to="finance.fincategory",on_delete=django.db.models.deletion.PROTECT)),
            ("sequence",models.PositiveIntegerField()),
            ("action",models.CharField(max_length=8,choices=[("create","Tạo"),("edit","Sửa"),("cancel","Hủy")])),
            ("before",models.JSONField(default=dict)),
            ("after",models.JSONField(default=dict)),
            ("reason",models.TextField(blank=True,default="")),
            ("actor",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","fund","entry","sequence"],name="fin_revision_sequence"),
            models.CheckConstraint(condition=models.Q(sequence__gt=0) &
                (models.Q(action="create",sequence=1) |
                (models.Q(action__in=["edit","cancel"],sequence__gt=1) & ~models.Q(reason=""))),name="fin_revision_valid"),
        ]}),
        migrations.CreateModel(name="FundPeriod",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("month",models.DateField()),
            ("locked",models.BooleanField(default=False)),
            ("version",models.PositiveIntegerField(default=1)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","fund","month"],name="fund_period_month_unique"),
            models.CheckConstraint(condition=models.Q(month__day=1,version__gt=0),name="fund_period_valid"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE finance_finentry ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentry FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_finentry USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_finentry ADD CONSTRAINT finentry_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_finentryrevision ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentryrevision FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_finentryrevision USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_finentryrevision ADD CONSTRAINT finentryrevision_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_fundperiod ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundperiod FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fundperiod USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_fundperiod ADD CONSTRAINT fundperiod_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_finentry ADD CONSTRAINT finentry_category_scope FOREIGN KEY (tenant_id,fund_id,category_id) REFERENCES finance_fincategory(tenant_id,fund_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_finentryrevision ADD CONSTRAINT finrevision_entry_scope FOREIGN KEY (tenant_id,fund_id,entry_id) REFERENCES finance_finentry(tenant_id,fund_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_finentryrevision ADD CONSTRAINT finrevision_category_scope FOREIGN KEY (tenant_id,fund_id,category_id) REFERENCES finance_fincategory(tenant_id,fund_id,id) ON DELETE RESTRICT;
            CREATE TRIGGER finance_entry_revision_immutable BEFORE UPDATE OR DELETE ON finance_finentryrevision
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
            CREATE FUNCTION finance_protect_entry_identity() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP = 'DELETE' THEN
                    RAISE EXCEPTION 'Finance entries must be retained';
                END IF;
                IF (NEW.id,NEW.tenant_id,NEW.fund_id,NEW.code,NEW.kind,NEW.creator_id,NEW.created_at)
                   IS DISTINCT FROM (OLD.id,OLD.tenant_id,OLD.fund_id,OLD.code,OLD.kind,OLD.creator_id,OLD.created_at) THEN
                    RAISE EXCEPTION 'Finance entry identity is immutable';
                END IF;
                RETURN NEW;
            END;
            $$;
            CREATE TRIGGER finance_entry_identity BEFORE UPDATE OR DELETE ON finance_finentry
            FOR EACH ROW EXECUTE FUNCTION finance_protect_entry_identity();
        ""","""
            DROP TRIGGER finance_entry_identity ON finance_finentry;
            DROP FUNCTION finance_protect_entry_identity();
            DROP TRIGGER finance_entry_revision_immutable ON finance_finentryrevision;
            ALTER TABLE finance_finentryrevision DROP CONSTRAINT finrevision_category_scope;
            ALTER TABLE finance_finentryrevision DROP CONSTRAINT finrevision_entry_scope;
            ALTER TABLE finance_finentry DROP CONSTRAINT finentry_category_scope;
            ALTER TABLE finance_fundperiod DROP CONSTRAINT fundperiod_fund_scope;
            DROP POLICY tenant_context ON finance_fundperiod;
            ALTER TABLE finance_fundperiod NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundperiod DISABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentryrevision DROP CONSTRAINT finentryrevision_fund_scope;
            DROP POLICY tenant_context ON finance_finentryrevision;
            ALTER TABLE finance_finentryrevision NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentryrevision DISABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentry DROP CONSTRAINT finentry_fund_scope;
            DROP POLICY tenant_context ON finance_finentry;
            ALTER TABLE finance_finentry NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_finentry DISABLE ROW LEVEL SECURITY;
        """),
    ]
