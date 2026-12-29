from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from .member_catalogs import change, choices, rows, DEFINITIONS
from .people import PersonForm

class MemberCatalogTests(SimpleTestCase):
    def test_separate_config_and_stable_historical_value(self):
        config, before, after = change({}, {"catalog":"marital","action":"toggle","id":"Độc thân"})
        self.assertNotIn("Độc thân",dict(choices(config,"marital")))
        self.assertIn("Độc thân",dict(choices(config,"marital",retain="Độc thân")))
        self.assertIn("Độc thân",dict(choices({},"marital")))
        self.assertTrue(before[0]["enabled"])
        self.assertFalse(after[0]["enabled"])
        config, _, _ = change(config, {"catalog":"marital","action":"edit","id":"Độc thân","label":"Chưa lập gia đình"})
        self.assertEqual(dict(choices(config,"marital",retain="Độc thân"))["Độc thân"],"Chưa lập gia đình")
    def test_mapped_options_do_not_create_new_database_states(self):
        with self.assertRaises(ValidationError):
            change({},{"catalog":"status","action":"add","label":"Mới","value":"invented"})
        config, _, _=change({},{"catalog":"status","action":"add","label":"Đang nhóm lại","value":"active"})
        self.assertEqual(rows(config,"status")[-1]["value"],"active")
        self.assertEqual(len(DEFINITIONS),23)
    def test_range_validation_and_custom_marital(self):
        with self.assertRaises(ValidationError):
            change({},{"catalog":"age","action":"add","label":"Sai","value":"29:18"})
        config, _, _=change({},{"catalog":"age","action":"add","label":"18 tới 25","value":"18:25"})
        self.assertIn(("18:25","18 tới 25"),choices(config,"age"))
        config, _, _=change(config,{"catalog":"marital","action":"add","label":"Ly thân"})
        self.assertIn(("Ly thân","Ly thân"),PersonForm(catalog_config=config).fields["marital"].widget.choices)
    def test_hidden_option_retained_on_edit(self):
        config, _, _=change({},{"catalog":"marital","action":"toggle","id":"Độc thân"})
        self.assertNotIn("Độc thân",dict(PersonForm(catalog_config=config).fields["marital"].widget.choices))
        self.assertIn("Độc thân",dict(PersonForm(catalog_config=config,initial={"marital":"Độc thân"}).fields["marital"].widget.choices))

    def test_baptism_classification_not_inferred_from_blank_date(self):
        from django.utils import timezone
        data={"full_name":"Fixture","gender":"male","address":"Fixture","state":"active","effective_on":timezone.localdate()}
        blank=PersonForm(data,catalog_config={})
        self.assertTrue(blank.is_valid(),blank.errors)
        self.assertEqual(blank.cleaned_data["baptism_status"],"")
        declared=PersonForm({**data,"baptism_status":"no"},catalog_config={})
        self.assertTrue(declared.is_valid(),declared.errors)
        self.assertEqual(declared.cleaned_data["baptism_status"],"no")
        self.assertFalse(PersonForm({**data,"baptism_status":"no","baptism_date":timezone.localdate()},catalog_config={}).is_valid())

    def test_movement_date_and_catalogue_period(self):
        from datetime import timedelta
        from django.utils import timezone
        from accounts.member_movements import BabyForm
        today=timezone.localdate()
        data={"name":"Child fixture","gender":"female","head":"1","relation":"child","birth":today,"occurred_on":today-timedelta(days=1)}
        self.assertFalse(BabyForm(data,config={}).is_valid())
        config,_,_=change({},{"catalog":"period","action":"add","label":"Quý thử nghiệm","value":"2026-01-01:2026-03-31"})
        self.assertIn(("2026-01-01:2026-03-31","Quý thử nghiệm"),choices(config,"period"))
