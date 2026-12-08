"""HTTP regression for finance transfer and settlement under a real non-bypass RLS role."""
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
from .models import Fund, FinCategory, FinEntry, FundPeriod, FundTransfer, FundVersion


class FinanceTransferHTTPTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_fin_transfer_" + uuid.uuid4().hex)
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

    def test_transfer_and_settlement_preserve_two_funds(self):
        from datetime import date
        from .transfers import balance_at
        owner=self.pending("transfer-ui-owner")
        other=self.pending("transfer-ui-other")
        day=date(2026,1,15)
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Transfer UI fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid=activate_registration(begin_registration(other.pk,"Other transfer fixture","Fixture").request_id,other.pk).tenant_id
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
                for row,amount in ((fund,100),(build,50)):
                    row.start_date=date(2026,1,1)
                    row.opening_amount=amount
                    row.save(update_fields=["start_date","opening_amount"])
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Season UI fixture",
                    start_date=date(2026,1,1),opening_amount=20)
                zero=Fund.objects.create(tenant_id=tid,kind="season",name="Zero UI fixture",
                    start_date=date(2026,1,1))
                deficit=Fund.objects.create(tenant_id=tid,kind="season",name="Deficit UI fixture",start_date=date(2026,1,1))
                category=FinCategory.objects.create(tenant_id=tid,fund=deficit,kind="expense",name="Deficit expense")
                FinEntry.objects.create(tenant_id=tid,fund=deficit,category=category,kind="expense",
                    code="DEFICIT-UI",event_date=day,amount=90,method="cash",content="Fixture expense",creator=owner)
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Transfer UI grant",scope_types=["fund"])
                for action in ("finance.transfer","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                def grant_for(row):
                    return AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=row)
                grant_for(fund)
                grant_for(season)
                grant_for(zero)
                grant_for(deficit)
            client=Client(enforce_csrf_checks=True,HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"]=raw
            listing=reverse("finance_transfer_funds")
            url=reverse("finance_transfer_change",args=[fund.pk,"transfer"])
            self.assertContains(client.get(listing,secure=True),fund.name)
            self.assertNotContains(client.get(url,secure=True),build.name)
            self.assertEqual(client.get(reverse("finance_transfer_change",args=[foreign,"transfer"]),secure=True).status_code,403)
            fields={"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),"amount":"30",
                    "reason":"Transfer fixture","target_id":str(build.pk)}
            self.assertEqual(client.post(url,fields,secure=True).status_code,403)
            fields["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            self.assertEqual(client.post(url,fields,secure=True).status_code,400)
            with tenant_transaction(tid):
                self.assertFalse(FundTransfer.objects.exists())
                grant=grant_for(build)
                FundPeriod.objects.create(tenant_id=tid,fund=build,month=date(2026,1,1),locked=True)
            self.assertEqual(client.post(url,fields,secure=True).status_code,400)
            with tenant_transaction(tid):
                FundPeriod.objects.filter(fund=build).update(locked=False)
            self.assertEqual(client.post(url,dict(fields,amount="101"),secure=True).status_code,400)
            preview=client.post(url,fields,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(url,dict(fields,amount="31",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                self.assertEqual((balance_at(fund,day),balance_at(build,day)),(70,80))
                self.assertEqual(FundTransfer.objects.count(),1)
                self.assertEqual(FinEntry.objects.count(),1)
            settle=reverse("finance_transfer_change",args=[season.pk,"settle"])
            data={"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),"reason":"Settlement fixture",
                  "fixed_id":str(build.pk),"csrfmiddlewaretoken":fields["csrfmiddlewaretoken"]}
            self.assertEqual(client.post(settle,dict(data,fixed_id=""),secure=True).status_code,400)
            preview=client.post(settle,data,secure=True)
            self.assertContains(preview,"Tồn sau quyết toán: 0")
            self.assertEqual(preview.context["preview"]["amount"],20)
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(settle,dict(data,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                season.refresh_from_db()
                self.assertEqual(season.state,"closed")
                self.assertEqual(balance_at(season,day),0)
                self.assertEqual(balance_at(build,day),100)
                self.assertEqual(FundVersion.objects.filter(fund=season,action="settle").count(),1)
            zero_url=reverse("finance_transfer_change",args=[zero.pk,"settle"])
            zero_data=dict(data,request_id=str(uuid.uuid4()),fixed_id="")
            preview=client.post(zero_url,zero_data,secure=True)
            self.assertContains(preview,"Không phát sinh chuyển quỹ")
            self.assertEqual(client.post(zero_url,dict(zero_data,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            with tenant_transaction(tid):
                zero.refresh_from_db()
                self.assertEqual(zero.state,"closed")
                self.assertEqual(FundTransfer.objects.count(),2)
            deficit_url=reverse("finance_transfer_change",args=[deficit.pk,"settle"])
            deficit_data=dict(data,request_id=str(uuid.uuid4()),fixed_id=str(fund.pk))
            self.assertEqual(client.post(deficit_url,deficit_data,secure=True).status_code,400)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=deficit.pk).state,"active")
                self.assertEqual(FundTransfer.objects.count(),2)
            deficit_data["fixed_id"]=str(build.pk)
            preview=client.post(deficit_url,deficit_data,secure=True)
            self.assertContains(preview,"Tồn sau quyết toán: 0")
            self.assertEqual(preview.context["preview"]["amount"],90)
            self.assertEqual(preview.context["preview"]["source_id"],build.pk)
            self.assertEqual(client.post(deficit_url,dict(deficit_data,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            with tenant_transaction(tid):
                deficit.refresh_from_db()
                self.assertEqual(deficit.state,"closed")
                self.assertEqual(balance_at(deficit,day),0)
                self.assertEqual(balance_at(build,day),10)
                self.assertEqual(FundTransfer.objects.count(),3)
                for action in ("finance.edit","finance.cancel"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                movement=FundTransfer.objects.get(source=fund,target=build)
                closed_movement=FundTransfer.objects.get(source=season,target=build)
                version=FundVersion.objects.get(fund=season,action="settle")
            edit=reverse("finance_transfer_correct",args=[fund.pk,movement.pk,"edit"])
            cancel=reverse("finance_transfer_correct",args=[fund.pk,movement.pk,"cancel"])
            closed_edit=reverse("finance_transfer_correct",args=[season.pk,closed_movement.pk,"edit"])
            reprocess=reverse("finance_season_reprocess",args=[season.pk])
            self.assertEqual(client.get(closed_edit,secure=True).status_code,403)
            self.assertEqual(client.get(reverse("finance_transfer_correct",args=[build.pk,movement.pk,"edit"]),secure=True).status_code,403)
            self.assertContains(client.get(edit,secure=True),"Sửa chuyển quỹ")
            change={"expected_version":"1","event_date":day.isoformat(),"amount":"35",
                    "reason":"Correction fixture","csrfmiddlewaretoken":fields["csrfmiddlewaretoken"]}
            with tenant_transaction(tid):
                FundPeriod.objects.filter(fund=build).update(locked=True)
            self.assertEqual(client.post(edit,change,secure=True).status_code,400)
            with tenant_transaction(tid):
                FundPeriod.objects.filter(fund=build).update(locked=False)
            preview=client.post(edit,change,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(edit,dict(change,amount="36",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(edit,dict(change,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                movement.refresh_from_db()
                self.assertEqual((movement.amount,movement.version),(35,2))
                self.assertEqual((balance_at(fund,day),balance_at(build,day)),(65,15))
            cancel_data={"expected_version":"2","reason":"Cancel fixture","csrfmiddlewaretoken":fields["csrfmiddlewaretoken"]}
            # Cancelling this transfer now would make the receiving fixed fund negative.
            self.assertEqual(client.post(cancel,cancel_data,secure=True).status_code,400)
            reopen_data={"expected_sequence":str(version.sequence),"reason":"Reprocess fixture","csrfmiddlewaretoken":fields["csrfmiddlewaretoken"]}
            preview=client.post(reprocess,reopen_data,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(reprocess,dict(reopen_data,reason="Changed fixture",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(reprocess,dict(reopen_data,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                season.refresh_from_db()
                self.assertEqual(season.state,"active")
                self.assertEqual(balance_at(season,day),0)
                self.assertEqual(FundTransfer.objects.count(),3)
                self.assertEqual(FundVersion.objects.filter(fund=season,action="reprocess").count(),1)
            self.assertContains(client.get(closed_edit,secure=True),"Sửa chuyển quỹ")
            settle_again=dict(data,request_id=str(uuid.uuid4()),fixed_id="")
            preview=client.post(settle,settle_again,secure=True)
            self.assertContains(preview,"Không phát sinh chuyển quỹ")
            self.assertEqual(client.post(settle,dict(settle_again,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            with tenant_transaction(tid):
                season.refresh_from_db()
                self.assertEqual(season.state,"closed")
                self.assertEqual(FundTransfer.objects.count(),3)
            small=dict(fields,request_id=str(uuid.uuid4()),amount="5")
            preview=client.post(url,small,secure=True)
            self.assertContains(preview,"Đối chiếu trước xác nhận")
            self.assertEqual(client.post(url,dict(small,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            with tenant_transaction(tid):
                extra=FundTransfer.objects.get(request_id=small["request_id"])
            extra_cancel=reverse("finance_transfer_correct",args=[fund.pk,extra.pk,"cancel"])
            payload=dict(cancel_data,expected_version="1")
            preview=client.post(extra_cancel,payload,secure=True)
            self.assertContains(preview,"Đã hủy")
            self.assertEqual(client.post(extra_cancel,dict(payload,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            with tenant_transaction(tid):
                extra.refresh_from_db()
                self.assertEqual((extra.status,extra.version),("cancelled",2))
                self.assertEqual((balance_at(fund,day),balance_at(build,day)),(65,15))
                self.assertEqual(FundTransfer.objects.count(),4)
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(edit,secure=True).status_code,403)
            self.assertEqual(client.post(url,dict(fields,request_id=str(uuid.uuid4())),secure=True).status_code,400)


    def test_unit_settlement_http_preserves_unit_and_lock(self):
        from datetime import date
        from tenancy.models import OrganizationUnit
        from .periods import preview_period, confirm_period
        owner = self.pending("unit-settlement-ui-owner")
        day = date(2026, 1, 15)
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Unit settlement fixture", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                unit = OrganizationUnit.objects.create(tenant_id=tid, kind="cp", name="Unit settlement fixture")
                fund = Fund.objects.create(tenant_id=tid, kind="unit", unit=unit, name="Unit settlement fund", start_date=day)
                other = Fund.objects.get(kind="self_support")
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid, name="Unit settlement rights", scope_types=["fund"])
                for action in ("finance.settle", "finance.lock", "finance.reopen", "finance.cancel", "finance.detail"):
                    GroupPermission.objects.create(tenant_id=tid, group=group, action_code=action, field_group="")
                AccessGrant.objects.create(tenant_id=tid, member=member, group=group, issuer=owner,
                    starts_at=now, scope_type="fund", scope_fund=fund)
                inc_cat = FinCategory.objects.create(tenant_id=tid, fund=fund, kind="income", name="Income")
                exp_cat = FinCategory.objects.create(tenant_id=tid, fund=fund, kind="expense", name="Expense")
                inc = FinEntry.objects.create(tenant_id=tid, fund=fund, category=inc_cat, kind="income",
                    code="UNIT-INC", event_date=day, amount=10, method="cash", content="Fixture", creator=owner)
                exp = FinEntry.objects.create(tenant_id=tid, fund=fund, category=exp_cat, kind="expense",
                    code="UNIT-EXP", event_date=day, amount=10, method="cash", content="Fixture", creator=owner)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            url = reverse("finance_unit_settlement", args=[fund.pk, "settle"])
            self.assertContains(client.get(url, secure=True), "Quyết toán quỹ đơn vị")
            self.assertContains(client.get(reverse("finance_transfer_funds"), secure=True), fund.name)
            self.assertEqual(client.get(reverse("finance_unit_settlement", args=[other.pk, "settle"]), secure=True).status_code, 403)
            fields = {"close_date": day.isoformat(), "reason": "Fixture settlement",
                      "csrfmiddlewaretoken": client.cookies["csrftoken"].value}
            self.assertEqual(client.post(url, fields, secure=True).status_code, 400)
            period_data = {"month": "2026-01-01"}
            confirm_period(raw, fund.pk, "lock", period_data, preview_period(raw, fund.pk, "lock", period_data)["token"])
            preview = client.post(url, fields, secure=True)
            self.assertContains(preview, "Số kỳ đã khóa: 1")
            token = preview.context["preview"]["token"]
            self.assertEqual(client.post(url, dict(fields, reason="Tampered", preview=token), secure=True).status_code, 400)
            self.assertEqual(client.post(url, dict(fields, preview=token), secure=True).status_code, 302)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=fund.pk).state, "closed")
                self.assertTrue(OrganizationUnit.objects.get(pk=unit.pk).active)
                sequence = FundVersion.objects.filter(fund=fund).latest("sequence").sequence
            reopen = reverse("finance_unit_period_change", args=[fund.pk, "reopen"])
            cancel_exp = reverse("finance_unit_entry_change", args=[fund.pk, exp.pk, "cancel"])
            self.assertEqual(client.get(reopen, secure=True).status_code, 403)
            self.assertEqual(client.get(cancel_exp, secure=True).status_code, 403)
            reprocess = reverse("finance_unit_settlement", args=[fund.pk, "reprocess"])
            data = {"expected_sequence": str(sequence), "reason": "Fixture correction",
                    "csrfmiddlewaretoken": fields["csrfmiddlewaretoken"]}
            preview = client.post(reprocess, data, secure=True)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(client.post(reprocess, dict(data, preview=preview.context["preview"]["token"]), secure=True).status_code, 302)
            resettle = reverse("finance_unit_settlement", args=[fund.pk, "resettle"])
            self.assertEqual(client.get(reverse("finance_period_change", args=[fund.pk, "reopen"]), secure=True).status_code, 403)
            self.assertEqual(client.get(reverse("finance_entry_change", args=[fund.pk, exp.pk, "cancel"]), secure=True).status_code, 403)
            change = {"expected_version": "1", "reason": "Fixture cancellation",
                      "csrfmiddlewaretoken": fields["csrfmiddlewaretoken"]}
            self.assertEqual(client.post(cancel_exp, change, secure=True).status_code, 400)
            period = {"month": "2026-01", "reason": "Fixture reopen",
                      "csrfmiddlewaretoken": fields["csrfmiddlewaretoken"]}
            self.assertEqual(client.post(reopen, dict(period, month="2026-02"), secure=True).status_code, 400)
            preview = client.post(reopen, period, secure=True)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(client.post(reopen, dict(period, preview=preview.context["preview"]["token"]), secure=True).status_code, 302)
            self.assertEqual(client.post(resettle, fields, secure=True).status_code, 400)
            for entry in (exp, inc):
                detail = reverse("finance_entry_detail", args=[fund.pk, entry.pk])
                url = reverse("finance_unit_entry_change", args=[fund.pk, entry.pk, "cancel"])
                self.assertContains(client.get(detail, secure=True), url)
                preview = client.post(url, change, secure=True)
                self.assertEqual(preview.status_code, 200)
                self.assertEqual(client.post(url, dict(change, preview=preview.context["preview"]["token"]), secure=True).status_code, 302)
            lock = reverse("finance_unit_period_change", args=[fund.pk, "lock"])
            preview = client.post(lock, period, secure=True)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(client.post(lock, dict(period, preview=preview.context["preview"]["token"]), secure=True).status_code, 302)
            preview = client.post(resettle, fields, secure=True)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(client.post(resettle, dict(fields, preview=preview.context["preview"]["token"]), secure=True).status_code, 302)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=fund.pk).state, "closed")
                self.assertTrue(OrganizationUnit.objects.get(pk=unit.pk).active)
                self.assertTrue(FundPeriod.objects.get(fund=fund).locked)
                self.assertFalse(FundTransfer.objects.exists())
                self.assertEqual(FinEntry.objects.filter(fund=fund, status="cancelled").count(), 2)
                self.assertEqual(FundVersion.objects.filter(fund=fund, action="unit_settle").count(), 2)
                GroupPermission.objects.filter(group=group, action_code="finance.settle").delete()
            self.assertEqual(client.get(reprocess, secure=True).status_code, 403)


    def test_transfer_receipt_requires_both_scopes_and_preserves_ledger(self):
        import io
        import tempfile
        from datetime import date
        from PIL import Image
        from django.core.exceptions import PermissionDenied, ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from tenancy.private_files import quota
        from tenancy.access import account_access
        from .models import TransferReceipt
        from .transfer_receipts import preview_attach, confirm_attach, list_receipts, download_receipt
        from .transfers import preview_transfer, confirm_transfer, balance_at

        def upload(color="red"):
            buffer = io.BytesIO()
            Image.new("RGB", (10,10), color).save(buffer, format="PNG")
            return SimpleUploadedFile("fixture.png", buffer.getvalue(), content_type="image/png")

        owner = self.pending("transfer-receipt-owner")
        day = date(2026,1,15)
        with tempfile.TemporaryDirectory() as root, override_settings(ECHURCH_PRIVATE_ROOT=root), self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Transfer receipt fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, hashed = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=hashed,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                source = Fund.objects.get(kind="self_support")
                target = Fund.objects.get(kind="construction")
                for fund in (source,target):
                    fund.start_date = day
                    fund.opening_amount = 100
                    fund.save(update_fields=["start_date","opening_amount"])
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid,name="Transfer evidence fixture",scope_types=["fund"])
                for action,field in (("finance.transfer",""),("finance.settle",""),("finance.edit",""),("finance.edit","receipt"),
                        ("finance.detail",""),("finance.detail","donor"),("finance.detail","receipt"),
                        ("file.download","receipt"),("audit.view","history"),("audit.view","receipt"),("audit.view","donor")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                season = Fund.objects.create(tenant_id=tid,kind="season",name="Receipt settlement fixture",start_date=day,opening_amount=20)
                zero = Fund.objects.create(tenant_id=tid,kind="season",name="Zero receipt fixture",start_date=day)
                for fund in (source,target,season,zero):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
            data = {"request_id":str(uuid.uuid4()),"target_id":target.pk,"event_date":day.isoformat(),
                    "amount":25,"reason":"Fixture transfer"}
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            url = reverse("finance_transfer_change",args=[source.pk,"transfer"])
            self.assertContains(client.get(url,secure=True),"Chứng từ tùy chọn")
            post = dict(data,csrfmiddlewaretoken=client.cookies["csrftoken"].value)
            with override_settings(ECHURCH_FINANCE_RECEIPT_UPLOAD=False):
                self.assertNotContains(client.get(url,secure=True),'name="receipts"')
                self.assertEqual(client.post(url,dict(post,receipts=upload()),secure=True).status_code,403)
                self.assertContains(client.post(url,post,secure=True),"Đối chiếu trước xác nhận")
                with tenant_transaction(tid):
                    self.assertFalse(FundTransfer.objects.filter(request_id=data["request_id"]).exists())
            initial = client.post(url,dict(post,receipts=upload()),secure=True)
            self.assertContains(initial,"Đã kiểm tra 1 tệp chứng từ")
            token = initial.context["preview"]["token"]
            self.assertEqual(client.post(url,dict(post,preview=token,receipts=upload("blue")),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(post,preview=token,receipts=upload()),secure=True).status_code,302)
            with tenant_transaction(tid):
                transfer = FundTransfer.objects.get(request_id=data["request_id"]).pk
                first_receipt = TransferReceipt.objects.get(transfer_id=transfer).pk
            listing = reverse("finance_transfer_receipts",args=[source.pk,transfer])
            file_url = reverse("finance_transfer_receipt_file",args=[source.pk,transfer,first_receipt])
            self.assertContains(client.get(listing,secure=True),"Chứng từ "+str(first_receipt))
            self.assertEqual(client.get(file_url,secure=True).status_code,200)
            self.assertEqual(client.get(file_url,secure=True)["X-Content-Type-Options"],"nosniff")
            with override_settings(ECHURCH_FINANCE_RECEIPT_UPLOAD=False):
                change_url=reverse("finance_transfer_receipt_change",args=[source.pk,transfer])
                self.assertNotContains(client.get(change_url,secure=True),'name="receipts"')
                self.assertNotContains(client.get(listing,secure=True),"Thêm / thay thế chứng từ")
                denied_fields={"expected_version":1,"reason":"Fixture","csrfmiddlewaretoken":client.cookies["csrftoken"].value}
                self.assertEqual(client.post(change_url,dict(denied_fields,receipts=upload()),secure=True).status_code,403)
                self.assertEqual(client.get(file_url,secure=True).status_code,200)
                with self.assertRaises(PermissionDenied):
                    preview_attach(raw,source.pk,transfer,{"expected_version":1,"reason":"Fixture"},[upload()])
                with tenant_transaction(tid):
                    self.assertEqual(TransferReceipt.objects.filter(transfer_id=transfer).count(),1)
            from .test_pdf_receipt import pdf_bytes
            # Use a stable PDF fixture for both preview and confirmation.
            pdf_blob=pdf_bytes()
            def pdf_upload():
                return SimpleUploadedFile("fixture.pdf",pdf_blob,content_type="application/pdf")
            pdf_fields=dict(post,request_id=str(uuid.uuid4()),amount=1)
            pdf_preview=client.post(url,dict(pdf_fields,receipts=pdf_upload()),secure=True)
            self.assertContains(pdf_preview,"Đã kiểm tra 1 tệp chứng từ")
            self.assertEqual(client.post(url,dict(pdf_fields,preview=pdf_preview.context["preview"]["token"],receipts=pdf_upload()),secure=True).status_code,302)
            with tenant_transaction(tid):
                pdf_transfer=FundTransfer.objects.get(request_id=pdf_fields["request_id"])
                pdf_record=TransferReceipt.objects.get(transfer=pdf_transfer)
                self.assertEqual(pdf_record.media_type,"application/pdf")
            pdf_url=reverse("finance_transfer_receipt_file",args=[source.pk,pdf_transfer.pk,pdf_record.pk])
            response=client.get(pdf_url,secure=True)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response["Content-Type"],"application/pdf")
            self.assertIn("attachment",response["Content-Disposition"])
            self.assertEqual(response.content,pdf_blob)

            attach = {"expected_version":1,"reason":"Fixture attachment"}
            with tenant_transaction(tid):
                grant = AccessGrant.objects.get(group=group,scope_fund=target)
                grant.revoked_at = timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                preview_attach(raw,source.pk,transfer,attach,[upload()])
            with tenant_transaction(tid):
                replacement = AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=timezone.now(),scope_type="fund",scope_fund=target)
                FundPeriod.objects.create(tenant_id=tid,fund=target,month=day.replace(day=1),locked=True)
            with self.assertRaises(ValidationError):
                preview_attach(raw,source.pk,transfer,attach,[upload()])
            with tenant_transaction(tid):
                FundPeriod.objects.filter(fund=target).update(locked=False)
            token = preview_attach(raw,source.pk,transfer,attach,[upload()])["token"]
            with self.assertRaises(ValidationError):
                confirm_attach(raw,source.pk,transfer,attach,[upload("blue")],token)
            ids = confirm_attach(raw,source.pk,transfer,attach,[upload()],token)
            self.assertEqual(len(ids),1)
            self.assertEqual([r["id"] for r in list_receipts(raw,source.pk,transfer)],[first_receipt,ids[0]])
            self.assertTrue(download_receipt(raw,source.pk,transfer,ids[0])["content"].startswith(b"\x89PNG"))
            with account_access(raw) as p:
                self.assertGreater(quota(p)["used"],0)
            change_url = reverse("finance_transfer_receipt_change",args=[source.pk,transfer])
            self.assertContains(client.get(change_url,secure=True),"Thêm / thay thế")
            retire = {"expected_version":2,"reason":"Fixture retirement","remove":[str(ids[0])],
                      "csrfmiddlewaretoken":client.cookies["csrftoken"].value}
            preview = client.post(change_url,retire,secure=True)
            self.assertContains(preview,"ngừng sử dụng 1 chứng từ")
            self.assertEqual(client.post(change_url,dict(retire,preview=preview.context["preview"]["token"]),secure=True).status_code,302)
            self.assertEqual([r["id"] for r in list_receipts(raw,source.pk,transfer)],[first_receipt])
            with self.assertRaises(PermissionDenied):
                download_receipt(raw,source.pk,transfer,ids[0])
            self.assertTrue(download_receipt(raw,source.pk,transfer,ids[0],history=True)["content"])
            with tenant_transaction(tid):
                self.assertEqual((balance_at(source,day),balance_at(target,day)),(74,126))
                self.assertEqual(FundTransfer.objects.get(pk=transfer).version,3)
                self.assertTrue(TransferReceipt.objects.get(pk=ids[0]).retired_at)
                self.assertFalse(FinEntry.objects.exists())
            settlement = reverse("finance_transfer_change",args=[season.pk,"settle"])
            zero_url = reverse("finance_transfer_change",args=[zero.pk,"settle"])
            fields = {"request_id":str(uuid.uuid4()),"fixed_id":str(source.pk),"event_date":day.isoformat(),
                      "reason":"Fixture settlement","csrfmiddlewaretoken":client.cookies["csrftoken"].value}
            self.assertContains(client.get(settlement,secure=True),"Chứng từ tùy chọn")
            self.assertEqual(client.post(zero_url,dict(fields,fixed_id="",receipts=upload()),secure=True).status_code,400)
            preview = client.post(settlement,dict(fields,receipts=pdf_upload()),secure=True)
            self.assertContains(preview,"Đã kiểm tra 1 tệp chứng từ")
            self.assertEqual(client.post(settlement,dict(fields,preview=preview.context["preview"]["token"],receipts=pdf_upload()),secure=True).status_code,302)
            with tenant_transaction(tid):
                season.refresh_from_db()
                self.assertEqual(season.state,"closed")
                settled=FundTransfer.objects.get(source=season,target=source)
                self.assertEqual(TransferReceipt.objects.filter(transfer=settled,media_type="application/pdf").count(),1)
                self.assertEqual((balance_at(source,day),balance_at(season,day)),(94,0))
                replacement.revoked_at = timezone.now()
                replacement.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                list_receipts(raw,source.pk,transfer,history=True)
            self.assertEqual(client.get(listing,secure=True).status_code,403)
            self.assertEqual(client.get(file_url,secure=True).status_code,403)
            self.assertEqual(client.get(pdf_url,secure=True).status_code,403)
