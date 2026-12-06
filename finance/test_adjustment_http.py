"""HTTP regression for finance balance adjustment under a real non-bypass RLS role."""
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
from .models import Fund, FinCategory, FinEntry, FundPeriod, FundAdjustment


class FinanceAdjustmentHTTPTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_fin_adjust_" + uuid.uuid4().hex)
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

    def test_adjustment_signed_amount_and_scope(self):
        from datetime import date
        from tenancy.models import AuditEvent
        owner=self.pending("adjust-ui-owner")
        other=self.pending("adjust-ui-other")
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Adjust UI fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid=activate_registration(begin_registration(other.pk,"Other adjust fixture","Fixture").request_id,other.pk).tenant_id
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
                category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Adjustment income")
                FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                    code="ADJUST-FIXTURE",event_date=date(2026,1,10),amount=25,method="cash",
                    content="Private adjustment fixture",creator=owner)
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Adjustment UI grant",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.opening_adjust",field_group="")
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            client=Client(enforce_csrf_checks=True,HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"]=raw
            listing=reverse("finance_adjustment_funds")
            url=reverse("finance_adjustment_change",args=[fund.pk])
            self.assertContains(client.get(listing,secure=True),fund.name)
            self.assertNotContains(client.get(listing,secure=True),build.name)
            self.assertEqual(client.get(reverse("finance_adjustment_change",args=[foreign]),secure=True).status_code,403)
            self.assertEqual(client.get(reverse("finance_adjustment_change",args=[build.pk]),secure=True).status_code,403)
            self.assertContains(client.get(url,secure=True),"Điều chỉnh số dư")
            fields={"request_id":str(uuid.uuid4()),"event_date":"2026-01-15","amount":"-20","reason":"Adjustment fixture"}
            self.assertEqual(client.post(url,fields,secure=True).status_code,403)
            fields["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            for invalid in (dict(fields,amount="0"),dict(fields,amount="-126"),dict(fields,reason="")):
                self.assertEqual(client.post(url,invalid,secure=True).status_code,400)
            preview=client.post(url,fields,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            self.assertEqual(preview.context["preview"]["before_balance"],125)
            self.assertEqual(preview.context["preview"]["after_balance"],105)
            self.assertNotContains(preview,"Private adjustment fixture")
            token=preview.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(FundAdjustment.objects.exists())
            self.assertEqual(client.post(url,dict(fields,amount="-21",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                self.assertEqual(FundAdjustment.objects.get(fund=fund).amount,-20)
                self.assertEqual(Fund.objects.get(pk=fund.pk).opening_amount,100)
                self.assertEqual(FinEntry.objects.get(fund=fund).amount,25)
                self.assertEqual(AuditEvent.objects.filter(action="finance.opening_adjustment").count(),1)
                FundPeriod.objects.create(tenant_id=tid,fund=fund,month=date(2026,2,1),locked=True)
            self.assertEqual(client.post(url,dict(fields,request_id=str(uuid.uuid4()),amount="10"),secure=True).status_code,400)
            with tenant_transaction(tid):
                self.assertEqual(FundAdjustment.objects.filter(fund=fund).count(),1)
                self.assertEqual(FinEntry.objects.filter(fund=fund).count(),1)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(listing,secure=True).status_code,403)
            self.assertEqual(client.post(url,fields,secure=True).status_code,403)
