from datetime import date
from django.core.exceptions import ValidationError
from django.http import QueryDict
from django.test import SimpleTestCase
from django.urls import reverse
from accounts.member_statistics import period_from, period_controls
from accounts.views import directory_selection
from tenancy.people import filter_values


class MemberWorkspaceTests(SimpleTestCase):
    def test_period_filters_use_real_calendar_and_today_cutoff(self):
        today = date(2026, 12, 29)
        year = period_from(QueryDict('year=2026&quarter=0&month=0'), today)
        self.assertEqual((year.start, year.end), (date(2026, 1, 1), today))
        month = period_from(QueryDict('age_year=2024&age_quarter=1&age_month=2'), today, 'age_', year)
        self.assertEqual((month.start, month.end), (date(2024, 2, 1), date(2024, 2, 29)))
        self.assertIn(2024, period_controls(month,today)['years'])
        with self.assertRaises(ValidationError):
            period_from(QueryDict('year=2026&quarter=1&month=12'), today)
        with self.assertRaises(ValidationError):
            period_from(QueryDict('year=2027'), today)
        with self.assertRaises(ValidationError):
            period_from(QueryDict('year=2026&year=2025'), today)

    def test_checkbox_filters_preserve_canonical_and_repeated_selections(self):
        self.assertEqual(filter_values(directory_selection(QueryDict('state=active&state=inactive'), 'state')), ['active','inactive'])
        self.assertEqual(filter_values(directory_selection(QueryDict('branch=2,3&branch=2'), 'branch')), ['2','3'])
        self.assertEqual(directory_selection(QueryDict(), 'state', 'active'), 'active')
        with self.assertRaises(ValidationError):
            filter_values('male,,female')
        self.assertEqual(reverse('member_statistics'), '/people/statistics/')
