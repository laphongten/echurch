from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("tenancy","0044_member_movement")]
    operations = [
        migrations.AddField(model_name="person",name="occupation",field=models.CharField(max_length=100,blank=True,default="")),
        migrations.AddField(model_name="person",name="family_condition",field=models.CharField(max_length=100,blank=True,default="")),
        migrations.AddField(model_name="person",name="baptism_status",field=models.CharField(max_length=8,blank=True,default="")),
        migrations.AddConstraint(model_name="person",constraint=models.CheckConstraint(condition=models.Q(baptism_status__in=["","yes","no","unknown"]) & (~models.Q(baptism_status="no") | models.Q(baptism_date__isnull=True)),name="person_baptism_status_valid")),
    ]
