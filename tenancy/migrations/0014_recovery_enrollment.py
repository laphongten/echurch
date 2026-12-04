from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0013_registration_evidence_hold")]

    operations = [
        migrations.RemoveConstraint(model_name="recoverycase", name="recovery_outcome_valid"),
        migrations.AlterField(model_name="recoverycase", name="target",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="+", to=settings.AUTH_USER_MODEL)),
        migrations.AlterField(model_name="recoverycase", name="outcome",
            field=models.CharField(max_length=16, choices=[("blocked", "Đã chặn truy cập"),
                ("restored", "Đã cấp lại quản trị"), ("onboarding", "Đã mời người nhận mới"),
                ("onboarded", "Đã xác minh tài khoản mới")])),
        migrations.AddConstraint(model_name="recoverycase", constraint=models.CheckConstraint(
            condition=models.Q(outcome="onboarding", target__isnull=True) |
                models.Q(outcome__in=["blocked", "restored", "onboarded"], target__isnull=False),
            name="recovery_outcome_valid")),
        migrations.CreateModel(
            name="RecoveryEnrollment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("email", models.CharField(max_length=254)),
                ("digest", models.CharField(blank=True, editable=False, max_length=64, null=True, unique=True)),
                ("created_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("account", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                    related_name="+", to=settings.AUTH_USER_MODEL)),
                ("case", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="tenancy.recoverycase")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(expires_at__gt=models.F("created_at")),
                    name="recovery_enrollment_valid_interval"),
                models.CheckConstraint(condition=models.Q(consumed_at__isnull=True, account__isnull=True) |
                    models.Q(consumed_at__isnull=False, account__isnull=False, revoked_at__isnull=True),
                    name="recovery_enrollment_consumption_valid"),
            ]},
        ),
    ]
