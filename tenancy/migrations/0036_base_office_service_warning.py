from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tenancy","0035_unit_office_warning")]
    operations = [
        migrations.AlterField(model_name="unitofficewarning",name="kind",
            field=models.CharField(max_length=16,choices=[("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),
                ("capacity","Mất tư cách Tín Hữu"),("cp_move","Chuyển Chi Phái"),("bn_move","Rời Ban Ngành"),
                ("service_end","Kết thúc phục vụ")])),
        migrations.RemoveConstraint(model_name="unitofficewarning",name="unit_warning_kind"),
        migrations.AddConstraint(model_name="unitofficewarning",
            constraint=models.CheckConstraint(condition=models.Q(kind__in=["inactive","deceased","capacity","cp_move","bn_move","service_end"]),
                name="unit_warning_kind")),
    ]
