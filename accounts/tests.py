from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .security import normalize_email, normalize_identity, new_token, token_digest


class SecurityPrimitiveTests(SimpleTestCase):
    def test_registration_normalization_keeps_accents(self):
        self.assertEqual(normalize_identity("  HỘI  THA\u0301NH "), "hội thánh")
        self.assertNotEqual(normalize_identity("Hội Thánh"), normalize_identity("Hoi Thanh"))

    def test_email_normalization_and_validation(self):
        self.assertEqual(normalize_email("  EXAMPLE@EXAMPLE.COM "), "example@example.com")
        with self.assertRaises(ValidationError):
            normalize_email("not-an-email")

    def test_password_length_and_no_numeric_rule(self):
        for password in ("Z9!abcXYZ01", "z" * 129):
            with self.subTest(length=len(password)):
                with self.assertRaises(ValidationError):
                    validate_password(password)
        validate_password("vQm7-aV9tL2s")
        validate_password("vQm7-aV9tL2s" + "x" * 116)
        validate_password("73948261509462817306")

    def test_token_digest_not_raw(self):
        raw, digest = new_token()
        raw2, _ = new_token()
        self.assertGreaterEqual(len(raw), 43)
        self.assertNotEqual(raw, raw2)
        self.assertEqual(len(digest), 64)
        self.assertNotEqual(raw, digest)
        self.assertEqual(token_digest(raw), digest)
