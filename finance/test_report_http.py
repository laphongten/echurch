"""HTTP regression for finance reporting under a real non-bypass RLS role."""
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


class FinanceReportHTTPTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_fin_report_" + uuid.uuid4().hex)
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

    def test_report_scope_and_private_post_export(self):
        from datetime import date
        from io import BytesIO
        from zipfile import ZipFile
        owner = self.pending("report-ui-owner")
        other = self.pending("report-ui-other")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Report UI fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid = activate_registration(begin_registration(other.pk,"Other report UI fixture","Fixture").request_id,other.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw,digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other_tid):
                foreign = Fund.objects.get(kind="self_support").pk
            with tenant_transaction(tid):
                fund = Fund.objects.get(kind="self_support")
                build = Fund.objects.get(kind="construction")
                fund.start_date = date(2026,1,1)
                fund.opening_amount = 100
                fund.save(update_fields=["start_date","opening_amount"])
                category = FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Fixture income")
                FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                    code="UI-FIXTURE",event_date=date(2026,1,10),amount=25,method="cash",
                    content="<script>Private fixture</script>",creator=owner)
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid,name="Report UI grant",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.monitor",field_group="")
                grant = AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            client = Client(enforce_csrf_checks=True,HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            overview = reverse("finance_overview")
            url = reverse("finance_fund_report",args=[fund.pk])
            export = reverse("finance_fund_export",args=[fund.pk])
            self.assertContains(client.get(overview, secure=True),"Hội Thánh — phạm vi một phần")
            self.assertNotContains(client.get(overview, secure=True),build.name)
            self.assertEqual(client.get(reverse("finance_fund_report",args=[foreign]), secure=True).status_code,403)
            self.assertEqual(client.get(reverse("finance_fund_report",args=[build.pk]), secure=True).status_code,403)
            self.assertEqual(client.get(url, secure=True).status_code,200)
            data={"start":"2026-01-01","end":"2026-01-31","mode":"summary"}
            self.assertEqual(client.post(url,data, secure=True).status_code,403)
            data["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            report=client.post(url,data, secure=True)
            self.assertContains(report,"125")
            self.assertNotContains(report,"Private fixture")
            self.assertEqual(client.post(export,dict(data,format="xlsx"), secure=True).status_code,403)
            self.assertEqual(client.post(url,dict(data,mode="entries"), secure=True).status_code,400)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="")
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="report.export",field_group="")
            detail=client.post(url,dict(data,mode="entries"), secure=True)
            self.assertContains(detail,"UI-FIXTURE")
            self.assertNotContains(detail,"Private fixture")
            self.assertEqual(client.post(url,dict(data,mode="entries",keyword="Private"), secure=True).status_code,403)
            xlsx=client.post(export,dict(data,format="xlsx"), secure=True)
            self.assertEqual(xlsx.status_code,200)
            self.assertIn("no-store",xlsx["Cache-Control"])
            with ZipFile(BytesIO(xlsx.content)) as archive:
                self.assertIn(b"125",archive.read("xl/worksheets/sheet1.xml"))
            self.assertEqual(client.get(export, secure=True).status_code,405)
            printed=client.post(export,dict(data,format="print"), secure=True)
            self.assertContains(printed,"125")
            self.assertIn("default-src 'none'",printed["Content-Security-Policy"])
            self.assertNotContains(printed,"Private fixture")
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="donor")
            detail=client.post(url,dict(data,mode="entries",keyword="Private"), secure=True)
            self.assertContains(detail,"&lt;script&gt;Private fixture&lt;/script&gt;")
            self.assertEqual(client.post(export,dict(data,mode="entries",keyword="Private",format="xlsx"), secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertFalse(FundPeriod.objects.exists())
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url, secure=True).status_code,403)
            self.assertEqual(client.post(export,dict(data,format="xlsx"), secure=True).status_code,403)
