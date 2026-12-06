from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies=[("finance","0008_transfer_revision")]
    operations=[
        migrations.AddField(model_name="entryreceipt",name="retired_at",field=models.DateTimeField(null=True,blank=True)),
        migrations.RunSQL("""
            DROP TRIGGER finance_receipt_immutable ON finance_entryreceipt;
            CREATE FUNCTION finance_receipt_retirement_guard() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Receipt history must be retained'; END IF;
                IF OLD.retired_at IS NOT NULL OR NEW.retired_at IS NULL
                    OR (to_jsonb(NEW)-'retired_at') IS DISTINCT FROM (to_jsonb(OLD)-'retired_at') THEN
                    RAISE EXCEPTION 'Only one-way receipt retirement is permitted';
                END IF;
                RETURN NEW;
            END;
            $$;
            CREATE TRIGGER finance_receipt_retire BEFORE UPDATE OR DELETE ON finance_entryreceipt
            FOR EACH ROW EXECUTE FUNCTION finance_receipt_retirement_guard();
        ""","""
            DROP TRIGGER finance_receipt_retire ON finance_entryreceipt;
            DROP FUNCTION finance_receipt_retirement_guard();
            CREATE TRIGGER finance_receipt_immutable BEFORE UPDATE OR DELETE ON finance_entryreceipt
            FOR EACH ROW EXECUTE FUNCTION finance_reject_fund_version_change();
        """),
    ]
