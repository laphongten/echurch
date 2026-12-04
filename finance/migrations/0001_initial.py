from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [("tenancy", "0003_registration_access")]
    operations = [
        migrations.CreateModel(
            name="Fund",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("self_support", "Tự Trị"), ("construction", "Xây Dựng")], max_length=16)),
                ("name", models.TextField()),
                ("start_date", models.DateField(blank=True, null=True)),
                ("opening_amount", models.PositiveBigIntegerField(default=0)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.tenant")),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("tenant", "id"), name="fund_tenant_id_unique"),
                models.UniqueConstraint(fields=("tenant", "kind"), name="fund_fixed_kind_unique"),
                models.CheckConstraint(condition=models.Q(kind__in=["self_support", "construction"]), name="fund_initial_kind_valid"),
            ]},
        ),
        migrations.RunSQL(
            """ALTER TABLE finance_fund ENABLE ROW LEVEL SECURITY;
            ALTER TABLE finance_fund FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_context ON finance_fund USING (tenant_id::text = current_setting('echurch.tenant_id', true))
            WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));""",
            """DROP POLICY tenant_context ON finance_fund; ALTER TABLE finance_fund NO FORCE ROW LEVEL SECURITY; ALTER TABLE finance_fund DISABLE ROW LEVEL SECURITY;""",
        ),
    ]
