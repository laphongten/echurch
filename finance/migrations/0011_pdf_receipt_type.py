from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies=[("finance","0010_transfer_receipt")]
    operations=[
        migrations.RemoveConstraint(model_name="entryreceipt",name="entry_receipt_valid"),
        migrations.AddConstraint(model_name="entryreceipt",constraint=models.CheckConstraint(
            condition=models.Q(size__gt=0) & (models.Q(size__lte=10485760,media_type="image/png") |
                models.Q(size__lte=10485760,media_type="application/pdf")),name="entry_receipt_valid")),
        migrations.RemoveConstraint(model_name="transferreceipt",name="transfer_receipt_valid"),
        migrations.AddConstraint(model_name="transferreceipt",constraint=models.CheckConstraint(
            condition=models.Q(size__gt=0) & (models.Q(size__lte=999999,media_type="image/png") |
                models.Q(size__lte=10485760,media_type="application/pdf")),name="transfer_receipt_valid")),
    ]
