from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0007_group_preview")]
    operations = [
        migrations.CreateModel(
            name="RegistrationReview",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("outcome", models.CharField(choices=[("pending", "Chưa đủ căn cứ"), ("approved", "HT mới hợp lệ")], max_length=16)),
                ("reason", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("registration", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="tenancy.registration")),
                ("reviewer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(outcome__in=["pending", "approved"]), name="registration_review_outcome_valid"),
            ]},
        ),
        migrations.CreateModel(
            name="RegistrationEvidence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("appointment", "Văn bản bổ nhiệm/ủy quyền"), ("confirmation", "Xác nhận chính thức HT/giáo hội")], max_length=16)),
                ("reference", models.TextField()),
                ("independent_channel", models.TextField()),
                ("review", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="tenancy.registrationreview")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(kind__in=["appointment", "confirmation"]), name="registration_evidence_kind_valid"),
            ]},
        ),
        migrations.RunSQL(
            """CREATE TRIGGER registration_review_append_only BEFORE UPDATE OR DELETE ON tenancy_registrationreview
            FOR EACH ROW EXECUTE FUNCTION echurch_reject_audit_mutation();""",
            """DROP TRIGGER registration_review_append_only ON tenancy_registrationreview;""",
        ),
    ]
