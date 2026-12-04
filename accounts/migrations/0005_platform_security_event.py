from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_sessions_totp")]
    operations = [
        migrations.CreateModel(
            name="PlatformGrant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action_code", models.CharField(max_length=100)),
                ("starts_at", models.DateTimeField()),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="accounts.user")),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=models.F("starts_at")), name="platform_grant_valid_interval"),
            ]},
        ),
        migrations.CreateModel(
            name="SecurityEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(max_length=100)),
                ("result", models.CharField(max_length=16)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("account", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="accounts.user")),
            ],
        ),
        migrations.RunSQL(
            """CREATE FUNCTION echurch_reject_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Audit records are append-only'; END;
            $$;
            CREATE TRIGGER security_event_append_only BEFORE UPDATE OR DELETE ON accounts_securityevent
            FOR EACH ROW EXECUTE FUNCTION echurch_reject_audit_mutation();""",
            """DROP TRIGGER security_event_append_only ON accounts_securityevent;
            DROP FUNCTION echurch_reject_audit_mutation();""",
        ),
    ]
