from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies=[("finance","0007_internal_transfer")]
    operations=[
        migrations.AddField(model_name="fundtransfer",name="status",field=models.CharField(max_length=9,choices=[("effective","Có hiệu lực"),("cancelled","Đã hủy")],default="effective")),
        migrations.AddField(model_name="fundtransfer",name="version",field=models.PositiveIntegerField(default=1)),
        migrations.AddConstraint(model_name="fundtransfer",constraint=models.CheckConstraint(condition=models.Q(status__in=["effective","cancelled"],version__gt=0),name="fund_transfer_state_valid")),
        migrations.RunSQL("""
            DROP TRIGGER finance_transfer_immutable ON finance_fundtransfer;
            CREATE FUNCTION finance_transfer_identity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Transfer history must be retained'; END IF;
                IF (NEW.id,NEW.tenant_id,NEW.source_id,NEW.target_id,NEW.actor_id,NEW.request_id,NEW.request_digest,NEW.recorded_at)
                   IS DISTINCT FROM (OLD.id,OLD.tenant_id,OLD.source_id,OLD.target_id,OLD.actor_id,OLD.request_id,OLD.request_digest,OLD.recorded_at)
                   OR OLD.status='cancelled' OR NEW.version<>OLD.version+1 THEN
                    RAISE EXCEPTION 'Transfer identity/version must be preserved';
                END IF;
                RETURN NEW;
            END;
            $$;
            CREATE TRIGGER finance_transfer_identity BEFORE UPDATE OR DELETE ON finance_fundtransfer
            FOR EACH ROW EXECUTE FUNCTION finance_transfer_identity_guard();
        ""","""
            DROP TRIGGER finance_transfer_identity ON finance_fundtransfer;
            DROP FUNCTION finance_transfer_identity_guard();
            CREATE TRIGGER finance_transfer_immutable BEFORE UPDATE OR DELETE ON finance_fundtransfer
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        """),
    ]
