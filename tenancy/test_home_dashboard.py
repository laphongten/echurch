"""Home v5 integration regression, using the same non-bypass RLS test role pattern."""
import uuid
from contextlib import contextmanager
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from .context import tenant_transaction
from .models import TenantAccount, PermissionGroup, GroupPermission, AccessGrant
from .registration import activate_registration, begin_registration
User = get_user_model()

class HomeDashboardTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_home_test_" + uuid.uuid4().hex)
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE ROLE {self.role} NOLOGIN NOSUPERUSER NOBYPASSRLS")
        self.addCleanup(self.drop_role)
        with connection.cursor() as cursor:
            cursor.execute(f"GRANT USAGE ON SCHEMA public TO {self.role}")
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON accounts_user, tenancy_tenant, tenancy_tenantaccount, tenancy_registration, tenancy_permissiongroup, tenancy_grouppermission, tenancy_accessgrant, tenancy_auditevent, finance_fund, finance_fundversion, finance_fincategory, finance_finentry, finance_finentryrevision, finance_fundperiod, finance_fundadjustment, finance_entryreceipt, finance_fundtransfer, finance_transferreceipt, accounts_authsession, accounts_platformgrant, accounts_totpdevice, accounts_securityevent, accounts_authchallenge, accounts_ratebucket, accounts_recoverycode, tenancy_invitationroute, tenancy_invitation, tenancy_groupchangepreview, tenancy_registrationreview, tenancy_registrationevidence, tenancy_organizationunit, tenancy_churchstructure, tenancy_recoverycase, tenancy_recoveryevidence, tenancy_recoveryenrollment, tenancy_evidenceaction, tenancy_subgroup, tenancy_ageruleversion, tenancy_agerule, tenancy_person, tenancy_personcapacity, tenancy_memberstate, tenancy_personversion, tenancy_newbelieverperiod, tenancy_bnmembership, tenancy_subgroupmembership, tenancy_cpmembership, tenancy_baseattendance, tenancy_family, tenancy_familymember, tenancy_familyrepresentative, tenancy_familyversion, tenancy_privatefile, tenancy_personmerge, tenancy_ministryassignment, tenancy_accountpersonlink, tenancy_ministrywarning, tenancy_leadershipterm, tenancy_deaconmembership, tenancy_btsassignment, tenancy_btsrole, tenancy_deaconwarning, tenancy_unitofficerole, tenancy_unitofficeassignment, tenancy_unitofficewarning, tenancy_agecycle, tenancy_agecandidate, tenancy_agemove, tenancy_membermovement TO {self.role}")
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

    def pending(self, username, verified=True):
        email = username + "@example.com"
        return User.objects.create_user(
            username=username, email=email, is_active=False,
            verified_email=email if verified else "",
            verified_at=timezone.now() if verified else None,
        )

    def test_home_v5_projection_scope_and_direct_detail(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.test import Client
        from .models import Person, PersonCapacity, MemberState, PersonVersion

        owner, outsider = [self.pending("home-v5-"+k) for k in ("owner","other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Home fixture","Fixture").request_id,owner.pk).tenant_id
            other = activate_registration(begin_registration(outsider.pk,"Foreign home fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now, day = timezone.now(), timezone.localdate()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member = TenantAccount.objects.get(account=owner)
                group = PermissionGroup.objects.create(tenant_id=tid,name="Home fixture rights")
                for action, field in (("org.view",""),("person.view","identity"),
                                      ("person.view","state"),("audit.view","history")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant = AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
            def fixture(tenant, actor, label):
                with tenant_transaction(tenant):
                    person = Person.objects.create(tenant_id=tenant,full_name=label,normalized_name=label.lower(),
                        address="Fixture",gender="female",member_code="TH-HOME-1")
                    PersonCapacity.objects.create(tenant_id=tenant,person=person,kind="official",valid_from=day,actor=actor)
                    MemberState.objects.create(tenant_id=tenant,person=person,state="active",valid_from=day,actor=actor)
                    event = PersonVersion.objects.create(tenant_id=tenant,person=person,actor=actor,
                        action="intake",effective_on=day,sequence=1,after={"state":"active","phone":"private fixture"})
                    return person.pk, event.pk
            pid, event = fixture(tid,owner,"Visible home fixture")
            foreign_pid, foreign_event = fixture(other,outsider,"Foreign home person")
            client = Client()
            client.cookies["echurch_auth"] = raw
            page = client.get("/",secure=True)
            for heading in ("Truy cập nhanh","Tổng quan Hội Thánh","Thông tin Hội Thánh",
                            "Công việc cần xử lý","Sự kiện sắp tới","Hoạt động gần đây"):
                self.assertContains(page,heading)
            self.assertNotContains(page,"Foreign home person")
            self.assertNotContains(page,"private fixture")
            detail = client.get("/home/work/missing-birth/",secure=True,HTTP_ACCEPT="application/json")
            self.assertEqual(detail.status_code,200)
            self.assertEqual(detail.json()["count"],1)
            self.assertEqual(detail.json()["records"][0]["url"],f"/people/{pid}/")
            activity = client.get(f"/home/activity/{event}/",secure=True,HTTP_ACCEPT="application/json")
            self.assertContains(activity,"Visible home fixture")
            self.assertNotContains(activity,"private fixture")
            self.assertEqual(client.get(f"/home/activity/{foreign_event}/",secure=True).status_code,404)
            self.assertEqual(client.get("/home/work/not-a-rule/",secure=True).status_code,404)
            self.assertEqual(client.get("/home/work/?module=invalid",secure=True).status_code,400)
            csrf = Client(enforce_csrf_checks=True)
            csrf.cookies["echurch_auth"] = raw
            self.assertEqual(csrf.post("/home/profile/",{"name":"Changed"},secure=True).status_code,403)
            with tenant_transaction(tid):
                grant.revoked_at = timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(f"/home/activity/{event}/",secure=True).status_code,404)
            self.assertEqual(client.get("/home/work/missing-birth/",secure=True).status_code,404)

    def test_member_catalog_drafts_and_dedication_are_tenant_scoped(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.test import Client
        from .models import MemberMovement, Person, FamilyMember
        from .people import preview_intake, confirm_intake
        owner, outsider=[self.pending("member-v69-"+s) for s in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Member fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now,day=timezone.now(),timezone.localdate()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Member fixture rights")
                rights=[("org.view",""),("org.update",""),("person.create",""),("person.search","identity"),
                        ("person.search","spiritual"),("person.search","contact"),("person.edit_contact","contact"),
                        ("person.edit_spiritual","spiritual"),("family.view","family"),("family.manage","family"),("audit.view","history")]
                rights += [("person.view",f) for f in ("identity","state","spiritual","contact","family")]
                for action,field in rights:
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
            client=Client()
            client.cookies["echurch_auth"]=raw
            settings=client.get("/people/settings/",secure=True)
            self.assertContains(settings,"Tình trạng hôn nhân")
            self.assertEqual(client.post("/people/settings/",{"catalog":"marital","action":"toggle","id":"Độc thân"},secure=True).status_code,302)
            self.assertNotContains(client.get("/people/create/",secure=True),'value="Độc thân"')
            intake={"full_name":"Head fixture","gender":"male","address":"Family fixture address",
                    "state":"active","effective_on":day.isoformat(),"family_mode":"new"}
            head=confirm_intake(raw,intake,preview_intake(raw,intake)["token"])
            lookup=client.get("/people/changes/lookup/baby/?q=Head",secure=True)
            self.assertEqual(lookup.json()["people"][0]["id"],head)
            draft={"person":head,"occurred_on":day.isoformat(),"partner_name":"Partner fixture","venue":"home","note":"Review"}
            self.assertEqual(client.post("/people/changes/record/marriage/",draft,secure=True).status_code,302)
            with tenant_transaction(tid):
                record=MemberMovement.objects.get(event="marriage")
                self.assertEqual(record.status,"draft")
                self.assertEqual(Person.objects.get(pk=head).marital,"")
            child={"name":"Child fixture","birth":day.isoformat(),"gender":"female","head":head,"relation":"child","occurred_on":day.isoformat(),"note":""}
            preview=client.post("/people/changes/record/baby/",child,secure=True)
            self.assertEqual(preview.status_code,200)
            proof=preview.context["proof"]
            self.assertEqual(client.post("/people/changes/record/baby/",{**child,"proof":proof},secure=True).status_code,302)
            with tenant_transaction(tid):
                baby=MemberMovement.objects.get(event="baby")
                self.assertEqual(baby.status,"recorded")
                self.assertEqual(baby.person.address,"Family fixture address")
                self.assertEqual(FamilyMember.objects.get(person=baby.person,valid_to__isnull=True).relationship,"child")
                self.assertEqual(FamilyMember.objects.get(person=baby.person).family_id,FamilyMember.objects.get(person_id=head).family_id)
            with tenant_transaction(other):
                self.assertFalse(MemberMovement.objects.filter(pk=record.pk).exists())
                foreign=MemberMovement.objects.create(tenant_id=other,actor=outsider,event="prayer",occurred_on=day,payload={"participants":[]})
            self.assertEqual(client.get(f"/people/changes/detail/{foreign.pk}/",secure=True).status_code,403)
