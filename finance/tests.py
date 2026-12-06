"""HTTP regression for finance settings under a real non-bypass RLS role."""
from contextlib import contextmanager
import uuid

from django.db import connection
from django.test import Client, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User, AuthSession, TotpDevice
from accounts.security import new_token
from tenancy.context import TENANT_TABLES, tenant_transaction
from tenancy.models import AccessGrant, GroupPermission, PermissionGroup, TenantAccount
from tenancy.registration import activate_registration, begin_registration
from .models import Fund, FinCategory


class FinanceSettingsHTTPTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_fin_setup_" + uuid.uuid4().hex)
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE ROLE {self.role} NOLOGIN NOSUPERUSER NOBYPASSRLS")
        self.addCleanup(self.drop_role)
        with connection.cursor() as cursor:
            cursor.execute(f"GRANT USAGE ON SCHEMA public TO {self.role}")
            tables = set(TENANT_TABLES) | {"accounts_user", "accounts_authsession", "accounts_totpdevice",
                "accounts_platformgrant", "accounts_securityevent", "tenancy_registration",
                "tenancy_invitationroute", "accounts_authchallenge", "accounts_ratebucket",
                "accounts_recoverycode"}
            cursor.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON " +
                           ", ".join(sorted(tables)) + f" TO {self.role}")
            cursor.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {self.role}")

    def drop_role(self):
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
            cursor.execute(f"DROP OWNED BY {self.role}")
            cursor.execute(f"DROP ROLE {self.role}")

    @contextmanager
    def runtime(self):
        with connection.cursor() as cursor:
            cursor.execute(f"SET ROLE {self.role}")
        try:
            yield
        finally:
            with connection.cursor() as cursor:
                cursor.execute("RESET ROLE")

    def pending(self, name):
        email = name + "@example.com"
        return User.objects.create_user(username=name, email=email, is_active=False,
            verified_email=email, verified_at=timezone.now())

    def test_settings_scope_csrf_and_signed_preview(self):
        owner = self.pending("finance-ui-owner")
        other = self.pending("finance-ui-other")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Finance UI fixture", "Fixture").request_id, owner.pk).tenant_id
            other_tid = activate_registration(begin_registration(other.pk, "Other UI fixture", "Fixture").request_id, other.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(other_tid):
                foreign = Fund.objects.get(kind="self_support").pk
            with tenant_transaction(tid):
                main = Fund.objects.get(kind="self_support")
                build = Fund.objects.get(kind="construction")
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid, name="Finance UI grant", scope_types=["fund"])
                for action in ("finance.view", "finance.opening_adjust", "finance.category"):
                    GroupPermission.objects.create(tenant_id=tid, group=group, action_code=action, field_group="")
                grant = AccessGrant.objects.create(tenant_id=tid, member=member, group=group, issuer=owner,
                    starts_at=now, scope_type="fund", scope_fund=main)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            url = reverse("finance_settings")
            page = client.get(url, secure=True)
            self.assertContains(page, "Thiết lập Tài Chính")
            self.assertContains(page, main.name)
            self.assertNotContains(page, build.name)
            self.assertNotContains(page, "Tạo quỹ phát sinh")
            opening = reverse("finance_setup_change", args=[main.pk, "opening"])
            self.assertEqual(client.get(reverse("finance_setup_change", args=[foreign,"opening"]), secure=True).status_code, 403)
            self.assertEqual(client.get(reverse("finance_setup_change", args=[build.pk,"opening"]), secure=True).status_code, 403)
            self.assertEqual(client.get(reverse("finance_season_create"), secure=True).status_code, 403)
            form = client.get(opening, secure=True)
            self.assertEqual(form.status_code, 200)
            data = {"start_date":"2026-01-10", "opening_amount":"125", "opening_note":"Fixture"}
            self.assertEqual(client.post(opening, data, secure=True).status_code, 403)
            data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
            preview = client.post(opening, data, secure=True)
            self.assertContains(preview, "Xác nhận thay đổi")
            token = preview.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertIsNone(Fund.objects.get(pk=main.pk).start_date)
            self.assertEqual(client.post(opening, dict(data, opening_amount="999", preview=token), secure=True).status_code, 400)
            self.assertEqual(client.post(opening, dict(data, preview=token), secure=True).status_code, 302)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=main.pk).opening_amount,125)
            category = reverse("finance_setup_change", args=[main.pk, "category_create"])
            values = {"name":"Thu fixture", "kind":"income", "position":"1",
                      "csrfmiddlewaretoken":client.cookies["csrftoken"].value}
            preview = client.post(category, values, secure=True)
            self.assertEqual(preview.status_code, 200)
            token = preview.context["preview"]["token"]
            self.assertEqual(client.post(category,dict(values,preview=token), secure=True).status_code,302)
            with tenant_transaction(tid):
                self.assertEqual(FinCategory.objects.get(fund=main).name,"Thu fixture")
                grant.revoked_at = timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url, secure=True).status_code,403)
            self.assertEqual(client.post(category,dict(values,preview=token), secure=True).status_code,403)
