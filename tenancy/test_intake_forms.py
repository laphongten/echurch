from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from django.utils import timezone

from .member_import import COLUMNS, LEGACY_COLUMNS, parse_xlsx
from .member_xlsx import member_workbook
from .people import IntakeForm, PersonForm


class IntakeFormTests(SimpleTestCase):
    def base_data(self):
        return {"full_name": "Synthetic person", "gender": "female", "address": "Synthetic address",
                "state": "active", "effective_on": timezone.localdate().isoformat()}

    def test_optional_dates_and_multiple_circumstances(self):
        form = PersonForm({**self.base_data(), "new_believer": True, "elderly_alone": True, "hardship": True})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.cleaned_data["belief_date"])
        self.assertIsNone(form.cleaned_data["baptism_date"])
        self.assertTrue(form.cleaned_data["elderly_alone"])
        self.assertTrue(form.cleaned_data["hardship"])
        self.assertFalse(form.cleaned_data["chronic_illness"])

    def test_existing_family_allows_inherited_fields(self):
        form = IntakeForm({**self.base_data(), "family_mode": "existing", "family_id": "1",
                           "relationship": "child", "address": ""}, family_choices=[("1", "Fixture house")])
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["address"], "")
        invalid = IntakeForm({**self.base_data(), "family_mode": "new", "address": ""},
                             family_choices=[("1", "Fixture house")])
        self.assertFalse(invalid.is_valid())
        invalid = IntakeForm({**self.base_data(), "family_mode": "existing", "family_id": "9",
                              "relationship": "child"}, family_choices=[("1", "Fixture house")])
        self.assertFalse(invalid.is_valid())

    def test_marital_no_unknown_option_and_legacy_value_normalized(self):
        form = PersonForm({**self.base_data(), "marital": "Chưa khai"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["marital"], "")
        self.assertNotIn("Chưa khai", str(form["marital"]))

    def test_excel_new_and_legacy_headers(self):
        row = {"full_name": "Synthetic person", "gender": "Nữ", "address": "Synthetic address",
               "hardship": "Có", "chronic_illness": "Không"}
        [(number, parsed, errors)] = parse_xlsx(member_workbook(COLUMNS, [row], []))
        self.assertEqual(number, 2)
        self.assertEqual(parsed["hardship"], "Có")
        self.assertFalse(errors)
        [(_, parsed, errors)] = parse_xlsx(member_workbook(LEGACY_COLUMNS, [row], []))
        self.assertEqual(parsed["hardship"], "")
        self.assertFalse(errors)
