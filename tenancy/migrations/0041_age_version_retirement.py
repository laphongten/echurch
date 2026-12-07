from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies=[("tenancy","0040_age_cycle_preview_proof")]
    operations=[
        migrations.AddField(model_name="ageruleversion",name="retiring_department_ids",
            field=models.JSONField(default=list,blank=True)),
    ]
