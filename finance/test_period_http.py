"""HTTP regression for finance period reconciliation under a real non-bypass RLS role."""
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
from .models import Fund, FinCategory, FinEntry, FundPeriod


class FinancePeriodHTTPTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_fin_period_" + uuid.uuid4().hex)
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

    def test_period_lock_and_reopen_are_explicit_scoped_and_versioned(self):
        from datetime import date
        from tenancy.models import AuditEvent
        owner=self.pending("period-ui-owner")
        other=self.pending("period-ui-other")
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Period UI fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid=activate_registration(begin_registration(other.pk,"Other period fixture","Fixture").request_id,other.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other_tid):
                foreign=Fund.objects.get(kind="self_support").pk
            with tenant_transaction(tid):
                fund=Fund.objects.get(kind="self_support")
                build=Fund.objects.get(kind="construction")
                fund.start_date=date(2026,1,1)
                fund.opening_amount=100
                fund.save(update_fields=["start_date","opening_amount"])
                category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Period income")
                FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                    code="PERIOD-FIXTURE",event_date=date(2026,1,10),amount=25,method="cash",
                    content="Private period fixture",creator=owner)
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Period UI grant",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.lock",field_group="")
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            client=Client(enforce_csrf_checks=True,HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"]=raw
            url=reverse("finance_period_funds")
            lock=reverse("finance_period_change",args=[fund.pk,"lock"])
            reopen=reverse("finance_period_change",args=[fund.pk,"reopen"])
            self.assertContains(client.get(url,secure=True),fund.name)
            self.assertNotContains(client.get(url,secure=True),build.name)
            self.assertEqual(client.get(reverse("finance_period_change",args=[foreign,"lock"]),secure=True).status_code,403)
            self.assertEqual(client.get(reverse("finance_period_change",args=[build.pk,"lock"]),secure=True).status_code,403)
            self.assertEqual(client.get(reopen,secure=True).status_code,403)
            self.assertContains(client.get(lock,secure=True),"Khóa sổ tháng")
            fields={"month":"2026-01","reason":""}
            self.assertEqual(client.post(lock,fields,secure=True).status_code,403)
            fields["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            preview=client.post(lock,fields,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            self.assertContains(preview,"125")
            self.assertNotContains(preview,"Private period fixture")
            token=preview.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(FundPeriod.objects.exists())
            self.assertEqual(client.post(lock,dict(fields,month="2026-02",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(lock,dict(fields,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                period=FundPeriod.objects.get(fund=fund,month=date(2026,1,1))
                self.assertTrue(period.locked)
                self.assertEqual(period.version,1)
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.reopen",field_group="")
            self.assertEqual(client.post(lock,fields,secure=True).status_code,400)
            self.assertEqual(client.post(reopen,fields,secure=True).status_code,400)
            fields["reason"]="Reconciliation fixture"
            preview=client.post(reopen,fields,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(reopen,dict(fields,reason="Changed fixture",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(reopen,dict(fields,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                period.refresh_from_db()
                self.assertFalse(period.locked)
                self.assertEqual(period.version,2)
                events=AuditEvent.objects.filter(action__in=["finance.period_lock","finance.period_reopen"],object_id=str(period.pk)).order_by("pk")
                self.assertEqual(list(events.values_list("action",flat=True)),["finance.period_lock","finance.period_reopen"])
                self.assertEqual(events.last().reason,"Reconciliation fixture")
                self.assertEqual(FinEntry.objects.get(fund=fund).amount,25)
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url,secure=True).status_code,403)
            self.assertEqual(client.post(lock,fields,secure=True).status_code,403)
