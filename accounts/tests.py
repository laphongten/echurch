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

from cryptography.fernet import Fernet
from django.test import override_settings
import pyotp

from .models import AuthSession, RateBucket, RecoveryCode, TotpDevice
from .sessions import login_password, locked_session, logout_all
from .totp import begin_enrollment, confirm_enrollment, verify_second_factor


class SessionAndTotpTests(TestCase):
    def setUp(self):
        self.password = "Pm9!vJx3a7Ks"
        self.user = User.objects.create_user(
            username="fixture-session", email="session@example.com", password=self.password,
            account_state=User.State.ACTIVE, verified_email="session@example.com", verified_at=timezone.now(),
        )

    def login(self):
        return login_password(self.user.email, self.password, "fixture-source")

    def test_login_limit_and_generic_failure(self):
        for _ in range(5):
            self.assertIsNone(login_password(self.user.email, "wrong", "fixture-source"))
        self.assertIsNone(self.login())
        self.assertFalse(AuthSession.objects.exists())
        self.assertTrue(RateBucket.objects.exists())

    def test_session_epoch_logout_all(self):
        a, b = self.login(), self.login()
        self.assertTrue(a and b)
        self.assertTrue(logout_all(a))
        with transaction.atomic():
            self.assertIsNone(locked_session(a, admin=False))
            self.assertIsNone(locked_session(b, admin=False))

    def test_admin_idle_and_absolute(self):
        raw = self.login()
        AuthSession.objects.filter(digest=token_digest(raw)).update(
            last_seen=timezone.now() - timedelta(minutes=31)
        )
        with transaction.atomic():
            self.assertIsNone(locked_session(raw, admin=True))
            self.assertIsNotNone(locked_session(raw, admin=False))
        AuthSession.objects.filter(digest=token_digest(raw)).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        with transaction.atomic():
            self.assertIsNone(locked_session(raw, admin=False))

    def test_session_idle_and_absolute_exact_boundaries(self):
        from .sessions import valid_session
        raw = self.login()
        session = AuthSession.objects.get(digest=token_digest(raw))
        now = timezone.now()
        for admin, idle, absolute in (
            (True, timedelta(minutes=30), timedelta(hours=12)),
            (False, timedelta(hours=2), timedelta(hours=24)),
        ):
            with self.subTest(admin=admin):
                session.created_at = now - absolute + timedelta(microseconds=1)
                session.last_seen = now - idle + timedelta(microseconds=1)
                self.assertTrue(valid_session(session, self.user, admin=admin, now=now))
                session.last_seen = now - idle
                self.assertFalse(valid_session(session, self.user, admin=admin, now=now))
                session.last_seen = now
                session.created_at = now - absolute
                self.assertFalse(valid_session(session, self.user, admin=admin, now=now))
                session.created_at = now - absolute + timedelta(microseconds=1)
                self.assertTrue(valid_session(session, self.user, admin=admin, now=now))

    def test_totp_encryption_replay_and_recovery(self):
        with override_settings(ECHURCH_TOTP_KEY=Fernet.generate_key().decode()):
            raw = self.login()
            secret = begin_enrollment(raw)
            self.assertTrue(secret)
            self.assertNotIn(secret, TotpDevice.objects.get().encrypted_secret)
            code = pyotp.TOTP(secret).now()
            factor = confirm_enrollment(raw, code)
            recovery = factor.recovery_codes
            self.assertEqual(len(recovery), 10)
            self.assertNotEqual(raw, factor.session_token)
            with transaction.atomic():
                self.assertIsNone(locked_session(raw, admin=True))
                self.assertIsNotNone(locked_session(factor.session_token, admin=True))
            self.assertEqual(RecoveryCode.objects.count(), 10)
            self.assertFalse(RecoveryCode.objects.filter(digest__in=recovery).exists())
            self.assertIsNone(begin_enrollment(factor.session_token))
            next_session = self.login()
            self.assertIsNone(verify_second_factor(next_session, code))
            verified = verify_second_factor(next_session, recovery[0])
            self.assertTrue(verified)
            self.assertNotEqual(verified.session_token, next_session)
            third = self.login()
            self.assertIsNone(verify_second_factor(third, recovery[0]))

    def test_otp_rate_limit(self):
        with override_settings(ECHURCH_TOTP_KEY=Fernet.generate_key().decode()):
            raw = self.login()
            secret = begin_enrollment(raw)
            for _ in range(5):
                self.assertIsNone(confirm_enrollment(raw, "invalid"))
            self.assertIsNone(confirm_enrollment(raw, pyotp.TOTP(secret).now()))


class PrivateDiagnosticTests(SimpleTestCase):
    def test_diagnostics_redact_credentials_and_request_values(self):
        import inspect
        from django.test import RequestFactory
        from django.views.debug import get_default_exception_reporter_filter

        fixture_password = "fixture-secret-value"
        request = RequestFactory().post("/auth/login/", {
            "password": fixture_password, "unanticipated_field": fixture_password,
        }, HTTP_AUTHORIZATION=fixture_password, HTTP_X_CUSTOM_HEADER=fixture_password)
        request.COOKIES["echurch_auth"] = fixture_password
        diagnostic = get_default_exception_reporter_filter()
        outputs = [
            diagnostic.get_cleansed_cookies(request),
            diagnostic.get_post_parameters(request),
            diagnostic.get_safe_request_meta(request),
            diagnostic.get_traceback_frame_variables(request, inspect.currentframe()),
        ]
        for output in outputs:
            self.assertNotIn(fixture_password, repr(output))
        self.assertEqual(outputs[0]["echurch_auth"], diagnostic.cleansed_substitute)
        self.assertEqual(outputs[1]["unanticipated_field"], diagnostic.cleansed_substitute)
        self.assertIn(("fixture_password", diagnostic.cleansed_substitute), outputs[3])


class RequestLimitBoundaryTests(TestCase):
    def test_reset_and_invite_account_source_limits(self):
        from unittest.mock import patch
        from .limits import request_limit

        now = timezone.now()
        for kind in ("reset", "invite"):
            with self.subTest(kind=kind), patch("django.utils.timezone.now", return_value=now):
                calls = []
                def operation():
                    calls.append(1)
                    return "fixture"
                for _ in range(3):
                    self.assertEqual(request_limit(kind, "recipient", "source-a", operation), "fixture")
                self.assertIsNone(request_limit(kind, "recipient", "source-b", operation))
                for n in range(17):
                    self.assertEqual(request_limit(kind, f"recipient-{n}", "source-a", operation), "fixture")
                self.assertIsNone(request_limit(kind, "new-recipient", "source-a", operation))
                self.assertEqual(len(calls), 20)
            with patch("django.utils.timezone.now", return_value=now + timedelta(hours=1)):
                self.assertEqual(request_limit(kind, "recipient", "source-a", lambda: "fixture"), "fixture")


    def test_reporter_suppresses_query_files_and_exception_value(self):
        from django.test import RequestFactory
        from django.views.debug import get_exception_reporter_class
        import sys

        marker = "fixture-private-diagnostic"
        request = RequestFactory().get("/auth/login/", {"unexpected": marker})
        try:
            raise ValueError(marker)
        except ValueError:
            reporter = get_exception_reporter_class(request)(request, *sys.exc_info())
            data = reporter.get_traceback_data()
        self.assertNotIn(marker, data["exception_value"])
        self.assertEqual(data["request_GET_items"], [])
        self.assertEqual(data["request_FILES_items"], [])
        self.assertIsNone(data["request"])


class LegalNoticePreviewTests(SimpleTestCase):
    def test_notice_pages_are_public_read_only_and_clearly_draft(self):
        from django.urls import reverse

        with self.settings(ECHURCH_LEGAL_PUBLISHED=False):
            for route in ("privacy_policy", "terms_of_use"):
                with self.subTest(route=route):
                    url = reverse(route)
                    response = self.client.get(url, secure=True)
                    self.assertContains(response, "Bản dự thảo")
                    self.assertContains(response, "info@echurch.space")
                    self.assertEqual(self.client.post(url, secure=True).status_code, 405)

    def test_registration_and_login_link_to_both_notices(self):
        from django.urls import reverse

        for route in ("register", "login"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route), secure=True)
                for notice in ("privacy_policy", "terms_of_use"):
                    self.assertContains(response, 'href="' + reverse(notice) + '"')

    def test_publication_requires_explicit_flag_and_complete_fields(self):
        from django.urls import reverse

        notice = {"operator": "Fixture operator", "contact": "Fixture contact",
                  "mail_provider": "Fixture mail provider", "effective_date": "2026-01-01"}
        for fields, enabled, ready in (
                (notice, False, False),
                ({**notice, "contact": ""}, True, False),
                ({**notice, "effective_date": "9999-12-31"}, True, False),
                ({**notice, "effective_date": "invalid"}, True, False),
                (notice, True, True)):
            with self.settings(ECHURCH_LEGAL_NOTICE=fields, ECHURCH_LEGAL_PUBLISHED=enabled):
                for route in ("privacy_policy", "terms_of_use"):
                    with self.subTest(route=route, enabled=enabled, ready=ready):
                        response = self.client.get(reverse(route), secure=True)
                        if ready:
                            self.assertNotContains(response, "Bản dự thảo")
                            self.assertContains(response, "Fixture operator")
                            self.assertContains(response, "Fixture contact")
                        else:
                            self.assertContains(response, "Bản dự thảo")
                            self.assertNotContains(response, "Fixture operator")
