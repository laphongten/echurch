from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy","0039_age_candidate_move")]
    operations = [
        migrations.AddField(model_name="agecycle",name="preview_digest",
            field=models.CharField(max_length=64,blank=True,default="")),
        migrations.AddField(model_name="agecycle",name="previewed_on",
            field=models.DateField(null=True,blank=True)),
    ]
