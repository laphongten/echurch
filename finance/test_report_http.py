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
        from .reports import finance_dashboard, finance_overview
        from django.core.exceptions import PermissionDenied
        from unittest.mock import patch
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
            # Monitoring does not imply any settings tab. The owner can
            # enter account administration but not church/finance settings.
            settings=client.get("/settings/church/",secure=True)
            self.assertContains(settings,"Phân quyền")
            self.assertEqual(client.get("/settings/church/",{"tab":"finance"},secure=True).status_code,403)
            self.assertEqual(client.get("/settings/church/",{"tab":"church"},secure=True).status_code,403)
            with tenant_transaction(tid):
                setup=GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.view",field_group="")
            settings=client.get("/settings/church/",{"tab":"finance"},secure=True)
            self.assertContains(settings,"Thiết lập Tài Chính")
            self.assertEqual(client.get("/settings/church/",{"tab":"departments"},secure=True).status_code,403)
            with tenant_transaction(tid):
                setup.delete()
            overview = reverse("finance_overview")
            url = reverse("finance_fund_report",args=[fund.pk])
            export = reverse("finance_fund_export",args=[fund.pk])
            self.assertContains(client.get(overview, secure=True),"Hội Thánh — phạm vi một phần")
            self.assertNotContains(client.get(overview, secure=True),build.name)
            with patch("django.utils.timezone.localdate",return_value=date(2026,2,15)):
                summary=finance_dashboard(raw,period="month",year=2026,number=1)
                reference=finance_overview(raw,date(2026,1,1),date(2026,1,31))
                self.assertFalse(summary["church"]["complete"])
                self.assertEqual(summary["church"]["totals"],reference["church"]["totals"])
                self.assertEqual(summary["church"]["totals"]["closing"],125)
                self.assertEqual(summary["alerts_as_of"],"2026-02-15")
                self.assertEqual([row["fund_id"] for row in summary["church"]["funds"]],[fund.pk])
                self.assertIn("previous_month_unlocked",[w["code"] for w in summary["church"]["funds"][0]["alerts"]])
                self.assertNotIn("Private fixture",str(summary))
                default=finance_dashboard(raw)
                self.assertEqual((default["start"],default["end"]),("2026-02-01","2026-02-15"))
                self.assertEqual(default["church"]["totals"]["carry_forward"],125)
                response=client.get(overview,secure=True)
                self.assertContains(response,"Tháng trước chưa khóa sổ")
                self.assertNotContains(response,build.name)
            with tenant_transaction(tid):
                self.assertFalse(FundPeriod.objects.exists())
            self.assertEqual(client.get(reverse("finance_fund_report",args=[foreign]), secure=True).status_code,403)
            self.assertEqual(client.get(reverse("finance_fund_report",args=[build.pk]), secure=True).status_code,403)
            self.assertEqual(client.get(url, secure=True).status_code,200)
            data={"start":"2026-01-01","end":"2026-01-31","mode":"summary"}
            self.assertEqual(client.post(url,data, secure=True).status_code,403)
            data["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            report=client.post(url,data, secure=True)
            self.assertContains(report,"125")
            self.assertNotContains(report,"Private fixture")
            from tenancy.tests import check_browser_settings
            check_browser_settings(self,{"U08":report},{"U08":"125"})
            calendar=dict(data,period="month",year="2026",number="1")
            selected=client.post(url,calendar,secure=True)
            self.assertEqual(selected.status_code,200)
            self.assertEqual((selected.context["report"]["start"],selected.context["report"]["end"]),("2026-01-01","2026-01-31"))
            self.assertContains(selected,"Cảnh báo tài chính hiện tại")
            self.assertNotContains(selected,"Private fixture")
            self.assertEqual(client.post(url,dict(calendar,period="quarter",number="5"),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(calendar,period="program"),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(calendar,closure_check="1"),secure=True).status_code,403)

            self.assertEqual(client.post(export,dict(data,format="xlsx"), secure=True).status_code,403)
            self.assertEqual(client.post(export,dict(data,format="pdf"), secure=True).status_code,403)
            self.assertEqual(client.post(url,dict(data,mode="entries"), secure=True).status_code,400)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="")
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="report.export",field_group="")
            detail=client.post(url,dict(data,mode="entries"), secure=True)
            self.assertContains(detail,"UI-FIXTURE")
            self.assertNotContains(detail,"Private fixture")
            self.assertEqual(client.post(url,dict(data,mode="entries",keyword="Private"), secure=True).status_code,403)
            xlsx=client.post(export,dict(calendar,format="xlsx"), secure=True)
            self.assertEqual(xlsx.status_code,200)
            self.assertIn("no-store",xlsx["Cache-Control"])
            with ZipFile(BytesIO(xlsx.content)) as archive:
                self.assertIn(b"125",archive.read("xl/worksheets/sheet1.xml"))
            self.assertEqual(client.get(export, secure=True).status_code,405)
            printed=client.post(export,dict(data,format="print"), secure=True)
            self.assertContains(printed,"125")
            self.assertIn("default-src 'none'",printed["Content-Security-Policy"])
            self.assertNotContains(printed,"Private fixture")
            from unittest.mock import patch
            from .pdf_export import render_pdf
            with patch("finance.pdf_export.render_pdf", wraps=render_pdf) as renderer:
                pdf=client.post(export,dict(calendar,format="pdf",mode="entries"),secure=True)
                self.assertEqual(pdf.status_code,200)
                self.assertEqual(pdf["Content-Type"],"application/pdf")
                self.assertIn("attachment",pdf["Content-Disposition"])
                self.assertIn("no-store",pdf["Cache-Control"])
                self.assertEqual(pdf["X-Content-Type-Options"],"nosniff")
                self.assertTrue(pdf.content.startswith(b"%PDF-"))
                columns,rows,metadata=renderer.call_args.args
                self.assertNotIn("content",[key for key,_ in columns])
                self.assertEqual(rows[0]["amount"],25)
                self.assertNotIn("Private fixture",str(rows))
            overall=client.post(reverse("finance_overview_export"),{
                "period":"month","year":"2026","number":"1","format":"pdf",
                "csrfmiddlewaretoken":data["csrfmiddlewaretoken"]},secure=True)
            self.assertEqual(overall.status_code,200)
            self.assertTrue(overall.content.startswith(b"%PDF-"))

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
            self.assertEqual(client.post(export,dict(data,format="pdf"), secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                finance_dashboard(raw)


    def test_entry_write_preview_confirm_and_cancel(self):
        from datetime import date
        from .models import FinEntryRevision
        from tenancy.models import Person, PersonCapacity
        owner = self.pending("entry-ui-owner")
        other = self.pending("entry-ui-other")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Entry UI fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid = activate_registration(begin_registration(other.pk,"Other entry UI fixture","Fixture").request_id,other.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw,digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other_tid):
                foreign = Fund.objects.get(kind="self_support").pk
                foreign_person=Person.objects.create(tenant_id=other_tid,member_code="TH-PICK-FOREIGN",
                    full_name="Picker foreign fixture",normalized_name="picker foreign fixture",gender="male",address="Fixture")
                PersonCapacity.objects.create(tenant_id=other_tid,person=foreign_person,kind="official",
                    valid_from=date(2026,1,1),actor=other)
            with tenant_transaction(tid):
                fund = Fund.objects.get(kind="self_support")
                build = Fund.objects.get(kind="construction")
                fund.start_date = date(2026,1,1)
                fund.opening_amount = 100
                fund.save(update_fields=["start_date","opening_amount"])
                category = FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Entry income")
                expense = FinCategory.objects.create(tenant_id=tid,fund=fund,kind="expense",name="Entry expense")
                person=Person.objects.create(tenant_id=tid,member_code="TH-PICK-LOCAL",
                    full_name="Picker local fixture",normalized_name="picker local fixture",gender="male",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=person,kind="official",valid_from=date(2026,1,1),actor=owner)
                external=Person.objects.create(tenant_id=tid,full_name="Picker external fixture",normalized_name="picker external fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=external,kind="external",valid_from=date(2026,1,1),actor=owner)
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid,name="Entry UI grant",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.create",field_group="")
                grant = AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            client=Client(enforce_csrf_checks=True,HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"]=raw
            self.assertContains(client.get(reverse("finance_entry_funds"),secure=True),fund.name)
            self.assertNotContains(client.get(reverse("finance_entry_funds"),secure=True),build.name)
            url=reverse("finance_entry_create",args=[fund.pk,"income"])
            self.assertEqual(client.get(reverse("finance_entry_create",args=[foreign,"income"]),secure=True).status_code,403)
            page=client.get(url,secure=True)
            self.assertContains(page,"Ghi khoản thu")
            self.assertNotContains(page,"Entry expense")
            self.assertNotContains(page,'name="donor_name"')
            fields={"request_id":str(uuid.uuid4()),"event_date":"2026-01-10","kind":"income",
                    "category_id":str(category.pk),"amount":"25","method":"cash",
                    "content":"<script>Private fixture</script>","note":""}
            self.assertEqual(client.post(url,fields,secure=True).status_code,403)
            fields["csrfmiddlewaretoken"]=client.cookies["csrftoken"].value
            self.assertEqual(client.post(url,dict(fields,donor_name="Denied fixture"),secure=True).status_code,403)
            self.assertEqual(client.post(url,dict(fields,category_id=expense.pk),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(fields,amount=0),secure=True).status_code,400)
            preview=client.post(url,fields,secure=True)
            self.assertContains(preview,"Xác nhận giao dịch")
            token=preview.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(FinEntry.objects.exists())
            self.assertEqual(client.post(url,dict(fields,amount="99",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            self.assertEqual(client.post(url,dict(fields,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                entry=FinEntry.objects.get(fund=fund)
                self.assertEqual(entry.amount,25)
                self.assertEqual(entry.version,1)
            self.assertEqual(client.post(url,dict(fields,find_donor="1",donor_query="Picker"),secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.create",field_group="donor")
                person_group=PermissionGroup.objects.create(tenant_id=tid,name="Picker identity grant",scope_types=["church"])
                for action,field in (("person.view","identity"),("person.view","state"),("person.search","identity")):
                    GroupPermission.objects.create(tenant_id=tid,group=person_group,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=person_group,issuer=owner,
                    starts_at=now,scope_type="church")
            with tenant_transaction(tid):
                GroupPermission.objects.filter(group=person_group,action_code="person.search",field_group="identity").delete()
            denied=client.post(url,dict(fields,find_donor="1",donor_query="Picker"),secure=True)
            self.assertNotContains(denied,"Picker local fixture")
            self.assertEqual(client.post(url,dict(fields,pick_donor=str(person.pk)),secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=person_group,action_code="person.search",field_group="identity")
            found=client.post(url,dict(fields,find_donor="1",donor_query="Picker"),secure=True)
            self.assertContains(found,"Picker local fixture")
            self.assertNotContains(found,"Picker foreign fixture")
            self.assertNotContains(found,"Picker external fixture")
            picked=client.post(url,dict(fields,pick_donor=str(person.pk)),secure=True)
            self.assertContains(picked,"Đã chọn: Picker local fixture")
            self.assertEqual(picked.context["form"].initial["amount"],"25")
            self.assertEqual(client.post(url,dict(fields,pick_donor=str(foreign_person.pk)),secure=True).status_code,403)
            self.assertEqual(client.post(url,dict(fields,pick_donor=str(external.pk)),secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.filter(fund=fund).count(),1)
            from tempfile import TemporaryDirectory
            from io import BytesIO
            from PIL import Image
            from django.core.files.uploadedfile import SimpleUploadedFile
            from django.test import override_settings
            from .models import EntryReceipt
            def image_upload(color="red"):
                stream=BytesIO()
                Image.new("RGB",(8,8),color).save(stream,format="PNG")
                return SimpleUploadedFile("fixture.png",stream.getvalue(),content_type="image/png")
            initial=dict(fields,request_id=str(uuid.uuid4()),amount="26")
            self.assertEqual(client.post(url,dict(initial,receipts=[image_upload()]),secure=True).status_code,403)
            with tenant_transaction(tid):
                for action,field in (("finance.create","receipt"),("finance.edit",""),("finance.edit","receipt"),
                                     ("finance.detail",""),("finance.detail","donor"),("finance.detail","receipt"),
                                     ("file.download","receipt")):
                    GroupPermission.objects.get_or_create(tenant_id=tid,group=group,action_code=action,field_group=field)
            with TemporaryDirectory() as root,override_settings(ECHURCH_PRIVATE_ROOT=root):
                from finance.receipts import MAX_BYTES
                from django.core.exceptions import PermissionDenied
                from finance.receipts import canonical_receipt
                with override_settings(ECHURCH_FINANCE_RECEIPT_UPLOAD=False):
                    self.assertNotContains(client.get(url,secure=True), 'name="receipts"')
                    self.assertEqual(client.post(url,dict(initial,receipts=[image_upload()]),secure=True).status_code,403)
                    self.assertEqual(client.post(url,dict(initial,receipts=[SimpleUploadedFile("fixture.pdf",b"%PDF-1.7",content_type="application/pdf")]),secure=True).status_code,403)
                    self.assertContains(client.post(url,initial,secure=True),"Xác nhận giao dịch")
                    with self.assertRaises(PermissionDenied):
                        canonical_receipt(image_upload())
                    with tenant_transaction(tid):
                        self.assertFalse(FinEntry.objects.filter(fund=fund,amount=26).exists())
                self.assertEqual(MAX_BYTES,999999)
                pdf=SimpleUploadedFile("fixture.pdf",b"%PDF-1.7",content_type="application/pdf")
                self.assertEqual(client.post(url,dict(initial,receipts=[pdf]),secure=True).status_code,400)
                with tenant_transaction(tid):
                    self.assertFalse(FinEntry.objects.filter(fund=fund,amount=26).exists())
                valid=image_upload().read()
                at_limit=SimpleUploadedFile("fixture.png",valid+b"x"*(1_000_000-len(valid)),content_type="image/png")
                self.assertEqual(client.post(url,dict(initial,receipts=[at_limit]),secure=True).status_code,400)
                import random
                noise=Image.frombytes("RGB",(800,800),random.Random(42).randbytes(800*800*3))
                jpg=BytesIO()
                noise.save(jpg,format="JPEG",quality=70)
                self.assertLess(len(jpg.getvalue()),1_000_000)
                expands=SimpleUploadedFile("fixture.jpg",jpg.getvalue(),content_type="image/jpeg")
                self.assertEqual(client.post(url,dict(initial,receipts=[expands]),secure=True).status_code,400)
                from .test_pdf_receipt import pdf_bytes
                pdf_blob=pdf_bytes()
                def pdf_upload():
                    return SimpleUploadedFile("fixture.pdf",pdf_blob,content_type="application/pdf")
                preview=client.post(url,dict(initial,receipts=[image_upload(),pdf_upload()]),secure=True)
                self.assertContains(preview,"Đã kiểm tra 2 tệp chứng từ")
                token=preview.context["preview"]["token"]
                self.assertEqual(client.post(url,dict(initial,preview=token),secure=True).status_code,400)
                self.assertEqual(client.post(url,dict(initial,preview=token,receipts=[image_upload(),pdf_upload()]),secure=True).status_code,302)
                with tenant_transaction(tid):
                    attached=FinEntry.objects.get(fund=fund,amount=26)
                    first=EntryReceipt.objects.filter(entry=attached).order_by("pk").first()
                    pdf_record=EntryReceipt.objects.get(entry=attached,media_type="application/pdf")
                listing=reverse("finance_receipts",args=[fund.pk,attached.pk])
                change=reverse("finance_receipt_change",args=[fund.pk,attached.pk])
                file_url=reverse("finance_receipt_file",args=[fund.pk,attached.pk,first.pk])
                self.assertContains(client.get(listing,secure=True),"Chứng từ giao dịch")
                with override_settings(ECHURCH_FINANCE_RECEIPT_UPLOAD=False):
                    self.assertNotContains(client.get(change,secure=True),'name="receipts"')
                    self.assertNotContains(client.get(listing,secure=True),"Thêm / thay thế chứng từ")
                    denied_fields={"expected_version":attached.version,"reason":"Fixture","csrfmiddlewaretoken":client.cookies["csrftoken"].value}
                    self.assertEqual(client.post(change,dict(denied_fields,receipts=image_upload()),secure=True).status_code,403)
                    self.assertEqual(client.get(file_url,secure=True).status_code,200)
                    with tenant_transaction(tid):
                        self.assertEqual(EntryReceipt.objects.filter(entry=attached).count(),2)
                download=client.get(file_url+"?download=1",secure=True)
                self.assertEqual(download.status_code,200)
                self.assertIn("attachment",download["Content-Disposition"])
                self.assertIn("no-store",download["Cache-Control"])
                self.assertTrue(download.content.startswith(bytes([137])+b"PNG"))
                pdf_url=reverse("finance_receipt_file",args=[fund.pk,attached.pk,pdf_record.pk])
                pdf_response=client.get(pdf_url,secure=True)
                self.assertEqual(pdf_response.status_code,200)
                self.assertEqual(pdf_response["Content-Type"],"application/pdf")
                self.assertIn("attachment",pdf_response["Content-Disposition"])
                self.assertEqual(pdf_response.content,pdf_blob)
                self.assertEqual(client.post(url,dict(initial,preview=token,receipts=[image_upload(),pdf_upload()]),secure=True).status_code,302)
                self.assertEqual(client.get(reverse("finance_receipt_file",args=[fund.pk,entry.pk,first.pk]),secure=True).status_code,403)
                change_data={"csrfmiddlewaretoken":fields["csrfmiddlewaretoken"],"expected_version":"1","reason":"Receipt fixture","remove":[str(first.pk)]}
                preview=client.post(change,dict(change_data,receipts=[image_upload("green")]),secure=True)
                self.assertContains(preview,"Xác nhận thay đổi")
                token=preview.context["preview"]["token"]
                self.assertEqual(client.post(change,dict(change_data,preview=token,receipts=[image_upload("red")]),secure=True).status_code,400)
                self.assertEqual(client.post(change,dict(change_data,preview=token,receipts=[image_upload("green")]),secure=True).status_code,302)
                self.assertEqual(client.get(file_url,secure=True).status_code,403)
                self.assertEqual(client.get(listing+"?history=1",secure=True).status_code,403)
                with tenant_transaction(tid):
                    for field in ("history","receipt","donor"):
                        GroupPermission.objects.get_or_create(tenant_id=tid,group=group,action_code="audit.view",field_group=field)
                self.assertContains(client.get(listing+"?history=1",secure=True),"Đã ngừng sử dụng")
                self.assertEqual(client.get(file_url+"?history=1",secure=True).status_code,200)
                with tenant_transaction(tid):
                    self.assertEqual(EntryReceipt.objects.filter(entry=attached,retired_at__isnull=True).count(),2)
                    GroupPermission.objects.filter(group=group,action_code="file.download",field_group="receipt").delete()
                    # Restore the original fixture permissions for subsequent tests.
                    GroupPermission.objects.filter(group=group,action_code__in=["finance.edit","finance.detail","audit.view"]).delete()
                self.assertEqual(client.get(file_url+"?history=1",secure=True).status_code,403)
                self.assertEqual(client.get(pdf_url,secure=True).status_code,403)
            duplicate=client.post(url,dict(fields,request_id=str(uuid.uuid4())),secure=True)
            self.assertContains(duplicate,"Có dấu hiệu trùng giao dịch")
            detail=reverse("finance_entry_detail",args=[fund.pk,entry.pk])
            edit=reverse("finance_entry_change",args=[fund.pk,entry.pk,"edit"])
            cancel=reverse("finance_entry_change",args=[fund.pk,entry.pk,"cancel"])
            self.assertEqual(client.get(detail,secure=True).status_code,403)
            with tenant_transaction(tid):
                for action in ("finance.detail","finance.edit","finance.cancel"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
            self.assertNotContains(client.get(detail,secure=True),"Private fixture")
            self.assertEqual(client.get(edit,secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="donor")
            self.assertContains(client.get(detail,secure=True),"&lt;script&gt;Private fixture&lt;/script&gt;")
            self.assertContains(client.get(edit,secure=True),"Sửa giao dịch")
            edit_data={key:value for key,value in fields.items() if key not in ("request_id","kind")}
            edit_data.update(expected_version="1",reason="Correction fixture",amount="30")
            preview=client.post(edit,edit_data,secure=True)
            self.assertContains(preview,"Xác nhận giao dịch")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(edit,dict(edit_data,amount="31",preview=token),secure=True).status_code,400)
            self.assertEqual(client.post(edit,dict(edit_data,preview=token),secure=True).status_code,302)
            with tenant_transaction(tid):
                current=FinEntry.objects.get(pk=entry.pk)
                self.assertEqual((current.amount,current.version,current.code,current.creator_id),(30,2,entry.code,owner.pk))
                FundPeriod.objects.create(tenant_id=tid,fund=fund,month=date(2026,1,1),locked=True)
            cancel_data={"expected_version":"2","reason":"Cancel fixture","csrfmiddlewaretoken":fields["csrfmiddlewaretoken"]}
            self.assertEqual(client.post(cancel,cancel_data,secure=True).status_code,400)
            with tenant_transaction(tid):
                FundPeriod.objects.filter(fund=fund).update(locked=False)
            preview=client.post(cancel,cancel_data,secure=True)
            self.assertContains(preview,"Xác nhận giao dịch")
            token=preview.context["preview"]["token"]
            self.assertEqual(client.post(cancel,dict(cancel_data,preview=token),secure=True).status_code,302)
            self.assertContains(client.get(detail,secure=True),"Đã hủy")
            history=reverse("finance_entry_history",args=[fund.pk,entry.pk])
            self.assertEqual(client.get(history,secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="audit.view",field_group="history")
            page=client.get(history,secure=True)
            self.assertContains(page,"Phiên bản 3")
            self.assertNotContains(page,"Private fixture")
            self.assertNotContains(page,"Cancel fixture")
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="audit.view",field_group="donor")
            page=client.get(history,secure=True)
            self.assertContains(page,"&lt;script&gt;Private fixture&lt;/script&gt;")
            self.assertContains(page,"Cancel fixture")
            self.assertEqual(client.post(history,fields,secure=True).status_code,405)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.get(pk=entry.pk).status,"cancelled")
                self.assertEqual(list(FinEntryRevision.objects.filter(entry=entry).order_by("sequence").values_list("action",flat=True)),["create","edit","cancel"])
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(detail,secure=True).status_code,403)
            self.assertEqual(client.get(history,secure=True).status_code,403)
            self.assertEqual(client.post(url,fields,secure=True).status_code,403)

    def test_report_scale_ten_thousand_entries_and_export(self):
        """Development-sized fixture, not the full D-102 concurrent load test."""
        from datetime import date, timedelta
        from io import BytesIO
        from math import ceil
        from time import perf_counter
        from zipfile import ZipFile
        from django.core.exceptions import PermissionDenied
        from .reports import fund_report, entry_report
        from .exports import export_finance

        owner = self.pending("report-scale-owner")
        other = self.pending("report-scale-other")
        start, end = date(2026,1,1), date(2026,12,31)
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Report scale fixture","Fixture").request_id,owner.pk).tenant_id
            other_tid = activate_registration(begin_registration(other.pk,"Foreign scale fixture","Fixture").request_id,other.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw,digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other_tid):
                foreign = Fund.objects.get(kind="self_support")
                cat = FinCategory.objects.create(tenant_id=other_tid,fund=foreign,kind="income",name="Foreign")
                FinEntry.objects.create(tenant_id=other_tid,fund=foreign,category=cat,kind="income",
                    code="FOREIGN-SCALE",event_date=start,amount=999999,method="cash",content="Foreign fixture",creator=other)
            with tenant_transaction(tid):
                fund = Fund.objects.get(kind="self_support")
                fund.start_date=start
                fund.opening_amount=100
                fund.save(update_fields=["start_date","opening_amount"])
                cat=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Scale fixture")
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Scale fixture",scope_types=["fund"])
                for action in ("finance.view","finance.detail","report.export"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
                for offset in range(0,10000,500):
                    FinEntry.objects.bulk_create([
                        FinEntry(tenant_id=tid,fund=fund,category=cat,kind="income",
                            code=f"SCALE-{i:05d}",event_date=start+timedelta(days=i%365),
                            amount=10,method="cash",content="Synthetic private fixture",creator=owner)
                        for i in range(offset,offset+500)],batch_size=500)
            summary_times=[]
            list_times=[]
            for i in range(20):
                began=perf_counter()
                summary=fund_report(raw,fund.pk,start,end)
                summary_times.append(perf_counter()-began)
                self.assertEqual(summary["totals"]["closing"],100100)
                began=perf_counter()
                page=entry_report(raw,fund.pk,start,end,page=1+i*10)
                list_times.append(perf_counter()-began)
                self.assertEqual((page["count"],page["pages"],len(page["rows"])),(10000,200,50))
                self.assertEqual(page["filtered_totals"]["income"],100000)
                self.assertNotIn("Synthetic private fixture",str(page))
            began=perf_counter()
            payload=export_finance(raw,fund.pk,start,end,format="xlsx",detail=True)
            elapsed=perf_counter()-began
            self.assertLessEqual(len(payload),20*1024*1024)
            with ZipFile(BytesIO(payload)) as book:
                sheet=book.read("xl/worksheets/sheet1.xml")
                self.assertIn(b"SCALE-00000",sheet)
                self.assertIn(b"SCALE-09999",sheet)
                self.assertNotIn(b"FOREIGN-SCALE",sheet)
                self.assertNotIn(b"Synthetic private fixture",sheet)
            with self.assertRaises(PermissionDenied):
                fund_report(raw,foreign.pk,start,end)
            def p95(values):
                return sorted(values)[ceil(.95*len(values))-1]
            print(f"D102_DEVELOPMENT_SCALE rows=10000 samples=20 summary_p95_s={p95(summary_times):.4f} "
                  f"list_p95_s={p95(list_times):.4f} export_s={elapsed:.4f} export_bytes={len(payload)}",flush=True)

    def test_independent_support_category_retirement_and_revoked_confirmation(self):
        from datetime import date
        from django.core.exceptions import PermissionDenied, ValidationError
        from tenancy.models import OrganizationUnit
        from .models import FundTransfer
        from .ledger import preview_entry, confirm_entry
        from .services import preview, confirm
        from .reports import fund_report

        owner = self.pending("independent-support-owner")
        day = date(2026,1,10)
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Independent support fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw,digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                ht=Fund.objects.get(kind="self_support")
                ht.start_date=day
                ht.opening_amount=100
                ht.save(update_fields=["start_date","opening_amount"])
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Independent CP fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Independent BN fixture")
                cp_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=cp,name=cp.name,start_date=day,opening_amount=30)
                bn_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=bn,name=bn.name,start_date=day)
                expense=FinCategory.objects.create(tenant_id=tid,fund=ht,kind="expense",name="Support fixture")
                income=FinCategory.objects.create(tenant_id=tid,fund=bn_fund,kind="income",name="Received fixture")
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Independent finance fixture",scope_types=["fund"])
                for action in ("finance.view","finance.create","finance.category"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                grants={}
                for fund in (ht,cp_fund,bn_fund):
                    grants[fund.pk]=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,
                        issuer=owner,starts_at=now,scope_type="fund",scope_fund=fund)
            def data(kind,category,amount):
                return {"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),"kind":kind,
                    "category_id":category.pk,"amount":amount,"method":"cash","content":"Support fixture"}
            def post(fund,payload):
                return confirm_entry(raw,fund.pk,payload,preview_entry(raw,fund.pk,payload)["token"])
            def balance(fund):
                return fund_report(raw,fund.pk,day,day)["totals"]["closing"]
            post(ht,data("expense",expense,20))
            self.assertEqual((balance(ht),balance(cp_fund),balance(bn_fund)),(80,30,0))
            with tenant_transaction(tid):
                self.assertFalse(FinEntry.objects.filter(fund=bn_fund).exists())
                self.assertFalse(FundTransfer.objects.exists())
            received=post(bn_fund,data("income",income,20))
            self.assertEqual((balance(ht),balance(cp_fund),balance(bn_fund)),(80,30,20))
            # Revocation after a valid preview must invalidate confirmation.
            pending=data("income",income,7)
            token=preview_entry(raw,bn_fund.pk,pending)["token"]
            with tenant_transaction(tid):
                grant=grants[bn_fund.pk]
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm_entry(raw,bn_fund.pk,pending,token)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.count(),2)
                self.assertFalse(FundTransfer.objects.exists())
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=timezone.now(),scope_type="fund",scope_fund=bn_fund)
            retirement={"name":income.name,"position":"1","active":False}
            proof=preview(raw,bn_fund.pk,"category_update",retirement,category_id=income.pk)["token"]
            confirm(raw,bn_fund.pk,"category_update",retirement,proof,category_id=income.pk)
            with self.assertRaises(ValidationError):
                preview_entry(raw,bn_fund.pk,data("income",income,1))
            self.assertEqual(balance(bn_fund),20)
            with tenant_transaction(tid):
                self.assertFalse(FinCategory.objects.get(pk=income.pk).active)
                self.assertEqual(FinEntry.objects.get(pk=received).category_id,income.pk)
                self.assertEqual(FinEntry.objects.count(),2)
                self.assertFalse(FundTransfer.objects.exists())

    def test_women_closure_preserves_primary_membership_and_finance_authority(self):
        from datetime import date, timedelta
        from django.core.exceptions import PermissionDenied, ValidationError
        from tenancy.models import OrganizationUnit, Person, PersonCapacity, MemberState, BnMembership
        from tenancy.organization import preview_disable_unit, confirm_disable_unit
        from tenancy.women_members import pick_women, preview_supplement, confirm_supplement
        from .periods import preview_period, confirm_period
        from .unit_settlement import preview_unit_settlement, confirm_unit_settlement
        from .ledger import preview_entry

        owner=self.pending("women-closure-owner")
        today=timezone.localdate()
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Women closure fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                primary=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Primary fixture")
                women=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",
                    women_supplement=True,name="Women closure fixture")
                primary_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=primary,name=primary.name,start_date=today)
                fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=women,name=women.name,start_date=today)
                cat=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income fixture")
                person=Person.objects.create(tenant_id=tid,member_code="W-CLOSE",full_name="Women member fixture",
                    normalized_name="women member fixture",gender="female",address="Fixture",birth_date=date(2000,1,1))
                common={"tenant_id":tid,"person":person,"actor":owner,"valid_from":today-timedelta(days=1)}
                PersonCapacity.objects.create(**common,kind="official")
                MemberState.objects.create(**common,state="active")
                main_link=BnMembership.objects.create(**common,department=primary,kind="primary")
                extra_link=BnMembership.objects.create(**common,department=women,kind="supplement")
                primary_before=list(BnMembership.objects.filter(pk=main_link.pk).values())
                primary_fund_before=list(Fund.objects.filter(pk=primary_fund.pk).values())
                group=PermissionGroup.objects.create(tenant_id=tid,name="Closure only fixture",scope_types=["church"])
                for action,field in (("org.view",""),("org.update",""),("org.disable",""),
                    ("person.view","identity"),("person.view","state"),("person.search","identity"),("bn.supplement","")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now,scope_type="church")
                finance=PermissionGroup.objects.create(tenant_id=tid,name="Settlement only fixture",scope_types=["fund"])
                for action in ("finance.lock","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=finance,action_code=action,field_group="")
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=finance,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            disable={"effective_on":today.isoformat(),"reason":"Closure fixture"}
            self.assertIsNone(preview_disable_unit(raw,women.pk,disable)["token"])
            data={"request_id":str(uuid.uuid4()),"event_date":today.isoformat(),"kind":"income",
                  "category_id":cat.pk,"amount":10,"method":"cash","content":"Denied fixture"}
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,data)
            period={"month":today.replace(day=1).isoformat(),"reason":"Lock fixture"}
            confirm_period(raw,fund.pk,"lock",period,preview_period(raw,fund.pk,"lock",period)["token"])
            settle={"close_date":today.isoformat(),"reason":"Settle fixture"}
            confirm_unit_settlement(raw,fund.pk,settle,preview_unit_settlement(raw,fund.pk,settle)["token"])
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            blocked=preview_disable_unit(raw,women.pk,disable)
            self.assertIsNone(blocked["token"])
            self.assertTrue(any("Còn quan hệ Ban viên" in item for item in blocked["blockers"]))
            selection=pick_women(raw,women.pk,"W-CLOSE")[0]["selection"]
            leave={"operation":"leave","effective_on":today.isoformat()}
            confirm_supplement(raw,women.pk,selection,leave,preview_supplement(raw,women.pk,selection,leave)["token"])
            token=preview_disable_unit(raw,women.pk,disable)["token"]
            self.assertIsNotNone(token)
            confirm_disable_unit(raw,women.pk,disable,token)
            with self.assertRaises(PermissionDenied):
                pick_women(raw,women.pk,"W-CLOSE")
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.get(pk=women.pk).active)
                self.assertTrue(OrganizationUnit.objects.get(pk=primary.pk).active)
                self.assertEqual(list(BnMembership.objects.filter(pk=main_link.pk).values()),primary_before)
                self.assertEqual(BnMembership.objects.get(pk=extra_link.pk).valid_to,today)
                self.assertEqual(list(Fund.objects.filter(pk=primary_fund.pk).values()),primary_fund_before)
                self.assertFalse(FinEntry.objects.exists())
