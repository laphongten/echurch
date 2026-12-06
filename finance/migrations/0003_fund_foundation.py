from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("finance","0002_fund_scope"), ("tenancy","0040_age_cycle_preview_proof"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.AddField(model_name="fund",name="state",field=models.CharField(
            max_length=8,choices=[("active","Hoạt động"),("closed","Đã kết thúc")],default="active")),
        migrations.AddField(model_name="fund",name="expected_end",field=models.DateField(null=True,blank=True)),
        migrations.AddField(model_name="fund",name="close_date",field=models.DateField(null=True,blank=True)),
        migrations.AddField(model_name="fund",name="opening_note",field=models.TextField(blank=True,default="")),
        migrations.AddConstraint(model_name="fund",constraint=models.CheckConstraint(
            condition=~models.Q(kind="season") | models.Q(start_date__isnull=False),name="fund_season_start_required")),
        migrations.AddConstraint(model_name="fund",constraint=models.CheckConstraint(
            condition=models.Q(expected_end__isnull=True) | models.Q(kind="season",start_date__isnull=False,expected_end__gte=models.F("start_date")),name="fund_expected_end_valid")),
        migrations.AddConstraint(model_name="fund",constraint=models.CheckConstraint(
            condition=models.Q(state="active",close_date__isnull=True) | models.Q(state="closed",kind__in=["season","unit"],
                start_date__isnull=False,close_date__isnull=False,close_date__gte=models.F("start_date")),name="fund_state_close_valid")),
        migrations.CreateModel(name="FundVersion",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("sequence",models.PositiveIntegerField()),
            ("action",models.CharField(max_length=50)),
            ("before",models.JSONField(default=dict)),
            ("after",models.JSONField(default=dict)),
            ("reason",models.TextField(blank=True,default="")),
            ("actor",models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT)),
            ("recorded_at",models.DateTimeField(auto_now_add=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","fund","sequence"],name="fund_version_sequence"),
            models.CheckConstraint(condition=models.Q(sequence__gt=0)&~models.Q(action=""),name="fund_version_valid"),
        ]}),
        migrations.CreateModel(name="FinCategory",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tenant",models.ForeignKey(to="tenancy.tenant",on_delete=django.db.models.deletion.PROTECT)),
            ("fund",models.ForeignKey(to="finance.fund",on_delete=django.db.models.deletion.PROTECT)),
            ("kind",models.CharField(max_length=8,choices=[("income","Thu"),("expense","Chi")])),
            ("name",models.CharField(max_length=250)),
            ("position",models.PositiveIntegerField(default=0)),
            ("active",models.BooleanField(default=True)),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["tenant","fund","id"],name="fin_category_scope_id"),
            models.CheckConstraint(condition=models.Q(kind__in=["income","expense"])&~models.Q(name=""),name="fin_category_valid"),
        ]}),
        migrations.RunSQL("""
            ALTER TABLE finance_fundversion ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundversion FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fundversion USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_fincategory ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fincategory FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fincategory USING (tenant_id::text=current_setting('echurch.tenant_id',true)) WITH CHECK (tenant_id::text=current_setting('echurch.tenant_id',true));
            ALTER TABLE finance_fundversion ADD CONSTRAINT fund_version_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            ALTER TABLE finance_fincategory ADD CONSTRAINT fin_category_fund_scope FOREIGN KEY (tenant_id,fund_id) REFERENCES finance_fund(tenant_id,id) ON DELETE RESTRICT;
            CREATE FUNCTION finance_reject_fund_version_change() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Fund version history is append-only';
            END;
            $$;
            CREATE TRIGGER finance_fund_version_immutable BEFORE UPDATE OR DELETE ON finance_fundversion
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        ""","""
            DROP TRIGGER finance_fund_version_immutable ON finance_fundversion;
            DROP FUNCTION finance_reject_fund_version_change();
            ALTER TABLE finance_fincategory DROP CONSTRAINT fin_category_fund_scope;
            ALTER TABLE finance_fundversion DROP CONSTRAINT fund_version_fund_scope;
            DROP POLICY tenant_context ON finance_fincategory;
            ALTER TABLE finance_fincategory NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_fincategory DISABLE ROW LEVEL SECURITY;
            DROP POLICY tenant_context ON finance_fundversion;
            ALTER TABLE finance_fundversion NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE finance_fundversion DISABLE ROW LEVEL SECURITY;
        """),
    ]
