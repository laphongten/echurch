from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0016_account_preview_scope")]

    operations = [
        *[
            operation for model in ("registrationevidence", "recoveryevidence")
            for operation in (
                migrations.AddField(model_name=model, name="closed_at", field=models.DateTimeField(blank=True, null=True)),
                migrations.AddField(model_name=model, name="storage_key", field=models.UUIDField(blank=True, editable=False, null=True, unique=True)),
                migrations.AddField(model_name=model, name="file_digest", field=models.CharField(blank=True, editable=False, max_length=64)),
                migrations.AddField(model_name=model, name="file_size", field=models.PositiveIntegerField(default=0, editable=False)),
            )
        ],
        migrations.CreateModel(
            name="EvidenceAction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(max_length=16, choices=[("upload", "Lưu tệp"), ("download", "Tải tệp"),
                    ("hold", "Giữ chứng cứ"), ("release", "Bỏ giữ chứng cứ"), ("close", "Đóng hồ sơ")])),
                ("reason", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("registration_evidence", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.registrationevidence")),
                ("recovery_evidence", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="tenancy.recoveryevidence")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=(
                    models.Q(registration_evidence__isnull=False, recovery_evidence__isnull=True) |
                    models.Q(registration_evidence__isnull=True, recovery_evidence__isnull=False)),
                    name="evidence_action_one_owner"),
                models.CheckConstraint(condition=models.Q(action__in=["upload", "download", "hold", "release", "close"]),
                    name="evidence_action_valid"),
            ]},
        ),
        migrations.RunSQL(
            """CREATE TRIGGER evidence_action_append_only BEFORE UPDATE OR DELETE ON tenancy_evidenceaction
            FOR EACH ROW EXECUTE FUNCTION echurch_reject_audit_mutation();""",
            """DROP TRIGGER evidence_action_append_only ON tenancy_evidenceaction;""",
        ),
    ]
