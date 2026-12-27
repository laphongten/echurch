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
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON accounts_user, tenancy_tenant, tenancy_tenantaccount, tenancy_registration, tenancy_permissiongroup, tenancy_grouppermission, tenancy_accessgrant, tenancy_auditevent, finance_fund, finance_fundversion, finance_fincategory, finance_finentry, finance_finentryrevision, finance_fundperiod, finance_fundadjustment, finance_entryreceipt, finance_fundtransfer, finance_transferreceipt, accounts_authsession, accounts_platformgrant, accounts_totpdevice, accounts_securityevent, accounts_authchallenge, accounts_ratebucket, accounts_recoverycode, tenancy_invitationroute, tenancy_invitation, tenancy_groupchangepreview, tenancy_registrationreview, tenancy_registrationevidence, tenancy_organizationunit, tenancy_churchstructure, tenancy_recoverycase, tenancy_recoveryevidence, tenancy_recoveryenrollment, tenancy_evidenceaction, tenancy_subgroup, tenancy_ageruleversion, tenancy_agerule, tenancy_person, tenancy_personcapacity, tenancy_memberstate, tenancy_personversion, tenancy_newbelieverperiod, tenancy_bnmembership, tenancy_subgroupmembership, tenancy_cpmembership, tenancy_baseattendance, tenancy_family, tenancy_familymember, tenancy_familyrepresentative, tenancy_familyversion, tenancy_privatefile, tenancy_personmerge, tenancy_ministryassignment, tenancy_accountpersonlink, tenancy_ministrywarning, tenancy_leadershipterm, tenancy_deaconmembership, tenancy_btsassignment, tenancy_btsrole, tenancy_deaconwarning, tenancy_unitofficerole, tenancy_unitofficeassignment, tenancy_unitofficewarning, tenancy_agecycle, tenancy_agecandidate, tenancy_agemove TO {self.role}")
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
