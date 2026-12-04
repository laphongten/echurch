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

from datetime import timedelta
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .challenges import issue, verify_email, reset_password
from .models import AuthChallenge, User


class IdentityChallengeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="fixture-user", email="Fixture@Example.com", password="Z7!qaLp99VnD"
        )

    def test_normalized_email_unique(self):
        self.assertEqual(self.user.email_normalized, "fixture@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username="other", email="fixture@EXAMPLE.COM")

    def test_verification_single_use_no_implicit_activation(self):
        raw = issue(self.user.pk, AuthChallenge.Purpose.VERIFY)
        challenge = AuthChallenge.objects.get()
        self.assertEqual(challenge.digest, token_digest(raw))
        self.assertNotEqual(challenge.digest, raw)
        self.assertEqual(verify_email(raw), self.user.pk)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_is_verified)
        self.assertFalse(self.user.can_use_account)
        with self.assertRaises(ValidationError):
            verify_email(raw)

    def test_reissue_revokes_old_token_and_expiry(self):
        old = issue(self.user.pk, AuthChallenge.Purpose.VERIFY)
        new = issue(self.user.pk, AuthChallenge.Purpose.VERIFY)
        with self.assertRaises(ValidationError):
            verify_email(old)
        AuthChallenge.objects.filter(digest=token_digest(new)).update(expires_at=timezone.now() - timedelta(seconds=1))
        with self.assertRaises(ValidationError):
            verify_email(new)

    def test_token_not_valid_after_email_change(self):
        raw = issue(self.user.pk, AuthChallenge.Purpose.VERIFY)
        self.user.email = "changed@example.com"
        self.user.save(update_fields=["email"])
        with self.assertRaises(ValidationError):
            verify_email(raw)

    def test_reset_changes_password_epoch_not_state(self):
        verify_email(issue(self.user.pk, AuthChallenge.Purpose.VERIFY))
        self.user.refresh_from_db()
        self.user.account_state = User.State.ACTIVE
        self.user.save(update_fields=["account_state"])
        raw = issue(self.user.pk, AuthChallenge.Purpose.RESET)
        with self.assertRaises(ValidationError):
            reset_password(raw, "short")
        reset_password(raw, "J2v$k9xQm8Lz")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("J2v$k9xQm8Lz"))
        self.assertEqual(self.user.session_epoch, 1)
        self.assertTrue(self.user.can_use_account)
        with self.assertRaises(ValidationError):
            reset_password(raw, "J2v$k9xQm8Lz")

    def test_pending_or_disabled_cannot_reset(self):
        with self.assertRaises(ValidationError):
            issue(self.user.pk, AuthChallenge.Purpose.RESET)
        self.user.account_state = User.State.DISABLED
        self.user.save(update_fields=["account_state"])
        with self.assertRaises(ValidationError):
            issue(self.user.pk, AuthChallenge.Purpose.VERIFY)
