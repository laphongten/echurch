from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0017_private_evidence")]

    operations = [
        migrations.AddField(model_name="tenant", name="abbreviation", field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name="tenant", name="denomination", field=models.CharField(blank=True, max_length=200)),
        migrations.AddField(model_name="tenant", name="phone", field=models.CharField(blank=True, max_length=50)),
        migrations.AddField(model_name="tenant", name="email", field=models.EmailField(blank=True, max_length=254)),
        migrations.AddField(model_name="tenant", name="website", field=models.URLField(blank=True, max_length=500)),
        migrations.AddField(model_name="tenant", name="founding_date", field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name="tenant", name="introduction", field=models.TextField(blank=True)),
        migrations.AddField(model_name="organizationunit", name="founding_date", field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name="organizationunit", name="introduction", field=models.TextField(blank=True)),
        migrations.AddField(model_name="organizationunit", name="meeting_address", field=models.TextField(blank=True)),
        migrations.AddField(model_name="organizationunit", name="contact", field=models.TextField(blank=True)),
    ]
