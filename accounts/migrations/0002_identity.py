"""Preserve existing users; never merge or verify legacy identities automatically."""
import unicodedata

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import migrations, models
import django.db.models.deletion


def backfill(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    alias = schema_editor.connection.alias
    seen = set()
    for user in User.objects.using(alias).order_by("id").iterator():
        raw = user.email.strip()
        normalized = unicodedata.normalize("NFC", raw).casefold() if raw else None
        if normalized:
            try:
                validate_email(normalized)
            except ValidationError:
                raise RuntimeError("Legacy email needs explicit correction before migration") from None
            if len(normalized) > 254 or normalized in seen:
                raise RuntimeError("Legacy email conflict needs explicit correction before migration")
            seen.add(normalized)
        User.objects.using(alias).filter(pk=user.pk).update(
            email_normalized=normalized,
            display_name=" ".join(part for part in (user.first_name, user.last_name) if part),
            account_state="pending" if user.is_active else "disabled",
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.AddField(model_name="user", name="display_name", field=models.TextField(blank=True)),
        migrations.AddField(model_name="user", name="phone", field=models.TextField(blank=True)),
        migrations.AddField(model_name="user", name="email_normalized", field=models.CharField(blank=True, editable=False, max_length=254, null=True, unique=True)),
        migrations.AddField(model_name="user", name="verified_email", field=models.CharField(blank=True, editable=False, max_length=254)),
        migrations.AddField(model_name="user", name="verified_at", field=models.DateTimeField(blank=True, editable=False, null=True)),
        migrations.AddField(model_name="user", name="account_state", field=models.CharField(choices=[("pending", "Chờ kích hoạt"), ("active", "Đang hoạt động"), ("disabled", "Đã vô hiệu hóa")], default="pending", max_length=8)),
        migrations.AddField(model_name="user", name="session_epoch", field=models.PositiveBigIntegerField(default=0, editable=False)),
        migrations.RunPython(backfill, migrations.RunPython.noop),
        migrations.AddConstraint(model_name="user", constraint=models.CheckConstraint(condition=models.Q(account_state__in=["pending", "active", "disabled"]), name="account_state_valid")),
        migrations.CreateModel(
            name="AuthChallenge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("purpose", models.CharField(choices=[("verify", "Xác minh email"), ("reset", "Đặt lại mật khẩu")], max_length=8)),
                ("digest", models.CharField(editable=False, max_length=64, unique=True)),
                ("email_snapshot", models.CharField(editable=False, max_length=254)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.user")),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(purpose__in=["verify", "reset"]), name="auth_challenge_purpose_valid")],
                "indexes": [models.Index(fields=["account", "purpose"], name="auth_challenge_account_kind")],
            },
        ),
    ]
