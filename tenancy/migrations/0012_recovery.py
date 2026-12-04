from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0011_invitation_scope")]
    operations = [
        migrations.CreateModel(
            name="RecoveryCase",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("outcome", models.CharField(choices=[("blocked", "Đã chặn truy cập"), ("restored", "Đã cấp lại quản trị")], max_length=16)),
                ("reason", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("registration", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.registration")),
                ("reviewer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
                ("target", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [models.CheckConstraint(condition=models.Q(outcome__in=["blocked", "restored"]), name="recovery_outcome_valid")]},
        ),
        migrations.CreateModel(
            name="RecoveryEvidence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("appointment", "Văn bản bổ nhiệm/ủy quyền"), ("confirmation", "Xác nhận HT/giáo hội")], max_length=16)),
                ("reference", models.TextField()),
                ("independent_channel", models.TextField()),
                ("hold", models.BooleanField(default=False)),
                ("case", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="tenancy.recoverycase")),
            ],
            options={"constraints": [models.CheckConstraint(condition=models.Q(kind__in=["appointment", "confirmation"]), name="recovery_evidence_kind_valid")]},
        ),
        migrations.RunSQL(
            """CREATE TRIGGER recovery_case_append_only BEFORE UPDATE OR DELETE ON tenancy_recoverycase
            FOR EACH ROW EXECUTE FUNCTION echurch_reject_audit_mutation();""",
            """DROP TRIGGER recovery_case_append_only ON tenancy_recoverycase;""",
        ),
    ]
