"""PostgreSQL integration tests; run only in an isolated Django test DB."""
import uuid
from contextlib import contextmanager

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.test import TransactionTestCase

from .context import tenant_transaction
from .models import Tenant, TenantAccount


def check_browser_settings(case, pages, expected=None):
    """Render real HTTP responses in isolated Chrome, using the runner's WebDriver.
    No live application endpoint, new package, or production credentials.
    """
    import json
    import os
    from pathlib import Path
    import re
    import shutil
    import socket
    import subprocess
    import tempfile
    import time
    from urllib.request import build_opener, ProxyHandler, Request
    from urllib.error import URLError
    from django.conf import settings

    if os.environ.get("GITHUB_ACTIONS") != "true" and os.environ.get("ECHURCH_BROWSER_CHECK") != "1":
        return
    # The v4 workspace has a white header; registration and platform pages
    # retain the green header. Expectations come from the tested page, not
    # from whichever shell the response happens to render.
    workspace_headers = {
        "U01-error": False, "U02": False,
        "U03": True, "U04": True, "U05": True, "U06-preview": True,
        "U07": True, "U08": True, "U09-preview": True, "U10": True,
    }
    driver = shutil.which("chromedriver")
    if not driver and os.environ.get("CHROMEWEBDRIVER"):
        driver = str(Path(os.environ["CHROMEWEBDRIVER"]) / "chromedriver")
    case.assertTrue(driver and Path(driver).is_file(), "ChromeDriver required for CI browser regression")
    browser = shutil.which("google-chrome") or shutil.which("chromium")
    case.assertTrue(browser, "Chrome required for CI browser regression")
    css = (Path(settings.BASE_DIR) / "accounts/static/accounts/site.css").read_text(encoding="utf-8")
    opener = build_opener(ProxyHandler({}))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    def request(path, payload=None, method=None):
        body = None if payload is None else json.dumps(payload).encode()
        with opener.open(Request(base+path, data=body, method=method,
                                 headers={"Content-Type":"application/json"}), timeout=30) as response:
            return json.load(response)["value"]

    with tempfile.TemporaryDirectory(prefix="echurch-browser-") as folder:
        with subprocess.Popen([driver, f"--port={port}"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as process:
            session = None
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        case.fail("ChromeDriver exited before startup")
                    try:
                        if request("/status").get("ready"):
                            break
                    except (URLError, OSError):
                        pass
                    time.sleep(.1)
                else:
                    case.fail("ChromeDriver did not become ready")
                session = request("/session", {"capabilities":{"alwaysMatch":{
                    "browserName":"chrome", "goog:chromeOptions":{"binary":browser,
                    "args":["--headless=new","--no-first-run","--disable-background-networking",
                            "--disable-dev-shm-usage","--no-sandbox"]}}}})["sessionId"]
                route = "/session/" + session
                def script(js):
                    return request(route+"/execute/sync", {"script":js,"args":[]})
                def tab():
                    request(route+"/actions", {"actions":[{"type":"key","id":"keyboard","actions":[
                        {"type":"keyDown","value":"\ue004"},{"type":"keyUp","value":"\ue004"}]}]})
                for name, response in pages.items():
                    html, count = re.subn(r'<link rel="stylesheet" href="[^"]*accounts/site\.css">', 
                        lambda _: "<style>"+css+"</style>", response.content.decode("utf-8"))
                    case.assertEqual(count,1)
                    page = Path(folder)/f"{name}.html"
                    page.write_text(html, encoding="utf-8")
                    for width,height in ((1440,900),(390,844)):
                        request(route+"/goog/cdp/execute", {"cmd":"Emulation.setDeviceMetricsOverride",
                            "params":{"width":width,"height":height,"deviceScaleFactor":1,"mobile":width<600}})
                        request(route+"/url", {"url":page.as_uri()})
                        if expected is not None:
                            rendered = script("""
                                const root=document.documentElement, body=document.body;
                                const main=document.querySelector('main');
                                const header=document.querySelector('header.topbar');
                                return {width:innerWidth, overflow:root.scrollWidth>innerWidth,
                                  lang:root.lang, heading:!!document.querySelector('h1'),
                                  main:!!main, text:body.innerText.replace(/\s+/g,' '),
                                  background:getComputedStyle(body).backgroundColor,
                                  header:header?getComputedStyle(header).backgroundColor:null,
                                  workspaceHeader:!!header && header.classList.contains('workspace-topbar'),
                                  error:!!document.querySelector('#id_address_error'),
                                  smallButtons:[...document.querySelectorAll('button')].filter(e=>
                                    e.getBoundingClientRect().width>0 && e.getBoundingClientRect().height>0 &&
                                    e.getBoundingClientRect().height<44).length};
                            """)
                            with case.subTest(browser_page=name, viewport=width):
                                case.assertEqual(rendered["width"],width)
                                case.assertFalse(rendered["overflow"],f"{name} overflow at {width}px")
                                case.assertEqual(rendered["lang"],"vi")
                                case.assertTrue(rendered["heading"] and rendered["main"])
                                case.assertEqual(rendered["background"],"rgb(255, 255, 255)")
                                case.assertIn(name,workspace_headers,"Missing header expectation")
                                workspace_header=workspace_headers[name]
                                case.assertEqual(rendered["workspaceHeader"],workspace_header)
                                case.assertEqual(rendered["header"],
                                    "rgb(255, 255, 255)" if workspace_header else "rgb(2, 82, 69)")
                                case.assertEqual(rendered["smallButtons"],0)
                                if name=="U01-error":
                                    case.assertTrue(rendered["error"])
                                marker=expected[name]
                                if marker:
                                    case.assertIn(marker,rendered["text"])
                                tab()
                                focus=script("""const e=document.activeElement;
                                  return [e!==document.body,e.matches(':focus-visible'),
                                    parseFloat(getComputedStyle(e).outlineWidth),
                                    getComputedStyle(e).outlineColor];""")
                                case.assertTrue(focus[0] and focus[1],f"{name} keyboard focus")
                                case.assertGreaterEqual(focus[2],3)
                                case.assertIn(focus[3],["rgb(2, 82, 69)","rgb(255, 255, 255)"])
                                # Verify the next keyboard target on the header itself,
                                # with an outline and brand text contrasting its surface.
                                tab()
                                brand=script("""const e=document.activeElement;
                                  const style=getComputedStyle(e);
                                  return [e.matches('header.topbar .brand'),e.matches(':focus-visible'),
                                    parseFloat(style.outlineWidth),style.outlineColor,style.color];""")
                                header_foreground="rgb(2, 82, 69)" if workspace_header else "rgb(255, 255, 255)"
                                case.assertTrue(brand[0] and brand[1],f"{name} header keyboard focus")
                                case.assertGreaterEqual(brand[2],3)
                                case.assertEqual(brand[3:], [header_foreground,header_foreground])
                            continue
                        rendered = script("""
                            const rgb = e => getComputedStyle(e).backgroundColor;
                            const panel=document.querySelector('.panel'), header=document.querySelector('header');
                            const nav=document.querySelector('nav[aria-label="Các mục thiết lập"]');
                            const button=header.querySelector('button');
                            return {width:innerWidth, overflow:document.documentElement.scrollWidth>innerWidth,
                              background:rgb(document.body), surface:rgb(panel), header:rgb(header),
                              padding:getComputedStyle(panel).paddingLeft,
                              tabs:Array.from(nav.querySelectorAll('a'),a=>a.textContent),
                              active:nav.querySelector('[aria-current="page"]').textContent,
                              buttonHeight:button.getBoundingClientRect().height};
                        """)
                        case.assertEqual(rendered["width"],width)
                        case.assertFalse(rendered["overflow"],f"{name} overflow at {width}px")
                        case.assertEqual((rendered["background"],rendered["surface"],rendered["header"]),
                            ("rgb(255, 255, 255)","rgb(255, 255, 255)","rgb(255, 255, 255)"))
                        case.assertEqual(rendered["padding"],"16px" if width<600 else "24px")
                        case.assertEqual(rendered["tabs"],["Hội Thánh","Ban Ngành","Tài Chính","Phân quyền"])
                        case.assertEqual(rendered["active"],{"church":"Hội Thánh","departments":"Ban Ngành",
                            "finance":"Tài Chính","access":"Phân quyền"}[name])
                        case.assertGreaterEqual(rendered["buttonHeight"],44)
                        tab()
                        first=script("const e=document.activeElement;return [e.className,e.matches(':focus-visible'),getComputedStyle(e).outlineColor,getComputedStyle(e).outlineWidth];")
                        # The workspace starts with an accessible skip link, then the brand.
                        case.assertEqual(first,["skip-link",True,"rgb(2, 82, 69)","3px"])
                        tab()
                        brand=script("const e=document.activeElement;return [e.className,e.matches(':focus-visible'),getComputedStyle(e).outlineColor,getComputedStyle(e).outlineWidth];")
                        case.assertEqual(brand,["brand",True,"rgb(2, 82, 69)","3px"])
                        # The account menu and responsive sidebar precede the settings tabs.
                        # Verify actual sequential keyboard access without depending on link count.
                        for _ in range(40):
                            tab()
                            focused=script("""const e=document.activeElement;return [
                                !!e.closest('nav[aria-label="Các mục thiết lập"]'),
                                e.textContent.trim(),e.matches(':focus-visible'),
                                getComputedStyle(e).outlineColor,getComputedStyle(e).outlineWidth];""")
                            if focused[0]:
                                break
                        else:
                            case.fail("Settings tabs are unreachable by keyboard")
                        case.assertEqual(focused,[True,"Hội Thánh",True,"rgb(2, 82, 69)","3px"])
                        contrast=script("""
                            const lum = c => {const rgb=c.match(/\d+/g).slice(0,3).map(Number)
                              .map(v=>v/255).map(v=>v<=0.04045?v/12.92:((v+0.055)/1.055)**2.4);
                              return rgb[0]*0.2126+rgb[1]*0.7152+rgb[2]*0.0722;};
                            const ratio=(a,b)=>{a=lum(a);b=lum(b);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);};
                            const root=getComputedStyle(document.documentElement);
                            const primary=root.getPropertyValue('--color-primary'), secondary=root.getPropertyValue('--color-secondary');
                            const probe=document.createElement('span');document.body.append(probe);
                            const color=v=>{probe.style.color=v;return getComputedStyle(probe).color;};
                            return [ratio(color(primary),'rgb(255,255,255)'),
                              ratio(color(root.getPropertyValue('--color-text')),color(secondary)),
                              ratio(color(root.getPropertyValue('--color-border')),'rgb(255,255,255)')];
                        """)
                        case.assertGreaterEqual(contrast[0],4.5)
                        case.assertGreaterEqual(contrast[1],4.5)
                        case.assertGreaterEqual(contrast[2],3)
                if expected is None:
                    print("Browser U11: four rendered tabs x desktop/mobile, keyboard focus and contrast PASS")
            finally:
                try:
                    if session:
                        request("/session/"+session, method="DELETE")
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


class TenantRLSTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_rls_test_" + uuid.uuid4().hex)
        self.account = get_user_model().objects.create_user(username="fixture-a")
        self.account_b = get_user_model().objects.create_user(username="fixture-b")
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE ROLE {self.role} NOLOGIN NOSUPERUSER NOBYPASSRLS")
        self.addCleanup(self.drop_role)
        with connection.cursor() as cursor:
            cursor.execute(f"GRANT USAGE ON SCHEMA public TO {self.role}")
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON tenancy_tenant, tenancy_tenantaccount TO {self.role}")
            cursor.execute(f"GRANT USAGE, SELECT ON SEQUENCE tenancy_tenant_id_seq, tenancy_tenantaccount_id_seq TO {self.role}")
        with self.runtime():
            for pk, account in [(101, self.account), (102, self.account_b)]:
                with tenant_transaction(pk):
                    Tenant.objects.create(id=pk, name=f"Fixture {pk}", address="Fixture address")
                    TenantAccount.objects.create(tenant_id=pk, account=account, active=True)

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

    def test_excel_admission_bounds_workers_and_releases_on_commit_rollback(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Event
        from django.core.exceptions import ValidationError
        from django.db import connections
        from .context import admit_excel_work

        ready = Barrier(3, timeout=10)
        release_commit, release_rollback = Event(), Event()
        def hold(tenant, release, rollback):
            try:
                with self.runtime():
                    try:
                        with tenant_transaction(tenant):
                            admit_excel_work()
                            ready.wait()
                            if not release.wait(15):
                                raise RuntimeError("Fixture release timeout")
                            if rollback:
                                raise ValueError("Fixture rollback")
                    except ValueError:
                        if not rollback:
                            raise
            finally:
                connections.close_all()

        with self.assertRaises(PermissionDenied):
            admit_excel_work()
        with ThreadPoolExecutor(max_workers=2) as pool:
            a = pool.submit(hold, 101, release_commit, False)
            b = pool.submit(hold, 102, release_rollback, True)
            try:
                ready.wait()
                with self.runtime():
                    with self.assertRaisesMessage(ValidationError, "Vui lòng thử lại sau"):
                        with tenant_transaction(101):
                            admit_excel_work()
                    release_commit.set()
                    a.result(timeout=10)
                    with tenant_transaction(101):
                        admit_excel_work()
                    release_rollback.set()
                    b.result(timeout=10)
                    with tenant_transaction(102):
                        admit_excel_work()
            finally:
                release_commit.set()
                release_rollback.set()

    def test_scope_reads_and_reused_connection(self):
        with self.runtime():
            self.assertEqual(Tenant.objects.count(), 0)
            with tenant_transaction(101):
                self.assertEqual(list(Tenant.objects.values_list("id", flat=True)), [101])
                self.assertEqual(list(TenantAccount.objects.values_list("account_id", flat=True)), [self.account.pk])
                self.assertFalse(Tenant.objects.filter(pk=102).exists())
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM tenancy_tenant")
                    self.assertEqual(cursor.fetchall(), [(101,)])
            self.assertEqual(Tenant.objects.count(), 0)
            with tenant_transaction(102):
                self.assertEqual(list(Tenant.objects.values_list("id", flat=True)), [102])
            self.assertEqual(TenantAccount.objects.count(), 0)

    def test_invalid_context_denies_raw_reads(self):
        with self.runtime(), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('echurch.tenant_id', 'invalid', true)")
                cursor.execute("SELECT count(*) FROM tenancy_tenant")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_cross_tenant_write_is_denied(self):
        with self.runtime():
            with tenant_transaction(101):
                self.assertEqual(Tenant.objects.filter(pk=102).update(name="Denied"), 0)
            with self.assertRaises(DatabaseError):
                with tenant_transaction(101):
                    TenantAccount.objects.create(tenant_id=102, account=self.account)
            with tenant_transaction(102):
                self.assertEqual(Tenant.objects.get().name, "Fixture 102")

    def test_nested_scope_and_invalid_id_denied(self):
        with self.runtime():
            for value in (None, True, "101", -1, 0):
                with self.assertRaises(PermissionDenied):
                    with tenant_transaction(value):
                        pass
            with tenant_transaction(101):
                with self.assertRaises(PermissionDenied):
                    with tenant_transaction(102):
                        pass
                self.assertEqual(Tenant.objects.get().pk, 101)

    def test_context_reset_on_error(self):
        with self.runtime():
            with self.assertRaises(RuntimeError):
                with tenant_transaction(101):
                    raise RuntimeError("rollback")
            self.assertEqual(Tenant.objects.count(), 0)

    def test_privileged_role_rejected(self):
        with self.assertRaises(PermissionDenied):
            with tenant_transaction(101):
                pass

    def test_runtime_guard_covers_later_person_family_and_file_tables(self):
        from .context import TENANT_TABLES, require_runtime_role
        later=("tenancy_baseattendance","tenancy_family","tenancy_familymember",
               "tenancy_familyrepresentative","tenancy_familyversion","tenancy_privatefile",
               "tenancy_personmerge","tenancy_ministryassignment","tenancy_accountpersonlink","tenancy_ministrywarning","tenancy_leadershipterm","tenancy_deaconmembership","tenancy_btsassignment","tenancy_btsrole","tenancy_deaconwarning","tenancy_unitofficerole","tenancy_unitofficeassignment","tenancy_unitofficewarning","tenancy_agecycle","tenancy_agecandidate","tenancy_agemove")
        self.assertTrue(set(later).issubset(TENANT_TABLES))
        with self.runtime():
            require_runtime_role()
        # DDL is restricted to the isolated test DB and rolled back after
        # each probe. Exercise both RLS flags, never alter live tables.
        for table in later:
            for change in ("NO FORCE ROW LEVEL SECURITY","DISABLE ROW LEVEL SECURITY"):
                with self.subTest(table=table,change=change), transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("ALTER TABLE "+connection.ops.quote_name(table)+" "+change)
                    with self.runtime():
                        with self.assertRaises(PermissionDenied):
                            require_runtime_role()
                    transaction.set_rollback(True)
        with self.runtime():
            require_runtime_role()


from django.db import IntegrityError
from finance.models import Fund
from accounts.models import User
from .models import AccessGrant, GroupPermission, PermissionGroup, Registration
from .registration import ADMIN_ACTIONS, activate_registration, begin_registration
from django.utils import timezone
from unittest.mock import patch


class RegistrationTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_registration_test_" + uuid.uuid4().hex)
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

    def test_account_person_link_and_pastor_finance_guard(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import AccountPersonLink, Person, PersonCapacity, MinistryAssignment, AuditEvent, PersonMerge
        from .account_person_link import preview, confirm, canonical_id
        from .grants import create_business_group, create_grant
        from .scope_policy import Scope, scoped_access, require_finance_identity, FINANCE_WRITE_ACTIONS
        from .access import Principal

        owner, worker, stranger = [self.pending("account-person-"+k) for k in ("owner","worker","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Identity fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Other identity fixture","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                worker.active_tenant_id=tid
                worker.account_state=User.State.ACTIVE
                worker.is_active=True
                worker.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=worker,active=True)
                owner_member=TenantAccount.objects.get(account=owner)
                pastor=Person.objects.create(tenant_id=tid,full_name="Pastor fixture",normalized_name="pastor fixture")
                ordinary=Person.objects.create(tenant_id=tid,full_name="Worker fixture",normalized_name="worker fixture")
                alias=Person.objects.create(tenant_id=tid,full_name="Alias fixture",normalized_name="alias fixture")
                for person in (pastor,ordinary,alias):
                    PersonCapacity.objects.create(tenant_id=tid,person=person,kind="external",valid_from=timezone.localdate(),actor=owner)
                role=MinistryAssignment.objects.create(tenant_id=tid,person=pastor,kind="pastor",
                    valid_from=timezone.localdate(),actor=owner)
                fixed=Fund.objects.get(kind="self_support")
                from .models import OrganizationUnit
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Independent fixture")
                unit_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Unit fixture")
                # Both principals must be denied ambiguous church writes until verified.
                op=Principal(worker.pk,tid,member.pk,False)
                admin=Principal(owner.pk,tid,owner_member.pk,True)
                with self.assertRaises(PermissionDenied):
                    require_finance_identity(admin,fixed,"finance.create")
                require_finance_identity(admin,unit_fund,"finance.create")
                require_finance_identity(admin,fixed,"finance.view")
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name="Foreign fixture",normalized_name="foreign fixture")
                foreign_member=TenantAccount.objects.get(account=stranger)
            op_raw,op_digest=new_token()
            AuthSession.objects.create(account=worker,digest=op_digest,epoch=worker.session_epoch,created_at=now,last_seen=now)
            data={"member_id":owner_member.pk,"person_id":pastor.pk,"reason":"Verified fixture","confirmed":"on"}
            with self.assertRaises(PermissionDenied):
                preview(op_raw,data)
            with self.assertRaises(PermissionDenied):
                preview(raw,data)
            # Grant explicit identity read/search using an existing business group.
            # Bootstrap admin cannot grant itself business rights; seed only
            # the isolated fixture to exercise the policy with explicit tuples.
            with tenant_transaction(tid):
                group=PermissionGroup.objects.create(tenant_id=tid,name="Identity fixture group",church_admin=False)
                for action in ("person.view","person.search"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="identity")
                AccessGrant.objects.create(tenant_id=tid,member=owner_member,group=group,issuer=owner,starts_at=now)
                finance_group=PermissionGroup.objects.create(tenant_id=tid,name="Finance fixture group",scope_types=["fund"])
                for action in ("finance.create","finance.view"):
                    GroupPermission.objects.create(tenant_id=tid,group=finance_group,action_code=action,field_group="")
                for target_member,target_fund in ((owner_member,fixed),(owner_member,unit_fund),(member,fixed)):
                    AccessGrant.objects.create(tenant_id=tid,member=target_member,group=finance_group,
                        issuer=owner,starts_at=now,scope_type="fund",scope_fund=target_fund)
                grants=list(AccessGrant.objects.order_by("pk").values())
            with self.assertRaises(PermissionDenied):
                preview(raw,dict(data,person_id=foreign.pk))
            with self.assertRaises(PermissionDenied):
                preview(raw,dict(data,member_id=foreign_member.pk))
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            limited=Client()
            limited.cookies["echurch_auth"]=op_raw
            url=f"/settings/access/members/{owner_member.pk}/person-link/"
            self.assertEqual(limited.get(url,secure=True).status_code,403)
            self.assertEqual(client.get(f"/settings/access/members/{foreign_member.pk}/person-link/",secure=True).status_code,403)
            self.assertContains(client.get("/settings/access/",secure=True),url)
            self.assertContains(client.get(url,secure=True),"Quản nhiệm hiện hành chưa có liên kết")
            self.assertNotContains(client.post(url,{"stage":"pick","q":"Foreign fixture"},secure=True),"Foreign fixture")
            self.assertContains(client.post(url,{"stage":"pick","q":"Pastor fixture"},secure=True),"Pastor fixture")
            payload={k:v for k,v in data.items() if k!="member_id"}
            response=client.post(url,dict(payload,stage="preview"),secure=True)
            self.assertContains(response,"Xem trước — chưa lưu")
            token=response.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(AccountPersonLink.objects.exists())
            with self.assertRaises(ValidationError):
                confirm(raw,dict(data,reason="Changed fixture"),token)
            csrf=Client(enforce_csrf_checks=True)
            csrf.cookies["echurch_auth"]=raw
            self.assertEqual(csrf.post(url,dict(payload,stage="confirm",preview=token),secure=True).status_code,403)
            self.assertRedirects(client.post(url,dict(payload,stage="confirm",preview=token),secure=True),url,fetch_redirect_response=False)
            with tenant_transaction(tid):
                link=AccountPersonLink.objects.get(member=owner_member).pk
            self.assertContains(client.get(url,secure=True),"Đã liên kết")
            self.assertNotContains(client.get(url,secure=True),"Quản nhiệm hiện hành chưa có liên kết")
            self.assertEqual(client.post(url,dict(payload,stage="unlink"),secure=True).status_code,400)
            self.assertEqual(client.post(url,dict(payload,stage="preview",person_id=ordinary.pk),secure=True).status_code,400)
            with self.assertRaises(ValidationError):
                confirm(raw,data,token)
            with self.assertRaises(ValidationError):
                preview(raw,dict(data,member_id=member.pk))
            with tenant_transaction(tid):
                self.assertEqual(AccountPersonLink.objects.get(pk=link).person_id,pastor.pk)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                self.assertTrue(AuditEvent.objects.filter(action="access.person_link",object_id=str(link)).exists())
                for action in FINANCE_WRITE_ACTIONS:
                    with self.assertRaises(PermissionDenied):
                        require_finance_identity(admin,fixed,action)
                require_finance_identity(op,fixed,"finance.create")
                require_finance_identity(admin,unit_fund,"finance.create")
                require_finance_identity(admin,fixed,"finance.monitor")
            with self.assertRaises(PermissionDenied):
                with scoped_access(raw,Scope("fund",fixed.pk),"finance.create",business_guard=lambda fund: True):
                    self.fail("Pastor cannot bypass restriction with explicit grant")
            with scoped_access(raw,Scope("fund",fixed.pk),"finance.view",business_guard=lambda fund: True):
                pass
            with scoped_access(raw,Scope("fund",unit_fund.pk),"finance.create",business_guard=lambda fund: True):
                pass
            with scoped_access(op_raw,Scope("fund",fixed.pk),"finance.create",business_guard=lambda fund: True):
                pass
            with self.assertRaises(PermissionDenied):
                with scoped_access(op_raw,Scope("fund",unit_fund.pk),"finance.create",business_guard=lambda fund: True):
                    self.fail("No implicit grant")
            # TC-BCS-04d: a linked, current church treasurer still requires exact unit fund grants.
            from .models import MemberState, DeaconMembership, BtsAssignment
            from finance.models import FinCategory, FinEntry
            from finance.ledger import preview_entry, confirm_entry
            with tenant_transaction(tid):
                today=timezone.localdate()
                treasurer_person=Person.objects.create(tenant_id=tid,full_name="Treasurer fixture",
                    normalized_name="treasurer fixture",member_code="TH-TREASURER",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=treasurer_person,kind="official",valid_from=today,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=treasurer_person,state="active",valid_from=today,actor=owner)
                deacon=DeaconMembership.objects.create(tenant_id=tid,person=treasurer_person,valid_from=today,actor=owner)
                BtsAssignment.objects.create(tenant_id=tid,deacon=deacon,kind="treasurer",valid_from=today,actor=owner)
                AccountPersonLink.objects.create(tenant_id=tid,member=member,person=treasurer_person,actor=owner,reason="Fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Treasurer BN fixture")
                bn_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=bn,name=bn.name,start_date=today)
                fixed.start_date=today
                fixed.save(update_fields=["start_date"])
                unit_fund.start_date=today
                unit_fund.save(update_fields=["start_date"])
                cats={f.pk:FinCategory.objects.create(tenant_id=tid,fund=f,kind="income",name="Treasurer receipt")
                      for f in (fixed,unit_fund,bn_fund)}
                before_units=list(FinEntry.objects.filter(fund__in=(unit_fund,bn_fund)).values())
            def receipt_data(f):
                return {"request_id":str(uuid.uuid4()),"event_date":today.isoformat(),"kind":"income",
                    "category_id":cats[f.pk].pk,"amount":1,"method":"cash","content":"Fixture"}
            payload=receipt_data(fixed)
            receipt=confirm_entry(op_raw,fixed.pk,payload,preview_entry(op_raw,fixed.pk,payload)["token"])
            for f in (unit_fund,bn_fund):
                with self.assertRaises(PermissionDenied):
                    preview_entry(op_raw,f.pk,receipt_data(f))
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.get(pk=receipt).fund_id,fixed.pk)
                self.assertEqual(list(FinEntry.objects.filter(fund__in=(unit_fund,bn_fund)).values()),before_units)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                AccountPersonLink.objects.create(tenant_id=tid,member=member,person=foreign,actor=owner,reason="Denied fixture")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                AccountPersonLink.objects.create(tenant_id=tid,member=foreign_member,person=ordinary,actor=owner,reason="Denied fixture")
            with tenant_transaction(other):
                self.assertFalse(AccountPersonLink.objects.exists())
            with tenant_transaction(tid):
                # Preserve identity through the immutable merge alias and a
                # changed assignment source; no link rewrite is needed.
                PersonMerge.objects.create(tenant_id=tid,canonical=alias,duplicate=pastor,actor=owner,
                    effective_on=timezone.localdate())
                role.valid_to=timezone.localdate()
                role.to_sequence=2
                role.save(update_fields=["valid_to","to_sequence"])
                MinistryAssignment.objects.create(tenant_id=tid,person=alias,kind="pastor",
                    valid_from=timezone.localdate(),from_sequence=2,actor=owner)
                self.assertEqual(canonical_id(tid,pastor.pk),alias.pk)
                with self.assertRaises(PermissionDenied):
                    require_finance_identity(admin,fixed,"finance.edit")
                AccessGrant.objects.filter(member=owner_member,scope_type="fund",scope_fund=fixed).update(revoked_at=timezone.now())
            from finance.reports import fund_report
            with self.assertRaises(PermissionDenied):
                fund_report(raw,fixed.pk)
            # The linked pastor retains identity but has no implicit read grant.
            self.assertFalse(AccountPersonLink.objects.exists())

    def test_ministry_warning_source_and_review(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from django.test import Client
        from .models import Person, PersonCapacity, MemberState, PersonVersion, MinistryAssignment, MinistryWarning, AuditEvent
        from .ministry import record_state_warnings, preview_warning, confirm_warning
        from .people import preview_edit, confirm_edit

        owner, outsider = [self.pending("warning-fixture-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Warning fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other warning fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Warning fixture rights")
                for action,field in (("org.view",""),("leadership.review",""),("person.view","identity"),("person.view","state"),("person.view","state_reason"),("person.edit_state","state"),("person.edit_state","state_reason")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                person=Person.objects.create(tenant_id=tid,full_name="Warning source",normalized_name="warning source",member_code="TH-WARN-1",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=person,kind="official",valid_from=day,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=person,state="active",valid_from=day,actor=owner)
                PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,action="intake",effective_on=day,sequence=1)
                role=MinistryAssignment.objects.create(tenant_id=tid,person=person,kind="pastor",valid_from=day,actor=owner)
            state_data={"effective_on":day.isoformat(),"state":"inactive","reason":"Fixture"}
            confirm_edit(raw,person.pk,"state",state_data,preview_edit(raw,person.pk,"state",state_data)["token"])
            with tenant_transaction(tid):
                event=PersonVersion.objects.get(person=person,action="person.state")
                self.assertEqual(MinistryWarning.objects.filter(cause_event=event).count(),1)
                record_state_warnings(event)
                warning=MinistryWarning.objects.get(assignment=role)
                grants=list(AccessGrant.objects.order_by("pk").values())
                self.assertEqual(MinistryWarning.objects.count(),1)
                self.assertIsNone(MinistryAssignment.objects.get(pk=role.pk).valid_to)
            with tenant_transaction(other):
                self.assertFalse(MinistryWarning.objects.exists())
            client=Client()
            client.cookies["echurch_auth"]=raw
            self.assertContains(client.get("/ministry/",secure=True),"Cảnh báo chức vụ chưa xử lý")
            data={"resolution":"Đã rà soát fixture"}
            response=client.post("/ministry/",dict(data,stage="warning_preview",warning_id=warning.pk),secure=True)
            self.assertContains(response,"Xem trước xử lý cảnh báo")
            token=response.context["warning_preview"]["token"]
            with tenant_transaction(tid):
                self.assertIsNone(MinistryWarning.objects.get(pk=warning.pk).resolved_at)
            with self.assertRaises(ValidationError):
                confirm_warning(raw,warning.pk,{"resolution":"Changed"},token)
            self.assertRedirects(client.post("/ministry/",dict(data,stage="warning_confirm",warning_id=warning.pk,preview=token),secure=True),
                "/ministry/",fetch_redirect_response=False)
            with tenant_transaction(tid):
                self.assertEqual(MinistryWarning.objects.get(pk=warning.pk).resolved_by_id,owner.pk)
                self.assertIsNone(MinistryAssignment.objects.get(pk=role.pk).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                self.assertTrue(AuditEvent.objects.filter(action="leadership.review",object_id=str(warning.pk)).exists())
            state_data={"effective_on":day.isoformat(),"state":"deceased"}
            confirm_edit(raw,person.pk,"state",state_data,preview_edit(raw,person.pk,"state",state_data)["token"])
            with tenant_transaction(tid):
                pending=MinistryWarning.objects.get(assignment=role,kind="deceased")
            with self.assertRaises(ValidationError):
                preview_warning(raw,pending.pk,data)
            with tenant_transaction(tid):
                role.valid_to=day
                role.to_sequence=4
                role.save(update_fields=["valid_to","to_sequence"])
            token=preview_warning(raw,pending.pk,data)["token"]
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm_warning(raw,pending.pk,data,token)
            with tenant_transaction(tid):
                self.assertIsNone(MinistryWarning.objects.get(pk=pending.pk).resolved_at)

    def test_deacon_warning_source_and_term_reminders(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import (Person, PersonCapacity, MemberState, PersonVersion, LeadershipTerm,
            DeaconMembership, BtsAssignment, DeaconWarning, AuditEvent, OrganizationUnit,
            UnitOfficeAssignment, UnitOfficeWarning)
        from .church_leadership import (record_deacon_warnings, review_queue, preview_warning,
            confirm_warning, preview, confirm)
        from .people import preview_edit, confirm_edit
        from .unit_offices import (preview as unit_preview, confirm as unit_confirm,
            pick_sources, preview_warning as unit_preview_warning)

        owner, outsider = [self.pending("deacon-warning-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Deacon review fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other deacon review fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            day=timezone.localdate()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Deacon review fixture rights")
                for action,field in (("org.view",""),("leadership.review",""),("leadership.end",""),
                    ("leadership.assign",""),("person.search","identity"),
                    ("person.view","identity"),("person.view","state"),("person.view","state_reason"),
                    ("person.edit_state","state"),("person.edit_state","state_reason")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                person=Person.objects.create(tenant_id=tid,full_name="Deacon review source",normalized_name="deacon review source",
                    member_code="TH-WARN-BCS",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=person,kind="official",valid_from=day,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=person,state="active",valid_from=day,actor=owner)
                PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,action="intake",effective_on=day,sequence=1)
                term=LeadershipTerm.objects.create(tenant_id=tid,name="Due term",starts_on=day,
                    expected_end=day+timedelta(days=1),notice_on=day,actor=owner)
                future=LeadershipTerm.objects.create(tenant_id=tid,name="No current members",starts_on=day,
                    expected_end=day,actor=owner)
                deacon=DeaconMembership.objects.create(tenant_id=tid,person=person,term=term,valid_from=day,actor=owner)
                office=BtsAssignment.objects.create(tenant_id=tid,deacon=deacon,kind="secretary",valid_from=day,actor=owner)
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Deacon HN fixture")
                dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="Deacon DN fixture")
                grants=list(AccessGrant.objects.order_by("pk").values())
            base_assignments=[]
            for unit in (hn,dn):
                d={"person_id":person.pk,"kind":"head","effective_on":day}
                base_assignments.append(unit_confirm(raw,unit.pk,"assign",None,d,
                    unit_preview(raw,unit.pk,"assign",None,d)["token"]))
            self.assertEqual([row["id"] for row in review_queue(raw)["terms"]],[term.pk])
            self.assertFalse(review_queue(raw)["warnings"])
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            self.assertEqual(client.get("/leadership/?history=1",secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="audit.view",field_group="history")
            self.assertContains(client.get("/leadership/?history=1",secure=True),"Chưa có cảnh báo đã xử lý.")
            def edit_state(state,reason=""):
                d={"effective_on":day.isoformat(),"state":state,"reason":reason}
                return confirm_edit(raw,person.pk,"state",d,preview_edit(raw,person.pk,"state",d)["token"])
            edit_state("inactive","Fixture")
            with tenant_transaction(tid):
                warning=DeaconWarning.objects.get(deacon=deacon,kind="inactive")
                record_deacon_warnings(warning.cause_event)
                self.assertEqual(DeaconWarning.objects.count(),1)
                self.assertEqual([row["id"] for row in warning.affected_offices],[office.pk])
                self.assertIsNone(DeaconMembership.objects.get(pk=deacon.pk).valid_to)
                self.assertIsNone(BtsAssignment.objects.get(pk=office.pk).valid_to)
                self.assertEqual(UnitOfficeWarning.objects.filter(assignment_id__in=base_assignments,kind="inactive").count(),2)
            self.assertEqual([row["pk"] for row in pick_sources(raw,hn.pk,person.member_code)],[person.pk])
            with tenant_transaction(other):
                self.assertFalse(DeaconWarning.objects.exists())
                self.assertFalse(UnitOfficeWarning.objects.exists())
            self.assertEqual([row["id"] for row in review_queue(raw)["warnings"]],[warning.pk])
            data={"resolution":"Rà soát fixture"}
            token=preview_warning(raw,warning.pk,data)["token"]
            with self.assertRaises(ValidationError):
                confirm_warning(raw,warning.pk,{"resolution":"Changed"},token)
            current=client.get("/leadership/",secure=True)
            self.assertContains(current,"BTS tại thời điểm cảnh báo: Thư ký Hội Thánh")
            history=client.get("/leadership/?history=1",secure=True)
            self.assertNotContains(history,"Ngưng sinh hoạt")
            self.assertEqual(client.post("/leadership/?history=1",{"stage":"preview","operation":"warning",
                "target_id":warning.pk,**data},secure=True).status_code,403)
            response=client.post("/leadership/",{"stage":"preview","operation":"warning","target_id":warning.pk,**data},secure=True)
            self.assertContains(response,"BTS tại thời điểm cảnh báo: Thư ký Hội Thánh")
            with tenant_transaction(tid):
                self.assertIsNone(DeaconWarning.objects.get(pk=warning.pk).resolved_at)
            fields=dict(response.context["confirmation_fields"])
            fields.update(stage="confirm",operation="warning",target_id=warning.pk,preview=response.context["preview"]["token"])
            self.assertRedirects(client.post("/leadership/",fields,secure=True),"/leadership/",fetch_redirect_response=False)
            self.assertFalse(review_queue(raw)["warnings"])
            history=client.get("/leadership/?history=1",secure=True)
            self.assertContains(history,"Lịch sử cảnh báo đã xử lý")
            self.assertContains(history,"Rà soát fixture")
            self.assertContains(history,"BTS tại thời điểm cảnh báo: Thư ký Hội Thánh")
            self.assertNotContains(client.get("/leadership/",secure=True),"Rà soát fixture")
            with self.assertRaises(PermissionDenied):
                confirm_warning(raw,warning.pk,data,token)
            with self.assertRaises(PermissionDenied):
                preview_warning(raw,999999,data)
            edit_state("deceased")
            self.assertEqual(pick_sources(raw,hn.pk,person.member_code),[])
            with tenant_transaction(tid):
                dead=DeaconWarning.objects.get(deacon=deacon,kind="deceased")
                self.assertIsNone(DeaconMembership.objects.get(pk=deacon.pk).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            with self.assertRaises(ValidationError):
                preview_warning(raw,dead.pk,data)
            blocked=client.post("/leadership/",{"stage":"preview","operation":"warning",
                "target_id":dead.pk,"resolution":"Giữ lại nội dung thử"},secure=True)
            self.assertContains(blocked,">Giữ lại nội dung thử</textarea>",status_code=400)
            self.assertNotContains(blocked,"Xác nhận lưu",status_code=400)
            end={"effective_on":day}
            proof=preview(raw,"end_deacon",deacon.pk,end)
            self.assertEqual([row["id"] for row in proof["closing"]],[office.pk])
            confirm(raw,"end_deacon",deacon.pk,end,proof["token"])
            with tenant_transaction(tid):
                self.assertEqual(UnitOfficeWarning.objects.filter(assignment_id__in=base_assignments,kind="deceased").count(),2)
                self.assertEqual(UnitOfficeWarning.objects.filter(assignment_id__in=base_assignments,kind="service_end").count(),2)
                self.assertEqual(UnitOfficeAssignment.objects.filter(pk__in=base_assignments,valid_to__isnull=True).count(),2)
                base_warning=UnitOfficeWarning.objects.get(assignment_id=base_assignments[0],kind="service_end")
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            with self.assertRaises(ValidationError):
                unit_preview_warning(raw,hn.pk,base_warning.pk,data)
            self.assertFalse(review_queue(raw)["terms"])
            token=preview_warning(raw,dead.pk,data)["token"]
            history=client.get("/leadership/?history=1",secure=True)
            self.assertContains(history,"Rà soát fixture")
            self.assertContains(history,"Giai đoạn BCS: Đã kết thúc")
            self.assertNotContains(history,"Qua đời")
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm_warning(raw,dead.pk,data,token)
            self.assertEqual(client.get("/leadership/?history=1",secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertIsNone(DeaconWarning.objects.get(pk=dead.pk).resolved_at)
                self.assertTrue(AuditEvent.objects.filter(object_kind="deacon_warning",object_id=str(warning.pk)).exists())

    def test_church_leadership_election_and_office_lifecycle(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import Person, PersonCapacity, MemberState, PersonVersion, LeadershipTerm, DeaconMembership, BtsAssignment, BtsRole, AuditEvent
        from .church_leadership import preview, confirm, configured_titles, preview_office_batch, confirm_office_batch

        owner, outsider = [self.pending("church-leadership-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Leadership fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Foreign leadership fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            day=timezone.localdate()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Leadership fixture rights")
                for action,field in (("org.view",""),("leadership.assign",""),("leadership.end",""),
                    ("person.view","identity"),("person.search","identity"),("person.view","state")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                people=[]
                for index,state in enumerate(("active","active","active","inactive","external")):
                    person=Person.objects.create(tenant_id=tid,full_name=f"Leadership fixture {index}",
                        normalized_name=f"leadership fixture {index}",address="Fixture",gender="female",
                        member_code=f"TH-LEAD-{index}" if state!="external" else None)
                    PersonCapacity.objects.create(tenant_id=tid,person=person,kind="external" if state=="external" else "official",
                        valid_from=day,actor=owner)
                    if state!="external":
                        MemberState.objects.create(tenant_id=tid,person=person,state=state,valid_from=day,actor=owner,
                            reason="Fixture inactive" if state=="inactive" else "")
                    PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,action="intake",
                        effective_on=day,sequence=1)
                    people.append(person)
                grants=list(AccessGrant.objects.order_by("pk").values())
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name="Foreign fixture",normalized_name="foreign fixture")
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            browser_page=client.get("/leadership/",secure=True)
            self.assertContains(browser_page,"Danh sách Chấp sự")
            check_browser_settings(self,{"U07":browser_page},{"U07":"Danh sách Chấp sự"})
            self.assertContains(client.get("/leadership/",secure=True),"Chấp sự hiện hành: 0")
            self.assertContains(client.get("/",secure=True),"Ban Chấp Sự / Ban Trị Sự")
            self.assertEqual(client.get("/leadership/?history=1",secure=True).status_code,403)
            csrf_client=Client(enforce_csrf_checks=True)
            csrf_client.cookies["echurch_auth"]=raw
            self.assertEqual(csrf_client.post("/leadership/",{"stage":"pick","q":"TH-LEAD-0"},secure=True).status_code,403)
            picked=client.post("/leadership/",{"stage":"pick","q":"TH-LEAD-0"},secure=True)
            self.assertContains(picked,"Leadership fixture 0")
            self.assertNotContains(picked,"Leadership fixture 1")
            multi=client.post("/leadership/",{"stage":"pick","q":"TH-LEAD-0\nTH-LEAD-1"},secure=True)
            self.assertContains(multi,"Leadership fixture 0")
            self.assertContains(multi,"Leadership fixture 1")
            self.assertContains(client.post("/leadership/",{"stage":"pick","q":"TH-LEAD-3"},secure=True),
                "Không tìm thấy Tín Hữu đủ điều kiện")
            def run(operation,target,data):
                result=preview(raw,operation,target,data)
                return confirm(raw,operation,target,data,result["token"])
            term_data={"name":"Term fixture","starts_on":day}
            term=run("term",None,term_data)[0]
            with self.assertRaises(ValidationError):
                run("term",None,term_data)
            def election(*members,term_id=term):
                return {"people":" ".join(str(person.pk) for person in members),"term_id":term_id,
                    "effective_on":day,"elected":"on"}
            for bad in (people[3],people[4]):
                with self.assertRaises(ValidationError):
                    preview(raw,"elect",None,election(people[0],bad))
            with self.assertRaises(PermissionDenied):
                preview(raw,"elect",None,election(foreign))
            with self.assertRaises(ValidationError) as errors:
                preview(raw,"elect",None,election(people[3],people[4]))
            self.assertEqual(len(errors.exception.messages),2)
            data=election(*people[:2])
            token=preview(raw,"elect",None,data)["token"]
            # TC-BCS-02f: only recorded election outcomes, never electronic ballot operations.
            for operation in ("vote","ballot","cast_vote"):
                with self.assertRaises(ValidationError):
                    preview(raw,operation,None,data)
                with self.assertRaises(ValidationError):
                    confirm(raw,operation,None,data,token)
            with self.assertRaises(ValidationError):
                preview(raw,"elect",None,dict(data,votes=1))
            with tenant_transaction(tid):
                self.assertFalse(DeaconMembership.objects.exists())
            with self.assertRaises(ValidationError):
                confirm(raw,"elect",None,election(people[0],people[2]),token)
            election_preview=client.post("/leadership/",{"stage":"preview","operation":"elect",
                "people":[people[0].pk,people[1].pk],"term_id":term,"effective_on":day,"elected":"on"},secure=True)
            self.assertContains(election_preview,"Xác nhận lưu")
            with tenant_transaction(tid):
                self.assertFalse(DeaconMembership.objects.exists())
            one,two=confirm(raw,"elect",None,data,token)
            self.assertContains(client.get("/leadership/",secure=True),"Chấp sự hiện hành: 2")
            from tenancy.organization import profile
            self.assertEqual(set(profile(raw)["personnel"]["deacons"]),{"Leadership fixture 0","Leadership fixture 1"})
            self.assertContains(client.get("/leadership/",secure=True),"Chấp sự Leadership fixture 0")
            with self.assertRaises(ValidationError):
                run("elect",None,election(people[0]))
            def office(member_id,kind,title=""):
                return {"deacon_id":member_id,"kind":kind,"title":title,"effective_on":day,"elected":"on"}
            secretary=run("assign_office",None,office(one,"secretary"))[0]
            with self.assertRaises(ValidationError):
                run("assign_office",None,office(two,"secretary"))
            with self.assertRaises(ValidationError):
                run("assign_office",None,office(one,"treasurer"))
            treasurer=run("assign_office",None,office(two,"treasurer"))[0]
            self.assertEqual({(row["title"],row["name"]) for row in profile(raw)["personnel"]["offices"]},
                {("Thư ký Hội Thánh","Leadership fixture 0"),("Thủ quỹ Hội Thánh","Leadership fixture 1")})
            self.assertContains(client.get("/settings/church/",secure=True),"Thư ký Hội Thánh — Leadership fixture 0")
            with self.assertRaises(PermissionDenied):
                run("assign_office",None,office(999999,"additional","Fixture"))
            with self.assertRaises(ValidationError):
                run("assign_office",None,office(one,"additional","Ủy viên fixture"))
            with self.assertRaises(ValidationError):
                run("role",None,{"name":"Thư ký Hội Thánh"})
            role=run("role",None,{"name":"Ủy viên fixture"})[0]
            run("role",None,{"name":"Phó thư ký fixture"})
            with self.assertRaises(ValidationError):
                run("role",None,{"name":"ỦY VIÊN FIXTURE"})
            self.assertEqual(len(configured_titles(raw)),2)
            with tenant_transaction(other):
                self.assertFalse(BtsRole.objects.exists())
            import json
            def batch(*rows):
                return {"rows":json.dumps(rows),"effective_on":day,"elected":"on"}
            invalid=batch({"deacon_id":one,"kind":"additional","title":"Unconfigured"},
                {"deacon_id":two,"kind":"additional","title":"Also unconfigured"})
            with self.assertRaises(ValidationError) as failure:
                preview_office_batch(raw,invalid)
            self.assertEqual(len(failure.exception.messages),2)
            invalid_http=client.post("/leadership/",{"stage":"preview","operation":"batch_office",
                "batch_role":[f"{one}|secretary|",f"{two}|treasurer|"],"effective_on":day,"elected":"on"},secure=True)
            self.assertContains(invalid_http,"<details open><summary>Ghi chức danh BTS hàng loạt",status_code=400)
            self.assertContains(invalid_http,f'name="batch_role" value="{one}|secretary|" checked',status_code=400)
            self.assertContains(invalid_http,f'name="batch_role" value="{two}|treasurer|" checked',status_code=400)
            with tenant_transaction(tid):
                self.assertEqual(BtsAssignment.objects.count(),2)
            row_one={"deacon_id":one,"kind":"additional","title":"Ủy viên fixture"}
            row_two={"deacon_id":two,"kind":"additional","title":"ỦY VIÊN FIXTURE"}
            with self.assertRaises(ValidationError):
                preview_office_batch(raw,batch(row_one,row_one))
            data=batch(row_one,row_two)
            token=preview_office_batch(raw,data)["token"]
            with tenant_transaction(tid):
                self.assertEqual(BtsAssignment.objects.count(),2)
            with self.assertRaises(ValidationError):
                confirm_office_batch(raw,batch(row_one),token)
            batch_page=client.get("/leadership/",secure=True)
            self.assertContains(batch_page,"Ghi chức danh BTS hàng loạt")
            batch_response=client.post("/leadership/",{"stage":"preview","operation":"batch_office",
                "batch_role":[f"{one}|additional|Ủy viên fixture",f"{two}|additional|Ủy viên fixture"],
                "effective_on":day,"elected":"on"},secure=True)
            self.assertContains(batch_response,"Xác nhận lưu")
            self.assertEqual(len(batch_response.context["preview"]["rows"]),2)
            with tenant_transaction(tid):
                self.assertEqual(BtsAssignment.objects.count(),2)
            batch_confirm=dict(batch_response.context["confirmation_fields"])
            batch_confirm.update(stage="confirm",operation="batch_office",preview=batch_response.context["preview"]["token"])
            self.assertRedirects(client.post("/leadership/",batch_confirm,secure=True),"/leadership/",fetch_redirect_response=False)
            with tenant_transaction(tid):
                first_extra=BtsAssignment.objects.get(deacon_id=one,kind="additional").pk
                second_extra=BtsAssignment.objects.get(deacon_id=two,kind="additional").pk
            with tenant_transaction(tid):
                self.assertEqual(BtsAssignment.objects.get(pk=second_extra).title,"Ủy viên fixture")
                self.assertEqual(BtsRole.objects.get(pk=role).name,"Ủy viên fixture")
            with self.assertRaises(ValidationError):
                confirm_office_batch(raw,data,token)
            def confirm_ui(operation,target,fields):
                response=client.post("/leadership/",dict(fields,stage="preview",operation=operation,
                    target_id=target),secure=True)
                self.assertContains(response,"Xác nhận lưu")
                submitted=dict(response.context["confirmation_fields"])
                submitted.update(stage="confirm",operation=operation,target_id=target,preview=response.context["preview"]["token"])
                self.assertRedirects(client.post("/leadership/",submitted,secure=True),"/leadership/",fetch_redirect_response=False)
            confirm_ui("change_office",first_extra,{"deacon_id":one,"office_role":"additional|Phó thư ký fixture",
                "effective_on":day,"elected":"on"})
            with tenant_transaction(tid):
                changed=BtsAssignment.objects.get(deacon_id=one,kind="additional",valid_to__isnull=True).pk
            end={"effective_on":day}
            run("end_office",secretary,end)
            self.assertFalse(any(row["title"]=="Thư ký Hội Thánh" for row in profile(raw)["personnel"]["offices"]))
            with tenant_transaction(tid):
                self.assertIsNone(DeaconMembership.objects.get(pk=one).valid_to)
                self.assertIsNotNone(BtsAssignment.objects.get(pk=secretary).valid_to)
            third=run("elect",None,election(people[2],term_id=None))[0]
            with self.assertRaises(ValidationError):
                preview_office_batch(raw,batch({"deacon_id":one,"kind":"secretary"},
                    {"deacon_id":third,"kind":"secretary"}))
            confirm_ui("replace_office",treasurer,office(third,"treasurer"))
            with tenant_transaction(tid):
                replacement=BtsAssignment.objects.get(deacon_id=third,kind="treasurer",valid_to__isnull=True).pk
            proof=preview(raw,"end_deacon",one,end)
            self.assertEqual([row["id"] for row in proof["closing"]],[changed])
            confirm(raw,"end_deacon",one,end,proof["token"])
            renewed=run("renew",two,{"effective_on":day,"term_id":term,"elected":"on"})[0]
            with tenant_transaction(tid):
                self.assertEqual(DeaconMembership.objects.filter(valid_to__isnull=True).count(),2)
                self.assertFalse(BtsAssignment.objects.filter(deacon_id__in=[one,two],valid_to__isnull=True).exists())
                self.assertIsNone(DeaconMembership.objects.get(pk=renewed).valid_to)
                self.assertIsNone(BtsAssignment.objects.get(pk=replacement).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                self.assertTrue(AuditEvent.objects.filter(object_kind="church_leadership").exists())
                self.assertEqual(Person.objects.count(),len(people))
            from datetime import timedelta
            extended_term=run("term",None,{"name":"Extended term fixture","starts_on":day,
                "expected_end":day+timedelta(days=365)})[0]
            def renewal(*roles):
                return {"effective_on":day,"term_id":extended_term,"elected":"on","offices":json.dumps(list(roles))}
            fixed={"kind":"treasurer"}
            additional={"kind":"additional","title":"ỦY VIÊN FIXTURE"}
            with self.assertRaises(ValidationError):
                preview(raw,"renew",renewed,renewal(fixed))
            for roles in ((fixed,{"kind":"secretary"}),(additional,additional),
                          ({"kind":"additional","title":"Unconfigured"},)):
                with self.assertRaises(ValidationError):
                    preview(raw,"renew",third,renewal(*roles))
            data=renewal(fixed,additional)
            proof=preview(raw,"renew",third,data)
            self.assertEqual([row["id"] for row in proof["closing"]],[replacement])
            self.assertEqual([row["title"] for row in proof["new_offices"]],["","Ủy viên fixture"])
            with tenant_transaction(tid):
                prior_member=DeaconMembership.objects.filter(pk=third).values().get()
                prior_office=BtsAssignment.objects.filter(pk=replacement).values().get()
            with self.assertRaises(ValidationError):
                confirm(raw,"renew",third,renewal(fixed),proof["token"])
            with tenant_transaction(tid):
                self.assertEqual(DeaconMembership.objects.filter(pk=third).values().get(),prior_member)
                self.assertEqual(BtsAssignment.objects.filter(pk=replacement).values().get(),prior_office)
            http_data={"stage":"preview","operation":"renew","target_id":third,
                "effective_on":day,"term_id":extended_term,"elected":"on",
                "new_role":["treasurer","additional:Ủy viên fixture"]}
            http_preview=client.post("/leadership/",http_data,secure=True)
            self.assertContains(http_preview,"Chức danh BTS mới:")
            self.assertContains(http_preview,"Xác nhận lưu")
            self.assertContains(http_preview,"Ủy viên fixture")
            confirmed=dict(http_preview.context["confirmation_fields"])
            confirmed.update(stage="confirm",operation="renew",target_id=third,preview=http_preview.context["preview"]["token"])
            self.assertRedirects(client.post("/leadership/",confirmed,secure=True),"/leadership/",fetch_redirect_response=False)
            with tenant_transaction(tid):
                new_deacon=DeaconMembership.objects.get(person_id=people[2].pk,valid_to__isnull=True).pk
                new_treasurer=BtsAssignment.objects.get(deacon_id=new_deacon,kind="treasurer",valid_to__isnull=True).pk
                new_extra=BtsAssignment.objects.get(deacon_id=new_deacon,kind="additional",valid_to__isnull=True).pk
            with tenant_transaction(tid):
                old=DeaconMembership.objects.get(pk=third)
                new=DeaconMembership.objects.get(pk=new_deacon)
                closed=BtsAssignment.objects.get(pk=replacement)
                for pk in (new_treasurer,new_extra):
                    assignment=BtsAssignment.objects.get(pk=pk)
                    self.assertEqual(assignment.deacon_id,new.pk)
                    self.assertEqual((assignment.valid_from,assignment.from_sequence),(new.valid_from,new.from_sequence))
                self.assertEqual((old.valid_to,old.to_sequence),(new.valid_from,new.from_sequence))
                self.assertEqual((closed.valid_to,closed.to_sequence),(new.valid_from,new.from_sequence))
                self.assertEqual(new.term_id,extended_term)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                event=PersonVersion.objects.get(person_id=people[2].pk,effective_on=day,sequence=new.from_sequence)
                self.assertEqual(len(event.after["church_leadership"]),3)
            with self.assertRaises(PermissionDenied):
                confirm(raw,"renew",third,data,proof["token"])
            from .church_leadership import preview_renewal_batch, confirm_renewal_batch
            def batch_renew(*rows):
                return {"rows":json.dumps(rows),"term_id":extended_term,"effective_on":day,"elected":"on"}
            first={"deacon_id":renewed,"offices":[{"kind":"treasurer"}]}
            second={"deacon_id":new_deacon,"offices":[{"kind":"secretary"}]}
            with self.assertRaises(ValidationError):
                preview_renewal_batch(raw,batch_renew(first))
            with self.assertRaises(ValidationError):
                preview_renewal_batch(raw,batch_renew(first,first))
            with self.assertRaises(ValidationError):
                preview_renewal_batch(raw,batch_renew(first,dict(second,offices=[{"kind":"treasurer"}])))
            with self.assertRaises(PermissionDenied):
                preview_renewal_batch(raw,batch_renew(first,{"deacon_id":999999,"offices":[]}))
            batch_data=batch_renew(first,second)
            batch_proof=preview_renewal_batch(raw,batch_data)
            self.assertCountEqual(batch_proof["rows"][1]["closing"],["Ủy viên fixture","Thủ quỹ Hội Thánh"])
            with self.assertRaises(ValidationError):
                confirm_renewal_batch(raw,batch_renew(first,dict(second,offices=[])),batch_proof["token"])
            self.assertContains(client.get("/leadership/",secure=True),"Gia hạn nhiều Chấp sự đồng thời")
            response=client.post("/leadership/",{"stage":"preview","operation":"batch_renew",
                "renew_member":[renewed,new_deacon],"renew_role":[f"{renewed}|treasurer|",f"{new_deacon}|secretary|"],
                "term_id":extended_term,"effective_on":day,"elected":"on"},secure=True)
            self.assertContains(response,"Xác nhận lưu")
            self.assertEqual(len(response.context["preview"]["rows"]),2)
            with tenant_transaction(tid):
                self.assertIsNone(DeaconMembership.objects.get(pk=new_deacon).valid_to)
                self.assertIsNone(BtsAssignment.objects.get(pk=new_treasurer).valid_to)
            submitted=dict(response.context["confirmation_fields"])
            submitted.update(stage="confirm",operation="batch_renew",preview=response.context["preview"]["token"])
            self.assertRedirects(client.post("/leadership/",submitted,secure=True),"/leadership/",fetch_redirect_response=False)
            with tenant_transaction(tid):
                old_ids=[renewed,new_deacon]
                new_members=list(DeaconMembership.objects.filter(valid_to__isnull=True).order_by("person_id"))
                self.assertEqual(len(new_members),2)
                self.assertEqual(len({(row.valid_from,row.from_sequence) for row in new_members}),1)
                for old_row in DeaconMembership.objects.filter(pk__in=old_ids):
                    self.assertEqual((old_row.valid_to,old_row.to_sequence),
                        (new_members[0].valid_from,new_members[0].from_sequence))
                self.assertFalse(BtsAssignment.objects.filter(deacon_id__in=old_ids,valid_to__isnull=True).exists())
                new_deacon=new_members[0].pk
                new_treasurer=BtsAssignment.objects.get(deacon_id=new_deacon,kind="treasurer",valid_to__isnull=True).pk
                self.assertTrue(BtsAssignment.objects.filter(deacon=new_members[1],kind="secretary",valid_to__isnull=True).exists())
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            with self.assertRaises(PermissionDenied):
                confirm_renewal_batch(raw,batch_data,batch_proof["token"])
            data=renewal(fixed)
            stale=preview(raw,"renew",new_deacon,data)["token"]
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm(raw,"renew",new_deacon,data,stale)
            self.assertEqual(client.get("/leadership/",secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertIsNone(DeaconMembership.objects.get(pk=new_deacon).valid_to)
                self.assertIsNone(BtsAssignment.objects.get(pk=new_treasurer).valid_to)

    def test_cp_bn_office_service_source_scope_and_history(self):
        from accounts.models import AuthSession,TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import OrganizationUnit,Person,PersonCapacity,MemberState,CpMembership,BnMembership,UnitOfficeRole,UnitOfficeAssignment,Subgroup,SubgroupMembership
        from .unit_offices import catalog,preview,confirm,roster,pick_sources
        owner, outsider=[self.pending("unit-office-service-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Office service fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other office service fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            day=timezone.localdate()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign_unit=OrganizationUnit.objects.create(tenant_id=other,kind="cp",name="Foreign CP")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Office service fixture rights")
                for action,field in (("org.view",""),("leadership.assign",""),("leadership.end",""),
                    ("person.view","identity"),("person.view","state"),("person.search","identity")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="BN fixture")
                base=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="HN fixture")
                people=[]
                for index,state in enumerate(("active","active","active","inactive")):
                    p=Person.objects.create(tenant_id=tid,full_name=f"Office source {index}",normalized_name=f"office source {index}",
                        member_code=f"TH-OFFICE-{index}",address="Fixture",gender="female")
                    PersonCapacity.objects.create(tenant_id=tid,person=p,kind="official",valid_from=day,actor=owner)
                    MemberState.objects.create(tenant_id=tid,person=p,state=state,valid_from=day,actor=owner,
                        reason="Fixture" if state=="inactive" else "")
                    people.append(p)
                for p in (people[0],people[1],people[3]):
                    CpMembership.objects.create(tenant_id=tid,person=p,branch=cp,valid_from=day,actor=owner)
                BnMembership.objects.create(tenant_id=tid,person=people[0],department=bn,kind="primary",valid_from=day,actor=owner)
                grants=list(AccessGrant.objects.order_by("pk").values())
            self.assertEqual({row["kind"] for row in catalog(raw,cp.pk)},{"head","treasurer"})
            self.assertEqual(catalog(raw,bn.pk),[])
            self.assertEqual(roster(raw,cp.pk)["count"],0)
            self.assertEqual({row["kind"] for row in roster(raw,cp.pk)["roles"]},{"head","treasurer"})
            self.assertEqual([row["pk"] for row in pick_sources(raw,cp.pk,people[0].member_code)], [people[0].pk])
            self.assertEqual(pick_sources(raw,cp.pk,people[2].member_code),[])
            self.assertEqual([row["pk"] for row in pick_sources(raw,bn.pk,people[2].member_code)], [people[2].pk])
            with self.assertRaises(PermissionDenied):
                catalog(raw,foreign_unit.pk)
            self.assertEqual({row["name"] for row in catalog(raw,base.pk)},{"Người phụ trách","Thủ quỹ"})
            def run(unit,op,target,data):
                return confirm(raw,unit.pk,op,target,data,preview(raw,unit.pk,op,target,data)["token"])
            def assign(person,kind,name=""):
                return {"person_id":person.pk,"kind":kind,"name":name,"effective_on":day}
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            path=f"/units/{cp.pk}/leadership/"
            self.assertContains(client.get(f"/units/{cp.pk}/",secure=True),"Ban Điều Hành")
            self.assertContains(client.get(path,secure=True),"Trưởng Chi Phái")
            self.assertEqual(client.get(f"/units/{foreign_unit.pk}/leadership/",secure=True).status_code,403)
            self.assertContains(client.get(f"/units/{base.pk}/leadership/",secure=True),"Nhân sự phụ trách")
            self.assertContains(client.post(path,{"stage":"pick","q":people[0].member_code},secure=True),people[0].full_name)
            self.assertNotContains(client.post(path,{"stage":"pick","q":people[2].member_code},secure=True),people[2].full_name)
            role_data={"operation":"role","kind":"additional","name":"Ủy viên fixture"}
            page=client.post(path,{"stage":"preview",**role_data},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            self.assertEqual(client.post(path,{"stage":"confirm",**role_data,"preview":page.context["preview"]["token"]},secure=True).status_code,302)
            run(bn,"role",None,{"kind":"head"})
            run(bn,"role",None,{"kind":"treasurer"})
            d=assign(people[0],"head")
            proof=preview(raw,cp.pk,"assign",None,d)["token"]
            with tenant_transaction(tid):
                self.assertFalse(UnitOfficeAssignment.objects.exists())
            with self.assertRaises(ValidationError):
                confirm(raw,cp.pk,"assign",None,assign(people[1],"head"),proof)
            post={"operation":"assign","person_id":people[0].pk,"role_choice":"head|","effective_on":day}
            page=client.post(path,{"stage":"preview",**post},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            self.assertEqual(client.post(path,{"stage":"confirm","operation":"assign","person_id":people[0].pk,"kind":"head","name":"","effective_on":day,"preview":page.context["preview"]["token"]},secure=True).status_code,302)
            with tenant_transaction(tid):
                head=UnitOfficeAssignment.objects.get(unit=cp,kind="head",valid_to__isnull=True).pk
            for bad in (assign(people[1],"head"),assign(people[0],"treasurer"),assign(people[2],"additional","Ủy viên fixture"),assign(people[3],"treasurer")):
                with self.assertRaises(ValidationError):
                    preview(raw,cp.pk,"assign",None,bad)
            source_q=people[1].member_code
            self.assertContains(client.post(path,{"stage":"pick","q":source_q},secure=True),"Thay nhân sự")
            def http_action(operation,target,person,role_choice):
                data={"operation":operation,"target_id":target,"person_id":person.pk,
                    "role_choice":role_choice,"effective_on":day.isoformat(),"source_q":source_q}
                page=client.post(path,{"stage":"preview",**data},secure=True)
                self.assertContains(page,"Xem trước — chưa lưu")
                kind,name=role_choice.split("|",1)
                payload={k:v for k,v in data.items() if k!="role_choice"}
                payload.update(stage="confirm",kind=kind,name=name,preview=page.context["preview"]["token"])
                invalid=client.post(path,{**payload,"preview":"invalid"},secure=True)
                self.assertEqual(invalid.status_code,400)
                self.assertEqual(invalid.context["retry"]["role_choice"],role_choice)
                self.assertNotIn("preview",invalid.context)
                self.assertEqual(client.post(path,payload,secure=True).status_code,302)
                with tenant_transaction(tid):
                    return UnitOfficeAssignment.objects.get(unit=cp,person=person,kind=kind,valid_to__isnull=True).pk
            second=http_action("replace",head,people[1],"head|")
            changed=http_action("change",second,people[1],"additional|Ủy viên fixture")
            bn_head=run(bn,"assign",None,assign(people[2],"head"))
            with tenant_transaction(tid):
                child=Subgroup.objects.create(tenant_id=tid,department=bn,name="Ban con fixture",mode="manual")
                other_bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="Other BN fixture")
                other_child=Subgroup.objects.create(tenant_id=tid,department=other_bn,name="Other subgroup",mode="manual")
            bpath=f"/units/{bn.pk}/leadership/"
            self.assertContains(client.get(bpath,secure=True),"Người phụ trách — Ban con fixture")
            with self.assertRaises(PermissionDenied):
                preview(raw,bn.pk,"assign",None,assign(people[2],"subgroup",str(other_child.pk)))
            with self.assertRaises(ValidationError):
                preview(raw,cp.pk,"assign",None,assign(people[0],"subgroup",str(child.pk)))
            post={"operation":"assign","person_id":people[2].pk,"role_choice":"subgroup|"+str(child.pk),"effective_on":day}
            page=client.post(bpath,{"stage":"preview",**post},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            self.assertEqual(client.post(bpath,{"stage":"confirm","operation":"assign","person_id":people[2].pk,
                "kind":"subgroup","name":str(child.pk),"effective_on":day,"preview":page.context["preview"]["token"]},secure=True).status_code,302)
            with tenant_transaction(tid):
                child_office=UnitOfficeAssignment.objects.get(role__subgroup=child,person=people[2],valid_to__isnull=True)
                self.assertFalse(SubgroupMembership.objects.filter(person=people[2]).exists())
                self.assertFalse(BnMembership.objects.filter(person=people[2]).exists())
            with self.assertRaises(ValidationError):
                preview(raw,bn.pk,"assign",None,assign(people[2],"subgroup",str(child.pk)))
            run(bn,"assign",None,assign(people[0],"treasurer"))
            with self.assertRaises(ValidationError):
                preview(raw,bn.pk,"assign",None,assign(people[2],"treasurer"))
            with tenant_transaction(tid):
                self.assertFalse(BnMembership.objects.filter(person=people[2]).exists())
                self.assertIsNotNone(UnitOfficeAssignment.objects.get(pk=head).valid_to)
                self.assertIsNotNone(UnitOfficeAssignment.objects.get(pk=second).valid_to)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=changed).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            with self.assertRaises(PermissionDenied):
                preview(raw,cp.pk,"end",bn_head,{"effective_on":day})
            end={"effective_on":day}
            token=preview(raw,cp.pk,"end",changed,end)["token"]
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm(raw,cp.pk,"end",changed,end,token)
            with tenant_transaction(tid):
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=changed).valid_to)
                unit_group=PermissionGroup.objects.create(tenant_id=tid,name="Unit leadership scope fixture",scope_types=["unit"])
                for action,field in (("org.view",""),("leadership.assign",""),("leadership.end",""),
                    ("person.view","identity"),("person.view","state"),("person.search","identity")):
                    GroupPermission.objects.create(tenant_id=tid,group=unit_group,action_code=action,field_group=field)
                cp_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=unit_group,issuer=owner,
                    scope_type="unit",scope_unit=cp,starts_at=now)
            self.assertEqual(roster(raw,cp.pk)["current_people"],1)
            self.assertEqual(client.get(f"/units/{bn.pk}/leadership/",secure=True).status_code,403)
            self.assertEqual(client.get(path+"?history=1",secure=True).status_code,403)
            self.assertNotContains(client.get(path,secure=True),"Thiết lập chức danh")
            self.assertEqual([row["pk"] for row in pick_sources(raw,cp.pk,people[0].member_code)],[people[0].pk])
            self.assertEqual(pick_sources(raw,cp.pk,people[2].member_code),[])
            self.assertEqual(pick_sources(raw,cp.pk,people[3].member_code),[])
            for call in (lambda: roster(raw,bn.pk),lambda: roster(raw,cp.pk,history=True),
                    lambda: pick_sources(raw,bn.pk,people[0].member_code),
                    lambda: preview(raw,cp.pk,"role",None,{"kind":"additional","name":"Denied"}),
                    lambda: preview(raw,cp.pk,"assign",None,assign(people[2],"head")),
                    lambda: preview(raw,cp.pk,"end",bn_head,end)):
                with self.assertRaises(PermissionDenied):
                    call()
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=unit_group,action_code="audit.view",field_group="history")
            self.assertEqual({row["id"] for row in roster(raw,cp.pk,history=True)["rows"]},{head,second})
            self.assertContains(client.get(path+"?history=1",secure=True),"Lịch sử chức vụ")
            self.assertEqual(client.post(path+"?history=1",{"stage":"pick","q":people[0].member_code},secure=True).status_code,403)
            self.assertFalse(any("address" in row or "state" in row for row in roster(raw,cp.pk)["rows"]))
            new_head=run(cp,"assign",None,assign(people[0],"head"))
            end_post={"operation":"end","target_id":new_head,"effective_on":day.isoformat()}
            page=client.post(path,{"stage":"preview",**end_post},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            self.assertEqual(client.post(path,{"stage":"confirm",**end_post,"preview":page.context["preview"]["token"]},secure=True).status_code,302)
            with tenant_transaction(tid):
                cp_grant.revoked_at=timezone.now()
                cp_grant.save(update_fields=["revoked_at"])
                bn_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=unit_group,issuer=owner,
                    scope_type="unit",scope_unit=bn,starts_at=now)
            with self.assertRaises(PermissionDenied):
                roster(raw,cp.pk)
            self.assertEqual({row["person_id"] for row in roster(raw,bn.pk)["rows"]},{people[0].pk,people[2].pk})
            self.assertEqual([row["pk"] for row in pick_sources(raw,bn.pk,people[0].member_code)],[people[0].pk])
            self.assertEqual(pick_sources(raw,bn.pk,people[2].member_code),[])
            with self.assertRaises(PermissionDenied):
                preview(raw,bn.pk,"assign",None,assign(people[2],"additional","Outside fixture"))
            with self.assertRaises(PermissionDenied):
                preview(raw,bn.pk,"assign",None,assign(people[2],"subgroup",str(child.pk)))
            replaced_child=run(bn,"replace",child_office.pk,assign(people[0],"subgroup",str(child.pk)))
            run(bn,"end",replaced_child,end)
            with tenant_transaction(tid):
                prior=UnitOfficeAssignment.objects.get(pk=child_office.pk)
                later=UnitOfficeAssignment.objects.get(pk=replaced_child)
                self.assertEqual((prior.valid_to,prior.to_sequence),(later.valid_from,later.from_sequence))
                self.assertIsNotNone(later.valid_to)
                self.assertFalse(SubgroupMembership.objects.filter(person__in=people).exists())
            self.assertContains(client.get(bpath+"?history=1",secure=True),"Người phụ trách — Ban con fixture")
            run(bn,"role",None,{"kind":"additional","name":"Ủy viên Ban fixture"})
            extra=run(bn,"assign",None,assign(people[0],"additional","Ủy viên Ban fixture"))
            token=preview(raw,bn.pk,"end",extra,end)["token"]
            with tenant_transaction(tid):
                bn_grant.revoked_at=timezone.now()
                bn_grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                confirm(raw,bn.pk,"end",extra,end,token)
            with tenant_transaction(tid):
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=extra).valid_to)
            # FIN-01d / BCS-04c: actual treasurer replacement keeps the
            # independent fund, entry and grant rows exactly as before.
            from datetime import timedelta
            from finance.models import FinCategory,FinEntry,FinEntryRevision
            from finance.periods import month_snapshot
            with tenant_transaction(tid):
                AccessGrant.objects.create(tenant_id=tid,member=member,group=unit_group,issuer=owner,
                    scope_type="unit",scope_unit=cp,starts_at=timezone.now())
                fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=cp,name=cp.name,start_date=day,opening_amount=100)
                category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Treasurer fixture")
                receipt=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                    code="TREASURER-FIXTURE",event_date=day,amount=40,method="cash",content="Fixture",creator=owner)
                FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=receipt,category=category,
                    sequence=1,action="create",actor=owner)
                prior_fund=list(Fund.objects.filter(pk=fund.pk).values())
                prior_entries=list(FinEntry.objects.filter(fund=fund).values())
                prior_revisions=list(FinEntryRevision.objects.filter(fund=fund).values())
                prior_grants=list(AccessGrant.objects.order_by("pk").values())
                prior_accounts=list(TenantAccount.objects.order_by("pk").values())
                owner.refresh_from_db()
                credential_before=owner.password
            from .models import AuditEvent, PersonVersion
            from .unit_offices import snapshot
            with tenant_transaction(tid):
                audit_before=set(AuditEvent.objects.filter(object_kind="unit_office_assignment").values_list("pk",flat=True))
                versions_before=set(PersonVersion.objects.filter(action__in=("leadership.assign","leadership.end")).values_list("pk",flat=True))
                old_snapshot=snapshot(UnitOfficeAssignment.objects.get(pk=changed))
            started=timezone.now()
            run(cp,"end",changed,end)
            treasurer=run(cp,"assign",None,assign(people[0],"treasurer"))
            successor=run(cp,"replace",treasurer,assign(people[1],"treasurer"))
            finished=timezone.now()
            with tenant_transaction(tid):
                events=list(AuditEvent.objects.filter(object_kind="unit_office_assignment").exclude(pk__in=audit_before).order_by("pk"))
                self.assertEqual([(e.action,e.object_id,e.after["operation"]) for e in events],[
                    ("leadership.end",str(changed),"end"),("leadership.assign",str(treasurer),"assign"),
                    ("leadership.assign",str(successor),"replace")])
                closed=snapshot(UnitOfficeAssignment.objects.get(pk=changed))
                replaced=snapshot(UnitOfficeAssignment.objects.get(pk=treasurer))
                active=snapshot(UnitOfficeAssignment.objects.get(pk=successor))
                self.assertEqual(events[0].before,{"unit_office":old_snapshot})
                self.assertEqual(events[0].after,{"closed":closed,"new":None,"operation":"end"})
                self.assertEqual(events[1].before,{"unit_office":None})
                self.assertIsNone(events[1].after["closed"])
                initial=events[1].after["new"]
                self.assertEqual(initial,dict(replaced,valid_to=None,to_sequence=None))
                self.assertEqual(events[2].before,{"unit_office":initial})
                self.assertEqual(events[2].after,{"closed":replaced,"new":active,"operation":"replace"})
                for event in events:
                    self.assertEqual((event.tenant_id,event.actor_id,event.result),(tid,owner.pk,"success"))
                    self.assertTrue(started<=event.created_at<=finished)
                    for secret in (raw,digest,credential_before):
                        self.assertNotIn(secret,str((event.before,event.after,event.reason)))
                versions=list(PersonVersion.objects.filter(action__in=("leadership.assign","leadership.end")).exclude(pk__in=versions_before))
                self.assertEqual(len(versions),4)
                self.assertTrue(all(v.actor_id==owner.pk and v.tenant_id==tid and v.effective_on==day for v in versions))
                self.assertEqual({v.person_id for v in versions if v.after.get("unit_office")==active},{people[1].pk})
                self.assertEqual({v.person_id for v in versions if v.after.get("closed")==replaced},{people[0].pk})
                self.assertIsNotNone(UnitOfficeAssignment.objects.get(pk=treasurer).valid_to)
                self.assertEqual(UnitOfficeAssignment.objects.get(pk=successor).person_id,people[1].pk)
                self.assertEqual(list(Fund.objects.filter(pk=fund.pk).values()),prior_fund)
                self.assertEqual(list(FinEntry.objects.filter(fund=fund).values()),prior_entries)
                self.assertEqual(list(FinEntryRevision.objects.filter(fund=fund).values()),prior_revisions)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),prior_grants)
                self.assertEqual(month_snapshot(fund,day.replace(day=1))["closing"],140)
                # BCS-04f: office succession creates no shared account and does not change credentials.
                self.assertEqual(list(TenantAccount.objects.order_by("pk").values()),prior_accounts)
                owner.refresh_from_db()
                self.assertTrue(owner.password==credential_before)
            from finance.ledger import preview_entry
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,{"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),
                    "kind":"income","category_id":category.pk,"amount":1,"method":"cash","content":"Denied fixture"})

    def test_base_office_sources_scope_and_ministry_end_warning(self):
        from accounts.models import AuthSession,TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from django.test import Client
        from .models import OrganizationUnit,Person,PersonCapacity,MemberState,MinistryAssignment,BaseAttendance,UnitOfficeAssignment,UnitOfficeWarning
        from .unit_offices import catalog,preview,confirm,pick_sources,roster,warning_rows,preview_warning,confirm_warning
        from .ministry import preview as ministry_preview,confirm as ministry_confirm
        from .people import preview_edit,confirm_edit
        owner,outsider=[self.pending("base-office-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Base office fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other base office fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            day=timezone.localdate()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            rights=[("org.view",""),("leadership.assign",""),("leadership.end",""),("leadership.review",""),
                ("person.view","identity"),("person.view","state"),("person.view","state_reason"),
                ("person.edit_state","state"),("person.edit_state","state_reason"),("person.search","identity"),("audit.view","history")]
            with tenant_transaction(other):
                foreign=OrganizationUnit.objects.create(tenant_id=other,kind="hn",name="Foreign base fixture")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Base office fixture rights")
                for action,field in rights:
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="HN office fixture")
                dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="DN office fixture")
                official=Person.objects.create(tenant_id=tid,full_name="Official base fixture",normalized_name="official base fixture",
                    member_code="TH-BASE-OFFICE",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=official,kind="official",valid_from=day,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=official,state="active",valid_from=day,actor=owner)
                external=[]
                for name in ("Ministry base fixture","Attendance only fixture"):
                    person=Person.objects.create(tenant_id=tid,full_name=name,normalized_name=name.lower(),gender="female",address="Fixture")
                    PersonCapacity.objects.create(tenant_id=tid,person=person,kind="external",valid_from=day,actor=owner)
                    external.append(person)
                ministry,visitor=external
                serving=MinistryAssignment.objects.create(tenant_id=tid,person=ministry,kind="assistant",valid_from=day,actor=owner)
                BaseAttendance.objects.create(tenant_id=tid,person=visitor,unit=hn,valid_from=day,actor=owner)
                attendance=list(BaseAttendance.objects.order_by("pk").values())
                grants=list(AccessGrant.objects.order_by("pk").values())
                capacities=list(PersonCapacity.objects.order_by("pk").values())
                from finance.models import FinCategory,FinEntry,FinEntryRevision
                from finance.periods import month_snapshot
                for unit in (hn,dn):
                    fund=Fund.objects.create(tenant_id=tid,unit=unit,kind="unit",name=unit.name,start_date=day,opening_amount=100)
                    category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Office receipt fixture")
                    receipt=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                        code="OFFICE-RECEIPT",event_date=day,amount=40,method="cash",content="Fixture",creator=owner)
                    FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=receipt,category=category,
                        sequence=1,action="create",actor=owner)
                finance_models=(Fund,FinCategory,FinEntry,FinEntryRevision)
                financial_before={model:list(model.objects.order_by("pk").values()) for model in finance_models}
            client=Client()
            client.cookies["echurch_auth"]=raw
            self.assertContains(client.get(f"/units/{hn.pk}/",secure=True),"Nhân sự phụ trách")
            self.assertContains(client.get(f"/units/{hn.pk}/leadership/",secure=True),"Người phụ trách")
            self.assertEqual({r["name"] for r in catalog(raw,dn.pk)},{"Người phụ trách","Thủ quỹ"})
            self.assertEqual(client.get(f"/units/{foreign.pk}/leadership/",secure=True).status_code,403)
            self.assertEqual([r["pk"] for r in pick_sources(raw,hn.pk,ministry.full_name)],[ministry.pk])
            self.assertEqual(pick_sources(raw,hn.pk,visitor.full_name),[])
            def assign(unit,person,kind,name=""):
                data={"person_id":person.pk,"kind":kind,"name":name,"effective_on":day}
                return confirm(raw,unit.pk,"assign",None,data,preview(raw,unit.pk,"assign",None,data)["token"])
            with self.assertRaises(ValidationError):
                assign(hn,visitor,"head")
            first=assign(hn,ministry,"head")
            second=assign(dn,ministry,"head")
            path=f"/units/{hn.pk}/leadership/"
            self.assertContains(client.post(path,{"stage":"pick","q":official.member_code},secure=True),official.full_name)
            post={"operation":"assign","person_id":official.pk,"role_choice":"treasurer|","effective_on":day.isoformat()}
            page=client.post(path,{"stage":"preview",**post},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            payload={"stage":"confirm","operation":"assign","person_id":official.pk,"kind":"treasurer","name":"",
                "effective_on":day.isoformat(),"preview":page.context["preview"]["token"]}
            self.assertEqual(client.post(path,{**payload,"preview":"invalid"},secure=True).status_code,400)
            self.assertEqual(client.post(path,payload,secure=True).status_code,302)
            with tenant_transaction(tid):
                treasurer=UnitOfficeAssignment.objects.get(unit=hn,person=official,kind="treasurer",valid_to__isnull=True).pk
            with self.assertRaises(ValidationError):
                assign(dn,ministry,"treasurer")
            role={"kind":"additional","name":"Nhân sự hỗ trợ"}
            confirm(raw,dn.pk,"role",None,role,preview(raw,dn.pk,"role",None,role)["token"])
            support=assign(dn,official,"additional","Nhân sự hỗ trợ")
            end={"effective_on":day}
            ministry_confirm(raw,"end",serving.pk,end,ministry_preview(raw,"end",serving.pk,end)["token"])
            with tenant_transaction(tid):
                self.assertEqual(UnitOfficeWarning.objects.filter(kind="service_end",assignment_id__in=[first,second]).count(),2)
                self.assertEqual(UnitOfficeAssignment.objects.filter(pk__in=[first,second],valid_to__isnull=True).count(),2)
                warning=UnitOfficeWarning.objects.get(assignment_id=first,kind="service_end")
                self.assertEqual(list(BaseAttendance.objects.order_by("pk").values()),attendance)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                self.assertEqual(list(PersonCapacity.objects.order_by("pk").values()),capacities)
            self.assertEqual(pick_sources(raw,hn.pk,ministry.full_name),[])
            self.assertEqual(warning_rows(raw,hn.pk)["count"],1)
            decision={"resolution":"Đã bàn giao fixture"}
            with self.assertRaises(ValidationError):
                preview_warning(raw,hn.pk,warning.pk,decision)
            confirm(raw,hn.pk,"end",first,end,preview(raw,hn.pk,"end",first,end)["token"])
            confirm_warning(raw,hn.pk,warning.pk,decision,preview_warning(raw,hn.pk,warning.pk,decision)["token"])
            self.assertContains(client.get(path+"?history=1",secure=True),"Lịch sử chức vụ")
            self.assertEqual(client.post(path+"?history=1",{"stage":"pick","q":official.member_code},secure=True).status_code,403)
            for state,reason in (("inactive","Fixture"),("deceased","")):
                data={"effective_on":day.isoformat(),"state":state,"reason":reason}
                confirm_edit(raw,official.pk,"state",data,preview_edit(raw,official.pk,"state",data)["token"])
                with tenant_transaction(tid):
                    self.assertEqual(UnitOfficeWarning.objects.filter(assignment_id__in=[treasurer,support],kind=state).count(),2)
                    self.assertEqual(UnitOfficeAssignment.objects.filter(pk__in=[treasurer,support],valid_to__isnull=True).count(),2)
                    self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                    self.assertEqual(list(BaseAttendance.objects.order_by("pk").values()),attendance)
            self.assertEqual(pick_sources(raw,hn.pk,official.member_code),[])
            with tenant_transaction(tid):
                # HN-DN-01g: assignments, service ending and warnings never modify either ledger.
                for model in finance_models:
                    self.assertEqual(list(model.objects.order_by("pk").values()),financial_before[model])
                for unit in (hn,dn):
                    self.assertEqual(month_snapshot(Fund.objects.get(unit=unit),day.replace(day=1))["closing"],140)
                dead=UnitOfficeWarning.objects.get(assignment_id=treasurer,kind="deceased")
            with self.assertRaises(ValidationError):
                preview_warning(raw,hn.pk,dead.pk,decision)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                scoped=PermissionGroup.objects.create(tenant_id=tid,name="Base scoped fixture",scope_types=["unit"])
                for action,field in rights:
                    GroupPermission.objects.create(tenant_id=tid,group=scoped,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=scoped,issuer=owner,starts_at=now,scope_type="unit",scope_unit=dn)
            current=roster(raw,dn.pk)
            self.assertFalse(current["can_assign"])
            self.assertFalse(current["can_review"])
            self.assertFalse(current["can_end"])
            with self.assertRaises(PermissionDenied):
                preview(raw,dn.pk,"end",second,end)
            with self.assertRaises(PermissionDenied):
                pick_sources(raw,dn.pk,official.full_name)
            with self.assertRaises(PermissionDenied):
                warning_rows(raw,dn.pk)
            self.assertEqual(client.get(f"/units/{hn.pk}/leadership/",secure=True).status_code,403)
            # TC-USR-05d: a base-only operator must not create church CP/BN/ministry
            # through direct services or HTTP, even with local leadership rights.
            from .organization import create_unit
            from .departments import create_department
            from .models import BnMembership, CpMembership
            with tenant_transaction(tid):
                before={model:list(model.objects.order_by("pk").values())
                        for model in (OrganizationUnit,Fund,MinistryAssignment,BnMembership,CpMembership)}
            for base_unit in (dn,hn):
                with tenant_transaction(tid):
                    AccessGrant.objects.filter(member=member,group=scoped).update(scope_unit=base_unit)
                self.assertEqual(client.get(f"/units/{base_unit.pk}/leadership/",secure=True).status_code,200)
                self.assertEqual(client.get("/ministry/",secure=True).status_code,403)
                ministry_data={"person_id":ministry.pk,"kind":"assistant","effective_on":day.isoformat()}
                self.assertEqual(client.post("/ministry/",dict(ministry_data,stage="preview",operation="assign"),secure=True).status_code,403)
                with self.assertRaises(PermissionDenied):
                    ministry_preview(raw,"assign",None,ministry_data)
                with self.assertRaises(PermissionDenied):
                    create_unit(raw,"cp",{"name":"Forbidden CP fixture"})
                with self.assertRaises(PermissionDenied):
                    create_department(raw,{"name":"Forbidden BN fixture","mode":"manual"})
                with tenant_transaction(tid):
                    for model,rows in before.items():
                        self.assertEqual(list(model.objects.order_by("pk").values()),rows)
            with tenant_transaction(tid):
                AccessGrant.objects.filter(member=member,group=scoped).update(scope_unit=dn)
            self.assertEqual(client.post(f"/units/{dn.pk}/leadership/",{"stage":"preview","operation":"end",
                "target_id":second,"effective_on":day.isoformat()},secure=True).status_code,403)

    def test_unit_office_warnings_source_events_and_review(self):
        from accounts.models import AuthSession,TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import OrganizationUnit,Person,PersonCapacity,MemberState,CpMembership,BnMembership,UnitOfficeRole,UnitOfficeAssignment,UnitOfficeWarning,PersonVersion,Subgroup,DeaconMembership,BtsAssignment
        from .unit_offices import record_unit_warnings,warning_rows,preview_warning,confirm_warning,preview,confirm
        from .organization import authorized
        from .chi_phai import persist_move,preview_move,confirm_move,preview_bulk
        from .people import preview_edit,confirm_edit,close_period
        owner, outsider=[self.pending("unit-warning-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Office warning fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other warning fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            day=timezone.localdate()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Office warning fixture rights")
                for action,field in (("org.view",""),("leadership.assign",""),("leadership.end",""),("leadership.review",""),
                    ("person.view","identity"),("person.view","state"),("person.view","state_reason"),
                    ("person.edit_state","state"),("person.edit_state","state_reason"),("cp.transfer",""),("person.search","identity")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP warning fixture")
                cp2=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP destination fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="BN warning fixture")
                person=Person.objects.create(tenant_id=tid,full_name="Warning source",normalized_name="warning source",
                    member_code="TH-UNIT-WARN",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=person,kind="official",valid_from=day,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=person,state="active",valid_from=day,actor=owner)
                PersonVersion.objects.create(tenant_id=tid,person=person,action="intake",effective_on=day,sequence=1,actor=owner)
                current=CpMembership.objects.create(tenant_id=tid,person=person,branch=cp,valid_from=day,actor=owner)
                membership=BnMembership.objects.create(tenant_id=tid,person=person,department=bn,kind="primary",valid_from=day,actor=owner)
                cpr=UnitOfficeRole.objects.create(tenant_id=tid,unit=cp,kind="head",name="Trưởng Chi Phái",normalized_name="truong chi phai",actor=owner)
                bnr=UnitOfficeRole.objects.create(tenant_id=tid,unit=bn,kind="head",name="Trưởng Ban",normalized_name="truong ban",actor=owner)
                ca=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=cp,role=cpr,kind="head",person=person,valid_from=day,actor=owner)
                ba=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=bn,role=bnr,kind="head",person=person,valid_from=day,actor=owner)
                child=Subgroup.objects.create(tenant_id=tid,department=bn,name="Warning subgroup fixture",mode="manual")
                child_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=bn,subgroup=child,kind="additional",
                    name="Người phụ trách",normalized_name="nguoi phu trach",actor=owner)
                child_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=bn,role=child_role,kind="additional",person=person,valid_from=day,actor=owner)
                deacon=DeaconMembership.objects.create(tenant_id=tid,person=person,valid_from=day,actor=owner)
                bts=BtsAssignment.objects.create(tenant_id=tid,deacon=deacon,kind="secretary",valid_from=day,actor=owner)
                leadership_before=(DeaconMembership.objects.filter(pk=deacon.pk).values().get(),
                    BtsAssignment.objects.filter(pk=bts.pk).values().get())
                grants=list(AccessGrant.objects.order_by("pk").values())
                from finance.models import FinCategory,FinEntry,FinEntryRevision
                from finance.periods import month_snapshot
                for unit in (cp,cp2,bn):
                    fund=Fund.objects.create(tenant_id=tid,unit=unit,kind="unit",name=unit.name,start_date=day,opening_amount=100)
                    category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Office receipt fixture")
                    receipt=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                        code="OFFICE-RECEIPT",event_date=day,amount=40,method="cash",content="Fixture",creator=owner)
                    FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=receipt,category=category,
                        sequence=1,action="create",actor=owner)
                finance_models=(Fund,FinCategory,FinEntry,FinEntryRevision)
                financial_before={model:list(model.objects.order_by("pk").values()) for model in finance_models}
            move={"branch":str(cp2.pk),"effective_on":day.isoformat()}
            proof=preview_move(raw,person.pk,move)
            self.assertTrue(proof["review_unit_leadership"])
            self.assertTrue(preview_bulk(raw,[str(person.pk)],move)["rows"][0]["review_unit_leadership"])
            with tenant_transaction(tid):
                review_permission=GroupPermission.objects.get(group=group,action_code="leadership.review")
                review_permission.delete()
            self.assertFalse(preview_move(raw,person.pk,move)["review_unit_leadership"])
            with self.assertRaises(ValidationError):
                confirm_move(raw,person.pk,move,proof["token"],True)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="leadership.review",field_group="")
                self.assertFalse(UnitOfficeWarning.objects.exists())
            confirm_move(raw,person.pk,move,preview_move(raw,person.pk,move)["token"],True)
            with authorized(raw,["org.view"]) as (principal,_):
                event=PersonVersion.objects.get(person=person,sequence=2)
                record_unit_warnings(event,lost_cp=cp.pk)
            with tenant_transaction(tid):
                cw=UnitOfficeWarning.objects.get(assignment=ca,kind="cp_move")
                self.assertEqual(UnitOfficeWarning.objects.count(),1)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=ca.pk).valid_to)
                self.assertEqual((DeaconMembership.objects.filter(pk=deacon.pk).values().get(),
                    BtsAssignment.objects.filter(pk=bts.pk).values().get()),leadership_before)
                close_period(membership,day,3)
                event=PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,
                    action="person.identity",effective_on=day,sequence=3,after={"allocation":{"old":bn.pk,"new":None}})
                record_unit_warnings(event,lost_bn=bn.pk)
                bw=UnitOfficeWarning.objects.get(assignment=ba,kind="bn_move")
                child_warning=UnitOfficeWarning.objects.get(assignment=child_office,kind="bn_move")
                # TC-BCS-01f: BN movement preserves elected offices and permissions as CP movement does.
                self.assertEqual((DeaconMembership.objects.filter(pk=deacon.pk).values().get(),
                    BtsAssignment.objects.filter(pk=bts.pk).values().get()),leadership_before)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            self.assertEqual(warning_rows(raw,cp.pk)["count"],1)
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            wpath=f"/units/{bn.pk}/leadership/"
            self.assertContains(client.get(wpath,secure=True),"Cảnh báo cần rà soát")
            self.assertContains(client.get(wpath,secure=True),"Người phụ trách — Warning subgroup fixture")
            self.assertEqual(warning_rows(raw,bn.pk)["count"],2)
            self.assertEqual(warning_rows(raw,cp2.pk)["count"],0)
            with self.assertRaises(PermissionDenied):
                preview_warning(raw,cp.pk,bw.pk,{"resolution":"Denied"})
            with self.assertRaises(PermissionDenied):
                warning_rows(raw,bn.pk,history=True)
            decision={"resolution":"Xác nhận ngoại lệ fixture"}
            with self.assertRaises(ValidationError):
                preview_warning(raw,cp.pk,cw.pk,decision)
            page=client.post(wpath,{"stage":"preview","operation":"warning","target_id":bw.pk,**decision},secure=True)
            self.assertContains(page,"Xem trước — chưa lưu")
            token=page.context["preview"]["token"]
            self.assertEqual(client.post(wpath,{"stage":"confirm","operation":"warning","target_id":bw.pk,**decision,"preview":token},secure=True).status_code,302)
            with self.assertRaises(PermissionDenied):
                confirm_warning(raw,bn.pk,bw.pk,decision,token)
            with tenant_transaction(tid):
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=ba.pk).valid_to)
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="audit.view",field_group="history")
            child_proof=preview_warning(raw,bn.pk,child_warning.pk,decision)
            self.assertEqual(child_proof["role"],"Người phụ trách — Warning subgroup fixture")
            confirm_warning(raw,bn.pk,child_warning.pk,decision,child_proof["token"])
            self.assertEqual(warning_rows(raw,bn.pk,history=True)["rows"][0]["resolution"],decision["resolution"])
            self.assertEqual(warning_rows(raw,bn.pk)["count"],0)
            def edit(state,reason=""):
                data={"effective_on":day.isoformat(),"state":state,"reason":reason}
                confirm_edit(raw,person.pk,"state",data,preview_edit(raw,person.pk,"state",data)["token"])
            edit("inactive","Fixture")
            with tenant_transaction(tid):
                self.assertEqual(UnitOfficeWarning.objects.filter(kind="inactive").count(),3)
            end_cp={"effective_on":day}
            confirm(raw,cp.pk,"end",ca.pk,end_cp,preview(raw,cp.pk,"end",ca.pk,end_cp)["token"])
            confirm_warning(raw,cp.pk,cw.pk,decision,preview_warning(raw,cp.pk,cw.pk,decision)["token"])
            edit("active")
            with tenant_transaction(tid):
                self.assertIsNotNone(UnitOfficeAssignment.objects.get(pk=ca.pk).valid_to)
                self.assertFalse(UnitOfficeAssignment.objects.filter(unit=cp,person=person,valid_to__isnull=True).exists())
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            edit("deceased")
            with tenant_transaction(tid):
                dead=UnitOfficeWarning.objects.get(assignment=ba,kind="deceased")
                child_dead=UnitOfficeWarning.objects.get(assignment=child_office,kind="deceased")
                self.assertEqual(UnitOfficeWarning.objects.filter(kind="inactive").count(),3)
                self.assertEqual(UnitOfficeWarning.objects.filter(kind="deceased").count(),2)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=child_office.pk).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            with tenant_transaction(other):
                self.assertFalse(UnitOfficeWarning.objects.exists())
            with self.assertRaises(ValidationError):
                preview_warning(raw,bn.pk,dead.pk,decision)
            with self.assertRaises(ValidationError):
                preview_warning(raw,bn.pk,child_dead.pk,decision)
            end={"effective_on":day}
            confirm(raw,bn.pk,"end",child_office.pk,end,preview(raw,bn.pk,"end",child_office.pk,end)["token"])
            confirm_warning(raw,bn.pk,child_dead.pk,decision,preview_warning(raw,bn.pk,child_dead.pk,decision)["token"])
            confirm(raw,bn.pk,"end",ba.pk,end,preview(raw,bn.pk,"end",ba.pk,end)["token"])
            confirm_warning(raw,bn.pk,dead.pk,decision,preview_warning(raw,bn.pk,dead.pk,decision)["token"])
            with tenant_transaction(tid):
                self.assertIsNotNone(UnitOfficeAssignment.objects.get(pk=ba.pk).valid_to)
                self.assertIsNotNone(UnitOfficeWarning.objects.get(pk=dead.pk).resolved_at)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                # BCS-03h: all CP/BN warning and confirmation steps preserve financial records.
                for model in finance_models:
                    self.assertEqual(list(model.objects.order_by("pk").values()),financial_before[model])
                for unit in (cp,cp2,bn):
                    self.assertEqual(month_snapshot(Fund.objects.get(unit=unit),day.replace(day=1))["closing"],140)

    def test_unit_office_foundation_tenant_scope_and_fixed_pair(self):
        from .models import OrganizationUnit, Person, UnitOfficeRole, UnitOfficeAssignment, Subgroup
        owner, outsider = [self.pending("unit-office-foundation-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Unit office fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other unit office fixture","Fixture").request_id,outsider.pk).tenant_id
            day=timezone.localdate()
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name="Other fixture",normalized_name="other fixture")
                foreign_unit=OrganizationUnit.objects.create(tenant_id=other,kind="cp",name="Other CP fixture")
                foreign_bn=OrganizationUnit.objects.create(tenant_id=other,kind="bn",name="Foreign BN fixture")
                foreign_group=Subgroup.objects.create(tenant_id=other,department=foreign_bn,name="Foreign subgroup",mode="manual")
                foreign_role=UnitOfficeRole.objects.create(tenant_id=other,unit=foreign_unit,kind="head",
                    name="Other head",normalized_name="other head",actor=outsider)
                UnitOfficeAssignment.objects.create(tenant_id=other,unit=foreign_unit,role=foreign_role,
                    person=foreign,kind="head",valid_from=day,actor=outsider)
            with tenant_transaction(tid):
                self.assertFalse(UnitOfficeRole.objects.exists())
                self.assertFalse(UnitOfficeAssignment.objects.exists())
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="BN fixture")
                subgroup=Subgroup.objects.create(tenant_id=tid,department=bn,name="Subgroup fixture",mode="manual")
                subgroup_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=bn,subgroup=subgroup,kind="additional",
                    name="Người phụ trách",normalized_name="nguoi phu trach",actor=owner)
                first=Person.objects.create(tenant_id=tid,full_name="First fixture",normalized_name="first fixture")
                second=Person.objects.create(tenant_id=tid,full_name="Second fixture",normalized_name="second fixture")
                grants=list(AccessGrant.objects.order_by("pk").values())
                def role(unit,kind,name):
                    return UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,kind=kind,
                        name=name,normalized_name=name.lower(),actor=owner)
                head=role(cp,"head","Trưởng Chi Phái")
                treasurer=role(cp,"treasurer","Thủ quỹ")
                extra=role(cp,"additional","Ủy viên")
                bn_head=role(bn,"head","Trưởng Ban")
                self.assertFalse(UnitOfficeAssignment.objects.exists())
                def assign(unit,role,person):
                    return UnitOfficeAssignment.objects.create(tenant_id=tid,unit=unit,role=role,
                        person=person,kind=role.kind,valid_from=day,actor=owner)
                old=assign(cp,head,first)
                assign(cp,treasurer,second)
                assign(cp,extra,first)
                assign(cp,extra,second)
                assign(bn,bn_head,first)
                self.assertEqual(UnitOfficeAssignment.objects.count(),5)
                self.assertEqual(subgroup_role.subgroup_id,subgroup.pk)
                self.assertEqual(subgroup_role.unit_id,bn.pk)
            for unit,group,kind in ((cp,subgroup,"additional"),(bn,foreign_group,"additional"),
                    (bn,subgroup,"head"),(bn,subgroup,"additional")):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,subgroup=group,kind=kind,
                        name="Denied subgroup fixture",normalized_name="denied subgroup fixture",actor=owner)
            for kwargs in (
                {"unit":cp,"role":head,"person":second,"kind":"head"},
                {"unit":cp,"role":treasurer,"person":first,"kind":"treasurer"},
                {"unit":cp,"role":extra,"person":first,"kind":"additional"},
                {"unit":bn,"role":extra,"person":second,"kind":"additional"},
                {"unit":bn,"role":bn_head,"person":second,"kind":"additional"},
                {"unit":cp,"role":extra,"person":foreign,"kind":"additional"},
                {"unit":foreign_unit,"role":foreign_role,"person":first,"kind":"head"},
            ):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    UnitOfficeAssignment.objects.create(tenant_id=tid,valid_from=day,actor=owner,**kwargs)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                UnitOfficeRole.objects.create(tenant_id=tid,unit=cp,kind="head",name="Other head",
                    normalized_name="other head",actor=owner)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                UnitOfficeRole.objects.create(tenant_id=tid,unit=foreign_unit,kind="additional",name="Denied",
                    normalized_name="denied",actor=owner)
            with tenant_transaction(tid):
                old.valid_to=day
                old.to_sequence=2
                old.save(update_fields=["valid_to","to_sequence"])
                new=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=cp,role=head,
                    person=first,kind="head",valid_from=day,from_sequence=2,actor=owner)
                self.assertEqual((old.valid_to,old.to_sequence),(new.valid_from,new.from_sequence))
                self.assertEqual(UnitOfficeAssignment.objects.filter(valid_to__isnull=True).count(),5)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            self.assertFalse(UnitOfficeAssignment.objects.exists())

    def test_deacon_foundation_tenant_constraints_and_term_independence(self):
        from .models import LeadershipTerm, DeaconMembership, BtsAssignment, Person
        from datetime import timedelta
        owner, outsider = [self.pending("deacon-foundation-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"BCS fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Foreign BCS fixture","Fixture").request_id,outsider.pk).tenant_id
            day=timezone.localdate()
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name="Foreign fixture",normalized_name="foreign fixture")
                foreign_term=LeadershipTerm.objects.create(tenant_id=other,name="Foreign term",starts_on=day,actor=outsider)
                foreign_deacon=DeaconMembership.objects.create(tenant_id=other,person=foreign,valid_from=day,actor=outsider)
            with tenant_transaction(tid):
                self.assertFalse(LeadershipTerm.objects.exists())
                self.assertFalse(DeaconMembership.objects.exists())
                self.assertFalse(BtsAssignment.objects.exists())
                grants=list(AccessGrant.objects.order_by("pk").values())
                term=LeadershipTerm.objects.create(tenant_id=tid,name="Optional term",starts_on=day-timedelta(days=30),
                    expected_end=day-timedelta(days=1),actor=owner)
                open_term=LeadershipTerm.objects.create(tenant_id=tid,name="No expected end",starts_on=day,actor=owner)
                first=Person.objects.create(tenant_id=tid,full_name="Deacon one fixture",normalized_name="deacon one fixture")
                second=Person.objects.create(tenant_id=tid,full_name="Deacon two fixture",normalized_name="deacon two fixture")
                third=Person.objects.create(tenant_id=tid,full_name="Deacon three fixture",normalized_name="deacon three fixture")
                one=DeaconMembership.objects.create(tenant_id=tid,person=first,term=term,valid_from=day-timedelta(days=10),actor=owner)
                two=DeaconMembership.objects.create(tenant_id=tid,person=second,valid_from=day,actor=owner)
                secretary=BtsAssignment.objects.create(tenant_id=tid,deacon=one,kind="secretary",valid_from=day,actor=owner)
                BtsAssignment.objects.create(tenant_id=tid,deacon=two,kind="treasurer",valid_from=day,actor=owner)
                for member in (one,two):
                    BtsAssignment.objects.create(tenant_id=tid,deacon=member,kind="additional",title="Ủy viên fixture",valid_from=day,actor=owner)
                self.assertEqual(DeaconMembership.objects.filter(valid_to__isnull=True).count(),2)
                self.assertEqual(BtsAssignment.objects.filter(valid_to__isnull=True).count(),4)
                self.assertIsNone(one.valid_to)
                self.assertIsNone(open_term.expected_end)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            for kwargs in (
                {"person":first},
                {"person":foreign},
                {"person":third,"term":foreign_term},
                {"person":third,"valid_to":day,"to_sequence":1},
            ):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    DeaconMembership.objects.create(tenant_id=tid,valid_from=day,actor=owner,**kwargs)
            for kwargs in (
                {"deacon":two,"kind":"secretary"},
                {"deacon":one,"kind":"treasurer"},
                {"deacon":foreign_deacon,"kind":"additional","title":"Denied fixture"},
                {"deacon":one,"kind":"additional","title":"Ủy viên fixture"},
                {"deacon":one,"kind":"additional"},
            ):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    BtsAssignment.objects.create(tenant_id=tid,valid_from=day,actor=owner,**kwargs)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                LeadershipTerm.objects.create(tenant_id=tid,name="Invalid fixture",starts_on=day,expected_end=day-timedelta(days=1),actor=owner)
            with tenant_transaction(tid):
                # Ending BTS does not terminate the BCS interval.
                secretary.valid_to=day
                secretary.to_sequence=2
                secretary.save(update_fields=["valid_to","to_sequence"])
                self.assertIsNone(DeaconMembership.objects.get(pk=one.pk).valid_to)
                self.assertEqual(DeaconMembership.objects.count(),2)
            self.assertFalse(LeadershipTerm.objects.exists())

    def test_ministry_assignment_foundation_tenant_and_current_pastor(self):
        from .models import MinistryAssignment, Person
        from datetime import date
        owner, outsider = [self.pending("ministry-foundation-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Ministry fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other ministry fixture","Fixture").request_id,outsider.pk).tenant_id
            day=timezone.localdate()
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name="Other fixture",normalized_name="other fixture")
                MinistryAssignment.objects.create(tenant_id=other,person=foreign,kind="pastor",valid_from=day,actor_id=outsider.pk)
            with tenant_transaction(tid):
                self.assertFalse(MinistryAssignment.objects.exists())
                first=Person.objects.create(tenant_id=tid,full_name="Ministry first fixture",normalized_name="ministry first fixture")
                second=Person.objects.create(tenant_id=tid,full_name="Ministry second fixture",normalized_name="ministry second fixture")
                grants=list(AccessGrant.objects.order_by("pk").values())
                for person in (first,second):
                    MinistryAssignment.objects.create(tenant_id=tid,person=person,kind="assistant",valid_from=day,actor_id=owner.pk)
                pastor=MinistryAssignment.objects.create(tenant_id=tid,person=first,kind="pastor",valid_from=day,actor_id=owner.pk)
                self.assertEqual(MinistryAssignment.objects.count(),3)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                MinistryAssignment.objects.create(tenant_id=tid,person=second,kind="pastor",valid_from=day,actor_id=owner.pk)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                MinistryAssignment.objects.create(tenant_id=tid,person=foreign,kind="staff",valid_from=day,actor_id=owner.pk)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                MinistryAssignment.objects.create(tenant_id=other,person=foreign,kind="staff",valid_from=day,actor_id=owner.pk)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                MinistryAssignment.objects.create(tenant_id=tid,person=second,kind="staff",valid_from=day,valid_to=day,to_sequence=1,actor_id=owner.pk)
            with tenant_transaction(tid):
                pastor.valid_to=day
                pastor.to_sequence=2
                pastor.save(update_fields=["valid_to","to_sequence"])
                MinistryAssignment.objects.create(tenant_id=tid,person=second,kind="pastor",valid_from=day,from_sequence=2,actor_id=owner.pk)
                self.assertEqual(MinistryAssignment.objects.filter(kind="pastor",valid_to__isnull=True).get().person_id,second.pk)
                self.assertEqual(MinistryAssignment.objects.filter(kind="pastor").count(),2)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
            self.assertFalse(MinistryAssignment.objects.exists())
            with tenant_transaction(other):
                self.assertEqual(MinistryAssignment.objects.get().person_id,foreign.pk)

    def test_ministry_authorized_service_preview_history_and_isolation(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_business_group, create_grant, revoke_grant
        from .ministry import preview, confirm
        from .models import MinistryAssignment, Person, PersonCapacity, AuditEvent, PersonVersion

        owner, operator, outsider = [self.pending("ministry-service-"+key) for key in ("owner","operator","other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Ministry service", "Fixture").request_id, owner.pk).tenant_id
            other = activate_registration(begin_registration(outsider.pk, "Ministry foreign", "Fixture").request_id, outsider.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            day = timezone.localdate()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id = tid
                operator.account_state = User.State.ACTIVE
                operator.is_active = True
                operator.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=operator, active=True)
                first = Person.objects.create(tenant_id=tid, full_name="Official fixture", normalized_name="official fixture",
                    member_code="TH-MV-1", gender="male", address="Fixture")
                second = Person.objects.create(tenant_id=tid, full_name="External fixture", normalized_name="external fixture")
                for obj, kind in ((first,"official"),(second,"external")):
                    PersonCapacity.objects.create(tenant_id=tid, person=obj, kind=kind, valid_from=day, actor_id=owner.pk)
            with tenant_transaction(other):
                foreign = Person.objects.create(tenant_id=other, full_name="Foreign fixture", normalized_name="foreign fixture")
                PersonCapacity.objects.create(tenant_id=other, person=foreign, kind="external", valid_from=day, actor_id=outsider.pk)
            op_raw, op_digest = new_token()
            AuthSession.objects.create(account=operator, digest=op_digest, epoch=operator.session_epoch, created_at=now, last_seen=now)
            data = {"person_id": first.pk, "kind": "pastor", "effective_on": day.isoformat()}
            with self.assertRaises(PermissionDenied):
                preview(raw, "assign", None, data)
            group = create_business_group(raw, "Ministry service fixture", "church", [
                ("org.view",""),("person.view","identity"),("person.search","identity"),
                ("leadership.assign",""),("leadership.end","")])
            grant = create_grant(raw, member.pk, group)
            with tenant_transaction(tid):
                grants = list(AccessGrant.objects.order_by("pk").values())
            with self.assertRaises(PermissionDenied):
                preview(op_raw, "assign", None, dict(data, person_id=foreign.pk))
            with self.assertRaises(ValidationError):
                preview(op_raw, "assign", None, dict(data, effective_on="2999-01-01"))
            token = preview(op_raw,"assign",None,data)["token"]
            first_role = confirm(op_raw,"assign",None,data,token)
            from tenancy.organization import profile
            self.assertEqual(profile(op_raw)["personnel"]["ministry"],[{"name":"Official fixture","title":"Quản nhiệm"}])
            with self.assertRaises(ValidationError):
                confirm(op_raw,"assign",None,data,token)
            replacement = dict(data,person_id=second.pk)
            with self.assertRaises(ValidationError):
                preview(op_raw,"assign",None,replacement)
            token = preview(op_raw,"replace",first_role,replacement)["token"]
            second_role = confirm(op_raw,"replace",first_role,replacement,token)
            self.assertEqual(profile(op_raw)["personnel"]["ministry"],[{"name":"External fixture","title":"Quản nhiệm"}])
            changed = dict(replacement,title="Updated fixture")
            token = preview(op_raw,"change",second_role,changed)["token"]
            third_role = confirm(op_raw,"change",second_role,changed,token)
            end = {"effective_on": day.isoformat()}
            token = preview(op_raw,"end",third_role,end)["token"]
            confirm(op_raw,"end",third_role,end,token)
            self.assertEqual(profile(op_raw)["personnel"]["ministry"],[])
            with tenant_transaction(tid):
                old, new, changed_row = [MinistryAssignment.objects.get(pk=pk) for pk in (first_role,second_role,third_role)]
                self.assertEqual((old.valid_to,old.to_sequence),(new.valid_from,new.from_sequence))
                self.assertEqual((new.valid_to,new.to_sequence),(changed_row.valid_from,changed_row.from_sequence))
                self.assertFalse(MinistryAssignment.objects.filter(valid_to__isnull=True).exists())
                self.assertEqual(Person.objects.count(),2)
                self.assertEqual(PersonCapacity.objects.filter(kind="official",valid_to__isnull=True).count(),1)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants)
                self.assertEqual(AuditEvent.objects.filter(object_kind="ministry_assignment").count(),4)
                self.assertEqual(PersonVersion.objects.filter(action__startswith="leadership.").count(),5)
            from django.test import Client
            client = Client()
            client.cookies["echurch_auth"] = op_raw
            admin_client = Client()
            admin_client.cookies["echurch_auth"] = raw
            self.assertEqual(admin_client.get("/ministry/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                profile(raw)
            settings=admin_client.get("/settings/church/",secure=True)
            self.assertContains(settings,"Phân quyền")
            self.assertNotContains(settings,"Nhân sự hiện hành")
            self.assertEqual(admin_client.get("/settings/church/",{"tab":"church"},secure=True).status_code,403)
            self.assertContains(client.get("/",secure=True),"/ministry/")
            self.assertContains(client.get("/ministry/",secure=True),"chưa có người đảm nhiệm")
            self.assertEqual(client.get("/ministry/?history=1",secure=True).status_code,403)
            result = client.post("/ministry/",{"stage":"pick","q":"Foreign fixture"},secure=True)
            self.assertNotContains(result,"Foreign fixture")
            result = client.post("/ministry/",{"stage":"pick","q":"External fixture"},secure=True)
            self.assertContains(result,"External fixture")
            self.assertContains(result,"Hồ sơ bổ sung")
            payload = dict(data,person_id=second.pk,kind="assistant",title="UI fixture",
                duty="Support",service_form="volunteer",operation="assign",stage="preview")
            result = client.post("/ministry/",payload,secure=True)
            self.assertContains(result,"Xem trước — chưa lưu")
            with tenant_transaction(tid):
                self.assertFalse(MinistryAssignment.objects.filter(valid_to__isnull=True).exists())
            token_ui = result.context["preview"]["token"]
            result = client.post("/ministry/",dict(payload,stage="confirm",preview=token_ui),secure=True)
            self.assertRedirects(result,"/ministry/",fetch_redirect_response=False)
            self.assertContains(client.get("/ministry/",secure=True),"UI fixture")
            page=client.get("/settings/church/",secure=True)
            self.assertContains(page,"UI fixture — External fixture")
            self.assertNotContains(page,"Foreign fixture")
            self.assertNotContains(page,"Updated fixture")
            with tenant_transaction(tid):
                # Change only the source identity in this isolated fixture.
                Person.objects.filter(pk=second.pk).update(full_name="Renamed source fixture",normalized_name="renamed source fixture")
            self.assertContains(client.get("/settings/church/",secure=True),"UI fixture — Renamed source fixture")
            self.assertNotContains(client.get("/settings/church/",secure=True),"UI fixture — External fixture")
            history_group = create_business_group(raw,"Ministry history fixture","church",[("audit.view","history")])
            history_grant = create_grant(raw,member.pk,history_group)
            self.assertContains(client.get("/ministry/?history=1",secure=True),"Updated fixture")
            revoke_grant(raw,history_grant,"Fixture history revoke")
            self.assertEqual(client.get("/ministry/?history=1",secure=True).status_code,403)
            csrf_client = Client(enforce_csrf_checks=True)
            csrf_client.cookies["echurch_auth"] = op_raw
            self.assertEqual(csrf_client.post("/ministry/",payload,secure=True).status_code,403)
            token = preview(op_raw,"assign",None,dict(data,kind="assistant"))["token"]
            revoke_grant(raw,grant,"Fixture revoke")
            with self.assertRaises(PermissionDenied):
                confirm(op_raw,"assign",None,dict(data,kind="assistant"),token)
            readonly_group=create_business_group(raw,"Church profile no identity fixture","church",[("org.view","")])
            create_grant(raw,member.pk,readonly_group)
            self.assertIsNone(profile(op_raw)["personnel"])
            self.assertNotContains(client.get("/settings/church/",secure=True),"Renamed source fixture")
            self.assertNotContains(client.get("/settings/church/",secure=True),"Nhân sự hiện hành")

    def test_activation_atomic_and_idempotent(self):
        user = self.pending("fixture-register")
        with self.runtime():
            req = begin_registration(user.pk, "HT thử nghiệm", "Địa chỉ A")
            result = activate_registration(req.request_id, user.pk)
            again = activate_registration(req.request_id, user.pk)
            self.assertEqual(result, again)
            self.assertEqual(result.state, Registration.State.ACTIVATED)
            with tenant_transaction(result.tenant_id):
                self.assertEqual(Tenant.objects.get().state, Tenant.State.ACTIVE)
                self.assertEqual(TenantAccount.objects.count(), 1)
                self.assertEqual(TenantAccount.objects.get().account_id, user.pk)
                from .models import (ChurchStructure, OrganizationUnit, Person, MinistryAssignment,
                                     DeaconMembership, BtsAssignment, Subgroup, UnitOfficeAssignment)
                from finance.models import FinEntry
                for model in (Person, MinistryAssignment, DeaconMembership, BtsAssignment,
                              Subgroup, UnitOfficeAssignment, FinEntry):
                    self.assertFalse(model.objects.exists(), model.__name__)
                self.assertSetEqual(set(ChurchStructure.objects.values_list("kind", flat=True)), {"ministry", "bcs", "bts"})
                self.assertFalse(OrganizationUnit.objects.exists())
                self.assertEqual(AccessGrant.objects.count(), 1)
                grant = AccessGrant.objects.get()
                self.assertEqual(grant.member_id, TenantAccount.objects.get().pk)
                self.assertEqual(grant.scope_type, "church")
                self.assertIsNone(grant.scope_unit_id)
                self.assertIsNone(grant.scope_fund_id)
                self.assertEqual(Fund.objects.count(), 2)
                self.assertSetEqual(set(GroupPermission.objects.values_list("action_code", flat=True)), set(ADMIN_ACTIONS))
                self.assertSetEqual(set(Fund.objects.values_list("name", flat=True)), {"Tự Trị", "Xây Dựng"})
                self.assertFalse(Fund.objects.exclude(opening_amount=0).exists())
        user.refresh_from_db()
        self.assertTrue(user.can_use_account)

    def test_duplicate_only_exact_pair_and_flag(self):
        a = self.pending("fixture-first")
        b = self.pending("fixture-second")
        c = self.pending("fixture-third")
        d = self.pending("fixture-flag")
        with self.runtime():
            first = begin_registration(a.pk, "Hội Thánh A", "Địa chỉ A")
            first_result = activate_registration(first.request_id, a.pk)
            second = begin_registration(b.pk, "  HỘI THÁNH A ", "Địa  chỉ A")
            self.assertEqual(activate_registration(second.request_id, b.pk).state, Registration.State.REVIEW)
            third = begin_registration(c.pk, "Hội Thánh A", "Địa chỉ B")
            third_result = activate_registration(third.request_id, c.pk)
            self.assertNotEqual(first_result.tenant_id, third_result.tenant_id)
            flagged = begin_registration(d.pk, "Hội Thánh C", "Địa chỉ C", security_flag=True)
            self.assertEqual(activate_registration(flagged.request_id, d.pk).state, Registration.State.REVIEW)
            with tenant_transaction(third_result.tenant_id):
                self.assertEqual(Fund.objects.count(), 2)
        b.refresh_from_db()
        self.assertIsNone(b.active_tenant_id)

    def test_unverified_and_bootstrap_rollback(self):
        user = self.pending("fixture-unverified", verified=False)
        verified = self.pending("fixture-rollback")
        with self.runtime():
            req = begin_registration(user.pk, "HT thử", "Địa chỉ")
            with self.assertRaises(PermissionDenied):
                activate_registration(req.request_id, user.pk)
            req2 = begin_registration(verified.pk, "HT khác", "Địa chỉ")
            with patch("tenancy.registration.Fund.objects.bulk_create", side_effect=RuntimeError("fixture failure")):
                with self.assertRaises(RuntimeError):
                    activate_registration(req2.request_id, verified.pk)
            req2.refresh_from_db()
            self.assertEqual(req2.state, Registration.State.PENDING)
            self.assertIsNone(req2.activated_tenant_id)
        verified.refresh_from_db()
        self.assertIsNone(verified.active_tenant_id)
        self.assertFalse(Tenant.objects.exists())
        self.assertFalse(Fund.objects.exists())
        from .models import ChurchStructure, OrganizationUnit
        for model in (TenantAccount, AccessGrant, PermissionGroup, GroupPermission, ChurchStructure, OrganizationUnit):
            self.assertFalse(model.objects.exists(), model.__name__)
        user.refresh_from_db()
        self.assertIsNone(user.active_tenant_id)
        with self.runtime():
            retried = activate_registration(req2.request_id, verified.pk)
            self.assertEqual(retried.state, Registration.State.ACTIVATED)
            with tenant_transaction(retried.tenant_id):
                self.assertEqual(TenantAccount.objects.count(), 1)
                self.assertEqual(AccessGrant.objects.count(), 1)
                self.assertEqual(Fund.objects.count(), 2)
        self.assertEqual(Tenant.objects.count(), 1)

    def test_composite_fk_rejects_cross_tenant_group(self):
        a = self.pending("fixture-group-a")
        b = self.pending("fixture-group-b")
        with self.runtime():
            ar = begin_registration(a.pk, "A", "A")
            br = begin_registration(b.pk, "B", "B")
            aid = activate_registration(ar.request_id, a.pk).tenant_id
            bid = activate_registration(br.request_id, b.pk).tenant_id
            with tenant_transaction(bid):
                other_group_id = PermissionGroup.objects.get().pk
            with self.assertRaises(IntegrityError):
                with tenant_transaction(aid):
                    GroupPermission.objects.create(tenant_id=aid, group_id=other_group_id, action_code="finance.view")

    def test_audit_append_only_and_tenant_scope(self):
        from .models import AuditEvent
        user = self.pending("fixture-audit")
        with self.runtime():
            req = begin_registration(user.pk, "Audit fixture", "Address")
            aid = activate_registration(req.request_id, user.pk).tenant_id
            with tenant_transaction(aid):
                self.assertEqual(AuditEvent.objects.filter(action="tenant.activate").count(), 1)
            with self.assertRaises(DatabaseError):
                with tenant_transaction(aid):
                    AuditEvent.objects.update(result="modified")
            self.assertEqual(AuditEvent.objects.count(), 0)
            with self.assertRaises(DatabaseError):
                with tenant_transaction(aid):
                    AuditEvent.objects.all().delete()
            with tenant_transaction(aid):
                self.assertEqual(AuditEvent.objects.filter(action="tenant.activate").count(), 1)

    def test_church_admin_optional_factor_and_no_business_permissions(self):
        from accounts.models import AuthSession, TotpDevice, SecurityEvent
        from accounts.security import new_token
        from .access import tenant_access, session_state

        user = self.pending("fixture-permissions")
        with self.runtime():
            req = begin_registration(user.pk, "Permission fixture", "Address")
            aid = activate_registration(req.request_id, user.pk).tenant_id
            user.refresh_from_db()
            raw, digest = new_token()
            now = timezone.now()
            session = AuthSession.objects.create(
                account=user, digest=digest, epoch=user.session_epoch, created_at=now, last_seen=now,
            )
            self.assertEqual(session_state(raw), "ready")
            with tenant_access(raw, "access.view") as principal:
                self.assertEqual(principal.tenant_id, aid)
            TotpDevice.objects.create(account=user, encrypted_secret="test-only-not-a-real-seed", confirmed_at=now)
            self.assertEqual(session_state(raw), "otp")
            with self.assertRaises(PermissionDenied):
                with tenant_access(raw, "access.view"):
                    pass
            session.second_factor_at = now
            session.save(update_fields=["second_factor_at"])
            with tenant_access(raw, "access.view") as principal:
                self.assertEqual(principal.tenant_id, aid)
            with self.assertRaises(PermissionDenied):
                with tenant_access(raw, "finance.view"):
                    pass
            with tenant_transaction(aid):
                AccessGrant.objects.update(revoked_at=timezone.now())
            with self.assertRaises(PermissionDenied):
                with tenant_access(raw, "access.view"):
                    pass
            self.assertTrue(SecurityEvent.objects.filter(action="access.denied").exists())

    def test_settings_four_tabs_navigation_and_scope(self):
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import OrganizationUnit

        owner, outsider = [self.pending("settings-tabs-"+key) for key in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Settings fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other settings fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                OrganizationUnit.objects.create(tenant_id=other,kind="bn",department_mode="manual",name="Foreign BN fixture")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Ordinary BN fixture")
                OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",
                    women_supplement=True,name="Women BN fixture")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Settings church fixture",scope_types=["church"])
                for action,field in (("org.view",""),("age.configure",""),("person.view","identity")):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                finance_group=PermissionGroup.objects.create(tenant_id=tid,name="Settings fund fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=finance_group,action_code="finance.view",field_group="")
                fund=Fund.objects.get(kind="self_support")
            client=Client()
            client.cookies["echurch_auth"]=raw
            url="/settings/church/"
            self.assertEqual(client.get(url,secure=True).context["tabs"],[("access","Phân quyền")])
            for tab in ("church","departments","finance"):
                self.assertEqual(client.get(url,{"tab":tab},secure=True).status_code,403)
            with tenant_transaction(tid):
                church_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                fund_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=finance_group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            tabs=[("church","Hội Thánh"),("departments","Ban Ngành"),("finance","Tài Chính"),("access","Phân quyền")]
            browser_pages={}
            for tab,label in tabs:
                response=client.get(url,{"tab":tab},secure=True)
                browser_pages[tab]=response
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.context["tabs"],tabs)
                self.assertContains(response,'aria-current="page"',count=1)
                self.assertContains(response,'<html lang="vi">')
                self.assertContains(response,'name="viewport"')
                self.assertContains(response,'accounts/site.css')
                self.assertNotContains(response,"Foreign BN fixture")
            check_browser_settings(self,browser_pages)
            departments=client.get(url,{"tab":"departments"},secure=True)
            for label in ("Ordinary BN fixture","Women BN fixture","Điều hành và nhiệm kỳ",
                    "Nhiệm kỳ Ban Chấp Sự / Ban Trị Sự","Cấu hình độ tuổi và Tiễn–Đón"):
                self.assertContains(departments,label)
            self.assertEqual([unit.name for unit in departments.context["departments"]],["Ordinary BN fixture","Women BN fixture"])
            self.assertContains(client.get(url,{"tab":"finance"},secure=True),"Thiết lập Tài Chính")
            self.assertEqual(client.get(url+"?tab=church&tab=finance",secure=True).status_code,403)
            self.assertEqual(client.get(url,{"tab":"women"},secure=True).status_code,403)
            self.assertEqual(client.post(url+"?tab=departments",{},secure=True).status_code,403)
            with tenant_transaction(tid):
                church_grant.revoked_at=timezone.now()
                church_grant.save(update_fields=["revoked_at"])
                fund_grant.revoked_at=timezone.now()
                fund_grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url,secure=True).context["tabs"],[("access","Phân quyền")])
            for tab in ("church","departments","finance"):
                self.assertEqual(client.get(url,{"tab":tab},secure=True).status_code,403)

    def test_http_registration_login_2fa_and_dashboard(self):
        import re
        from cryptography.fernet import Fernet
        from django.core import mail
        from django.test import Client, override_settings
        import pyotp
        from accounts.models import AuthSession
        from accounts.security import token_digest

        client = Client(enforce_csrf_checks=True, HTTP_ORIGIN='https://testserver')
        with self.runtime(), override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            ECHURCH_TOTP_KEY=Fernet.generate_key().decode(),
        ):
            self.assertEqual(client.get("/auth/register/", secure=True).status_code, 200)
            data = {"church": "HT giao diện", "address": "Địa chỉ fixture", "name": "Fixture User",
                    "email": "web-fixture@example.com", "phone": "", "password": "Z7!qaLp99VnD"}
            self.assertEqual(client.post("/auth/register/", data, secure=True).status_code, 403)
            data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
            self.assertEqual(client.post("/auth/register/", data, secure=True, HTTP_ORIGIN="https://invalid.example").status_code, 403)
            missing = {**data, "address": "  "}
            invalid_registration=client.post("/auth/register/", missing, secure=True)
            self.assertContains(invalid_registration, 'id_address_error')
            check_browser_settings(self,{"U01-error":invalid_registration},{"U01-error":""})
            self.assertFalse(Registration.objects.exists())
            self.assertFalse(User.objects.filter(email_normalized=data["email"]).exists())
            self.assertEqual(len(mail.outbox), 0)
            response = client.post("/auth/register/", data, secure=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(mail.outbox), 1)
            raw = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[0].body).group(1)
            self.assertEqual(client.get("/auth/verify/", secure=True).status_code, 200)
            self.assertEqual(Registration.objects.get().state, Registration.State.PENDING)
            response = client.post("/auth/verify/", {"token": raw, "csrfmiddlewaretoken": client.cookies["csrftoken"].value}, secure=True)
            self.assertContains(response, "đã được kích hoạt")
            self.assertEqual(Registration.objects.get().state, Registration.State.ACTIVATED)
            response = client.post("/auth/login/", {"email": data["email"], "password": data["password"],
                                  "csrfmiddlewaretoken": client.cookies["csrftoken"].value}, secure=True)
            self.assertRedirects(response, "/", fetch_redirect_response=False)
            self.assertIsNotNone(User.objects.get(email_normalized=data["email"]).last_login)
            old = client.cookies["echurch_auth"].value
            self.assertTrue(client.cookies["echurch_auth"]["httponly"])
            self.assertTrue(client.cookies["echurch_auth"]["secure"])
            self.assertContains(client.get("/", secure=True), "HT giao diện")
            response = client.post("/auth/2fa/enroll/", {"action": "start", "csrfmiddlewaretoken": client.cookies["csrftoken"].value}, secure=True)
            secret = response.context["secret"]
            self.assertTrue(secret)
            response = client.post("/auth/2fa/enroll/", {"code": pyotp.TOTP(secret).now(),
                                   "csrfmiddlewaretoken": client.cookies["csrftoken"].value}, secure=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.context["codes"]), 10)
            self.assertNotEqual(client.cookies["echurch_auth"].value, old)
            self.assertFalse(AuthSession.objects.filter(digest=token_digest(old)).exists())
            self.assertIsNotNone(User.objects.get(email_normalized=data["email"]).last_login)
            self.assertContains(client.get("/auth/profile/", secure=True), "Lần đăng nhập gần nhất")
            self.assertContains(client.get("/", secure=True), "HT giao diện")
            self.assertContains(client.get("/settings/access/", secure=True), "Quản trị Hội Thánh")
            self.assertEqual(client.get("/admin/", secure=True).status_code, 404)
            from accounts.models import SecurityEvent
            account = User.objects.get(email_normalized=data["email"])
            for action in ("auth.verify", "auth.password", "auth.factor_enroll"):
                self.assertTrue(SecurityEvent.objects.filter(account=account, action=action, result="success").exists())
            session_token = client.cookies["echurch_auth"].value
            self.assertRedirects(client.post("/auth/logout/", {"csrfmiddlewaretoken": client.cookies["csrftoken"].value},
                secure=True), "/auth/login/", fetch_redirect_response=False)
            self.assertTrue(SecurityEvent.objects.filter(account=account, action="auth.logout", result="success").exists())
            logs = repr(list(SecurityEvent.objects.values()))
            for credential in (data["password"], account.password, raw, old, secret, session_token, *response.context["codes"]):
                self.assertNotIn(credential, logs)

    def test_http_reset_rate_limit_single_use_and_session_revocation(self):
        import re
        from django.core import mail
        from django.test import Client, override_settings
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token

        user = self.pending("fixture-reset")
        user.set_password("Q7!xN3vyL5mA")
        user.save(update_fields=["password"])
        client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        with self.runtime(), override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            req = begin_registration(user.pk, "Reset HT", "Fixture")
            activate_registration(req.request_id, user.pk)
            user.refresh_from_db()
            now = timezone.now()
            _, digest = new_token()
            AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                                       created_at=now, last_seen=now)
            TotpDevice.objects.create(account=user, encrypted_secret="fixture-only", confirmed_at=now)
            client.get("/auth/reset/", secure=True)
            csrf = client.cookies["csrftoken"].value
            payload = {"email": user.email, "csrfmiddlewaretoken": csrf}
            self.assertEqual(client.post("/auth/reset/", {"email": user.email}, secure=True).status_code, 403)
            for _ in range(4):
                response = client.post("/auth/reset/", payload, secure=True)
                self.assertContains(response, "Nếu email đủ điều kiện")
            self.assertEqual(len(mail.outbox), 3)
            old = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[0].body).group(1)
            raw = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[-1].body).group(1)
            data = {"token": old, "password": "J8!vX5pmL3qW", "confirm_password": "J8!vX5pmL3qW",
                    "csrfmiddlewaretoken": csrf}
            self.assertContains(client.post("/auth/reset/confirm/", data, secure=True), "không hợp lệ")
            data["token"] = raw
            self.assertContains(client.post("/auth/reset/confirm/", data, secure=True), "Đã đổi mật khẩu")
            user.refresh_from_db()
            self.assertTrue(user.check_password(data["password"]))
            self.assertTrue(AuthSession.objects.filter(account=user, revoked_at__isnull=False).exists())
            self.assertTrue(TotpDevice.objects.filter(account=user, confirmed_at__isnull=False).exists())
            self.assertContains(client.post("/auth/reset/confirm/", data, secure=True), "không hợp lệ")
            unknown = client.post("/auth/reset/", {"email": "unknown@example.com", "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(unknown, "Nếu email đủ điều kiện")
            self.assertEqual(len(mail.outbox), 3)
            # TC-SEC-01j: real reset success and denial events carry time,
            # result and authenticated account, never request credentials.
            from accounts.models import SecurityEvent
            events=SecurityEvent.objects.filter(action="auth.reset",created_at__gte=now)
            self.assertEqual(events.filter(result="success",account=user).count(),1)
            self.assertEqual(events.filter(result="denied",account__isnull=True).count(),2)
            self.assertEqual(events.count(),3)
            self.assertTrue(all(event.created_at>=now for event in events))
            logs=repr(list(SecurityEvent.objects.values()))
            for credential in (old,raw,csrf,data["password"],user.password,"Q7!xN3vyL5mA"):
                self.assertNotIn(credential,logs)

    def test_profile_and_logout_all_require_factor(self):
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token

        user = self.pending("fixture-profile")
        client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        with self.runtime():
            req = begin_registration(user.pk, "Profile HT", "Fixture")
            activate_registration(req.request_id, user.pk)
            user.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            session = AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                                                 created_at=now, last_seen=now)
            client.cookies["echurch_auth"] = raw
            self.assertEqual(client.get("/auth/profile/", secure=True).status_code, 200)
            TotpDevice.objects.create(account=user, encrypted_secret="fixture-only", confirmed_at=now)
            self.assertEqual(client.get("/auth/profile/", secure=True).status_code, 403)
            session.second_factor_at = now
            session.save(update_fields=["second_factor_at"])
            self.assertEqual(client.get("/auth/profile/", secure=True).status_code, 200)
            csrf = client.cookies["csrftoken"].value
            self.assertRedirects(client.post("/auth/profile/", {"display_name": "Fixture name", "phone": "",
                                 "csrfmiddlewaretoken": csrf}, secure=True), "/auth/profile/", fetch_redirect_response=False)
            user.refresh_from_db()
            self.assertEqual(user.display_name, "Fixture name")
            self.assertEqual(client.get("/auth/logout-all/", secure=True).status_code, 405)
            self.assertRedirects(client.post("/auth/logout-all/", {"csrfmiddlewaretoken": csrf}, secure=True),
                                 "/auth/login/", fetch_redirect_response=False)
            client.cookies["echurch_auth"] = raw
            self.assertEqual(client.get("/auth/profile/", secure=True).status_code, 403)

    def test_grant_and_revoke_preserve_last_admin_and_other_source(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_grant, revoke_grant
        from .access import tenant_access
        from .models import AuditEvent

        first = self.pending("fixture-grant-first")
        other = self.pending("fixture-grant-other")
        with self.runtime():
            req = begin_registration(first.pk, "Grant HT", "Fixture")
            tenant_id = activate_registration(req.request_id, first.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tenant_id):
                other.active_tenant_id = tenant_id
                other.account_state = User.State.ACTIVE
                other.is_active = True
                other.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tenant_id, account=other, active=True)
                bootstrap = AccessGrant.objects.get()
                group = PermissionGroup.objects.get()
                viewer = PermissionGroup.objects.create(tenant_id=tenant_id, name="View")
                GroupPermission.objects.create(tenant_id=tenant_id, group=viewer, action_code="access.view")
                business = PermissionGroup.objects.create(tenant_id=tenant_id, name="Business")
                GroupPermission.objects.create(tenant_id=tenant_id, group=business, action_code="finance.view")
            with self.assertRaises(ValidationError):
                revoke_grant(raw, bootstrap.pk, "Last admin")
            with self.assertRaises(PermissionDenied):
                create_grant(raw, member.pk, business.pk)
            with self.assertRaises(PermissionDenied):
                create_grant(raw, bootstrap.member_id, group.pk)
            admin_id = create_grant(raw, member.pk, group.pk)
            view_id = create_grant(raw, member.pk, viewer.pk)
            with self.assertRaises(ValidationError):
                create_grant(raw, member.pk, viewer.pk)
            other_raw, other_digest = new_token()
            TotpDevice.objects.create(account=other, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=other, digest=other_digest, epoch=other.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            revoke_grant(raw, admin_id, "Change assignment")
            with tenant_access(other_raw, "access.view"):
                pass
            with self.assertRaises(PermissionDenied):
                with tenant_access(other_raw, "access.revoke"):
                    pass
            revoke_grant(raw, view_id, "End assignment")
            with self.assertRaises(PermissionDenied):
                with tenant_access(other_raw, "access.view"):
                    pass
            with tenant_transaction(tenant_id):
                event = AuditEvent.objects.filter(action="access.revoke", object_id=str(admin_id)).get()
                self.assertIsNone(event.before["revoked_at"])
                self.assertIsNotNone(event.after["revoked_at"])

    def test_admin_transfer_to_active_successor_and_cross_tenant_denied(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_grant, revoke_grant

        first = self.pending("fixture-transfer-first")
        other = self.pending("fixture-transfer-other")
        foreign = self.pending("fixture-transfer-foreign")
        with self.runtime():
            req = begin_registration(first.pk, "Transfer HT", "Fixture")
            tid = activate_registration(req.request_id, first.pk).tenant_id
            req2 = begin_registration(foreign.pk, "Foreign HT", "Fixture")
            fid = activate_registration(req2.request_id, foreign.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(fid):
                foreign_member = TenantAccount.objects.get()
                foreign_group = PermissionGroup.objects.get()
            with tenant_transaction(tid):
                other.active_tenant_id = tid
                other.account_state = User.State.ACTIVE
                other.is_active = True
                other.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=other, active=True)
                group = PermissionGroup.objects.get()
                bootstrap = AccessGrant.objects.get()
            with self.assertRaises(PermissionDenied):
                create_grant(raw, foreign_member.pk, group.pk)
            with self.assertRaises(PermissionDenied):
                create_grant(raw, member.pk, foreign_group.pk)
            successor_id=create_grant(raw, member.pk, group.pk,reason="Successor transfer fixture")
            revoke_grant(raw, bootstrap.pk, "Successor active")
            # TC-USR-03d: successful handover preserves both grant records and audit evidence.
            from .models import AuditEvent
            with tenant_transaction(tid):
                previous=AccessGrant.objects.get(pk=bootstrap.pk)
                successor=AccessGrant.objects.get(pk=successor_id)
                self.assertIsNotNone(previous.revoked_at)
                self.assertIsNone(successor.revoked_at)
                self.assertEqual(successor.member_id,member.pk)
                created=AuditEvent.objects.get(action="access.grant",object_kind="access_grant",object_id=str(successor_id),result="success")
                revoked=AuditEvent.objects.get(action="access.revoke",object_kind="access_grant",object_id=str(bootstrap.pk),result="success")
                self.assertEqual(created.actor_id,first.pk)
                self.assertEqual(created.after["member_id"],member.pk)
                self.assertEqual(created.reason,"Successor transfer fixture")
                self.assertIsNone(revoked.before["revoked_at"])
                self.assertEqual(revoked.after["revoked_at"],previous.revoked_at.isoformat())
                self.assertEqual(revoked.reason,"Successor active")

    def test_invite_new_existing_replay_revocation_and_cross_tenant(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .invitations import issue_invitation, accept_invitation, revoke_invitation
        from .models import Invitation
        from .access import tenant_access

        first = self.pending("fixture-invite-admin")
        foreign = self.pending("fixture-invite-foreign")
        with self.runtime():
            req = begin_registration(first.pk, "Invite HT", "Fixture")
            tid = activate_registration(req.request_id, first.pk).tenant_id
            req2 = begin_registration(foreign.pk, "Other HT", "Fixture")
            fid = activate_registration(req2.request_id, foreign.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                group = PermissionGroup.objects.create(tenant_id=tid, name="View")
                GroupPermission.objects.create(tenant_id=tid, group=group, action_code="access.view")
                group2 = PermissionGroup.objects.create(tenant_id=tid, name="View second")
                GroupPermission.objects.create(tenant_id=tid, group=group2, action_code="access.view")
            target = "invited@example.com"
            old = issue_invitation(raw, target, group.pk, "fixture-source")
            with tenant_transaction(tid):
                expiry = Invitation.objects.get(email=target).expires_at
            with patch("django.utils.timezone.now", return_value=expiry), self.assertRaises(ValidationError):
                accept_invitation(old, name="Fixture", password="J8!vX5pmL3qW")
            self.assertFalse(User.objects.filter(email_normalized=target).exists())
            token = issue_invitation(raw, target, group.pk, "fixture-source")
            from accounts.sessions import login_password
            self.assertIsNone(login_password(target, "J8!vX5pmL3qW", "fixture-unaccepted-invite"))
            self.assertFalse(User.objects.filter(email_normalized=target).exists())
            self.assertFalse(AuthSession.objects.filter(account__email_normalized=target).exists())
            self.assertEqual(Invitation.objects.count(), 0)
            with tenant_transaction(fid):
                self.assertEqual(Invitation.objects.count(), 0)
            with self.assertRaises(ValidationError):
                accept_invitation(old, name="Invited", password="J8!vX5pmL3qW")
            accept_invitation(token, name="Invited", password="J8!vX5pmL3qW")
            account = User.objects.get(email_normalized=target)
            self.assertTrue(account.can_use_account)
            self.assertEqual(account.active_tenant_id, tid)
            with self.assertRaises(ValidationError):
                accept_invitation(token, name="Invited", password="J8!vX5pmL3qW")
            existing_token = issue_invitation(raw, target, group2.pk, "fixture-source")
            with self.assertRaises(ValidationError):
                accept_invitation(existing_token, name="Replacement", password="J8!vX5pmL3qW")
            user_raw, user_digest = new_token()
            AuthSession.objects.create(account=account, digest=user_digest, epoch=account.session_epoch,
                                       created_at=now, last_seen=now)
            accept_invitation(existing_token, session_token=user_raw)
            self.assertEqual(User.objects.filter(email_normalized=target).count(), 1)
            with tenant_access(user_raw, "access.view"):
                pass
            self.assertIsNone(issue_invitation(raw, target, group2.pk, "fixture-source"))
            foreign_token = issue_invitation(raw, foreign.email, group.pk, "fixture-source")
            with self.assertRaises(ValidationError):
                accept_invitation(foreign_token, name="No transfer", password="J8!vX5pmL3qW")
            with tenant_transaction(tid):
                inv = Invitation.objects.get(email=foreign.email)
            revoke_invitation(raw, inv.pk, "Fixture revoke")
            with self.assertRaises(ValidationError):
                accept_invitation(foreign_token, name="No transfer", password="J8!vX5pmL3qW")

    def test_group_preview_and_disable_keep_audit_and_deny_self_edit(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_group, preview_group, confirm_group
        from .models import AuditEvent, GroupChangePreview
        from accounts.security import token_digest

        first = self.pending("fixture-group-admin")
        with self.runtime():
            req = begin_registration(first.pk, "Group HT", "Fixture")
            tid = activate_registration(req.request_id, first.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                bootstrap = PermissionGroup.objects.get()
            with self.assertRaises(PermissionDenied):
                preview_group(raw, bootstrap.pk, name="Self", actions=["access.view"], reason="Denied")
            with self.assertRaises(PermissionDenied):
                create_group(raw, "Forbidden", ["finance.view"])
            gid = create_group(raw, "Viewer", ["access.view"])
            token, labels = preview_group(raw, gid, name="Viewer revised", actions=["access.view"], reason="Rename")
            self.assertEqual(labels, [])
            with tenant_transaction(tid):
                preview = GroupChangePreview.objects.get(digest=token_digest(token))
                self.assertNotEqual(preview.digest, token)
            with self.assertRaises(ValidationError):
                confirm_group(raw, gid, token + "invalid")
            confirm_group(raw, gid, token)
            with tenant_transaction(tid):
                self.assertIsNotNone(GroupChangePreview.objects.get(digest=token_digest(token)).consumed_at)
            with self.assertRaises(ValidationError):
                confirm_group(raw, gid, token)
            token, _ = preview_group(raw, gid, name="Viewer revised", actions=[], disable=True, reason="End")
            confirm_group(raw, gid, token)
            with tenant_transaction(tid):
                self.assertFalse(PermissionGroup.objects.get(pk=gid).active)
                event = AuditEvent.objects.get(action="access.group_edit", object_id=str(gid))
                self.assertEqual(event.before["name"], "Viewer")
                self.assertEqual(event.after["name"], "Viewer revised")

    def test_http_invitation_and_group_creation(self):
        import re
        from .models import Invitation
        from django.core import mail
        from django.test import Client, override_settings
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token

        first = self.pending("fixture-web-invite")
        admin_client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        recipient = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        with self.runtime(), override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            req = begin_registration(first.pk, "Web invite HT", "Fixture")
            tid = activate_registration(req.request_id, first.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            admin_client.cookies["echurch_auth"] = raw
            self.assertEqual(admin_client.get("/settings/access/groups/create/", secure=True).status_code, 200)
            csrf = admin_client.cookies["csrftoken"].value
            self.assertRedirects(admin_client.post("/settings/access/groups/create/",
                {"name": "Web viewer", "actions": ["access.view"], "csrfmiddlewaretoken": csrf}, secure=True),
                "/settings/access/", fetch_redirect_response=False)
            with tenant_transaction(tid):
                group_id = PermissionGroup.objects.get(name="Web viewer").pk
            response = admin_client.post("/settings/access/invite/", {
                "email": "web-invited@example.com", "group_id": group_id, "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước lời mời")
            self.assertEqual(len(mail.outbox), 0)
            with tenant_transaction(tid):
                self.assertFalse(Invitation.objects.filter(email="web-invited@example.com").exists())
            preview = response.context["preview"]
            response = admin_client.post("/settings/access/invite/", {"preview": preview, "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(mail.outbox), 1)
            admin_client.post("/settings/access/invite/", {"preview": preview, "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertEqual(len(mail.outbox), 1)
            token = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[0].body).group(1)
            recipient.get("/auth/invite/", secure=True)
            self.assertFalse(User.objects.filter(email_normalized="web-invited@example.com").exists())
            data = {"token": token, "name": "Recipient", "password": "J8!vX5pmL3qW",
                    "confirm_password": "J8!vX5pmL3qW", "csrfmiddlewaretoken": recipient.cookies["csrftoken"].value}
            self.assertContains(recipient.post("/auth/invite/", data, secure=True), "Đã chấp nhận lời mời")
            self.assertContains(recipient.post("/auth/invite/", data, secure=True), "không hợp lệ")
            self.assertRedirects(recipient.post("/auth/login/", {"email": "web-invited@example.com",
                "password": data["password"], "csrfmiddlewaretoken": data["csrfmiddlewaretoken"]}, secure=True),
                "/", fetch_redirect_response=False)
            self.assertIsNotNone(User.objects.get(email_normalized="web-invited@example.com").last_login)
            self.assertContains(recipient.get("/settings/access/", secure=True), "Web viewer")
            denied = recipient.get("/settings/access/groups/create/", secure=True)
            self.assertContains(denied, "Quyền của bạn có thể đã thay đổi", status_code=403)
            self.assertNotContains(denied, "Web viewer", status_code=403)
            self.assertIn("no-store", denied["Cache-Control"])
            self.assertContains(admin_client.get("/settings/access/", {"grant_status": "effective", "scope": "church"}, secure=True), "Nguồn đang hiệu lực")
            self.assertContains(admin_client.get("/settings/access/", {"grant_status": "expired"}, secure=True), "Không có nguồn quyền phù hợp.")
            with tenant_transaction(tid):
                PermissionGroup.objects.bulk_create([PermissionGroup(tenant_id=tid, name=f"Fixture paged {i:02d}") for i in range(52)])
            response = admin_client.get("/settings/access/", {"group_page": 2}, secure=True)
            self.assertEqual(response.context["group_page"].number, 2)
            self.assertEqual(response.context["group_page"].paginator.count, 54)
            self.assertEqual(len(response.context["groups"]), 4)
            self.assertContains(response, "Phân trang tài khoản")
            self.assertContains(response, "Phân trang lời mời")

    def test_platform_review_only_after_factor_and_evidence(self):
        from accounts.models import AuthSession, PlatformGrant, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from django.test import Client
        from .review import review_registration
        from .models import RegistrationReview, RegistrationEvidence

        original = self.pending("fixture-review-original")
        applicant = self.pending("fixture-review-applicant")
        synthetic_password = "Fixture-only-A6!q39x"
        applicant.set_password(synthetic_password)
        applicant.save(update_fields=["password"])
        reviewer = self.pending("fixture-review-platform")
        reviewer.account_state = User.State.ACTIVE
        reviewer.is_active = True
        reviewer.save(update_fields=["account_state", "is_active"])
        with self.runtime():
            first = begin_registration(original.pk, "Duplicate HT", "Fixture")
            old_id = activate_registration(first.request_id, original.pk).tenant_id
            second = begin_registration(applicant.pk, "Duplicate HT", "Fixture")
            self.assertEqual(activate_registration(second.request_id, applicant.pk).state, Registration.State.REVIEW)
            now = timezone.now()
            PlatformGrant.objects.create(account=reviewer, action_code="platform.registration.review", starts_at=now)
            raw, digest = new_token()
            session = AuthSession.objects.create(account=reviewer, digest=digest, epoch=reviewer.session_epoch,
                                                 created_at=now, last_seen=now)
            client = Client()
            client.cookies["echurch_auth"] = raw
            self.assertEqual(client.get("/platform/registrations/", secure=True).status_code, 403)
            self.assertEqual(client.get("/platform/", secure=True).status_code, 403)
            TotpDevice.objects.create(account=reviewer, encrypted_secret="fixture", confirmed_at=now)
            session.second_factor_at = now
            session.save(update_fields=["second_factor_at"])
            # A confirmed second factor alone is not a platform review grant.
            platform_grant = PlatformGrant.objects.get(account=reviewer, action_code="platform.registration.review")
            PlatformGrant.objects.filter(pk=platform_grant.pk).update(revoked_at=now)
            self.assertEqual(client.get("/platform/registrations/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/platform/registrations/{second.request_id}/", secure=True).status_code, 403)
            with self.assertRaises(PermissionDenied):
                review_registration(raw, second.request_id, approve=True, reason="Fixture unauthorized review",
                    evidence_kind="confirmation", evidence_reference="Fixture reference",
                    independent_channel="Fixture confirmation", verified=True)
            second.refresh_from_db()
            self.assertEqual(second.state, Registration.State.REVIEW)
            self.assertIsNone(second.activated_tenant_id)
            self.assertFalse(RegistrationReview.objects.exists())
            PlatformGrant.objects.filter(pk=platform_grant.pk).update(revoked_at=None)
            overview = client.get("/platform/", secure=True)
            self.assertEqual(overview.context["registration_counts"], {"activated": 1, "review": 1})
            self.assertEqual(overview.context["account_counts"], {"active": 1})
            self.assertNotContains(overview, applicant.email)
            browser_page=client.get("/platform/registrations/", secure=True)
            self.assertContains(browser_page,"Duplicate HT")
            check_browser_settings(self,{"U02":browser_page},{"U02":"Duplicate HT"})
            self.assertContains(client.get("/platform/registrations/", {"q": "Duplicate"}, secure=True), "Duplicate HT")
            self.assertNotContains(client.get("/platform/registrations/", {"q": "No match fixture"}, secure=True), "Duplicate HT")
            self.assertEqual(client.get("/platform/recovery/", {"q": "Duplicate"}, secure=True).status_code, 403)
            self.assertEqual(client.get("/settings/access/", secure=True).status_code, 403)
            # TC-USR-03a: platform review grants never authorize church member or ledger reads.
            from finance.reports import fund_report
            from datetime import date
            with tenant_transaction(old_id):
                protected_fund=Fund.objects.get(kind="self_support").pk
            self.assertEqual(client.get("/people/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                fund_report(raw,protected_fund,date(2026,1,1),date(2026,1,31))
            self.assertEqual(Tenant.objects.count(), 0)
            with self.assertRaises(ValidationError):
                review_registration(raw, second.request_id, approve=True, reason="Incomplete")
            review_registration(raw, second.request_id, approve=False, reason="Fixture pending")
            self.assertEqual(RegistrationReview.objects.count(), 1)
            self.assertEqual(RegistrationReview.objects.get().outcome, "pending")
            self.assertEqual(RegistrationReview.objects.get().reason, "Fixture pending")
            second.refresh_from_db()
            applicant.refresh_from_db()
            self.assertEqual(second.state, Registration.State.REVIEW)
            self.assertIsNone(second.activated_tenant_id)
            self.assertIsNone(applicant.active_tenant_id)
            with tenant_transaction(old_id):
                self.assertFalse(TenantAccount.objects.filter(account_id=applicant.pk).exists())
            result = review_registration(raw, second.request_id, approve=True, reason="Fixture independent HT",
                evidence_kind="confirmation", evidence_reference="Fixture reference",
                independent_channel="Fixture confirmation", verified=True)
            self.assertNotEqual(result.tenant_id, old_id)
            self.assertEqual(RegistrationEvidence.objects.count(), 1)
            self.assertContains(client.get("/platform/registrations/?state=activated", secure=True), "Duplicate HT")
            self.assertContains(client.get(f"/platform/registrations/{second.request_id}/", secure=True), "Fixture independent HT")
            applicant.refresh_from_db()
            self.assertEqual(applicant.active_tenant_id, result.tenant_id)
            self.assertNotEqual(applicant.password, synthetic_password)
            self.assertTrue(applicant.check_password(synthetic_password))
            from accounts.models import SecurityEvent
            from .models import AuditEvent
            review_rows = list(RegistrationReview.objects.values()) + list(RegistrationEvidence.objects.values())
            security_rows = list(SecurityEvent.objects.values())
            for value in (synthetic_password, applicant.password):
                self.assertNotIn(value, repr(review_rows + security_rows))
                self.assertNotContains(client.get(f"/platform/registrations/{second.request_id}/", secure=True), value)
            with tenant_transaction(result.tenant_id):
                self.assertTrue(AuditEvent.objects.filter(action="tenant.activate").exists())
                for value in (synthetic_password, applicant.password):
                    self.assertNotIn(value, repr(list(AuditEvent.objects.values())))
                self.assertEqual(Fund.objects.count(), 2)
                self.assertSetEqual(set(GroupPermission.objects.values_list("action_code", flat=True)), set(ADMIN_ACTIONS))
            self.assertEqual(Tenant.objects.count(), 0)
            with self.assertRaises(PermissionDenied):
                review_registration(raw, second.request_id, approve=False, reason="Already handled")

    def test_optional_totp_enrollment_revokes_unfactored_access(self):
        from cryptography.fernet import Fernet
        from django.test import Client, override_settings
        import pyotp
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_group, create_grant

        admin = self.pending("fixture-optional-admin")
        user = self.pending("fixture-optional-user")
        with self.runtime(), override_settings(ECHURCH_TOTP_KEY=Fernet.generate_key().decode()):
            req = begin_registration(admin.pk, "Optional HT", "Fixture")
            tid = activate_registration(req.request_id, admin.pk).tenant_id
            admin.refresh_from_db()
            now = timezone.now()
            admin_raw, admin_digest = new_token()
            TotpDevice.objects.create(account=admin, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=admin, digest=admin_digest, epoch=admin.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                user.active_tenant_id = tid
                user.account_state = User.State.ACTIVE
                user.is_active = True
                user.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=user, active=True)
            gid = create_group(admin_raw, "Viewer", ["access.view"])
            create_grant(admin_raw, member.pk, gid)
            user_raw, user_digest = new_token()
            second_raw, second_digest = new_token()
            for digest in (user_digest, second_digest):
                AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                                           created_at=now, last_seen=now)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = user_raw
            self.assertContains(client.get("/auth/profile/", secure=True), "Bật xác thực hai bước")
            csrf = client.cookies["csrftoken"].value
            result = client.post("/auth/2fa/enroll/", {"action": "start", "csrfmiddlewaretoken": csrf}, secure=True)
            secret = result.context["secret"]
            result = client.post("/auth/2fa/enroll/", {"code": pyotp.TOTP(secret).now(), "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertEqual(len(result.context["codes"]), 10)
            self.assertContains(client.get("/auth/profile/", secure=True), "Đã bật")
            client.cookies["echurch_auth"] = second_raw
            self.assertEqual(client.get("/auth/profile/", secure=True).status_code, 403)

    def test_scoped_permission_exact_tuple_and_same_tenant_constraints(self):
        from .models import ChurchStructure, OrganizationUnit
        from .scope_policy import Scope, permission_tuple_exists, require_scoped_permission
        from .access import Principal
        first = self.pending("scope-first")
        other = self.pending("scope-other")
        with self.runtime():
            a = activate_registration(begin_registration(first.pk, "Scope A", "A").request_id, first.pk).tenant_id
            b = activate_registration(begin_registration(other.pk, "Scope B", "B").request_id, other.pk).tenant_id
            with tenant_transaction(b):
                foreign = OrganizationUnit.objects.create(tenant_id=b, kind="cp", name="Foreign")
                foreign_fund = Fund.objects.create(tenant_id=b, kind="unit", unit=foreign, name="Foreign fund")
            with tenant_transaction(a):
                member = TenantAccount.objects.get()
                principal = Principal(first.pk, a, member.pk, True)
                u1 = OrganizationUnit.objects.create(tenant_id=a, kind="cp", name="CP1")
                u2 = OrganizationUnit.objects.create(tenant_id=a, kind="cp", name="CP2")
                f1 = Fund.objects.create(tenant_id=a, kind="unit", unit=u1, name="Fund1")
                f2 = Fund.objects.create(tenant_id=a, kind="unit", unit=u2, name="Fund2")
                group1 = PermissionGroup.objects.create(tenant_id=a, name="View", scope_types=["unit"])
                group2 = PermissionGroup.objects.create(tenant_id=a, name="Export", scope_types=["unit"])
                group3 = PermissionGroup.objects.create(tenant_id=a, name="Fund", scope_types=["fund"])
                for group, action, field in [(group1, "report.view", "contact"), (group2, "report.export", "contact"), (group3, "finance.view", "")]:
                    GroupPermission.objects.create(tenant_id=a, group=group, action_code=action, field_group=field)
                now = timezone.now()
                for group, kind, obj in [(group1, "unit", u1), (group2, "unit", u2), (group3, "fund", f1)]:
                    AccessGrant.objects.create(tenant_id=a, member=member, group=group, issuer=first, starts_at=now,
                        scope_type=kind, scope_unit=obj if kind == "unit" else None, scope_fund=obj if kind == "fund" else None)
                self.assertTrue(permission_tuple_exists(principal, Scope("unit", u1.pk), "report.view", "contact"))
                self.assertFalse(permission_tuple_exists(principal, Scope("unit", u1.pk), "report.export", "contact"))
                self.assertFalse(permission_tuple_exists(principal, Scope("unit", u1.pk), "report.view", "spiritual"))
                self.assertFalse(permission_tuple_exists(principal, Scope("unit", u2.pk), "report.view", "contact"))
                self.assertTrue(permission_tuple_exists(principal, Scope("fund", f1.pk), "finance.view"))
                self.assertFalse(permission_tuple_exists(principal, Scope("fund", f2.pk), "finance.view"))
                self.assertFalse(permission_tuple_exists(principal, Scope("church", a), "finance.view"))
                with self.assertRaises(PermissionDenied):
                    permission_tuple_exists(principal, Scope("unit", foreign.pk), "report.view", "contact")
                with self.assertRaises(PermissionDenied):
                    require_scoped_permission(principal, Scope("fund", f1.pk), "finance.view", business_guard=lambda _: False)
                from unittest.mock import patch
                from .scope_policy import resolve_scope
                with patch("tenancy.scope_policy.resolve_scope", wraps=resolve_scope) as resolved:
                    self.assertEqual(require_scoped_permission(principal, Scope("fund", f1.pk), "finance.view", business_guard=lambda _: True), f1)
                    resolved.assert_called_once_with(principal, Scope("fund", f1.pk))
                with self.assertRaises(PermissionDenied):
                    require_scoped_permission(principal, Scope("fund", foreign_fund.pk), "finance.view", business_guard=lambda _: True)
                with self.assertRaises(PermissionDenied):
                    require_scoped_permission(principal, Scope("fund", f2.pk), "finance.view", business_guard=lambda _: True)
                for kwargs in ({"scope_type": "unit", "scope_unit": foreign}, {"scope_type": "fund", "scope_fund": foreign_fund},
                               {"scope_type": "church", "scope_unit": u1}):
                    with self.assertRaises(IntegrityError), transaction.atomic():
                        AccessGrant.objects.create(tenant_id=a, member=member, group=group1, issuer=first, starts_at=now, **kwargs)
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Fund.objects.create(tenant_id=a, kind="unit", unit=foreign, name="Cross tenant")
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Fund.objects.create(tenant_id=a, kind="unit", unit=u1, name="Duplicate fund")
                # A report accepts either full live tuple, never a field-only
                # grant, different fund, foreign scope or revoked grant.
                from finance.reports import can_report
                from django.test.utils import CaptureQueriesContext
                self.assertTrue(can_report(principal, f1))
                with CaptureQueriesContext(connection) as denied_queries:
                    self.assertFalse(can_report(principal, f2))
                self.assertEqual(len(denied_queries), 2)
                with self.assertRaises(PermissionDenied):
                    can_report(principal, foreign_fund)
                permission = GroupPermission.objects.get(group=group3, action_code="finance.view")
                permission.action_code = "finance.monitor"
                permission.save(update_fields=["action_code"])
                self.assertTrue(can_report(principal, f1))
                self.assertFalse(can_report(principal, f2))
                permission.field_group = "donor"
                permission.save(update_fields=["field_group"])
                self.assertFalse(can_report(principal, f1))
                permission.field_group = ""
                permission.save(update_fields=["field_group"])
                AccessGrant.objects.filter(group=group3).update(revoked_at=now)
                self.assertFalse(can_report(principal, f1))
                AccessGrant.objects.filter(group=group1).update(revoked_at=now)
                self.assertFalse(permission_tuple_exists(principal, Scope("unit", u1.pk), "report.view", "contact"))
                self.assertEqual(ChurchStructure.objects.count(), 3)
            self.assertEqual(OrganizationUnit.objects.count(), 0)
            self.assertEqual(ChurchStructure.objects.count(), 0)

    def test_account_disable_reactivate_expiry_and_audit(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_group, create_grant, edit_grant_expiry
        from .account_lifecycle import disable_account, reactivate_account
        from .access import tenant_access
        from .models import AuditEvent
        admin = self.pending("life-admin")
        user = self.pending("life-user")
        from accounts.sessions import login_password
        fixture_password = "Fixture-only-A7!k39x"
        user.set_password(fixture_password)
        user.save(update_fields=["password"])
        with self.runtime():
            tid = activate_registration(begin_registration(admin.pk, "Life HT", "Fixture").request_id, admin.pk).tenant_id
            admin.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=admin, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=admin, digest=digest, epoch=admin.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                user.active_tenant_id = tid
                user.account_state = User.State.ACTIVE
                user.is_active = True
                user.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=user, active=True)
                original = AccessGrant.objects.get()
            gid = create_group(raw, "Viewer", ["access.view"])
            grant_id = create_grant(raw, member.pk, gid)
            expiry = now + timedelta(days=1)
            edit_grant_expiry(raw, grant_id, expires_at=expiry, reason="Fixture edit")
            user_raw, user_digest = new_token()
            AuthSession.objects.create(account=user, digest=user_digest, epoch=user.session_epoch,
                created_at=now, last_seen=now)
            with tenant_access(user_raw, "access.view"):
                pass
            self.assertIsNotNone(login_password(user.email, fixture_password, "fixture-life-login"))
            with self.assertRaises(PermissionDenied):
                edit_grant_expiry(raw, original.pk, expires_at=expiry, reason="Self")
            from django.test import Client
            from .account_lifecycle import preview_account_lifecycle, confirm_account_lifecycle
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            disable_url = f"/settings/access/members/{member.pk}/disable/"
            client.get(disable_url, secure=True)
            csrf = client.cookies["csrftoken"].value
            response = client.post(disable_url, {"reason": "Fixture disable", "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước tác động")
            stale = response.context["preview"]
            user.refresh_from_db()
            self.assertTrue(user.can_use_account)
            edit_grant_expiry(raw, grant_id, expires_at=None, reason="Fixture change")
            with self.assertRaises(ValidationError):
                confirm_account_lifecycle(raw, "disable", member.pk, stale)
            edit_grant_expiry(raw, grant_id, expires_at=expiry, reason="Fixture restore expiry")
            response = client.post(disable_url, {"reason": "Fixture disable", "csrfmiddlewaretoken": csrf}, secure=True)
            token = response.context["preview"]
            self.assertRedirects(client.post(disable_url, {"preview": token, "csrfmiddlewaretoken": csrf}, secure=True),
                "/settings/access/", fetch_redirect_response=False)
            with self.assertRaises(ValidationError):
                confirm_account_lifecycle(raw, "disable", member.pk, token)
            user.refresh_from_db()
            self.assertEqual(user.account_state, User.State.DISABLED)
            self.assertFalse(user.can_use_account)
            self.assertIsNone(login_password(user.email, fixture_password, "fixture-life-login"))
            self.assertFalse(AuthSession.objects.filter(account=user, revoked_at__isnull=True).exists())
            with self.assertRaises(PermissionDenied):
                with tenant_access(user_raw, "access.view"):
                    pass
            with self.assertRaises(ValidationError):
                reactivate_account(raw, member.pk, [], "No review")
            reactivate_url = f"/settings/access/members/{member.pk}/reactivate/"
            response = client.post(reactivate_url, {"group_ids": [gid], "reason": "Explicit new rights", "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước tác động")
            user.refresh_from_db()
            self.assertFalse(user.can_use_account)
            token = response.context["preview"]
            self.assertRedirects(client.post(reactivate_url, {"preview": token, "csrfmiddlewaretoken": csrf}, secure=True),
                "/settings/access/", fetch_redirect_response=False)
            user.refresh_from_db()
            self.assertTrue(user.can_use_account)
            with self.assertRaises(PermissionDenied):
                with tenant_access(user_raw, "access.view"):
                    pass
            with tenant_transaction(tid):
                old = AccessGrant.objects.get(pk=grant_id)
                self.assertIsNotNone(old.revoked_at)
                self.assertEqual(old.expires_at, expiry)
                self.assertEqual(AccessGrant.objects.filter(member=member, revoked_at__isnull=True).count(), 1)
                # TC-SEC-01j: reconcile durable records with confirmed transitions;
                # rejected stale/replayed previews must not append successful transitions.
                for action, previous, current, reason in (
                    ("access.account_disable", User.State.ACTIVE, User.State.DISABLED, "Fixture disable"),
                    ("access.account_reactivate", User.State.DISABLED, User.State.ACTIVE, "Explicit new rights"),
                ):
                    event = AuditEvent.objects.get(action=action, object_id=str(member.pk))
                    self.assertEqual((event.tenant_id, event.actor_id, event.object_kind, event.result, event.reason),
                        (tid, admin.pk, "tenant_account", "success", reason))
                    self.assertEqual(event.before, {"state": previous})
                    self.assertEqual(event.after, {"state": current})
                    self.assertGreaterEqual(event.created_at, now)
                revoke = AuditEvent.objects.get(action="access.revoke", object_id=str(grant_id))
                self.assertEqual((revoke.tenant_id, revoke.actor_id, revoke.result, revoke.reason),
                    (tid, admin.pk, "success", "Fixture disable"))
                self.assertIsNone(revoke.before["revoked_at"])
                self.assertEqual(revoke.after["revoked_at"], old.revoked_at.isoformat())
                self.assertTrue(AuditEvent.objects.filter(action="access.edit").exists())
                logs = repr(list(AuditEvent.objects.values()))
                for credential in (raw, digest, user_raw, user_digest, csrf, stale, token, fixture_password, user.password):
                    self.assertNotIn(credential, logs)

    def test_authenticated_scope_wrapper_denies_missing_tuple_and_revocation(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import OrganizationUnit
        from .scope_policy import Scope, scoped_access

        first = self.pending("scope-session")
        with self.runtime():
            tid = activate_registration(begin_registration(first.pk, "Scope session", "Fixture").request_id, first.pk).tenant_id
            first.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=first, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=first, digest=digest, epoch=first.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                member = TenantAccount.objects.get()
                unit = OrganizationUnit.objects.create(tenant_id=tid, kind="bn", name="Ban fixture")
                group = PermissionGroup.objects.create(tenant_id=tid, name="Fixture scope", scope_types=["unit"])
                GroupPermission.objects.create(tenant_id=tid, group=group, action_code="person.view", field_group="contact")
                grant = AccessGrant.objects.create(tenant_id=tid, member=member, group=group, issuer=first, starts_at=now,
                    scope_type="unit", scope_unit=unit)
            scope = Scope("unit", unit.pk)
            with scoped_access(raw, scope, "person.view", "contact", business_guard=lambda target: target.kind == "bn") as (principal, target):
                self.assertEqual(principal.tenant_id, tid)
                self.assertEqual(target.pk, unit.pk)
            for action, field, guard in [("person.view", "spiritual", lambda _: True), ("access.view", "", lambda _: True),
                                         ("person.view", "contact", lambda _: False)]:
                with self.assertRaises(PermissionDenied):
                    with scoped_access(raw, scope, action, field, business_guard=guard):
                        pass
            with tenant_transaction(tid):
                grant.revoked_at = timezone.now()
                grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                with scoped_access(raw, scope, "person.view", "contact", business_guard=lambda _: True):
                    pass

    def test_explicit_cross_church_transfer_keeps_history_and_blocks_last_admin(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .grants import create_group, create_grant
        from .invitations import issue_invitation, transfer_invitation
        from .access import tenant_access
        from .models import AuditEvent, Invitation

        a = self.pending("transfer-admin-a")
        b = self.pending("transfer-admin-b")
        user = self.pending("transfer-member")
        with self.runtime():
            aid = activate_registration(begin_registration(a.pk, "Transfer A", "A").request_id, a.pk).tenant_id
            bid = activate_registration(begin_registration(b.pk, "Transfer B", "B").request_id, b.pk).tenant_id
            now = timezone.now()
            tokens = []
            for admin in (a, b):
                admin.refresh_from_db()
                raw, digest = new_token()
                TotpDevice.objects.create(account=admin, encrypted_secret="fixture", confirmed_at=now)
                AuthSession.objects.create(account=admin, digest=digest, epoch=admin.session_epoch,
                    created_at=now, last_seen=now, second_factor_at=now)
                tokens.append(raw)
            ar, br = tokens
            with tenant_transaction(aid):
                user.active_tenant_id = aid
                user.account_state = User.State.ACTIVE
                user.is_active = True
                user.save(update_fields=["active_tenant", "account_state", "is_active"])
                old_member = TenantAccount.objects.create(tenant_id=aid, account=user, active=True)
                first_grant = AccessGrant.objects.get()
            gid = create_group(ar, "Old viewer", ["access.view"])
            old_grant = create_grant(ar, old_member.pk, gid)
            new_gid = create_group(br, "New viewer", ["access.view"])
            raw, digest = new_token()
            AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                created_at=now, last_seen=now)
            token = issue_invitation(br, user.email, new_gid, "fixture-transfer")
            with self.assertRaises(ValidationError):
                transfer_invitation(token, raw, confirmed=False)
            with tenant_transaction(aid):
                self.assertTrue(TenantAccount.objects.get(pk=old_member.pk).active)
                self.assertIsNone(AccessGrant.objects.get(pk=old_grant).revoked_at)
            blocked = issue_invitation(br, a.email, new_gid, "fixture-transfer")
            with self.assertRaises(ValidationError):
                transfer_invitation(blocked, ar, confirmed=True)
            with tenant_transaction(aid):
                self.assertIsNone(AccessGrant.objects.get(pk=first_grant.pk).revoked_at)
            from django.test import Client
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            client.get("/auth/invite/", secure=True)
            csrf = client.cookies["csrftoken"].value
            response = client.post("/auth/invite/", {"token": token, "confirm_transfer": "on",
                "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước chuyển Hội Thánh")
            self.assertContains(response, "Transfer A")
            self.assertContains(response, "Transfer B")
            stale = response.context["preview"]
            with tenant_transaction(aid):
                self.assertIsNone(AccessGrant.objects.get(pk=old_grant).revoked_at)
            another = create_group(ar, "Extra source", ["access.view"])
            create_grant(ar, old_member.pk, another)
            with self.assertRaises(ValidationError):
                transfer_invitation(token, raw, confirmed=True, preview_token=stale)
            response = client.post("/auth/invite/", {"token": token, "confirm_transfer": "on",
                "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Extra source")
            self.assertContains(client.post("/auth/invite/", {"token": token, "preview": response.context["preview"],
                "csrfmiddlewaretoken": csrf}, secure=True), "Đã chấp nhận lời mời")
            user.refresh_from_db()
            self.assertEqual(user.active_tenant_id, bid)
            self.assertEqual(user.session_epoch, 1)
            with self.assertRaises(PermissionDenied):
                with tenant_access(raw, "access.view"):
                    pass
            with tenant_transaction(aid):
                self.assertFalse(TenantAccount.objects.get(pk=old_member.pk).active)
                self.assertIsNotNone(AccessGrant.objects.get(pk=old_grant).revoked_at)
                self.assertTrue(AuditEvent.objects.filter(action="access.transfer_out").exists())
                self.assertEqual(Fund.objects.count(), 2)
            with tenant_transaction(bid):
                member = TenantAccount.objects.get(account=user)
                self.assertTrue(member.active)
                self.assertEqual(AccessGrant.objects.get(member=member).group_id, new_gid)
                self.assertTrue(Invitation.objects.filter(email=user.email, consumed_at__isnull=False).exists())
                self.assertTrue(AuditEvent.objects.filter(action="access.transfer_in").exists())
                self.assertEqual(Fund.objects.count(), 2)
            fresh, fresh_digest = new_token()
            AuthSession.objects.create(account=user, digest=fresh_digest, epoch=user.session_epoch,
                created_at=now, last_seen=now)
            with tenant_access(fresh, "access.view") as principal:
                self.assertEqual(principal.tenant_id, bid)
            with self.assertRaises(ValidationError):
                transfer_invitation(token, fresh, confirmed=True)

    def test_business_group_and_scoped_grants_require_delegation_not_usage(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import OrganizationUnit, AuditEvent
        from .grants import create_business_group, create_grant, revoke_grant, edit_grant_expiry
        from .scope_policy import Scope, scoped_access
        from django.core.exceptions import ValidationError
        from datetime import timedelta
        owner = self.pending("business-owner")
        recipient = self.pending("business-recipient")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Business HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                recipient.active_tenant_id = tid
                recipient.account_state = User.State.ACTIVE
                recipient.is_active = True
                recipient.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=recipient, active=True)
                unit = OrganizationUnit.objects.create(tenant_id=tid, kind="cp", name="CP test")
                other = OrganizationUnit.objects.create(tenant_id=tid, kind="cp", name="CP other")
                owner_member = TenantAccount.objects.get(account=owner)
            group = create_business_group(raw, "Contact view", "unit", [("person.view", "contact")])
            scope = Scope("unit", unit.pk)
            with self.assertRaises(PermissionDenied):
                with scoped_access(raw, scope, "person.view", "contact", business_guard=lambda _: True):
                    pass
            with self.assertRaises(PermissionDenied):
                create_grant(raw, owner_member.pk, group, scope=scope)
            with self.assertRaises(PermissionDenied):
                create_business_group(raw, "Invalid", "unit", [("person.edit_identity", "identity")])
            gid = create_grant(raw, member.pk, group, scope=scope)
            user_raw, user_digest = new_token()
            AuthSession.objects.create(account=recipient, digest=user_digest, epoch=recipient.session_epoch,
                created_at=now, last_seen=now)
            with scoped_access(user_raw, scope, "person.view", "contact", business_guard=lambda _: True):
                pass
            for target, field in [(Scope("unit", other.pk), "contact"), (scope, "spiritual")]:
                with self.assertRaises(PermissionDenied):
                    with scoped_access(user_raw, target, "person.view", field, business_guard=lambda _: True):
                        pass
            edit_grant_expiry(raw, gid, expires_at=now + timedelta(days=1), reason="Fixture expiry")
            revoke_grant(raw, gid, "Fixture revoke")
            with self.assertRaises(PermissionDenied):
                with scoped_access(user_raw, scope, "person.view", "contact", business_guard=lambda _: True):
                    pass
            with tenant_transaction(tid):
                event = AuditEvent.objects.get(action="access.revoke", object_id=str(gid))
                self.assertEqual(event.before["scope_unit_id"], unit.pk)

    def test_scoped_invitation_and_group_change_invalidates_snapshot(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import OrganizationUnit
        from .grants import create_business_group, preview_group, confirm_group
        from .invitations import issue_invitation, accept_invitation
        from .scope_policy import Scope, scoped_access
        from django.core.exceptions import ValidationError
        from datetime import timedelta
        owner = self.pending("scope-invite-owner")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Scope invite HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                unit = OrganizationUnit.objects.create(tenant_id=tid, kind="bn", name="Ban fixture")
            scope = Scope("unit", unit.pk)
            gid = create_business_group(raw, "Viewer", "unit", [("person.view", "contact")])
            stale = issue_invitation(raw, "scoped@example.com", gid, "fixture", scope=scope)
            preview, _ = preview_group(raw, gid, name="Viewer changed", actions=[], pairs=[("person.view", "identity")], reason="Fixture edit")
            confirm_group(raw, gid, preview)
            with self.assertRaises(ValidationError):
                accept_invitation(stale, name="Fixture", password="J8!vX5pmL3qW")
            expiry = now + timedelta(days=1)
            token = issue_invitation(raw, "scoped@example.com", gid, "fixture", scope=scope, grant_expires_at=expiry)
            accept_invitation(token, name="Fixture", password="J8!vX5pmL3qW")
            recipient = User.objects.get(email_normalized="scoped@example.com")
            uraw, udigest = new_token()
            AuthSession.objects.create(account=recipient, digest=udigest, epoch=recipient.session_epoch, created_at=now, last_seen=now)
            with scoped_access(uraw, scope, "person.view", "identity", business_guard=lambda _: True):
                pass
            with tenant_transaction(tid):
                grant = AccessGrant.objects.get(member__account=recipient)
                self.assertEqual(grant.scope_unit_id, unit.pk)
                self.assertEqual(grant.expires_at, expiry)
            preview, _ = preview_group(raw, gid, name="Viewer changed", actions=[], pairs=[], disable=True, reason="Fixture stop")
            confirm_group(raw, gid, preview)
            with self.assertRaises(PermissionDenied):
                with scoped_access(uraw, scope, "person.view", "identity", business_guard=lambda _: True):
                    pass

    def test_exceptional_recovery_blocks_compromised_admin_and_restores_only_admin_rights(self):
        from accounts.models import AuthSession, TotpDevice, PlatformGrant
        from accounts.security import new_token
        from .models import RecoveryCase, RecoveryEvidence
        from .recovery import process_recovery
        from .access import tenant_access
        from .scope_policy import Scope, scoped_access
        from django.core.exceptions import ValidationError

        admin = self.pending("recovery-admin")
        replacement = self.pending("recovery-replacement")
        reviewer = self.pending("recovery-reviewer")
        reviewer.account_state = User.State.ACTIVE
        reviewer.is_active = True
        reviewer.save(update_fields=["account_state", "is_active"])
        with self.runtime():
            req = begin_registration(admin.pk, "Recovery HT", "Fixture")
            tid = activate_registration(req.request_id, admin.pk).tenant_id
            admin.refresh_from_db()
            with tenant_transaction(tid):
                replacement.active_tenant_id = tid
                replacement.account_state = User.State.ACTIVE
                replacement.is_active = True
                replacement.save(update_fields=["active_tenant", "account_state", "is_active"])
                TenantAccount.objects.create(tenant_id=tid, account=replacement, active=True)
            now = timezone.now()
            tokens = {}
            for user in (admin, replacement, reviewer):
                TotpDevice.objects.create(account=user, encrypted_secret="fixture", confirmed_at=now)
                raw, digest = new_token()
                AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                    created_at=now, last_seen=now, second_factor_at=now)
                tokens[user.pk] = raw
            for action in ("tenant.suspend", "recovery.review"):
                PlatformGrant.objects.create(account=reviewer, action_code=action, starts_at=now)
            kwargs = {"reason": "Fixture verified", "evidence_kind": "confirmation", "evidence_reference": "Fixture ref",
                      "independent_channel": "Fixture independent", "verified": True}
            with self.assertRaises(ValidationError):
                process_recovery(tokens[reviewer.pk], req.request_id, email=replacement.email, operation="restore", **kwargs)
            with self.assertRaises(ValidationError):
                process_recovery(tokens[reviewer.pk], req.request_id, email=admin.email, operation="block", unresolved_dispute=True, **kwargs)
            with self.assertRaises(PermissionDenied):
                process_recovery(tokens[admin.pk], req.request_id, email=admin.email, operation="block", **kwargs)
            process_recovery(tokens[reviewer.pk], req.request_id, email=admin.email, operation="block", **kwargs)
            admin.refresh_from_db()
            self.assertFalse(admin.can_use_account)
            with self.assertRaises(PermissionDenied):
                with tenant_access(tokens[admin.pk], "access.view"):
                    pass
            process_recovery(tokens[reviewer.pk], req.request_id, email=replacement.email, operation="restore", **kwargs)
            self.assertEqual(RecoveryCase.objects.count(), 2)
            self.assertEqual(RecoveryEvidence.objects.count(), 2)
            replacement.refresh_from_db()
            self.assertEqual(replacement.session_epoch, 1)
            with self.assertRaises(PermissionDenied):
                with tenant_access(tokens[replacement.pk], "access.view"):
                    pass
            raw, digest = new_token()
            session = AuthSession.objects.create(account=replacement, digest=digest, epoch=replacement.session_epoch,
                created_at=now, last_seen=now)
            with self.assertRaises(PermissionDenied):
                with tenant_access(raw, "access.view"):
                    pass
            session.second_factor_at = now
            session.save(update_fields=["second_factor_at"])
            with tenant_access(raw, "access.view"):
                pass
            with tenant_transaction(tid):
                fund = Fund.objects.filter(kind="self_support").get()
                active = AccessGrant.objects.filter(member__account=replacement, revoked_at__isnull=True).get()
                self.assertSetEqual(set(GroupPermission.objects.filter(group=active.group).values_list("action_code", flat=True)), set(ADMIN_ACTIONS))
            with self.assertRaises(PermissionDenied):
                with scoped_access(raw, Scope("fund", fund.pk), "finance.view", business_guard=lambda _: True):
                    pass
            self.assertEqual(Tenant.objects.count(), 0)

    def test_expiry_audit_and_retention_inventory_are_non_destructive(self):
        from datetime import timedelta
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice, AuthChallenge, SecurityEvent
        from accounts.security import new_token
        from .grants import create_business_group, create_grant
        from .scope_policy import Scope
        from .maintenance import expired_grant_events, retention_inventory
        from .models import AuditEvent, RegistrationReview, RegistrationEvidence

        owner = self.pending("audit-owner")
        reader = self.pending("audit-reader")
        other_owner = self.pending("audit-other-owner")
        with self.runtime():
            req = begin_registration(owner.pk, "Audit HT", "Fixture")
            tid = activate_registration(req.request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                reader.active_tenant_id = tid
                reader.account_state = User.State.ACTIVE
                reader.is_active = True
                reader.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=reader, active=True)
                AuditEvent.objects.create(tenant_id=tid, action="finance.create", object_kind="fixture",
                    object_id="999", result="success")
                AuditEvent.objects.create(tenant_id=tid, actor=owner, action="access.edit", object_kind="access_grant",
                    object_id="AUDIT-FILTER-FIXTURE", result="success", reason="Fixture audit reason",
                    before={"scope_type": "church", "member_id": member.pk, "password": "HIDDEN-PAYLOAD-FIXTURE"},
                    after={"scope_type": "unit", "scope_unit_id": 123, "token": "HIDDEN-TOKEN-FIXTURE"})
            other_tid = activate_registration(begin_registration(other_owner.pk, "Other audit HT", "Fixture").request_id, other_owner.pk).tenant_id
            with tenant_transaction(other_tid):
                AuditEvent.objects.create(tenant_id=other_tid, actor=other_owner, action="access.edit",
                    object_kind="access_grant", object_id="OUTSIDE-AUDIT-FIXTURE", result="success")
            client = Client()
            client.cookies["echurch_auth"] = raw
            self.assertEqual(client.get("/settings/access/audit/", secure=True).status_code, 403)
            gid = create_business_group(raw, "Audit viewer", "church", [("audit.view", "access")])
            grant = create_grant(raw, member.pk, gid, expires_at=now + timedelta(days=1), scope=Scope("church", tid))
            reader_raw, reader_digest = new_token()
            AuthSession.objects.create(account=reader, digest=reader_digest, epoch=reader.session_epoch,
                created_at=now, last_seen=now)
            client.cookies["echurch_auth"] = reader_raw
            response = client.get("/settings/access/audit/", secure=True)
            self.assertContains(response, "access.grant")
            self.assertNotContains(response, "finance.create")
            self.assertNotContains(response, "OUTSIDE-AUDIT-FIXTURE")
            self.assertNotContains(response, "HIDDEN-PAYLOAD-FIXTURE")
            self.assertNotContains(response, "HIDDEN-TOKEN-FIXTURE")
            day = timezone.localdate(now).isoformat()
            response = client.get("/settings/access/audit/", {"action": "access.edit", "actor_id": owner.pk,
                "date_from": day, "date_to": day, "object_id": "AUDIT-FILTER-FIXTURE"}, secure=True)
            self.assertContains(response, "Fixture audit reason")
            self.assertContains(response, "Trước thay đổi")
            self.assertContains(response, "Sau thay đổi")
            self.assertNotContains(response, "access.grant")
            self.assertContains(client.get("/settings/access/audit/", {"actor_id": "-1"}, secure=True), "Không có bản ghi.")
            self.assertEqual(expired_grant_events(tid, now=now + timedelta(days=2)), 1)
            self.assertEqual(expired_grant_events(tid, now=now + timedelta(days=2)), 0)
            with tenant_transaction(tid):
                self.assertEqual(AuditEvent.objects.filter(action="access.expired", object_id=str(grant)).count(), 1)
                self.assertIsNone(AccessGrant.objects.get(pk=grant).revoked_at)
            # No production cleanup; only counts from approved cutoffs.
            _, token_digest_value = new_token()
            challenge = AuthChallenge.objects.create(account=reader, purpose="reset", digest=token_digest_value,
                email_snapshot=reader.email, expires_at=now - timedelta(days=8))
            event = SecurityEvent.objects.create(account=reader, action="fixture", result="success")
            review = RegistrationReview.objects.create(registration=req, reviewer=owner, outcome="approved", reason="Fixture")
            evidence = RegistrationEvidence.objects.create(review=review, kind="confirmation", reference="Fixture", independent_channel="Fixture", hold=True)
            counts = retention_inventory(now=now + timedelta(days=400))
            self.assertGreaterEqual(counts["auth_challenge_review"], 1)
            self.assertGreaterEqual(counts["security_log_review"], 1)
            self.assertEqual(counts["registration_evidence_review"], 0)
            self.assertTrue(AuthChallenge.objects.filter(pk=challenge.pk).exists())
            self.assertTrue(SecurityEvent.objects.filter(pk=event.pk).exists())
            self.assertTrue(RegistrationEvidence.objects.filter(pk=evidence.pk).exists())


    def test_grant_preview_confirmation_replay_stale_and_http(self):
        from datetime import timedelta
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import (create_group, preview_group, confirm_group, preview_grant_change,
                             confirm_grant_change)
        from .models import GroupChangePreview

        owner = self.pending("grant-preview-owner")
        recipient = self.pending("grant-preview-recipient")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Preview HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                recipient.active_tenant_id = tid
                recipient.account_state = User.State.ACTIVE
                recipient.is_active = True
                recipient.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=recipient, active=True)
            group_id = create_group(raw, "Preview viewer", ["access.view"])
            token, impact = preview_grant_change(raw, "grant", member_id=member.pk, group_id=group_id)
            self.assertEqual(impact["group"], "Preview viewer")
            with tenant_transaction(tid):
                self.assertFalse(AccessGrant.objects.filter(member=member).exists())
                self.assertFalse(GroupChangePreview.objects.filter(digest=token).exists())
            with self.assertRaises(ValidationError):
                confirm_group(raw, group_id, token)
            group_token, _ = preview_group(raw, group_id, name="Changed viewer", actions=["access.view"], reason="Fixture")
            confirm_group(raw, group_id, group_token)
            with self.assertRaises(ValidationError):
                confirm_grant_change(raw, "grant", token)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            self.assertEqual(client.get("/settings/access/grant/", secure=True).status_code, 200)
            csrf = client.cookies["csrftoken"].value
            data = {"member_id": member.pk, "group_id": group_id, "csrfmiddlewaretoken": csrf}
            self.assertEqual(client.post("/settings/access/grant/", data, secure=True).status_code, 200)
            response = client.post("/settings/access/grant/", data, secure=True)
            self.assertContains(response, "Xem trước tác động")
            check_browser_settings(self,{"U09-preview":response},{"U09-preview":"Xem trước tác động"})
            with tenant_transaction(tid):
                self.assertFalse(AccessGrant.objects.filter(member=member).exists())
            token = response.context["preview"]
            self.assertRedirects(client.post("/settings/access/grant/", {"preview": token, "csrfmiddlewaretoken": csrf}, secure=True),
                                 "/settings/access/", fetch_redirect_response=False)
            with self.assertRaises(ValidationError):
                confirm_grant_change(raw, "grant", token)
            with tenant_transaction(tid):
                gid = AccessGrant.objects.get(member=member).pk
            expiry = now + timedelta(days=1)
            edit_token, _ = preview_grant_change(raw, "edit", grant_id=gid, expires_at=expiry, reason="Fixture")
            with self.assertRaises(ValidationError):
                confirm_grant_change(raw, "revoke", edit_token, grant_id=gid)
            confirm_grant_change(raw, "edit", edit_token, grant_id=gid)
            revoke_token, _ = preview_grant_change(raw, "revoke", grant_id=gid, reason="Fixture")
            with self.assertRaises(ValidationError):
                confirm_grant_change(raw, "revoke", revoke_token, grant_id=gid + 1)
            with tenant_transaction(tid):
                self.assertEqual(AccessGrant.objects.get(pk=gid).expires_at, expiry)
                self.assertIsNone(AccessGrant.objects.get(pk=gid).revoked_at)
            confirm_grant_change(raw, "revoke", revoke_token, grant_id=gid)
            with tenant_transaction(tid):
                self.assertIsNotNone(AccessGrant.objects.get(pk=gid).revoked_at)


    def test_recovery_enrollment_no_grant_before_verified_totp_and_review(self):
        import re
        from django.core import mail
        from django.core.exceptions import ValidationError
        from django.test import Client, override_settings
        from accounts.models import AuthSession, TotpDevice, PlatformGrant
        from accounts.security import new_token, token_digest
        from .models import RecoveryEnrollment, RecoveryCase
        from .recovery import issue_recovery_enrollment, accept_recovery_enrollment, process_recovery
        from .access import tenant_access

        admin = self.pending("onboarding-admin")
        reviewer = self.pending("onboarding-reviewer")
        reviewer.account_state = User.State.ACTIVE
        reviewer.is_active = True
        reviewer.save(update_fields=["account_state", "is_active"])
        with self.runtime(), override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            req = begin_registration(admin.pk, "Onboarding HT", "Fixture")
            tid = activate_registration(req.request_id, admin.pk).tenant_id
            now = timezone.now()
            TotpDevice.objects.create(account=reviewer, encrypted_secret="fixture", confirmed_at=now)
            raw, digest = new_token()
            AuthSession.objects.create(account=reviewer, digest=digest, epoch=reviewer.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            for action in ("tenant.suspend", "recovery.review"):
                PlatformGrant.objects.create(account=reviewer, action_code=action, starts_at=now)
            email = "onboarding-recipient@example.com"
            kwargs = {"reason": "Fixture verified", "evidence_kind": "confirmation", "evidence_reference": "Fixture ref",
                      "independent_channel": "Fixture independent", "verified": True}
            with self.assertRaises(ValidationError):
                issue_recovery_enrollment(raw, req.request_id, email=email, source="fixture-source", **kwargs)
            process_recovery(raw, req.request_id, email=admin.email, operation="block", **kwargs)
            with self.assertRaises(ValidationError):
                issue_recovery_enrollment(raw, req.request_id, email=email, source="fixture-source",
                                          unresolved_dispute=True, **kwargs)
            with self.assertRaises(ValidationError):
                issue_recovery_enrollment(raw, req.request_id, email=admin.email, source="fixture-source", **kwargs)
            first = issue_recovery_enrollment(raw, req.request_id, email=email, source="fixture-source", **kwargs)
            expires = RecoveryEnrollment.objects.get(digest=token_digest(first)).expires_at
            with patch("django.utils.timezone.now", return_value=expires), self.assertRaises(ValidationError):
                accept_recovery_enrollment(first, name="Fixture", password="J8!vX5pmL3qW")
            self.assertFalse(User.objects.filter(email_normalized=email).exists())
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            path = f"/platform/recovery/{req.request_id}/"
            self.assertEqual(client.get(path, secure=True).status_code, 200)
            csrf = client.cookies["csrftoken"].value
            response = client.post(path, {"email": email, "operation": "onboard", **kwargs,
                "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Chưa cấp quyền quản trị")
            self.assertEqual(len(mail.outbox), 1)
            token = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[0].body).group(1)
            self.assertNotEqual(first, token)
            self.assertIsNotNone(RecoveryEnrollment.objects.get(digest=token_digest(first)).revoked_at)
            with self.assertRaises(ValidationError):
                accept_recovery_enrollment(first, name="Fixture", password="J8!vX5pmL3qW")
            recipient_client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            path = "/auth/recovery-enroll/"
            self.assertEqual(recipient_client.get(path, secure=True).status_code, 200)
            data = {"token": token, "name": "Fixture recipient", "password": "J8!vX5pmL3qW",
                    "confirm_password": "J8!vX5pmL3qW", "csrfmiddlewaretoken": recipient_client.cookies["csrftoken"].value}
            self.assertContains(recipient_client.post(path, data, secure=True), "Đã xác minh tài khoản mới")
            with self.assertRaises(ValidationError):
                accept_recovery_enrollment(token, name="Fixture", password="J8!vX5pmL3qW")
            recipient = User.objects.get(email_normalized=email)
            self.assertTrue(recipient.email_is_verified)
            self.assertEqual(recipient.active_tenant_id, tid)
            with tenant_transaction(tid):
                member = TenantAccount.objects.get(account=recipient)
                self.assertFalse(AccessGrant.objects.filter(member=member).exists())
            with self.assertRaises(ValidationError):
                process_recovery(raw, req.request_id, email=email, operation="restore", **kwargs)
            TotpDevice.objects.create(account=recipient, encrypted_secret="fixture", confirmed_at=now)
            process_recovery(raw, req.request_id, email=email, operation="restore", **kwargs)
            recipient.refresh_from_db()
            with tenant_transaction(tid):
                grant = AccessGrant.objects.get(member=member)
                self.assertSetEqual(set(GroupPermission.objects.filter(group=grant.group).values_list("action_code", flat=True)), set(ADMIN_ACTIONS))
            self.assertEqual(RecoveryCase.objects.filter(registration=req, outcome="onboarded", target=recipient).count(), 1)
            self.assertEqual(RecoveryCase.objects.filter(registration=req, outcome="restored", target=recipient).count(), 1)


    def test_terminal_token_redaction_preserves_history_and_live_tokens(self):
        from datetime import timedelta
        from io import StringIO
        from django.test import override_settings
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.core.exceptions import ValidationError
        from accounts.models import AuthChallenge, AuthSession, TotpDevice, SecurityEvent
        from accounts.security import new_token, token_digest
        from accounts.challenges import verify_email
        from .grants import create_group
        from .invitations import issue_invitation, preview_invitation, accept_invitation
        from .models import Invitation, InvitationRoute, GroupChangePreview, AuditEvent
        from .maintenance import redact_terminal_tokens, retention_inventory

        owner = self.pending("retention-owner")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Retention HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            gid = create_group(raw, "Retention viewer", ["access.view"])
            old_token = issue_invitation(raw, "old@example.com", gid, "fixture-source")
            live_token = issue_invitation(raw, "live@example.com", gid, "fixture-source")
            old_preview, _ = preview_invitation(raw, "preview@example.com", gid, "fixture-source")
            live_preview, _ = preview_invitation(raw, "live-preview@example.com", gid, "fixture-source")
            with tenant_transaction(tid):
                old = Invitation.objects.get(route__digest=token_digest(old_token))
                old_id, route_id = old.pk, old.route_id
                old.expires_at = now - timedelta(days=8)
                old.created_at = now - timedelta(days=10)
                old.save(update_fields=["created_at", "expires_at"])
                preview = GroupChangePreview.objects.get(digest=token_digest(old_preview))
                preview_id = preview.pk
                preview.created_at = now - timedelta(days=9)
                preview.expires_at = now - timedelta(days=8)
                preview.save(update_fields=["created_at", "expires_at"])
                audit_count = AuditEvent.objects.count()
            expired_raw, expired_digest = new_token()
            old_challenge = AuthChallenge.objects.create(account=owner, purpose="verify", digest=expired_digest,
                email_snapshot=owner.email, expires_at=now - timedelta(days=8))
            _, recent_digest = new_token()
            recent = AuthChallenge.objects.create(account=owner, purpose="verify", digest=recent_digest,
                email_snapshot=owner.email, expires_at=now - timedelta(days=6))
            security = SecurityEvent.objects.create(account=owner, action="fixture.retention", result="success")
            before = retention_inventory(now=now)
            self.assertEqual(before["invite_review"], 1)
            self.assertEqual(before["group_preview_review"], 1)
            with override_settings(ECHURCH_ALLOW_TOKEN_REDACTION=False):
                self.assertRaises(PermissionDenied, redact_terminal_tokens, now=now)
                output = StringIO()
                call_command("access_maintenance", stdout=output)
                self.assertIn("inventory", output.getvalue())
                with self.assertRaises(CommandError):
                    call_command("access_maintenance", redact_terminal_tokens=True, stdout=StringIO())
            self.assertTrue(AuthChallenge.objects.filter(pk=old_challenge.pk, digest=expired_digest).exists())
            with override_settings(ECHURCH_ALLOW_TOKEN_REDACTION=True):
                result = redact_terminal_tokens(now=now)
                self.assertEqual(result, {"auth_challenge": 1, "recovery_enrollment": 0, "invitation": 1, "preview": 1})
                self.assertEqual(sum(redact_terminal_tokens(now=now).values()), 0)
            old_challenge.refresh_from_db()
            self.assertIsNone(old_challenge.digest)
            self.assertEqual(old_challenge.email_snapshot, "")
            self.assertTrue(AuthChallenge.objects.filter(pk=recent.pk, digest=recent_digest).exists())
            self.assertTrue(SecurityEvent.objects.filter(pk=security.pk).exists())
            with tenant_transaction(tid):
                self.assertTrue(Invitation.objects.filter(pk=old_id).exists())
                self.assertIsNone(InvitationRoute.objects.get(pk=route_id).digest)
                preview = GroupChangePreview.objects.get(pk=preview_id)
                self.assertIsNone(preview.digest)
                self.assertEqual(preview.payload, {})
                self.assertTrue(GroupChangePreview.objects.filter(digest=token_digest(live_preview)).exists())
                self.assertTrue(Invitation.objects.filter(route__digest=token_digest(live_token)).exists())
                self.assertEqual(AuditEvent.objects.count(), audit_count)
            with self.assertRaises(ValidationError):
                verify_email(expired_raw)
            with self.assertRaises(ValidationError):
                accept_invitation(old_token, name="Fixture", password="J8!vX5pmL3qW")
            accept_invitation(live_token, name="Fixture", password="J8!vX5pmL3qW")


    def test_private_evidence_review_permissions_integrity_and_hold(self):
        from datetime import timedelta
        from io import BytesIO
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import os
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.exceptions import ValidationError
        from django.test import Client, override_settings
        from accounts.models import AuthSession, TotpDevice, PlatformGrant
        from accounts.security import new_token
        from .models import RegistrationReview, RegistrationEvidence, EvidenceAction
        from .review import review_registration
        from .evidence import upload_evidence, download_evidence, set_disposition
        from .maintenance import retention_inventory

        owner = self.pending("evidence-owner")
        applicant = self.pending("evidence-applicant")
        reviewer = self.pending("evidence-reviewer")
        reviewer.account_state = User.State.ACTIVE
        reviewer.is_active = True
        reviewer.save(update_fields=["account_state", "is_active"])
        with TemporaryDirectory() as root, self.runtime(), override_settings(ECHURCH_EVIDENCE_ROOT=root):
            first = begin_registration(owner.pk, "Evidence HT", "Fixture")
            activate_registration(first.request_id, owner.pk)
            second = begin_registration(applicant.pk, "Evidence HT", "Fixture")
            self.assertEqual(activate_registration(second.request_id, applicant.pk).state, Registration.State.REVIEW)
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=reviewer, encrypted_secret="fixture", confirmed_at=now)
            session = AuthSession.objects.create(account=reviewer, digest=digest, epoch=reviewer.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            platform_grant = PlatformGrant.objects.create(account=reviewer, action_code="platform.registration.review", starts_at=now)
            review_registration(raw, second.request_id, approve=False, reason="Fixture pending",
                evidence_kind="confirmation", evidence_reference="Fixture", independent_channel="Fixture", unresolved_dispute=True)
            evidence = RegistrationEvidence.objects.get(review__registration=second)
            self.assertTrue(evidence.hold)
            with self.assertRaises(ValidationError):
                set_disposition(raw, "registration", second.request_id, evidence.pk, operation="close", reason="Fixture", resolved=True)
            source = BytesIO()
            Image.new("RGB", (20, 20), "white").save(source, format="PNG")
            def file():
                return SimpleUploadedFile("fixture.png", source.getvalue(), content_type="image/png")
            with self.assertRaises(PermissionDenied):
                upload_evidence(raw, "registration", first.request_id, evidence.pk, file())
            with self.assertRaises(ValidationError):
                upload_evidence(raw, "registration", second.request_id, evidence.pk,
                    SimpleUploadedFile("fixture.png", b"<script>fixture</script>", content_type="image/png"))
            self.assertEqual(list(Path(root).iterdir()), [])
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            url = f"/platform/evidence/registration/{second.request_id}/{evidence.pk}/"
            self.assertContains(client.get(url, secure=True), "Chứng cứ xác minh riêng tư")
            csrf = client.cookies["csrftoken"].value
            self.assertRedirects(client.post(url, {"action": "upload", "attachment": file(), "csrfmiddlewaretoken": csrf},
                secure=True), url, fetch_redirect_response=False)
            evidence.refresh_from_db()
            self.assertIsNotNone(evidence.storage_key)
            location = Path(root) / (evidence.storage_key.hex + ".png")
            self.assertEqual(os.stat(location).st_mode & 0o777, 0o600)
            response = client.get(url + "download/", secure=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Disposition"], 'attachment; filename="evidence.png"')
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(response.content, location.read_bytes())
            with self.assertRaises(ValidationError):
                upload_evidence(raw, "registration", second.request_id, evidence.pk, file())
            original = location.read_bytes()
            location.write_bytes(b"X" * len(original))
            self.assertEqual(client.get(url + "download/", secure=True).status_code, 403)
            location.write_bytes(original)
            with self.assertRaises(ValidationError):
                set_disposition(raw, "registration", second.request_id, evidence.pk, operation="release", reason="Fixture")
            set_disposition(raw, "registration", second.request_id, evidence.pk, operation="release", reason="Fixture resolved", resolved=True)
            self.assertEqual(retention_inventory(now=now+timedelta(days=100))["registration_evidence_review"], 0)
            review_registration(raw, second.request_id, approve=True, reason="Fixture verified", evidence_kind="confirmation",
                evidence_reference="Fixture", independent_channel="Fixture", verified=True)
            set_disposition(raw, "registration", second.request_id, evidence.pk, operation="close", reason="Fixture resolved", resolved=True)
            evidence.refresh_from_db()
            self.assertEqual(retention_inventory(now=evidence.closed_at+timedelta(days=89))["registration_evidence_review"], 0)
            self.assertEqual(retention_inventory(now=evidence.closed_at+timedelta(days=90))["registration_evidence_review"], 1)
            set_disposition(raw, "registration", second.request_id, evidence.pk, operation="hold", reason="Fixture legal hold")
            self.assertEqual(retention_inventory(now=evidence.closed_at+timedelta(days=100))["registration_evidence_review"], 0)
            self.assertTrue(location.exists())
            import uuid
            orphan = Path(root) / (uuid.uuid4().hex + ".png")
            orphan.write_bytes(b"fixture")
            old = (now - timedelta(days=8)).timestamp()
            os.utime(orphan, (old, old))
            os.utime(location, (old, old))
            self.assertEqual(retention_inventory(now=now)["evidence_orphan_review"], 1)
            self.assertTrue(orphan.exists())
            self.assertEqual(EvidenceAction.objects.filter(registration_evidence=evidence, action="upload").count(), 1)
            self.assertEqual(EvidenceAction.objects.filter(registration_evidence=evidence, action="download").count(), 1)
            platform_grant.revoked_at = timezone.now()
            platform_grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url + "download/", secure=True).status_code, 403)


    def test_recovery_evidence_requires_review_not_suspension_and_resolution(self):
        from datetime import timedelta
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice, PlatformGrant
        from accounts.security import new_token
        from .models import RecoveryEvidence, RecoveryCase, EvidenceAction
        from .recovery import process_recovery
        from .evidence import evidence_summary, set_disposition
        from .maintenance import retention_inventory

        admin = self.pending("private-recovery-admin")
        replacement = self.pending("private-recovery-replacement")
        reviewer = self.pending("private-recovery-reviewer")
        reviewer.account_state = User.State.ACTIVE
        reviewer.is_active = True
        reviewer.save(update_fields=["account_state", "is_active"])
        with self.runtime():
            req = begin_registration(admin.pk, "Private recovery HT", "Fixture")
            tid = activate_registration(req.request_id, admin.pk).tenant_id
            with tenant_transaction(tid):
                replacement.active_tenant_id = tid
                replacement.account_state = User.State.ACTIVE
                replacement.is_active = True
                replacement.save(update_fields=["active_tenant", "account_state", "is_active"])
                TenantAccount.objects.create(tenant_id=tid, account=replacement, active=True)
            now = timezone.now()
            for user in (reviewer, replacement):
                TotpDevice.objects.create(account=user, encrypted_secret="fixture", confirmed_at=now)
            raw, digest = new_token()
            AuthSession.objects.create(account=reviewer, digest=digest, epoch=reviewer.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            PlatformGrant.objects.create(account=reviewer, action_code="tenant.suspend", starts_at=now)
            kwargs = {"reason": "Fixture verified", "evidence_kind": "confirmation",
                "evidence_reference": "Fixture", "independent_channel": "Fixture", "verified": True}
            cid = process_recovery(raw, req.request_id, email=admin.email, operation="block", **kwargs)
            evidence = RecoveryEvidence.objects.get(case_id=cid)
            with self.assertRaises(PermissionDenied):
                evidence_summary(raw, "recovery", req.request_id, evidence.pk)
            PlatformGrant.objects.create(account=reviewer, action_code="recovery.review", starts_at=now)
            self.assertFalse(evidence_summary(raw, "recovery", req.request_id, evidence.pk)["has_file"])
            with self.assertRaises(ValidationError):
                set_disposition(raw, "recovery", req.request_id, evidence.pk, operation="close", reason="Fixture", resolved=True)
            process_recovery(raw, req.request_id, email=replacement.email, operation="restore", **kwargs)
            set_disposition(raw, "recovery", req.request_id, evidence.pk, operation="close", reason="Fixture resolved", resolved=True)
            evidence.refresh_from_db()
            self.assertEqual(retention_inventory(now=evidence.closed_at+timedelta(days=90))["recovery_evidence_review"], 1)
            self.assertEqual(RecoveryCase.objects.count(), 2)
            self.assertTrue(EvidenceAction.objects.filter(recovery_evidence=evidence, action="close").exists())


    def test_invitation_revocation_preview_requires_confirmation_and_rejects_wrong_target(self):
        from django.test import Client
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token, token_digest
        from .grants import create_group
        from .invitations import issue_invitation, confirm_invite_revocation, accept_invitation
        from .models import Invitation

        owner = self.pending("invite-revoke-preview")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Invite revoke HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            gid = create_group(raw, "Viewer fixture", ["access.view"])
            first = issue_invitation(raw, "revoke-first@example.com", gid, "fixture")
            second = issue_invitation(raw, "revoke-second@example.com", gid, "fixture")
            with tenant_transaction(tid):
                first_id = Invitation.objects.get(route__digest=token_digest(first)).pk
                second_id = Invitation.objects.get(route__digest=token_digest(second)).pk
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            path = f"/settings/access/invitations/{first_id}/revoke/"
            client.get(path, secure=True)
            csrf = client.cookies["csrftoken"].value
            response = client.post(path, {"reason": "Fixture reason", "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước tác động")
            token = response.context["preview"]
            with tenant_transaction(tid):
                self.assertIsNone(Invitation.objects.get(pk=first_id).revoked_at)
            with self.assertRaises(ValidationError):
                confirm_invite_revocation(raw, second_id, token)
            self.assertRedirects(client.post(path, {"preview": token, "csrfmiddlewaretoken": csrf}, secure=True),
                "/settings/access/", fetch_redirect_response=False)
            with self.assertRaises(ValidationError):
                confirm_invite_revocation(raw, first_id, token)
            with self.assertRaises(ValidationError):
                accept_invitation(first, name="Fixture", password="J8!vX5pmL3qW")
            with tenant_transaction(tid):
                self.assertIsNotNone(Invitation.objects.get(pk=first_id).revoked_at)
                self.assertIsNone(Invitation.objects.get(pk=second_id).revoked_at)


    def test_handover_requires_prepared_successor_and_keeps_independent_sources(self):
        from django.test import Client
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_group, create_grant, preview_handover, confirm_handover, revoke_grant
        from .models import AuditEvent

        owner = self.pending("handover-owner")
        successor = self.pending("handover-successor")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Handover HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                successor.active_tenant_id = tid
                successor.account_state = User.State.ACTIVE
                successor.is_active = True
                successor.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=successor, active=True)
                owner_member = TenantAccount.objects.get(account=owner)
                old = AccessGrant.objects.get(member=owner_member)
            with self.assertRaises(ValidationError):
                preview_handover(raw, old.pk, member.pk, "Fixture")
            replacement = create_grant(raw, member.pk, old.group_id)
            token, _ = preview_handover(raw, old.pk, member.pk, "Fixture")
            revoke_grant(raw, replacement, "Fixture changed")
            with self.assertRaises(ValidationError):
                confirm_handover(raw, old.pk, token)
            replacement = create_grant(raw, member.pk, old.group_id)
            with tenant_transaction(tid):
                # Independent viewer grant remains with the outgoing account.
                group = PermissionGroup.objects.create(tenant_id=tid, name="Independent viewer")
                GroupPermission.objects.create(tenant_id=tid, group=group, action_code="access.view")
                independent = AccessGrant.objects.create(tenant_id=tid, group=group, member=owner_member,
                    issuer=owner, starts_at=now)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.cookies["echurch_auth"] = raw
            url = f"/settings/access/grants/{old.pk}/handover/"
            self.assertEqual(client.get(url, secure=True).status_code, 200)
            csrf = client.cookies["csrftoken"].value
            response = client.post(url, {"successor_id": member.pk, "reason": "Fixture transfer",
                "csrfmiddlewaretoken": csrf}, secure=True)
            self.assertContains(response, "Xem trước chuyển giao")
            token = response.context["preview"]
            with tenant_transaction(tid):
                self.assertIsNone(AccessGrant.objects.get(pk=old.pk).revoked_at)
            with self.assertRaises(ValidationError):
                confirm_handover(raw, independent.pk, token)
            self.assertRedirects(client.post(url, {"preview": token, "csrfmiddlewaretoken": csrf},
                secure=True), "/", fetch_redirect_response=False)
            with tenant_transaction(tid):
                self.assertIsNotNone(AccessGrant.objects.get(pk=old.pk).revoked_at)
                self.assertIsNone(AccessGrant.objects.get(pk=replacement).revoked_at)
                self.assertIsNone(AccessGrant.objects.get(pk=independent.pk).revoked_at)
                audit = AuditEvent.objects.get(action="access.handover")
                self.assertEqual(audit.after["successor_grant_id"], replacement)
            with self.assertRaises(PermissionDenied):
                confirm_handover(raw, old.pk, token)


    def test_concurrent_admin_revocation_preserves_last_admin(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_grant, revoke_grant, permanent_admin_exists

        a = self.pending("concurrent-admin-a")
        b = self.pending("concurrent-admin-b")
        with self.runtime():
            tid = activate_registration(begin_registration(a.pk, "Concurrent HT", "Fixture").request_id, a.pk).tenant_id
            a.refresh_from_db()
            now = timezone.now()
            raw_a, digest_a = new_token()
            raw_b, digest_b = new_token()
            with tenant_transaction(tid):
                b.active_tenant_id = tid
                b.account_state = User.State.ACTIVE
                b.is_active = True
                b.save(update_fields=["active_tenant", "account_state", "is_active"])
                member_b = TenantAccount.objects.create(tenant_id=tid, account=b, active=True)
                old = AccessGrant.objects.get()
            for user, digest in ((a, digest_a), (b, digest_b)):
                TotpDevice.objects.create(account=user, encrypted_secret="fixture", confirmed_at=now)
                AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                    created_at=now, last_seen=now, second_factor_at=now)
            second = create_grant(raw_a, member_b.pk, old.group_id)

        barrier = Barrier(2)
        role = self.role

        def worker(raw, target):
            db = connections["default"]
            try:
                with db.cursor() as cursor:
                    cursor.execute(f"SET ROLE {role}")
                    cursor.execute("SET lock_timeout = '5s'")
                    cursor.execute("SET statement_timeout = '10s'")
                barrier.wait(timeout=10)
                try:
                    revoke_grant(raw, target, "Concurrent fixture")
                except (PermissionDenied, ValidationError):
                    return "denied"
                return "revoked"
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(worker, raw_a, second)
            two = pool.submit(worker, raw_b, old.pk)
            self.assertCountEqual([one.result(timeout=20), two.result(timeout=20)], ["revoked", "denied"])
        with self.runtime(), tenant_transaction(tid):
            self.assertTrue(permanent_admin_exists(tid, timezone.now()))
            self.assertEqual(AccessGrant.objects.filter(group_id=old.group_id, revoked_at__isnull=True).count(), 1)


    def _race_runtime(self, *operations):
        """Independent PostgreSQL sessions; fail on unexpected DB errors/timeouts."""
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        barrier = Barrier(len(operations))
        role = self.role

        def worker(operation):
            db = connections["default"]
            try:
                with db.cursor() as cursor:
                    cursor.execute(f"SET ROLE {role}")
                    cursor.execute("SET lock_timeout = '5s'")
                    cursor.execute("SET statement_timeout = '10s'")
                barrier.wait(timeout=10)
                return operation()
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
            futures = [pool.submit(worker, op) for op in operations]
            return [future.result(timeout=20) for future in futures]

    def test_concurrent_duplicate_registration_creates_one_tenant(self):
        a = self.pending("race-registration-a")
        b = self.pending("race-registration-b")
        with self.runtime():
            first = begin_registration(a.pk, "HT Đồng thời", "Địa chỉ A")
            second = begin_registration(b.pk, "  ht đồng  thời ", "địa chỉ a")
        results = self._race_runtime(
            lambda: activate_registration(first.request_id, a.pk),
            lambda: activate_registration(second.request_id, b.pk),
        )
        self.assertCountEqual([result.state for result in results],
            [Registration.State.ACTIVATED, Registration.State.REVIEW])
        tid = next(result.tenant_id for result in results if result.tenant_id)
        with self.runtime(), tenant_transaction(tid):
            self.assertEqual(TenantAccount.objects.count(), 1)
            self.assertEqual(AccessGrant.objects.count(), 1)
            self.assertEqual(Fund.objects.count(), 2)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(sum(bool(user.active_tenant_id) for user in (a, b)), 1)

    def test_concurrent_invitation_and_grant_preview_single_use(self):
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token, token_digest
        from .grants import create_group, preview_grant_change, confirm_grant_change
        from .invitations import issue_invitation, accept_invitation
        from .models import Invitation, AuditEvent

        owner = self.pending("race-token-owner")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Race token HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            gid = create_group(raw, "Viewer race", ["access.view"])
            email = "race-token-recipient@example.com"
            token = issue_invitation(raw, email, gid, "fixture")

        def accept():
            try:
                accept_invitation(token, name="Fixture recipient", password="J8!vX5pmL3qW")
            except ValidationError:
                return "denied"
            return "accepted"

        self.assertCountEqual(self._race_runtime(accept, accept), ["accepted", "denied"])
        with self.runtime():
            self.assertEqual(User.objects.filter(email_normalized=email).count(), 1)
            recipient = User.objects.get(email_normalized=email)
            with tenant_transaction(tid):
                member = TenantAccount.objects.get(account=recipient)
                invite = Invitation.objects.get(route__digest=token_digest(token))
                self.assertIsNotNone(invite.consumed_at)
                self.assertEqual(AccessGrant.objects.filter(member=member, group_id=gid).count(), 1)
                self.assertEqual(AuditEvent.objects.filter(action="access.invite_accept").count(), 1)
            gid2 = create_group(raw, "Viewer race two", ["access.view"])
            preview, _ = preview_grant_change(raw, "grant", member_id=member.pk, group_id=gid2)

        def confirm():
            try:
                confirm_grant_change(raw, "grant", preview)
            except ValidationError:
                return "denied"
            return "accepted"

        self.assertCountEqual(self._race_runtime(confirm, confirm), ["accepted", "denied"])
        with self.runtime(), tenant_transaction(tid):
            self.assertEqual(AccessGrant.objects.filter(member=member, group_id=gid2).count(), 1)

    def test_partial_admin_cannot_disable_target_with_undelegable_pending_invite_or_future_grant(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_group, create_grant
        from .invitations import issue_invitation, revoke_invitation
        from .account_lifecycle import disable_account
        from .models import Invitation

        owner = self.pending("authority-owner")
        partial = self.pending("authority-partial")
        target = self.pending("authority-target")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Authority HT", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            limited, limited_digest = new_token()
            with tenant_transaction(tid):
                full = PermissionGroup.objects.get(church_admin=True)
                for user in (partial, target):
                    user.active_tenant_id = tid
                    user.account_state = User.State.ACTIVE
                    user.is_active = True
                    user.save(update_fields=["active_tenant", "account_state", "is_active"])
                    TenantAccount.objects.create(tenant_id=tid, account=user, active=True)
                pm = TenantAccount.objects.get(account=partial)
                tm = TenantAccount.objects.get(account=target)
            for user, secret in ((owner, digest), (partial, limited_digest)):
                TotpDevice.objects.create(account=user, encrypted_secret="fixture", confirmed_at=now)
                AuthSession.objects.create(account=user, digest=secret, epoch=user.session_epoch,
                    created_at=now, last_seen=now, second_factor_at=now)
            limited_group = create_group(raw, "Limited revoke", ["access.view", "access.revoke"])
            create_grant(raw, pm.pk, limited_group)
            issue_invitation(raw, target.email, full.pk, "fixture")
            with self.assertRaises(PermissionDenied):
                disable_account(limited, tm.pk, "Fixture out of scope")
            target.refresh_from_db()
            self.assertTrue(target.can_use_account)
            with tenant_transaction(tid):
                invite = Invitation.objects.get(email=target.email)
                self.assertIsNone(invite.revoked_at)
            revoke_invitation(raw, invite.pk, "Fixture remove")
            future_id = create_grant(raw, tm.pk, full.pk)
            with tenant_transaction(tid):
                AccessGrant.objects.filter(pk=future_id).update(starts_at=now + timedelta(days=1))
            with self.assertRaises(PermissionDenied):
                disable_account(limited, tm.pk, "Fixture out of scope")
            with tenant_transaction(tid):
                self.assertIsNone(AccessGrant.objects.get(pk=future_id).revoked_at)
            disable_account(raw, tm.pk, "Fixture authorized")
            target.refresh_from_db()
            self.assertFalse(target.can_use_account)


    def test_group_disable_preview_warns_and_preserves_independent_grant(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.test import Client
        from .grants import create_group, create_grant, preview_group, confirm_group
        from .access import tenant_access
        from .models import AuditEvent

        owner = self.pending("fixture-group-owner")
        viewer = self.pending("fixture-group-viewer")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Group disable fixture", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            viewer_raw, viewer_digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                viewer.active_tenant_id = tid
                viewer.account_state = User.State.ACTIVE
                viewer.is_active = True
                viewer.display_name = "Affected fixture viewer"
                viewer.save(update_fields=["active_tenant", "account_state", "is_active", "display_name"])
                member = TenantAccount.objects.create(tenant_id=tid, account=viewer, active=True)
            AuthSession.objects.create(account=viewer, digest=viewer_digest, epoch=viewer.session_epoch,
                created_at=now, last_seen=now)
            gid = create_group(raw, "Disable source", ["access.view"])
            independent_gid = create_group(raw, "Independent source", ["access.view"])
            grant = create_grant(raw, member.pk, gid)
            independent = create_grant(raw, member.pk, independent_gid)
            token, labels = preview_group(raw, gid, name="Disable source", actions=[], disable=True, reason="Fixture end")
            self.assertEqual(labels, ["Affected fixture viewer"])
            with tenant_transaction(tid):
                self.assertTrue(PermissionGroup.objects.get(pk=gid).active)
                self.assertIsNone(AccessGrant.objects.get(pk=grant).revoked_at)
            confirm_group(raw, gid, token)
            with tenant_access(viewer_raw, "access.view"):
                pass
            with tenant_transaction(tid):
                self.assertIsNotNone(AccessGrant.objects.get(pk=grant).revoked_at)
                self.assertIsNone(AccessGrant.objects.get(pk=independent).revoked_at)
                event = AuditEvent.objects.get(action="access.group_disable", object_id=str(gid))
                self.assertTrue(event.before["active"])
                self.assertFalse(event.after["active"])

    def test_expiry_boundary_and_last_permanent_admin(self):
        from datetime import timedelta
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_group, create_grant, edit_grant_expiry
        from .access import tenant_access
        from .maintenance import expired_grant_events

        owner = self.pending("fixture-expiry-owner")
        temporary = self.pending("fixture-expiry-temp")
        viewer = self.pending("fixture-expiry-viewer")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Expiry fixture", "Fixture").request_id, owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            expiry = now + timedelta(minutes=5)
            tokens = {}
            with tenant_transaction(tid):
                old = AccessGrant.objects.get()
                for user in (temporary, viewer):
                    user.active_tenant_id = tid
                    user.account_state = User.State.ACTIVE
                    user.is_active = True
                    user.save(update_fields=["active_tenant", "account_state", "is_active"])
                    TenantAccount.objects.create(tenant_id=tid, account=user, active=True)
                tm = TenantAccount.objects.get(account=temporary)
                vm = TenantAccount.objects.get(account=viewer)
            for user in (owner, temporary, viewer):
                raw, digest = new_token()
                if user != viewer:
                    TotpDevice.objects.create(account=user, encrypted_secret="fixture", confirmed_at=now)
                AuthSession.objects.create(account=user, digest=digest, epoch=user.session_epoch,
                    created_at=now, last_seen=now, second_factor_at=now if user != viewer else None)
                tokens[user.pk] = raw
            create_grant(tokens[owner.pk], tm.pk, old.group_id, expires_at=expiry)
            with self.assertRaises(ValidationError):
                edit_grant_expiry(tokens[temporary.pk], old.pk, expires_at=expiry, reason="Fixture last admin")
            with tenant_transaction(tid):
                self.assertIsNone(AccessGrant.objects.get(pk=old.pk).expires_at)
            gid = create_group(tokens[owner.pk], "Viewer expiring", ["access.view"])
            create_grant(tokens[owner.pk], vm.pk, gid, expires_at=expiry)
            with patch("django.utils.timezone.now", return_value=expiry - timedelta(microseconds=1)):
                with tenant_access(tokens[viewer.pk], "access.view"):
                    pass
            with patch("django.utils.timezone.now", return_value=expiry):
                with self.assertRaises(PermissionDenied):
                    with tenant_access(tokens[viewer.pk], "access.view"):
                        pass
                with self.assertRaises(PermissionDenied):
                    with tenant_access(tokens[temporary.pk], "access.revoke"):
                        pass
                with tenant_access(tokens[owner.pk], "access.revoke"):
                    pass
            self.assertEqual(expired_grant_events(tid, now=expiry), 2)
            self.assertEqual(expired_grant_events(tid, now=expiry), 0)


    def test_repeated_verified_password_registration_routes_to_review(self):
        import re
        from django.core import mail
        from django.test import Client, override_settings
        from accounts.models import AuthChallenge, SecurityEvent
        from accounts.security import token_digest

        client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
        with self.runtime(), override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            client.get("/auth/register/", secure=True)
            csrf = client.cookies["csrftoken"].value
            data = {"church": "Unique anomaly fixture", "address": "Fixture address", "name": "Fixture applicant",
                "email": "anomaly-fixture@example.com", "phone": "", "password": "Z7!qaLp99VnD",
                "csrfmiddlewaretoken": csrf, "security_flag": ""}
            for _ in range(3):
                self.assertEqual(client.post("/auth/register/", data, secure=True).status_code, 200)
            reg = Registration.objects.get()
            self.assertFalse(reg.security_flag)
            # A caller without the pending account password cannot flag it.
            client.post("/auth/register/", {**data, "password": "Wrong-fixture-P7!"}, secure=True)
            reg.refresh_from_db()
            self.assertFalse(reg.security_flag)
            self.assertEqual(len(mail.outbox), 3)
            client.post("/auth/register/", data, secure=True)
            reg.refresh_from_db()
            self.assertTrue(reg.security_flag)
            self.assertEqual(reg.state, Registration.State.PENDING)
            self.assertEqual(len(mail.outbox), 4)
            self.assertEqual(SecurityEvent.objects.filter(account=reg.account, action="registration.anomaly").count(), 1)
            token = re.search(r"#([A-Za-z0-9_-]{43})", mail.outbox[-1].body).group(1)
            self.assertEqual(client.post("/auth/verify/", {"token": token, "csrfmiddlewaretoken": csrf}, secure=True).status_code, 200)
            reg.refresh_from_db()
            self.assertEqual(reg.state, Registration.State.REVIEW)
            self.assertIsNone(reg.activated_tenant_id)
            reg.account.refresh_from_db()
            self.assertTrue(reg.account.email_is_verified)
            self.assertFalse(reg.account.can_use_account)
            self.assertTrue(SecurityEvent.objects.filter(account=reg.account, action="registration.review", result="pending").exists())
            self.assertIsNotNone(AuthChallenge.objects.get(digest=token_digest(token)).consumed_at)

    def test_http_login_source_limit_ignores_forwarded_headers(self):
        from datetime import timedelta
        from django.test import Client
        from accounts.models import RateBucket, AuthSession
        from accounts.limits import bucket_key

        owner = self.pending("fixture-source-limit")
        owner.set_password("Z7!qaLp99VnD")
        owner.save(update_fields=["password"])
        with self.runtime():
            activate_registration(begin_registration(owner.pk, "Source limit HT", "Fixture").request_id, owner.pk)
            now = timezone.now()
            source = "192.0.2.20"
            bucket = RateBucket.objects.create(key=bucket_key("login", "source", source),
                recent=[now.timestamp()] * 29)
            client = Client(enforce_csrf_checks=True, HTTP_ORIGIN="https://testserver")
            client.get("/auth/login/", secure=True)
            csrf = client.cookies["csrftoken"].value
            def login(email, password, peer, spoof):
                return client.post("/auth/login/", {"email": email, "password": password,
                    "csrfmiddlewaretoken": csrf}, secure=True, REMOTE_ADDR=peer,
                    HTTP_X_FORWARDED_FOR=spoof, HTTP_X_REAL_IP=spoof)
            self.assertContains(login("absent-fixture@example.com", "wrong", source, "192.0.2.21"),
                "Không thể đăng nhập")
            bucket.refresh_from_db()
            self.assertEqual(len(bucket.recent), 30)
            self.assertIsNotNone(bucket.blocked_until)
            self.assertContains(login(owner.email, "Z7!qaLp99VnD", source, "192.0.2.22"), "Không thể đăng nhập")
            self.assertFalse(AuthSession.objects.filter(account=owner).exists())
            self.assertRedirects(login(owner.email, "Z7!qaLp99VnD", "192.0.2.23", source),
                "/", fetch_redirect_response=False)
            self.assertTrue(AuthSession.objects.filter(account=owner).exists())

    def test_security_and_review_history_are_append_only(self):
        from accounts.models import SecurityEvent
        from .models import RegistrationReview, RecoveryCase, RegistrationEvidence, EvidenceAction

        applicant = self.pending("fixture-immutable-applicant")
        reviewer = self.pending("fixture-immutable-reviewer")
        with self.runtime():
            req = begin_registration(applicant.pk, "Immutable fixture HT", "Fixture", security_flag=True)
            activate_registration(req.request_id, applicant.pk)
            security = SecurityEvent.objects.create(account=reviewer, action="fixture.immutable", result="success")
            review = RegistrationReview.objects.create(registration=req, reviewer=reviewer, outcome="pending", reason="Fixture")
            evidence = RegistrationEvidence.objects.create(review=review, kind="confirmation",
                reference="Fixture", independent_channel="Fixture")
            action = EvidenceAction.objects.create(registration_evidence=evidence, actor=reviewer, action="hold", reason="Fixture")
            recovery = RecoveryCase.objects.create(registration=req, reviewer=reviewer, target=applicant,
                outcome="blocked", reason="Fixture")
            for row, field in ((security, "result"), (review, "reason"), (action, "reason"), (recovery, "reason")):
                model = type(row)
                original = getattr(row, field)
                with self.assertRaises(DatabaseError), transaction.atomic():
                    model.objects.filter(pk=row.pk).update(**{field: "changed"})
                # EvidenceAction, RegistrationReview and SecurityEvent are
                # leaf history rows except review, whose child FK is PROTECT.
                # Raw SQL proves DB trigger, not just ORM deletion protection.
                with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute("DELETE FROM " + connection.ops.quote_name(model._meta.db_table) + " WHERE id = %s", [row.pk])
                row.refresh_from_db()
                self.assertEqual(getattr(row, field), original)


    def test_organization_profiles_and_unit_fund_atomic_scope(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant
        from .organization import create_unit, profile, update_unit, unit_detail
        from .models import OrganizationUnit, AuditEvent
        from .scope_policy import Scope
        from django.core.exceptions import ValidationError
        from unittest.mock import patch

        owner = self.pending("fixture-org-owner")
        operator = self.pending("fixture-org-operator")
        stranger = self.pending("fixture-org-stranger")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Organization fixture", "Fixture").request_id, owner.pk).tenant_id
            other = activate_registration(begin_registration(stranger.pk, "Other fixture", "Other").request_id, stranger.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch, created_at=now,
                last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id = tid
                operator.account_state = User.State.ACTIVE
                operator.is_active = True
                operator.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=operator, active=True)
            op_raw, op_digest = new_token()
            AuthSession.objects.create(account=operator, digest=op_digest, epoch=operator.session_epoch, created_at=now, last_seen=now)
            with self.assertRaises(PermissionDenied):
                create_unit(raw, "cp", {"name": "No implicit permission"})
            gid = create_business_group(raw, "Organization fixture", "church",
                [("org.view", ""), ("org.create", ""), ("org.update", "")])
            create_grant(raw, member.pk, gid)
            self.assertEqual(profile(op_raw)["fields"]["name"], "Organization fixture")
            profile(op_raw, {"name": "Renamed fixture", "address": "Updated fixture"})
            with self.assertRaises(ValidationError):
                profile(op_raw, {"name": "", "address": "Fixture"})
            with self.assertRaises(ValidationError):
                profile(op_raw, {"name": "Fixture", "address": "Fixture", "tenant_id": other})
            # TC-HT-06c: derived personnel and foreign tenant fields are not writable.
            for forbidden in ("personnel","pastor","deacons","bts","tenant_id"):
                with self.assertRaises(ValidationError):
                    profile(op_raw,{"name":"Forbidden fixture","address":"Fixture",forbidden:other})
            self.assertEqual(profile(op_raw)["fields"]["name"],"Renamed fixture")
            with tenant_transaction(other):
                self.assertEqual(Tenant.objects.get(pk=other).name,"Other fixture")
            cp = create_unit(op_raw, "cp", {"name": "Chi phái fixture"})
            hn = create_unit(op_raw, "hn", {"name": "Hội nhánh fixture", "address": "Fixture base"})
            with self.assertRaises(ValidationError):
                create_unit(op_raw, "cp", {"name": "Wrong", "parent_id": hn})
            with self.assertRaises(ValidationError):
                create_unit(op_raw, "bn", {"name": "Missing age config"})
            with self.assertRaises(RuntimeError), patch("tenancy.organization.Fund.objects.create", side_effect=RuntimeError("fixture rollback")):
                create_unit(op_raw, "dn", {"name": "Rollback fixture"})
            with tenant_transaction(tid):
                self.assertEqual(OrganizationUnit.objects.count(), 2)
                self.assertEqual(Fund.objects.count(), 4)
                fund = Fund.objects.get(unit_id=cp)
                self.assertIsNone(fund.start_date)
                self.assertEqual(fund.opening_amount, 0)
            update_unit(op_raw, cp, {"name": "Chi phái renamed"})
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(unit_id=cp).pk, fund.pk)
                self.assertTrue(AuditEvent.objects.filter(action="org.update", object_id=str(cp)).exists())
                self.assertEqual(Tenant.objects.get().name, "Renamed fixture")
            with tenant_transaction(other):
                foreign = OrganizationUnit.objects.create(tenant_id=other, kind="cp", name="Foreign fixture")
            with self.assertRaises(PermissionDenied):
                unit_detail(op_raw, foreign.pk)
            from django.test import Client
            client = Client()
            client.cookies["echurch_auth"] = op_raw
            self.assertContains(client.get("/settings/church/", secure=True), "Renamed fixture")
            browser_page=client.get("/units/", secure=True)
            self.assertContains(browser_page,"Chi phái renamed")
            check_browser_settings(self,{"U03":browser_page},{"U03":"Chi phái renamed"})
            self.assertEqual(client.get(f"/units/{foreign.pk}/", secure=True).status_code, 403)
            # Rename does not overwrite the declared registration snapshot.
            reg = Registration.objects.get(activated_tenant_id=tid)
            self.assertEqual(reg.name, "Organization fixture")
            self.assertEqual(reg.address, "Fixture")
            self.assertEqual(reg.current_normalized_name, "renamed fixture")
            duplicate = self.pending("fixture-org-current-duplicate")
            result = activate_registration(begin_registration(duplicate.pk, " RENAMED fixture ", "updated fixture").request_id, duplicate.pk)
            self.assertEqual(result.state, Registration.State.REVIEW)
            former = self.pending("fixture-org-former-identity")
            self.assertEqual(activate_registration(begin_registration(former.pk, "Organization fixture", "Fixture").request_id, former.pk).state, Registration.State.ACTIVATED)
            # TC-HT-04b/c and TC-HT-06a/b: empty units and stable source
            # relationships when changing the church's display name.
            from .departments import create_department,create_subgroup
            from .people import preview_intake,confirm_intake
            from .models import Person,CpMembership,BnMembership,BaseAttendance,Subgroup
            from .grants import revoke_grant
            day=timezone.localdate().isoformat()
            dn=create_unit(op_raw,"dn",{"name":"Empty point fixture"})
            empty_hn=create_unit(op_raw,"hn",{"name":"Empty branch fixture"})
            bn=create_department(op_raw,{"name":"Organization manual BN fixture","mode":"manual"})
            with tenant_transaction(tid):
                for unit_id in (dn,empty_hn,bn):
                    self.assertEqual(Fund.objects.filter(unit_id=unit_id).count(),1)
                for unit_id in (dn,empty_hn):
                    unit=OrganizationUnit.objects.get(pk=unit_id)
                    self.assertIsNone(unit.founded_on)
                    self.assertEqual((unit.address,unit.contact,unit.introduction),("","",""))
                    self.assertFalse(BaseAttendance.objects.filter(unit_id=unit_id).exists())
                self.assertFalse(BnMembership.objects.filter(department_id=bn).exists())
                unit_rows=list(OrganizationUnit.objects.order_by("pk").values())
                fund_rows=list(Fund.objects.order_by("pk").values())
            settings=client.get("/settings/church/",{"tab":"departments"},secure=True)
            self.assertContains(settings,"Organization manual BN fixture")
            self.assertContains(settings,"Tạo Ban Ngành")
            self.assertNotContains(settings,"Cấu hình độ tuổi và Tiễn–Đón")
            self.assertNotContains(settings,"Foreign fixture")
            self.assertEqual(client.get("/settings/church/",{"tab":"invalid"},secure=True).status_code,403)
            self.assertEqual(client.get("/settings/church/",{"tab":"finance"},secure=True).status_code,403)
            self.assertEqual(client.post("/settings/church/?tab=departments",{"name":"Unexpected"},secure=True).status_code,403)
            subgroup=create_subgroup(op_raw,bn,{"name":"Internal subgroup fixture","mode":"manual"})
            for parent in (hn,dn):
                for kind in ("cp","bn"):
                    with self.assertRaises(ValidationError):
                        if kind=="bn":
                            create_department(op_raw,{"name":"Forbidden nested fixture","mode":"manual","parent_id":parent})
                        else:
                            create_unit(op_raw,kind,{"name":"Forbidden nested fixture","parent_id":parent})
            with tenant_transaction(tid):
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values()),unit_rows)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),fund_rows)
                self.assertEqual(Subgroup.objects.get(pk=subgroup).department_id,bn)
            extra=create_business_group(raw,"Organization person fixture","church",[
                ("person.create",""),("person.view","identity"),("cp.allocate","")])
            extra_grant=create_grant(raw,member.pk,extra)
            person_data={"full_name":"Organization member fixture","gender":"male","address":"Fixture",
                         "effective_on":day,"state":"active","branch":str(cp)}
            pid=confirm_intake(op_raw,person_data,preview_intake(op_raw,person_data)["token"])
            with tenant_transaction(tid):
                person_before=list(Person.objects.order_by("pk").values())
                cp_before=list(CpMembership.objects.order_by("pk").values())
                self.assertEqual(CpMembership.objects.get(person_id=pid,valid_to__isnull=True).branch_id,cp)
            # TC-HT-05a: rename an occupied CP, preserving identity, membership and fund.
            self.assertEqual(update_unit(op_raw,cp,{"name":"Occupied CP renamed fixture"}),cp)
            with tenant_transaction(tid):
                self.assertEqual(OrganizationUnit.objects.get(pk=cp).name,"Occupied CP renamed fixture")
                self.assertEqual(list(CpMembership.objects.order_by("pk").values()),cp_before)
                self.assertEqual(list(Person.objects.order_by("pk").values()),person_before)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),fund_rows)
                unit_rows=list(OrganizationUnit.objects.order_by("pk").values())
            # Lifecycle preflight is read-only and fails closed until finance
            # settlement and lock evidence exists, even for an empty fund.
            self.assertEqual(unit_detail(op_raw,empty_hn)["closure_blockers"],
                ["Chưa xác minh quyết toán, tồn quỹ bằng 0 và khóa sổ (DEV-04)."])
            self.assertTrue(any("Còn Tín Hữu thuộc Chi Phái" in item for item in unit_detail(op_raw,cp)["closure_blockers"]))
            self.assertContains(client.get(f"/units/{cp}/",secure=True),"Kiểm tra điều kiện ngừng hoạt động")
            from .departments import department_detail
            from .models import UnitOfficeRole,UnitOfficeAssignment
            with tenant_transaction(tid):
                child_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=bn,subgroup_id=subgroup,kind="additional",
                    name="Người phụ trách",normalized_name="nguoi phu trach",actor=operator)
                child_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=bn,role=child_role,kind="additional",
                    person_id=pid,valid_from=timezone.localdate(),actor=operator)
                before_office=list(UnitOfficeAssignment.objects.order_by("pk").values())
                before_grants=list(AccessGrant.objects.order_by("pk").values())
            dept_review=department_detail(op_raw,bn)
            self.assertTrue(any("Còn chức vụ" in item for item in dept_review["closure_blockers"]))
            self.assertEqual(dept_review["groups"][0]["closure_blockers"],["Còn người phụ trách Ban con đang đảm nhiệm."])
            with tenant_transaction(tid):
                self.assertEqual(list(UnitOfficeAssignment.objects.order_by("pk").values()),before_office)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),before_grants)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=child_office.pk).valid_to)
            updated=profile(op_raw,{"name":"Final organization fixture","address":"Updated fixture"})
            self.assertEqual(updated["fields"]["name"],"Final organization fixture")
            self.assertEqual(updated["fields"]["address"],"Updated fixture")
            self.assertEqual(set(updated["fields"]),{"name","address","short_name","denomination","phone","email","website","founded_on","introduction"})
            for key in ("short_name","denomination","phone","email","website","introduction"):
                self.assertEqual(updated["fields"][key],"")
            self.assertIsNone(updated["fields"]["founded_on"])
            self.assertEqual({img["kind"] for img in updated["images"]},{"church_logo","church_image"})
            self.assertTrue(all(img["key"] is None and not img["has_current"] for img in updated["images"]))
            with tenant_transaction(tid):
                self.assertEqual(Tenant.objects.get().pk,tid)
                self.assertEqual(list(Person.objects.order_by("pk").values()),person_before)
                self.assertEqual(list(CpMembership.objects.order_by("pk").values()),cp_before)
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values()),unit_rows)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),fund_rows)
            # Exercise HN/DN current attendance, aged subgroup rules and
            # outstanding future fund grants without mutating them in preflight.
            from datetime import timedelta
            from .models import AgeRule,AgeRuleVersion,SubgroupMembership,MemberState
            with tenant_transaction(tid):
                today=timezone.localdate()
                for unit_id in (hn,dn):
                    BaseAttendance.objects.create(tenant_id=tid,unit_id=unit_id,person_id=pid,valid_from=today,actor=operator)
                MemberState.objects.filter(person_id=pid,valid_to__isnull=True).update(state="inactive",reason="Fixture")
                age_bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Age closure fixture")
                age_child=Subgroup.objects.create(tenant_id=tid,department=age_bn,mode="age",name="Age child closure fixture")
                version=AgeRuleVersion.objects.create(tenant_id=tid,number=1,state="draft")
                AgeRule.objects.create(tenant_id=tid,version=version,department=age_bn,min_age=0)
                AgeRule.objects.create(tenant_id=tid,version=version,department=age_bn,subgroup=age_child,min_age=0)
                BnMembership.objects.create(tenant_id=tid,department=age_bn,person_id=pid,kind="primary",valid_from=today,actor=operator)
                SubgroupMembership.objects.create(tenant_id=tid,department=age_bn,subgroup=age_child,person_id=pid,valid_from=today,actor=operator)
                age_before=list(AgeRule.objects.order_by("pk").values())
                attendance_before=list(BaseAttendance.objects.order_by("pk").values())
                group_before=list(SubgroupMembership.objects.order_by("pk").values())
                fund_group=PermissionGroup.objects.create(tenant_id=tid,name="Future fund closure fixture",scope_types=["fund"])
                future=AccessGrant.objects.create(tenant_id=tid,member=member,group=fund_group,issuer=owner,scope_type="fund",
                    scope_fund=Fund.objects.get(unit_id=empty_hn),starts_at=now+timedelta(days=1))
            for unit_id in (hn,dn):
                self.assertTrue(any("Còn quan hệ sinh hoạt" in item for item in unit_detail(op_raw,unit_id)["closure_blockers"]))
            self.assertTrue(any("Còn Tín Hữu thuộc Chi Phái" in item for item in unit_detail(op_raw,cp)["closure_blockers"]))
            self.assertTrue(any("Còn quyền theo đơn vị hoặc quỹ" in item for item in unit_detail(op_raw,empty_hn)["closure_blockers"]))
            age_review=department_detail(op_raw,age_bn.pk)
            self.assertTrue(any("Cần kiểm tra cấu hình tuổi" in item for item in age_review["closure_blockers"]))
            self.assertTrue(any("Còn quan hệ Ban viên" in item for item in age_review["closure_blockers"]))
            self.assertEqual(set(age_review["groups"][0]["closure_blockers"]),{
                "Còn quan hệ thành viên Ban con cần xử lý.","Cần xử lý cấu hình tuổi Ban con và phân bổ theo kỳ."})
            with tenant_transaction(tid):
                self.assertEqual(list(AgeRule.objects.order_by("pk").values()),age_before)
                self.assertEqual(list(BaseAttendance.objects.order_by("pk").values()),attendance_before)
                self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),group_before)
                self.assertIsNone(AccessGrant.objects.get(pk=future.pk).revoked_at)
                self.assertTrue(OrganizationUnit.objects.get(pk=age_bn.pk).active)
            # TC-BN-10a: rename a populated BN, keeping membership, subgroup and financial sources.
            with tenant_transaction(tid):
                Fund.objects.create(tenant_id=tid,unit=age_bn,kind="unit",name=age_bn.name,start_date=today,opening_amount=50)
                members_before=list(BnMembership.objects.order_by("pk").values())
                funds_before=list(Fund.objects.order_by("pk").values())
            self.assertEqual(update_unit(op_raw,age_bn.pk,{"name":"Renamed age closure fixture"}),age_bn.pk)
            with tenant_transaction(tid):
                self.assertEqual(OrganizationUnit.objects.get(pk=age_bn.pk).name,"Renamed age closure fixture")
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),members_before)
                self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),group_before)
                self.assertEqual(list(AgeRule.objects.order_by("pk").values()),age_before)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),funds_before)
            # Closure is an independent church grant, never inherited from update.
            from .organization import preview_disable_subgroup,confirm_disable_subgroup
            from django.urls import reverse
            closure={"effective_on":day,"reason":"Fixture closure"}
            with self.assertRaises(PermissionDenied):
                preview_disable_subgroup(op_raw,bn,subgroup,closure)
            close_group=create_business_group(raw,"Closure fixture","church",[("org.disable","")])
            close_grant=create_grant(raw,member.pk,close_group)
            from .organization import preview_disable_unit
            with tenant_transaction(tid):
                cp_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=cp,kind="treasurer",
                    name="Thủ quỹ",normalized_name="thủ quỹ",actor=operator)
                cp_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=cp,role=cp_role,
                    kind="treasurer",person_id=pid,valid_from=today,actor=operator)
            blocked_cp=preview_disable_unit(op_raw,cp,closure)
            self.assertIsNone(blocked_cp["token"])
            self.assertTrue(any("Còn Tín Hữu thuộc Chi Phái" in b for b in blocked_cp["blockers"]))
            self.assertTrue(any("Còn chức vụ" in b for b in blocked_cp["blockers"]))
            blocked_age=preview_disable_unit(op_raw,age_bn.pk,closure)
            self.assertIsNone(blocked_age["token"])
            self.assertTrue(any("Cần kiểm tra cấu hình tuổi" in b for b in blocked_age["blockers"]))
            self.assertTrue(any("Còn quan hệ Ban viên" in b for b in blocked_age["blockers"]))
            with tenant_transaction(tid):
                self.assertTrue(OrganizationUnit.objects.get(pk=cp).active)
                self.assertTrue(OrganizationUnit.objects.get(pk=age_bn.pk).active)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=cp_office.pk).valid_to)
            blocked=preview_disable_subgroup(op_raw,age_bn.pk,age_child.pk,closure)
            self.assertIsNone(blocked["token"])
            self.assertTrue(blocked["blockers"])
            with self.assertRaises(PermissionDenied):
                preview_disable_subgroup(op_raw,bn,age_child.pk,closure)
            self.assertIsNone(preview_disable_subgroup(op_raw,bn,subgroup,closure)["token"])
            empty_child=create_subgroup(op_raw,bn,{"name":"Empty subgroup closure fixture","mode":"manual"})
            close_url=reverse("subgroup_disable",args=[bn,empty_child])
            self.assertContains(client.get(close_url,secure=True),"Ngừng hoạt động")
            review=client.post(close_url,closure,secure=True)
            self.assertEqual(review.status_code,200)
            signed=review.context["preview"]["token"]
            self.assertTrue(signed)
            with tenant_transaction(tid):
                self.assertTrue(Subgroup.objects.get(pk=empty_child).active)
                unchanged_fund=list(Fund.objects.filter(unit_id=bn).values())
            self.assertEqual(client.post(close_url,dict(closure,reason="Changed fixture",preview=signed),secure=True).status_code,400)
            self.assertEqual(client.post(close_url,dict(closure,preview=signed),secure=True).status_code,302)
            with tenant_transaction(tid):
                self.assertFalse(Subgroup.objects.get(pk=empty_child).active)
                self.assertEqual(list(Fund.objects.filter(unit_id=bn).values()),unchanged_fund)
                self.assertTrue(AuditEvent.objects.filter(action="org.disable",object_kind="subgroup",object_id=str(empty_child)).exists())
            self.assertEqual(client.get(close_url,secure=True).status_code,403)
            self.assertNotIn(empty_child,[g["id"] for g in department_detail(op_raw,bn)["groups"]])
            # Closed BN is visible to church org.view but history needs
            # all three church-scoped tuples; mutations remain denied.
            with tenant_transaction(tid):
                closed_bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",
                    name="Closed history fixture",active=False)
            closed_url=reverse("department_detail",args=[closed_bn.pk])
            history_url=reverse("department_history_list",args=[closed_bn.pk])
            self.assertContains(client.get(closed_url,secure=True),"Đã ngừng hoạt động")
            self.assertEqual(client.get(history_url,secure=True).status_code,403)
            self.assertEqual(client.get(reverse("department_members",args=[closed_bn.pk]),secure=True).status_code,403)
            hist_gid=create_business_group(raw,"Closed history fixture","church",[
                ("org.view",""),("person.view","identity"),("audit.view","history")])
            hist_grant=create_grant(raw,member.pk,hist_gid)
            self.assertContains(client.get(closed_url,secure=True),"Lịch sử thành viên")
            self.assertContains(client.get(history_url,secure=True),"Chưa có lịch sử.")
            with tenant_transaction(tid):
                closed_cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Closed CP fixture",active=False)
                closed_hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Closed HN fixture",active=False)
                closed_dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="Closed DN fixture",active=False)
            cp_history_url=reverse("cp_history_list",args=[closed_cp.pk])
            self.assertContains(client.get(cp_history_url,secure=True),"Closed CP fixture")
            self.assertContains(client.get(reverse("organization_unit_detail",args=[closed_cp.pk]),secure=True),"Lịch sử thành viên Chi Phái")
            for base in (closed_hn,closed_dn):
                history_list_url=reverse("base_closed_history_list",args=[base.pk])
                self.assertEqual(client.get(history_list_url,secure=True).status_code,403)
                self.assertEqual(client.get(reverse("base_members",args=[base.pk]),secure=True).status_code,403)
            state_gid=create_business_group(raw,"Closed base state fixture","church",[("person.view","state")])
            state_grant=create_grant(raw,member.pk,state_gid)
            for base in (closed_hn,closed_dn):
                history_list_url=reverse("base_closed_history_list",args=[base.pk])
                self.assertContains(client.get(history_list_url,secure=True),"Chưa có lịch sử.")
                self.assertContains(client.get(reverse("organization_unit_detail",args=[base.pk]),secure=True),"Lịch sử người sinh hoạt")
                self.assertEqual(client.get(reverse("base_history",args=[base.pk,pid]),secure=True).status_code,403)
            # Nonempty historical intervals: use a separate synthetic person and
            # close the units only after their historical relationships have ended.
            from .models import PersonCapacity
            with tenant_transaction(tid):
                started=today-timedelta(days=2)
                ended=today-timedelta(days=1)
                historical=Person.objects.create(tenant_id=tid,member_code="CLOSED-HIST-01",
                    full_name="Current identity fixture",normalized_name="current identity fixture",
                    gender="female",address="Private current contact fixture")
                common=dict(tenant_id=tid,person=historical,valid_from=started,actor=operator)
                PersonCapacity.objects.create(**common,kind="official")
                MemberState.objects.create(**common,state="active")
                interval=dict(**common,valid_to=ended,to_sequence=2)
                history_cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Populated CP fixture")
                history_bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",
                    name="Populated BN fixture")
                CpMembership.objects.create(**interval,branch=history_cp)
                BnMembership.objects.create(**interval,department=history_bn,kind="primary")
                history_bases=[]
                for kind in ("hn","dn"):
                    base=OrganizationUnit.objects.create(tenant_id=tid,kind=kind,name="Populated "+kind+" fixture")
                    BaseAttendance.objects.create(**interval,unit=base,end_name="Recorded identity fixture",
                        end_code="CLOSED-HIST-01",end_capacity="official",end_note="Private historical note fixture")
                    history_bases.append(base.pk)
                OrganizationUnit.objects.filter(pk__in=[history_cp.pk,history_bn.pk,*history_bases]).update(active=False)
            for route,unit_id in (("cp_history_list",history_cp.pk),("department_history_list",history_bn.pk)):
                response=client.get(reverse(route,args=[unit_id]),secure=True)
                self.assertContains(response,"CLOSED-HIST-01")
                self.assertNotContains(response,"Current identity fixture")
                self.assertNotContains(response,"Private current contact fixture")
            for base_id in history_bases:
                response=client.get(reverse("base_closed_history_list",args=[base_id]),secure=True)
                self.assertContains(response,"Recorded identity fixture")
                self.assertContains(response,"CLOSED-HIST-01")
                self.assertNotContains(response,"Current identity fixture")
                self.assertNotContains(response,"Private current contact fixture")
                self.assertNotContains(response,"Private historical note fixture")
                detail=client.get(reverse("base_history",args=[base_id,historical.pk]),secure=True)
                self.assertEqual(detail.status_code,200)
                self.assertNotContains(detail,"Private historical note fixture")
                self.assertNotContains(detail,"Private current contact fixture")
                self.assertEqual(client.get(reverse("base_members",args=[base_id]),secure=True).status_code,403)
            revoke_grant(raw,state_grant,"Closed base state fixture complete")
            revoke_grant(raw,hist_grant,"Closed history fixture complete")
            self.assertEqual(client.get(cp_history_url,secure=True).status_code,403)
            self.assertEqual(client.get(reverse("base_closed_history_list",args=[closed_hn.pk]),secure=True).status_code,403)
            self.assertEqual(client.get(history_url,secure=True).status_code,403)
            # Only unused CP/BN can be deleted; no cascade through dependencies.
            from .organization import preview_delete_unused_unit
            deletion={"reason":"Created by mistake fixture"}
            fresh_cp=create_unit(op_raw,"cp",{"name":"Unused CP fixture"})
            fresh_bn=create_department(op_raw,{"name":"Unused BN fixture","mode":"manual"})
            with self.assertRaises(PermissionDenied):
                preview_delete_unused_unit(op_raw,fresh_cp,deletion)
            delete_gid=create_business_group(raw,"Unused unit delete fixture","church",[("org.delete","")])
            delete_grant=create_grant(raw,member.pk,delete_gid)
            for unit_id in (hn,dn):
                with self.assertRaises(PermissionDenied):
                    preview_delete_unused_unit(op_raw,unit_id,deletion)
            for unit_id in (cp,bn):
                result=preview_delete_unused_unit(op_raw,unit_id,deletion)
                self.assertIsNone(result["token"])
                self.assertTrue(result["blockers"])
            for unit_id in (fresh_cp,fresh_bn):
                delete_url=reverse("organization_delete_unused",args=[unit_id])
                review=client.post(delete_url,deletion,secure=True)
                self.assertEqual(review.status_code,200)
                signed=review.context["preview"]["token"]
                self.assertTrue(signed,review.context["preview"]["blockers"])
                with tenant_transaction(tid):
                    fund_id=Fund.objects.get(unit_id=unit_id).pk
                    self.assertTrue(OrganizationUnit.objects.filter(pk=unit_id).exists())
                self.assertEqual(client.post(delete_url,dict(reason="Different fixture",preview=signed),secure=True).status_code,400)
                self.assertEqual(client.post(delete_url,dict(deletion,preview=signed),secure=True).status_code,302)
                with tenant_transaction(tid):
                    self.assertFalse(OrganizationUnit.objects.filter(pk=unit_id).exists())
                    self.assertFalse(Fund.objects.filter(pk=fund_id).exists())
                    self.assertTrue(AuditEvent.objects.filter(action="org.delete",object_id=str(unit_id)).exists())
                self.assertEqual(client.get(delete_url,secure=True).status_code,403)
            # A financial dependency added after preview must block confirmation.
            from finance.models import FinCategory
            funded_cp=create_unit(op_raw,"cp",{"name":"Category dependency fixture"})
            delete_url=reverse("organization_delete_unused",args=[funded_cp])
            review=client.post(delete_url,deletion,secure=True)
            signed=review.context["preview"]["token"]
            self.assertTrue(signed)
            with tenant_transaction(tid):
                funded=Fund.objects.get(unit_id=funded_cp)
                category=FinCategory.objects.create(tenant_id=tid,fund=funded,kind="income",name="Fixture category")
            self.assertEqual(client.post(delete_url,dict(deletion,preview=signed),secure=True).status_code,400)
            with tenant_transaction(tid):
                self.assertTrue(OrganizationUnit.objects.filter(pk=funded_cp).exists())
                self.assertTrue(Fund.objects.filter(pk=funded.pk).exists())
                self.assertTrue(FinCategory.objects.filter(pk=category.pk).exists())
            self.assertIsNone(preview_delete_unused_unit(op_raw,funded_cp,deletion)["token"])
            with self.assertRaises(PermissionDenied):
                preview_delete_unused_unit(op_raw,foreign.pk,deletion)
            revoke_grant(raw,delete_grant,"Unused unit delete fixture complete")
            revoke_grant(raw,close_grant,"Closure fixture complete")
            revoke_grant(raw,extra_grant,"Organization person fixture complete")
            # Replace the church-scoped source with an exact CP-only grant.
            from .grants import revoke_grant
            unit_group = create_business_group(raw, "CP-only fixture", "unit", [("org.view", ""), ("org.update", "")])
            unit_grant = create_grant(raw, member.pk, unit_group, scope=Scope("unit", cp))
            self.assertTrue(any("Còn quyền theo đơn vị hoặc quỹ" in item for item in unit_detail(op_raw,cp)["closure_blockers"]))
            with tenant_transaction(tid):
                church_grant = AccessGrant.objects.get(member=member, group_id=gid).pk
            revoke_grant(raw, church_grant, "Fixture scoped navigation")
            response = client.get("/units/", secure=True)
            self.assertContains(response, "Occupied CP renamed fixture")
            self.assertNotContains(response, "Hội nhánh fixture")
            self.assertEqual(response.context["page"].paginator.count, 1)
            self.assertFalse(response.context["can_create"])
            self.assertContains(response, 'aria-label="Menu quản lý"')
            filtered = client.get("/units/", {"kind": "cp"}, secure=True)
            self.assertContains(filtered, "Occupied CP renamed fixture")
            self.assertEqual(filtered.context["page"].paginator.count, 1)
            other_kind = client.get("/units/", {"kind": "bases"}, secure=True)
            self.assertEqual(other_kind.context["page"].paginator.count, 0)
            self.assertNotContains(other_kind, "Hội nhánh fixture")
            self.assertContains(client.get("/", secure=True), "Cơ cấu tổ chức")
            settings=client.get("/settings/church/",secure=True)
            self.assertContains(settings,"Occupied CP renamed fixture")
            self.assertNotContains(settings,"Hội nhánh fixture")
            self.assertNotContains(settings,"Hồ sơ Hội Thánh")
            self.assertEqual(client.get("/settings/church/",{"tab":"finance"},secure=True).status_code,403)
            self.assertEqual(client.post("/settings/church/",{"name":"Unauthorized"},secure=True).status_code,403)
            self.assertEqual(client.get(f"/units/{hn}/", secure=True).status_code, 403)
            self.assertIsNone(unit_detail(op_raw,cp)["closure_blockers"])
            self.assertNotContains(client.get(f"/units/{cp}/",secure=True),"Kiểm tra điều kiện ngừng hoạt động")
            update_unit(op_raw, cp, {"name": "CP scoped edit"})
            with self.assertRaises(PermissionDenied):
                update_unit(op_raw, hn, {"name": "Out of scope"})
            revoke_grant(raw, unit_grant, "Fixture revoke")
            self.assertEqual(client.get("/units/", secure=True).status_code, 403)


    def test_department_age_versions_and_subgroups(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .models import OrganizationUnit, Subgroup, AgeRule, AgeRuleVersion, AgeCycle
        from .departments import (create_department, create_subgroup, configure_age, overview,
                                  confirm_initial, select_department, select_subgroup, save_age_cycle)
        from .scope_policy import Scope
        from django.core.exceptions import ValidationError
        from django.test import Client

        owner, operator, other_owner = [self.pending("dept-fixture-" + name) for name in ("owner", "operator", "other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Dept fixture", "Fixture").request_id, owner.pk).tenant_id
            other = activate_registration(begin_registration(other_owner.pk, "Other dept fixture", "Fixture").request_id, other_owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw, digest = new_token()
            op_raw, op_digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch, created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id = tid
                operator.account_state = User.State.ACTIVE
                operator.is_active = True
                operator.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=operator, active=True)
            AuthSession.objects.create(account=operator, digest=op_digest, epoch=operator.session_epoch, created_at=now, last_seen=now)
            gid = create_business_group(raw, "Department editor fixture", "church",
                [("org.view", ""), ("org.create", ""), ("org.update", ""), ("age.configure", "")])
            grant = create_grant(raw, member.pk, gid)
            with self.assertRaises(PermissionDenied):
                create_department(raw, {"name": "No implicit rights", "mode": "manual"})
            with self.assertRaises(ValidationError):
                create_department(op_raw, {"name": "Invalid", "mode": "age", "min_age": 10, "max_age": 5})
            # TC-BN-04a: only approved fields, no automatic template units.
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.exists())
            for invalid in ({"name":"Invalid extra","mode":"manual","template":"preset"},
                            {"name":"Invalid manual age","mode":"manual","min_age":0},
                            {"name":"Invalid missing minimum","mode":"age"}):
                with self.assertRaises(ValidationError):
                    create_department(op_raw,invalid)
            a = create_department(op_raw, {"name": "Fixture A", "mode": "age", "min_age": 0, "max_age": 11})
            b = create_department(op_raw, {"name": "Fixture B", "mode": "age", "min_age": 13})
            manual = create_department(op_raw, {"name": "Fixture manual", "mode": "manual"})
            self.assertFalse(overview(op_raw)["valid"])
            with self.assertRaises(ValidationError):
                confirm_initial(op_raw, overview(op_raw)["snapshot"])
            # TC-TH-04e/06b: real intake with incomplete/overlapping draft
            # configuration must retain the person and flag missing allocation.
            from .people import preview_intake,confirm_intake,person_detail,list_people
            from .models import Person,BnMembership,PersonVersion
            from datetime import date,timedelta
            from unittest.mock import patch
            person_right=create_business_group(raw,"Age exception person fixture","church",[
                ("person.create",""),("person.view","identity"),("person.view","state"),("person.search","identity")])
            person_grant=create_grant(raw,member.pk,person_right)
            today=timezone.localdate()
            def intake_age(name,birth):
                data={"full_name":name,"gender":"female","address":"Age fixture "+name,
                      "birth_date":birth,"state":"active","effective_on":today.isoformat()}
                return confirm_intake(op_raw,data,preview_intake(op_raw,data)["token"])
            gap=intake_age("Gap age fixture","2000-01-01")
            configure_age(op_raw, b, {"min_age": 11})
            self.assertFalse(overview(op_raw)["valid"])
            overlap=intake_age("Overlap age fixture","2000-01-01")
            missing=intake_age("Missing age fixture","")
            with tenant_transaction(tid):
                for pid,reason in ((gap,"missing_configuration"),(overlap,"missing_configuration"),(missing,"missing_birth")):
                    self.assertFalse(BnMembership.objects.filter(person_id=pid).exists())
                    self.assertEqual(PersonVersion.objects.get(person_id=pid).after["allocation_warning"],reason)
            for pid in (gap,overlap,missing):
                self.assertTrue(person_detail(op_raw,pid)["warning"])
            from .departments import save_primary_age_table, version_snapshot
            table=overview(op_raw)
            self.assertEqual([row["id"] for row in table["primary_rows"]],[a,b])
            params={"table_proof":table["table_proof"],f"min_{a}":"0",f"max_{a}":"11",
                f"min_{b}":"11",f"max_{b}":""}
            with tenant_transaction(tid):
                before=version_snapshot(tid,AgeRuleVersion.objects.get(state="draft"))
            with self.assertRaises(ValidationError):
                save_primary_age_table(op_raw,params)
            with tenant_transaction(tid):
                self.assertEqual(version_snapshot(tid,AgeRuleVersion.objects.get(state="draft")),before)
            params[f"min_{b}"]="12"
            with self.assertRaises(PermissionDenied):
                save_primary_age_table(raw,params)
            save_primary_age_table(op_raw,params)
            with self.assertRaises(ValidationError):
                save_primary_age_table(op_raw,params)
            self.assertTrue(overview(op_raw)["valid"])
            self.assertIsNone(overview(op_raw)["current"] or None)
            with tenant_transaction(tid):
                self.assertFalse(BnMembership.objects.exists())
            first_group = create_subgroup(op_raw, a, {"name": "Fixture group A", "mode": "age", "min_age": 0, "max_age": 5})
            second_group = create_subgroup(op_raw, a, {"name": "Fixture group B", "mode": "age", "min_age": 5, "max_age": 8})
            client = Client()
            client.cookies["echurch_auth"] = op_raw
            self.assertContains(client.get(f"/units/departments/{a}/", secure=True), "Fixture group A")
            age_page=client.get("/settings/age/",secure=True)
            self.assertContains(age_page,"Kiểm tra và lưu cấu hình dự kiến")
            self.assertContains(age_page,f'name="min_{a}"')
            self.assertNotContains(age_page,f'name="min_{manual}"')
            stale=client.post("/settings/age/",dict(params,operation="primary_table"),secure=True)
            self.assertContains(stale,"Cấu hình đã thay đổi")
            self.assertEqual(stale.context["data"]["table_proof"],params["table_proof"])
            self.assertContains(stale,'value="12"')

            preview = overview(op_raw)
            self.assertTrue(preview["valid"])
            with tenant_transaction(tid):
                self.assertIsNone(select_department(tid, 4))
            confirm_initial(op_raw, preview["snapshot"])
            with tenant_transaction(tid):
                self.assertEqual(select_department(tid, 0), a)
                self.assertEqual(select_department(tid, 11), a)
                self.assertEqual(select_department(tid, 12), b)
                self.assertEqual(select_department(tid, 120), b)
                self.assertIsNone(select_department(tid, None))
                self.assertEqual(select_subgroup(tid, a, 4), first_group)
                self.assertIsNone(select_subgroup(tid, a, 5))
                self.assertIsNone(select_subgroup(tid, a, 10))
                self.assertEqual(Fund.objects.count(), 5)
                self.assertEqual(OrganizationUnit.objects.count(), 3)
                self.assertEqual(Subgroup.objects.count(), 2)
            # TC-BN-05g: a real intake at an overlapping subgroup age
            # retains the primary BN but does not guess a subgroup.
            ambiguous=intake_age("Overlapping subgroup fixture",today.replace(year=today.year-5).isoformat())
            from .models import SubgroupMembership
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=ambiguous,valid_to__isnull=True).department_id,a)
                self.assertFalse(SubgroupMembership.objects.filter(person_id=ambiguous).exists())
                self.assertEqual(Fund.objects.count(),5)
                self.assertEqual(OrganizationUnit.objects.count(),3)
            # TC-TH-06d / TC-BN-04f: on the day of a boundary birthday,
            # reading the roster or profile must not move the member.
            tomorrow=today+timedelta(days=1)
            try:
                birth=tomorrow.replace(year=tomorrow.year-12)
            except ValueError:
                birth=date(tomorrow.year-12,2,28)
            birthday=intake_age("Birthday boundary fixture",birth.isoformat())
            from .people import age_at
            self.assertEqual(age_at(birth,today),11)
            self.assertEqual(age_at(birth,tomorrow),12)
            with tenant_transaction(tid):
                before_members=list(BnMembership.objects.order_by("pk").values())
                before_history=list(PersonVersion.objects.order_by("pk").values())
                self.assertEqual(BnMembership.objects.get(person_id=birthday,valid_to__isnull=True).department_id,a)
            with patch("django.utils.timezone.localdate",return_value=tomorrow):
                self.assertFalse(person_detail(op_raw,birthday)["warning"])
                self.assertEqual(list_people(op_raw,"Birthday boundary fixture","active",1,age_min="12",age_max="12",department=str(a))["page"].paginator.count,1)
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before_members)
                self.assertEqual(list(PersonVersion.objects.order_by("pk").values()),before_history)
            # Retirement only edits a draft and must not break coverage or
            # change current allocation before the normal cycle.
            from .departments import preview_retire_age_rule,confirm_retire_age_rule,coverage
            from django.urls import reverse
            retire_data={"reason":"Retirement fixture"}
            with self.assertRaises(PermissionDenied):
                preview_retire_age_rule(op_raw,b,None,retire_data)
            retire_gid=create_business_group(raw,"Age retirement fixture","church",[("org.disable","")])
            retire_grant=create_grant(raw,member.pk,retire_gid)
            with tenant_transaction(tid):
                current=AgeRuleVersion.objects.get(state="current")
                current_before=list(AgeRule.objects.filter(version=current).order_by("pk").values())
                self.assertFalse(AgeRuleVersion.objects.filter(state="draft").exists())
            retire_url=reverse("department_age_retire",args=[b])
            review=client.post(retire_url,retire_data,secure=True)
            self.assertEqual(review.status_code,200)
            proof=review.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(AgeRuleVersion.objects.filter(state="draft").exists())
            self.assertEqual(client.post(retire_url,dict(reason="Changed fixture",preview=proof),secure=True).status_code,400)
            self.assertEqual(client.post(retire_url,dict(retire_data,preview=proof),secure=True).status_code,302)
            self.assertFalse(overview(op_raw)["valid"])
            configure_age(op_raw,a,{"min_age":0})
            self.assertTrue(overview(op_raw)["valid"])
            with tenant_transaction(tid):
                draft=AgeRuleVersion.objects.get(state="draft")
                self.assertEqual(draft.retiring_department_ids,[b])
                self.assertFalse(AgeRule.objects.filter(version=draft,department_id=b).exists())
                self.assertEqual(list(AgeRule.objects.filter(version=current).order_by("pk").values()),current_before)
                self.assertEqual(select_department(tid,12),b)
                self.assertEqual(select_subgroup(tid,a,4),first_group)
            token=preview_retire_age_rule(op_raw,a,first_group,retire_data)["token"]
            confirm_retire_age_rule(op_raw,a,first_group,retire_data,token)
            with tenant_transaction(tid):
                self.assertFalse(AgeRule.objects.filter(version=draft,subgroup_id=first_group).exists())
                self.assertEqual(select_subgroup(tid,a,4),first_group)
            # Restore the proposed rules for the existing cycle fixture.
            configure_age(op_raw,a,{"min_age":0,"max_age":5},first_group)
            revoke_grant(raw,retire_grant,"Age retirement fixture complete")
            configure_age(op_raw, a, {"min_age": 0, "max_age": 12})
            configure_age(op_raw, b, {"min_age": 13})
            with tenant_transaction(tid):
                draft.refresh_from_db()
                self.assertEqual(draft.retiring_department_ids,[])
                self.assertTrue(coverage(tid,draft))
            # Deleting a newly created overlapping draft band must preserve
            # the valid receiving bands and immutable current rules.
            from .organization import preview_delete_unused_unit,confirm_delete_unused_unit
            delete_gid=create_business_group(raw,"Age delete fixture","church",[("org.delete","")])
            delete_grant=create_grant(raw,member.pk,delete_gid)
            deletion={"reason":"Age band created by mistake"}
            self.assertIsNone(preview_delete_unused_unit(op_raw,b,deletion)["token"])
            redundant=create_department(op_raw,{"name":"Redundant draft fixture","mode":"age","min_age":5,"max_age":6})
            self.assertFalse(overview(op_raw)["valid"])
            # Removing the redundant draft band restores full coverage.
            preview=preview_delete_unused_unit(op_raw,redundant,deletion)
            self.assertTrue(preview["token"],preview["blockers"])
            confirm_delete_unused_unit(op_raw,redundant,deletion,preview["token"])
            self.assertTrue(overview(op_raw)["valid"])
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.filter(pk=redundant).exists())
                self.assertFalse(AgeRule.objects.filter(department_id=redundant).exists())
                self.assertEqual(list(AgeRule.objects.filter(version=current).order_by("pk").values()),current_before)
            # A draft-only band filling a required gap is not deletable.
            configure_age(op_raw,b,{"min_age":14})
            required=create_department(op_raw,{"name":"Required draft fixture","mode":"age","min_age":13,"max_age":13})
            self.assertTrue(overview(op_raw)["valid"])
            self.assertIsNone(preview_delete_unused_unit(op_raw,required,deletion)["token"])
            configure_age(op_raw,b,{"min_age":13})
            preview=preview_delete_unused_unit(op_raw,required,deletion)
            self.assertTrue(preview["token"],preview["blockers"])
            confirm_delete_unused_unit(op_raw,required,deletion,preview["token"])
            self.assertTrue(overview(op_raw)["valid"])
            revoke_grant(raw,delete_grant,"Age delete fixture complete")
            revoke_grant(raw,person_grant,"Age fixture restrict preview")
            future = overview(op_raw)
            self.assertTrue(future["valid"])
            self.assertFalse(future["initial"])
            self.assertFalse(future["can_preview"])
            self.assertEqual(client.get("/settings/age/?cutoff="+timezone.localdate().isoformat(),secure=True).status_code,403)
            with self.assertRaises(ValidationError):
                confirm_initial(op_raw, future["snapshot"])
            with tenant_transaction(tid):
                self.assertEqual(select_department(tid, 12), b)
                self.assertEqual(AgeRuleVersion.objects.count(), 2)
            # A new intake on the old current version still goes to B.
            person_grant=create_grant(raw,member.pk,person_right)
            after_draft=intake_age("Draft version fixture",today.replace(year=today.year-12).isoformat())
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=after_draft,valid_to__isnull=True).department_id,b)
                self.assertEqual(BnMembership.objects.get(person_id=birthday,valid_to__isnull=True).department_id,a)
                self.assertFalse(BnMembership.objects.filter(person_id__in=(gap,overlap,missing)).exists())
            # Exercise real transitions for both primary and supplementary groups.
            source_group=create_subgroup(op_raw,b,{"name":"Old manual age fixture","mode":"manual"})
            target_group=create_subgroup(op_raw,a,{"name":"Twelve age fixture","mode":"age","min_age":12,"max_age":12})
            manual_group=create_subgroup(op_raw,a,{"name":"Stay manual fixture","mode":"manual"})
            women=create_department(op_raw,{"name":"Women age fixture","mode":"women"})
            women_old=create_subgroup(op_raw,women,{"name":"Women younger fixture","mode":"age","min_age":0,"max_age":11})
            women_new=create_subgroup(op_raw,women,{"name":"Women older fixture","mode":"age","min_age":12})
            women_manual=create_subgroup(op_raw,women,{"name":"Women manual fixture","mode":"manual"})
            stays=intake_age("Manual retention fixture",today.replace(year=today.year-10).isoformat())
            no_birth=intake_age("No birth cycle fixture","")
            with tenant_transaction(tid):
                for pid,primary_group,primary_unit,supp_group in (
                    (after_draft,source_group,b,women_old),(stays,manual_group,a,women_manual)):
                    common={"tenant_id":tid,"person_id":pid,"valid_from":today,"actor_id":operator.pk}
                    BnMembership.objects.create(**common,department_id=women,kind="supplement")
                    SubgroupMembership.objects.create(**common,department_id=primary_unit,subgroup_id=primary_group)
                    SubgroupMembership.objects.create(**common,department_id=women,subgroup_id=supp_group)
                supplement_before=list(BnMembership.objects.filter(kind="supplement").order_by("pk").values())
                manual_before=list(SubgroupMembership.objects.filter(person_id=stays).order_by("pk").values())
                before_members=list(BnMembership.objects.order_by("pk").values())
                before_versions=list(AgeRuleVersion.objects.order_by("pk").values())
                before_history=list(PersonVersion.objects.order_by("pk").values())
            from .models import UnitOfficeRole,UnitOfficeAssignment
            with tenant_transaction(tid):
                role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=b,kind="head",
                    name="Trưởng Ban",normalized_name="truong ban",actor=operator)
                UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=b,role=role,kind="head",
                    person_id=after_draft,valid_from=today,actor=operator)
            cutoff=today+timedelta(days=7)
            schedule={"notice_date":today.isoformat(),"cutoff_date":cutoff.isoformat(),"recurring":True}
            with self.assertRaises(PermissionDenied):
                save_age_cycle(raw,schedule)
            with self.assertRaises(ValidationError):
                save_age_cycle(op_raw,{**schedule,"notice_date":(cutoff+timedelta(days=1)).isoformat()})
            self.assertEqual(client.post("/settings/age/",{"operation":"schedule",**schedule},secure=True).status_code,302)
            self.assertContains(client.get("/settings/age/",secure=True),"Lịch Tiễn–Đón chung Hội Thánh")
            from .departments import department_detail
            cycle_view=overview(op_raw)
            self.assertEqual(cycle_view["notice"]["cutoff"],cutoff)
            self.assertContains(client.get("/settings/age/",secure=True),"Dự kiến Tiễn–Đón theo lịch")
            self.assertTrue(any(row["name"]=="Missing age fixture" for row in cycle_view["notice"]["impact"]["page"].object_list))
            self.assertTrue(any(row["name"]=="Draft version fixture" and row["office_warning"] for row in cycle_view["notice"]["impact"]["page"].object_list))
            scoped_notice=department_detail(op_raw,a)["notice"]
            self.assertFalse(any(row["name"]=="Missing age fixture" for row in scoped_notice["impact"]["page"].object_list))
            self.assertNotIn("people",scoped_notice["impact"]["counts"])
            with patch("django.utils.timezone.localdate",return_value=today-timedelta(days=1)):
                self.assertIsNone(overview(op_raw)["notice"])
            with patch("django.utils.timezone.localdate",return_value=cutoff+timedelta(days=1)):
                self.assertIsNone(overview(op_raw)["notice"])
            cycle=cycle_view["cycle"]
            self.assertEqual(cycle["cutoff_date"],cutoff.isoformat())
            self.assertTrue(cycle["recurring"])
            from .age_cycles import refresh_candidates, begin_cycle
            with tenant_transaction(tid):
                refresh_candidates(tid,cycle["id"])
                self.assertTrue(AgeCycle.objects.get(pk=cycle["id"]).preview_digest)
                with self.assertRaises(ValidationError):
                    begin_cycle(tid,cycle["id"])
            later=cutoff+timedelta(days=1)
            self.assertEqual(save_age_cycle(op_raw,{**schedule,"cutoff_date":later.isoformat()}),cycle["id"])
            with tenant_transaction(tid):
                self.assertEqual(AgeCycle.objects.get(pk=cycle["id"]).preview_digest,"")
                with patch("django.utils.timezone.localdate",return_value=later+timedelta(days=1)):
                    with self.assertRaises(ValidationError):
                        begin_cycle(tid,cycle["id"])
            with patch("django.utils.timezone.localdate",return_value=later+timedelta(days=1)):
                with self.assertRaises(ValidationError):
                    save_age_cycle(op_raw,{"notice_date":later.isoformat(),"cutoff_date":(later+timedelta(days=7)).isoformat()})
                with self.assertRaises(ValidationError):
                    configure_age(op_raw,a,{"min_age":0,"max_age":20})
            with tenant_transaction(tid):
                self.assertEqual(AgeCycle.objects.count(),1)
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before_members)
                self.assertEqual(list(AgeRuleVersion.objects.order_by("pk").values()),before_versions)
                self.assertEqual(list(PersonVersion.objects.order_by("pk").values()),before_history)
                self.assertIsNone(AgeCycle.objects.get().rule_version_id)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                AgeCycle.objects.create(tenant_id=tid,notice_date=today,cutoff_date=cutoff,actor=operator)
            with tenant_transaction(other):
                self.assertFalse(AgeCycle.objects.exists())
            revoke_grant(raw,person_grant,"Age exception fixture complete")
            with tenant_transaction(other):
                foreign = OrganizationUnit.objects.create(tenant_id=other, kind="bn", name="Foreign", department_mode="manual")
                self.assertEqual(AgeRule.objects.count(), 0)
            with self.assertRaises(PermissionDenied):
                create_subgroup(op_raw, foreign.pk, {"name": "Denied", "mode": "manual"})
            with self.assertRaises(DatabaseError), tenant_transaction(tid):
                Subgroup.objects.create(tenant_id=tid, department=foreign, name="Invalid FK", mode="manual")
            with self.assertRaises(DatabaseError), tenant_transaction(tid):
                current = AgeRuleVersion.objects.get(state="current")
                AgeRule.objects.create(tenant_id=tid, version=current, department_id=b,
                    subgroup_id=first_group, min_age=0, max_age=5)
            revoke_grant(raw, grant, "Fixture limit")
            with self.assertRaises(PermissionDenied):
                save_age_cycle(op_raw,schedule)
            unit_gid = create_business_group(raw, "Unit editor fixture", "unit", [("org.view", ""), ("org.update", "")])
            create_grant(raw, member.pk, unit_gid, scope=Scope("unit", a))
            from .organization import update_unit
            with tenant_transaction(tid):
                fund_ids = set(Fund.objects.values_list("pk", flat=True))
                original_funds=list(Fund.objects.order_by("pk").values())
                original_units=list(OrganizationUnit.objects.order_by("pk").values_list("pk","kind"))
            with tenant_transaction(other):
                foreign_funds=list(Fund.objects.order_by("pk").values())
                foreign_units=list(OrganizationUnit.objects.order_by("pk").values())
            from .models import BnMembership,SubgroupMembership
            with tenant_transaction(tid):
                before_rename=[list(model.objects.order_by("pk").values()) for model in
                    (BnMembership,SubgroupMembership,AgeRule,Subgroup,Fund)]
            update_unit(op_raw, a, {"name": "Renamed department fixture"})
            with tenant_transaction(tid):
                self.assertEqual([list(model.objects.order_by("pk").values()) for model in
                    (BnMembership,SubgroupMembership,AgeRule,Subgroup,Fund)],before_rename)
            self.assertContains(client.get(f"/units/departments/{a}/", secure=True), "Renamed department fixture")
            self.assertIsNone(department_detail(op_raw,a)["notice"])
            self.assertNotContains(client.get(f"/units/departments/{a}/",secure=True),"Dự kiến Tiễn–Đón theo lịch")
            with self.assertRaises(PermissionDenied):
                update_unit(op_raw, b, {"name": "Denied rename"})
            with self.assertRaises(PermissionDenied):
                update_unit(op_raw, foreign.pk, {"name": "Denied foreign rename"})
            with self.assertRaises(ValidationError):
                update_unit(op_raw, a, {"name": "Denied extra field", "min_age": 5})
            with tenant_transaction(tid):
                self.assertEqual(set(Fund.objects.values_list("pk", flat=True)), fund_ids)
                self.assertEqual(OrganizationUnit.objects.get(pk=b).name, "Fixture B")
                self.assertEqual(OrganizationUnit.objects.get(pk=a).name, "Renamed department fixture")
            create_subgroup(op_raw, a, {"name": "Manual permitted", "mode": "manual"})
            with self.assertRaises(PermissionDenied):
                configure_age(op_raw, a, {"min_age": 0, "max_age": 10})
            with self.assertRaises(PermissionDenied):
                create_subgroup(op_raw, a, {"name": "Age denied", "mode": "age", "min_age": 0})
            from .departments import rename_subgroup
            rename_subgroup(op_raw, a, first_group, {"name": "Renamed subgroup"})
            self.assertContains(client.get(f"/units/departments/{a}/", secure=True), "Renamed subgroup")
            self.assertEqual(client.get("/settings/age/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/units/departments/{manual}/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/units/departments/{a}/", secure=True).status_code, 200)
            self.assertEqual(AgeRule.objects.count(), 0)
            notice_gid=create_business_group(raw,"Scoped notice fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state")])
            create_grant(raw,member.pk,notice_gid,scope=Scope("unit",a))
            notice=department_detail(op_raw,a)["notice"]
            self.assertTrue(any(row["name"]=="Draft version fixture" and not row["office_warning"] for row in notice["impact"]["page"].object_list))
            self.assertFalse(any(row["name"]=="Missing age fixture" for row in notice["impact"]["page"].object_list))
            self.assertNotIn("people",notice["impact"]["counts"])
            self.assertContains(client.get(f"/units/departments/{a}/",secure=True),"Dự kiến Tiễn–Đón theo lịch")
            self.assertEqual(client.get(f"/units/departments/{b}/",secure=True).status_code,403)
            # TC-BN-01c: scoped organization management may rename and
            # manage subgroups but cannot create new departments or funds.
            with self.assertRaises(PermissionDenied):
                create_department(op_raw,{"name":"Unauthorized department fixture","mode":"manual"})
            with tenant_transaction(tid):
                self.assertEqual(list(Tenant.objects.values_list("pk",flat=True)),[tid])
                self.assertEqual(list(Fund.objects.order_by("pk").values()),original_funds)
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values_list("pk","kind")),original_units)
            with tenant_transaction(other):
                self.assertEqual(list(Tenant.objects.values_list("pk",flat=True)),[other])
                self.assertEqual(list(Fund.objects.order_by("pk").values()),foreign_funds)
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values()),foreign_units)
            # Persisted projection uses the same cutoff rules as live notice.
            from .models import AgeCandidate,MemberState
            with tenant_transaction(tid):
                membership_before=list(BnMembership.objects.order_by("pk").values())
                history_before=list(PersonVersion.objects.order_by("pk").values())
                config_before=list(AgeRuleVersion.objects.order_by("pk").values())
                with patch("django.utils.timezone.localdate",return_value=today-timedelta(days=1)):
                    with self.assertRaises(ValidationError):
                        refresh_candidates(tid,cycle["id"])
                summary=refresh_candidates(tid,cycle["id"])
                candidate=AgeCandidate.objects.get(cycle_id=cycle["id"],person_id=after_draft,kind="primary")
                self.assertEqual((candidate.source_department_id,candidate.target_department_id),(b,a))
                self.assertTrue(AgeCandidate.objects.get(cycle_id=cycle["id"],person_id=missing,kind="primary").warning)
                self.assertEqual(refresh_candidates(tid,cycle["id"]),summary)
                self.assertEqual(AgeCycle.objects.get(pk=cycle["id"]).previewed_on,today)
                self.assertEqual(AgeCandidate.objects.get(cycle_id=cycle["id"],person_id=after_draft,kind="primary").pk,candidate.pk)
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),membership_before)
                self.assertEqual(list(PersonVersion.objects.order_by("pk").values()),history_before)
                self.assertEqual(list(AgeRuleVersion.objects.order_by("pk").values()),config_before)
                # Source changes remove only a stale provisional row.
                MemberState.objects.filter(person_id=missing,valid_to__isnull=True).update(state="inactive",reason="Fixture")
                refresh_candidates(tid,cycle["id"])
                self.assertFalse(AgeCandidate.objects.filter(cycle_id=cycle["id"],person_id=missing).exists())
                with patch("django.utils.timezone.localdate",return_value=later+timedelta(days=1)):
                    with self.assertRaises(ValidationError):
                        refresh_candidates(tid,cycle["id"])
                # Clear the projection in this isolated fixture before exercising
                # the existing independent ledger-only assertions below.
                AgeCandidate.objects.filter(cycle_id=cycle["id"]).delete()
            with tenant_transaction(other):
                self.assertFalse(AgeCandidate.objects.exists())
                with self.assertRaises(ValidationError):
                    refresh_candidates(other,cycle["id"])
            # Ledger-only fixture: no actual transfer is implied by this test.
            from .models import AgeCandidate,AgeMove
            from .age_cycles import record_outcome, recheck_person
            with tenant_transaction(other):
                foreign_cycle=AgeCycle.objects.create(tenant_id=other,notice_date=today,cutoff_date=later,actor=other_owner)
                self.assertFalse(AgeCandidate.objects.exists())
                self.assertFalse(AgeMove.objects.exists())
            with tenant_transaction(tid):
                active_cycle=AgeCycle.objects.get(pk=cycle["id"])
                candidate=AgeCandidate.objects.create(tenant_id=tid,cycle=active_cycle,person_id=after_draft,kind="primary",
                    source_department_id=b,target_department_id=a)
                with self.assertRaises(ValidationError):
                    record_outcome(tid,candidate.pk,"error")
            for invalid in (
                {"cycle_id":foreign_cycle.pk,"person_id":after_draft,"kind":"primary"},
                {"cycle_id":active_cycle.pk,"person_id":after_draft,"kind":"primary"},
                {"cycle_id":active_cycle.pk,"person_id":birthday,"kind":"primary","target_department_id":b,"target_subgroup_id":first_group},
                {"cycle_id":active_cycle.pk,"person_id":birthday,"kind":"supplement","source_department_id":a,"target_department_id":b},
            ):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    AgeCandidate.objects.create(tenant_id=tid,**invalid)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                AgeMove.objects.create(tenant_id=tid,candidate=candidate,result="success")
            effective=later+timedelta(days=1)
            with tenant_transaction(tid):
                old_version=AgeRuleVersion.objects.get(state="current")
                draft_version=AgeRuleVersion.objects.get(state="draft")
                before_activation=list(BnMembership.objects.order_by("pk").values())
                groups_before_activation=list(SubgroupMembership.objects.order_by("pk").values())
                with self.assertRaises(ValidationError):
                    record_outcome(tid,candidate.pk,"error")
                with patch("django.utils.timezone.localdate",return_value=effective):
                    proof=active_cycle.preview_digest
                    AgeCycle.objects.filter(pk=active_cycle.pk).update(preview_digest="invalid")
                    with self.assertRaises(ValidationError):
                        begin_cycle(tid,active_cycle.pk)
                    AgeCycle.objects.filter(pk=active_cycle.pk).update(preview_digest=proof)
                    self.assertEqual(begin_cycle(tid,active_cycle.pk),draft_version.pk)
                    self.assertEqual(begin_cycle(tid,active_cycle.pk),draft_version.pk)
                    active_cycle.refresh_from_db()
                    self.assertEqual(active_cycle.state,"running")
                    self.assertEqual(active_cycle.rule_version_id,draft_version.pk)
                    self.assertEqual(AgeRuleVersion.objects.get(pk=old_version.pk).state,"retired")
                    self.assertEqual(AgeRuleVersion.objects.get(state="current").effective_on,effective)
                    self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before_activation)
                    # Recompute from the bound rule version, not the ledger fixture.
                    check=recheck_person(tid,active_cycle.pk,after_draft)
                    self.assertEqual(check["status"],"ready")
                    primary=next(row for row in check["rows"] if row["relation_kind"]=="primary")
                    self.assertEqual((primary["source_department_id"],primary["target_department_id"]),(b,a))
                    self.assertTrue(primary["office_warning"])
                    self.assertEqual(recheck_person(tid,active_cycle.pk,missing)["status"],"exception")
                    self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before_activation)
                    failure_id=record_outcome(tid,candidate.pk,"error",reason="Fixture error")
                    wrong=PersonVersion.objects.create(tenant_id=tid,person_id=birthday,action="age.move",
                        effective_on=effective,sequence=1,actor=operator)
                    with self.assertRaises(ValidationError):
                        record_outcome(tid,candidate.pk,"success",event_id=wrong.pk)
                    self.assertEqual(recheck_person(tid,active_cycle.pk,birthday)["status"],"exception")

            # Actual worker owns its transaction; failed ledger result is retried.
            from .age_cycles import execute_person
            from .models import UnitOfficeWarning,AuditEvent
            with patch("django.utils.timezone.localdate",return_value=effective):
                with patch("tenancy.unit_offices.record_unit_warnings",side_effect=ValidationError("Fixture rollback")):
                    with self.assertRaises(ValidationError):
                        execute_person(tid,active_cycle.pk,after_draft)
                with tenant_transaction(tid):
                    self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before_activation)
                    self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),groups_before_activation)
                    self.assertEqual(AgeMove.objects.get(pk=failure_id).result,"error")
                    self.assertFalse(PersonVersion.objects.filter(person_id=after_draft,action="age.move").exists())
                result=execute_person(tid,active_cycle.pk,after_draft)
                self.assertEqual(result["primary"],failure_id)
                self.assertEqual(execute_person(tid,active_cycle.pk,after_draft),result)
                with tenant_transaction(tid):
                    event=PersonVersion.objects.get(person_id=after_draft,action="age.move")
                    self.assertEqual(event.effective_on,effective)
                    self.assertFalse(event.actor.is_active)
                    self.assertFalse(event.actor.has_usable_password())
                    self.assertEqual(event.actor.account_state,"disabled")
                    self.assertEqual(BnMembership.objects.get(person_id=after_draft,kind="primary",valid_to__isnull=True).department_id,a)
                    self.assertEqual(BnMembership.objects.get(person_id=after_draft,kind="primary",department_id=b).valid_to,effective)
                    self.assertTrue(UnitOfficeWarning.objects.filter(cause_event=event,kind="bn_move").exists())
                    self.assertTrue(UnitOfficeAssignment.objects.filter(person_id=after_draft,unit_id=b,valid_to__isnull=True).exists())
                    self.assertEqual(AuditEvent.objects.filter(action="age.move",object_id=str(after_draft)).count(),1)
                    self.assertEqual(record_outcome(tid,candidate.pk,"success",event_id=event.pk),failure_id)
                    with self.assertRaises(ValidationError):
                        record_outcome(tid,candidate.pk,"error")
                    self.assertEqual(AgeMove.objects.filter(candidate=candidate).count(),1)
                    self.assertEqual(AgeMove.objects.get(pk=failure_id).event_id,event.pk)
                    self.assertEqual(set(result),{"primary","supplement"})
                    self.assertEqual(AgeMove.objects.get(pk=result["supplement"]).event_id,event.pk)
                    self.assertEqual(SubgroupMembership.objects.get(person_id=after_draft,subgroup_id=source_group).valid_to,effective)
                    self.assertEqual(SubgroupMembership.objects.get(person_id=after_draft,subgroup_id=women_old).valid_to,effective)
                    self.assertEqual(SubgroupMembership.objects.get(person_id=after_draft,department_id=a,valid_to__isnull=True).subgroup_id,target_group)
                    self.assertEqual(SubgroupMembership.objects.get(person_id=after_draft,department_id=women,valid_to__isnull=True).subgroup_id,women_new)
                    self.assertEqual(list(BnMembership.objects.filter(kind="supplement").order_by("pk").values()),supplement_before)
                stable=execute_person(tid,active_cycle.pk,stays)
                exception=execute_person(tid,active_cycle.pk,no_birth)
                inactive=execute_person(tid,active_cycle.pk,missing)
                conflict=execute_person(tid,active_cycle.pk,birthday)
                with tenant_transaction(tid):
                    self.assertEqual(set(stable),{"primary","supplement"})
                    self.assertEqual(set(AgeMove.objects.filter(pk__in=stable.values()).values_list("result",flat=True)),{"unchanged"})
                    self.assertEqual(list(SubgroupMembership.objects.filter(person_id=stays).order_by("pk").values()),manual_before)
                    self.assertFalse(PersonVersion.objects.filter(person_id=stays,action="age.move").exists())
                    for outcome in (exception,inactive,conflict):
                        self.assertEqual(set(AgeMove.objects.filter(pk__in=outcome.values()).values_list("result",flat=True)),{"exception"})
                    self.assertFalse(BnMembership.objects.filter(person_id=no_birth).exists())
                    self.assertEqual(BnMembership.objects.get(person_id=birthday,kind="primary",valid_to__isnull=True).department_id,a)
                    self.assertEqual(list(BnMembership.objects.filter(kind="supplement").order_by("pk").values()),supplement_before)
                with self.assertRaises(ValidationError):
                    execute_person(other,active_cycle.pk,after_draft)
            # Result history requires all tuples at one live scope, not just a roster grant.
            self.assertNotContains(client.get(f"/units/departments/{a}/",secure=True),"Kết quả và lịch sử Tiễn–Đón")
            self.assertEqual(client.get(f"/units/departments/{a}/?result_cycle={active_cycle.pk}",secure=True).status_code,403)
            history_gid=create_business_group(raw,"Age result history fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),("audit.view","history")])
            history_grant=create_grant(raw,member.pk,history_gid,scope=Scope("unit",a))
            response=client.get(f"/units/departments/{a}/?result_cycle={active_cycle.pk}",secure=True)
            self.assertContains(response,"Kết quả và lịch sử Tiễn–Đón")
            panel=response.context["detail"]["results"]
            self.assertEqual(panel["id"],active_cycle.pk)
            rows=panel["page"].object_list
            self.assertTrue(any(row["name"]=="Draft version fixture" and row["result"]=="Đã chuyển" for row in rows))
            self.assertTrue(all(row["kind"]=="Ban chính" for row in rows))
            self.assertFalse(any(row["name"]=="No birth cycle fixture" for row in rows))
            self.assertTrue(any(row["effective"]==effective for row in rows))
            self.assertEqual(client.get(f"/units/departments/{a}/?result_cycle={foreign_cycle.pk}",secure=True).status_code,403)
            revoke_grant(raw,history_grant,"End age history scope fixture")
            self.assertEqual(client.get(f"/units/departments/{a}/?result_cycle={active_cycle.pk}",secure=True).status_code,403)
            # Church-wide read-only access is separate from age.configure.
            self.assertEqual(client.get("/age/history/",secure=True).status_code,403)
            self.assertNotContains(client.get("/",secure=True),"/age/history/")
            church_history_gid=create_business_group(raw,"Church age history fixture","church",[
                ("org.view",""),("person.view","identity"),("person.view","state"),("audit.view","history")])
            church_history_grant=create_grant(raw,member.pk,church_history_gid)
            with tenant_transaction(tid):
                old=AgeCycle.objects.create(tenant_id=tid,notice_date=today-timedelta(days=365),
                    cutoff_date=today-timedelta(days=364),state="completed",
                    rule_version_id=old_version.pk,actor=operator)
                historical=AgeCandidate.objects.create(tenant_id=tid,cycle=old,person_id=no_birth,kind="primary")
                AgeMove.objects.create(tenant_id=tid,candidate=historical,result="exception",reason="Historical fixture")
                waiting=Person.objects.create(tenant_id=tid,full_name="Pending age history fixture",
                    normalized_name="pending age history fixture")
                AgeCandidate.objects.create(tenant_id=tid,cycle=active_cycle,person=waiting,kind="primary")
            self.assertContains(client.get("/",secure=True),"/age/history/")
            response=client.get("/age/history/",secure=True)
            self.assertContains(response,"Tiễn–Đón Hội Thánh")
            self.assertEqual(response.context["results"]["id"],active_cycle.pk)
            self.assertContains(response,"Pending age history fixture")
            self.assertContains(response,"Chờ xử lý")
            self.assertContains(response,"Phụ Nữ bổ sung")
            self.assertEqual(client.get("/settings/age/",secure=True).status_code,403)
            self.assertEqual(client.post("/age/history/",{"operation":"schedule"},secure=True).status_code,405)
            historical_response=client.get(f"/age/history/?result_cycle={old.pk}",secure=True)
            self.assertContains(historical_response,"Historical fixture")
            self.assertContains(historical_response,"Ngoại lệ")
            self.assertNotContains(historical_response,"Pending age history fixture")
            self.assertEqual(client.get(f"/age/history/?result_cycle={foreign_cycle.pk}",secure=True).status_code,403)
            revoke_grant(raw,church_history_grant,"End church age history fixture")
            self.assertEqual(client.get("/age/history/",secure=True).status_code,403)
            self.assertNotContains(client.get("/",secure=True),"/age/history/")
            with tenant_transaction(other):
                self.assertFalse(AgeCandidate.objects.exists())
                self.assertFalse(AgeMove.objects.exists())
                with self.assertRaises(ValidationError):
                    record_outcome(other,candidate.pk,"error")
                with self.assertRaises(ValidationError):
                    recheck_person(other,active_cycle.pk,after_draft)
            self.assertEqual(AgeCandidate.objects.count(),0)
            self.assertEqual(AgeMove.objects.count(),0)


    def test_person_intake_projection_duplicates_and_initial_allocation(self):
        from datetime import date
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .departments import create_department, overview, confirm_initial
        from .people import preview_intake, confirm_intake, person_detail, list_people
        from .models import Person, PersonCapacity, MemberState, PersonVersion, NewBelieverPeriod, BnMembership

        owner, operator, outsider = [self.pending("people-fixture-" + x) for x in ("owner","operator","outsider")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"People fixture","Fixture").request_id,owner.pk).tenant_id
            other = activate_registration(begin_registration(outsider.pk,"Other people fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            raw,digest = new_token()
            op_raw,op_digest = new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            gid=create_business_group(raw,"People fixture rights","church",[
                ("org.view",""),("org.create",""),("age.configure",""),("person.create",""),
                ("person.view","identity"),("person.view","state"),("person.search","identity"),
                ("person.edit_spiritual","spiritual")])
            grant=create_grant(raw,member.pk,gid)
            department=create_department(op_raw,{"name":"All ages fixture","mode":"age","min_age":0})
            confirm_initial(op_raw,overview(op_raw)["snapshot"])
            data={"full_name":"Fixture believer","gender":"female","address":"Fixture address",
                "birth_date":"2000-01-01","phone":"0900000000","state":"active","effective_on":timezone.localdate().isoformat(),
                "new_believer":True,"belief_date":"2025-01-01"}
            with self.assertRaises(PermissionDenied):
                preview_intake(raw,data)
            with self.assertRaises(ValidationError):
                preview_intake(op_raw,{**data,"address":""})
            self.assertFalse(preview_intake(op_raw,{**data,"belief_date":""})["suspected"])
            with self.assertRaises(ValidationError):
                preview_intake(op_raw,{**data,"occupation":"Forbidden occupation fixture"})
            preview=preview_intake(op_raw,data)
            self.assertFalse(preview["suspected"])
            pk=confirm_intake(op_raw,data,preview["token"])
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,data,preview["token"])
            preview=preview_intake(op_raw,data)
            self.assertTrue(preview["suspected"])
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,data,preview["token"])
            second=confirm_intake(op_raw,data,preview["token"],True)
            self.assertNotEqual(pk,second)
            missing={**data,"full_name":"Missing birth fixture","phone":"","birth_date":"","new_believer":False}
            third=confirm_intake(op_raw,missing,preview_intake(op_raw,missing)["token"])
            with tenant_transaction(tid):
                p=Person.objects.get(pk=pk)
                self.assertTrue(p.member_code.startswith("TH-"))
                self.assertEqual(PersonCapacity.objects.filter(kind="official").count(),3)
                self.assertEqual(MemberState.objects.filter(state="active").count(),3)
                self.assertEqual(NewBelieverPeriod.objects.count(),2)
                self.assertEqual(str(p.belief_date),"2025-01-01")
                self.assertTrue(NewBelieverPeriod.objects.filter(person_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(PersonVersion.objects.get(person_id=pk).after["belief_date"],"2025-01-01")
                self.assertTrue(PersonVersion.objects.get(person_id=pk).after["new_believer"])
                self.assertEqual(BnMembership.objects.get(person_id=pk).department_id,department)
                self.assertFalse(BnMembership.objects.filter(person_id=third).exists())
                self.assertEqual(PersonVersion.objects.get(person_id=third).after["allocation_warning"],"missing_birth")
                from .models import AuditEvent
                events=list(AuditEvent.objects.filter(action="person.create").order_by("pk"))
                self.assertEqual([event.object_id for event in events],[str(pk),str(second),str(third)])
                for event in events:
                    person=Person.objects.get(pk=int(event.object_id))
                    self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.result),
                                     (tid,operator.pk,"person","success"))
                    self.assertLessEqual(now,event.created_at)
                    self.assertLessEqual(event.created_at,timezone.now())
                    self.assertEqual(event.before,{})
                    self.assertEqual(event.after,{"member_code":person.member_code,
                        "allocation_warning":PersonVersion.objects.get(person=person,sequence=1).after["allocation_warning"],
                        "different_person_confirmed":person.pk==second})
                    for secret in (raw,digest,op_raw,op_digest,preview["token"],data["phone"],data["address"]):
                        self.assertNotIn(secret,str(event.after))
                with self.assertRaises(DatabaseError),transaction.atomic():
                    PersonVersion.objects.filter(person_id=pk).update(action="changed")
                with self.assertRaises(DatabaseError),transaction.atomic():
                    PersonVersion.objects.filter(person_id=pk).delete()
            self.assertTrue(person_detail(op_raw,third)["warning"])
            self.assertNotIn("Fixture address",repr(person_detail(op_raw,pk)))
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            browser_page=client.get("/people/",secure=True)
            self.assertContains(browser_page,"Fixture believer")
            check_browser_settings(self,{"U04":browser_page},{"U04":"Fixture believer"})
            self.assertNotContains(client.get("/people/",secure=True),"0900000000")
            self.assertNotContains(client.get(f"/people/{pk}/",secure=True),"0900000000")
            self.assertContains(client.get("/people/",secure=True),"All ages fixture")
            # Church-only list scope: no CP export/search intersections are
            # needed when the initial CP identity set is empty. No global cache.
            from unittest.mock import patch
            from .people import cp_scope_ids
            with patch("tenancy.people.cp_scope_ids", wraps=cp_scope_ids) as scope_calls:
                listing=list_people(op_raw,"","active",1,department=str(department))
            self.assertEqual(listing["page"].paginator.count,2)
            # Compare the correlated current-state projection against the
            # original membership subqueries under the same RLS transaction.
            from .people import current_official_query
            from .models import Person, PersonCapacity, MemberState
            from .access import Principal
            with tenant_transaction(tid):
                p = Principal(member.account_id, tid, member.pk, False)
                for state in ("active", "inactive", "deceased"):
                    original = Person.objects.filter(tenant_id=tid,
                        pk__in=PersonCapacity.objects.filter(tenant_id=tid, kind="official",
                            valid_to__isnull=True).values("person_id")).filter(
                        pk__in=MemberState.objects.filter(tenant_id=tid, state=state,
                            valid_to__isnull=True).values("person_id"))
                    self.assertEqual(set(current_official_query(p,state).values_list("pk",flat=True)),
                                     set(original.values_list("pk",flat=True)))
            self.assertFalse(listing["partial_scope"])
            self.assertFalse(listing["can_export"])
            self.assertFalse(listing["show_contact"])
            calls=[call.args[1:] for call in scope_calls.call_args_list]
            self.assertIn(("person.view","identity"),calls)
            self.assertNotIn(("person.view","state"),calls)
            self.assertFalse(any(args[0]=="report.export" for args in calls))
            self.assertNotIn(("person.search","identity"),calls)
            self.assertEqual(list_people(op_raw,"","active",1,gender="female",age_min="0",age_max="150")["page"].paginator.count,2)
            self.assertEqual(list_people(op_raw,"","active",1,gender="male")["page"].paginator.count,0)
            mixed = client.get("/people/?state=active&state=inactive&gender=male&gender=female&age_min=0&age_max=150",secure=True)
            self.assertEqual(mixed.status_code,200)
            self.assertEqual(mixed.context["page"].paginator.count, list_people(op_raw,"","active,inactive",1,gender="male,female",age_min="0",age_max="150")["page"].paginator.count)
            self.assertEqual(client.get("/people/?new_believer=yes&new_believer=no",secure=True).status_code,403)
            self.assertEqual(client.get("/people/?department="+str(department)+"&department=9223372036854775807",secure=True).status_code,403)
            self.assertEqual(client.get("/people/statistics/",secure=True).status_code,403)
            self.assertEqual(client.get("/people/?age_min=50&age_max=10",secure=True).status_code,400)
            self.assertEqual(client.get("/people/?new_believer=yes",secure=True).status_code,403)
            self.assertEqual(client.get("/people/?department=9223372036854775807",secure=True).status_code,403)
            spiritual_group=create_business_group(raw,"Spiritual filter fixture","church",[
                ("person.view","spiritual"),("person.search","spiritual")])
            spiritual_grant=create_grant(raw,member.pk,spiritual_group)
            self.assertEqual(list_people(op_raw,"","active",1,new_believer="yes")["page"].paginator.count,2)
            self.assertEqual(list_people(op_raw,"","active",1,new_believer="no")["page"].paginator.count,1)
            self.assertContains(client.get(f"/people/{pk}/",secure=True),"2025")
            from .models import CpMembership
            with tenant_transaction(tid):
                self.assertFalse(CpMembership.objects.filter(person_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(BnMembership.objects.filter(person_id=pk,kind="primary",valid_to__isnull=True).count(),1)
            revoke_grant(raw,spiritual_grant,"Fixture filter revoke")
            self.assertEqual(client.get("/people/?new_believer=yes",secure=True).status_code,403)
            from io import BytesIO
            from zipfile import ZipFile
            from xml.etree import ElementTree as ET
            from .models import AuditEvent
            from .member_xlsx import member_workbook
            export_path = "/people/export/"
            from concurrent.futures import ThreadPoolExecutor
            from threading import Event
            from django.db import connections
            from contextlib import contextmanager

            @contextmanager
            def saturated_excel():
                # Separate PostgreSQL connection holds both real transaction slots.
                # The service under test never bypasses its authorization boundary.
                ready, release = Event(), Event()
                def hold():
                    try:
                        with self.runtime(), tenant_transaction(other):
                            with connection.cursor() as cursor:
                                for slot in (1, 2):
                                    cursor.execute("SELECT pg_try_advisory_xact_lock(%s,%s)", [1162037320,slot])
                                    self.assertTrue(cursor.fetchone()[0])
                            ready.set()
                            if not release.wait(20):
                                raise AssertionError("Excel fixture release timeout")
                    finally:
                        connections.close_all()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future=pool.submit(hold)
                    try:
                        self.assertTrue(ready.wait(10), "Excel fixture failed to occupy slots")
                        yield
                    finally:
                        release.set()
                        future.result(timeout=10)

            with saturated_excel():
                self.assertEqual(client.post(export_path, {}, secure=True).status_code,403)
            self.assertEqual(client.post(export_path, {}, secure=True).status_code,403)
            self.assertEqual(client.get(export_path, secure=True).status_code,405)
            export_group = create_business_group(raw,"People export fixture","church",[
                ("report.export",""),("report.export","identity"),("report.export","state"),
                ("report.export","contact")])
            export_grant = create_grant(raw,member.pk,export_group)
            with tenant_transaction(tid):
                exports_before=AuditEvent.objects.filter(action="report.export").count()
            with saturated_excel():
                busy=client.post(export_path,{},secure=True)
                self.assertContains(busy,"Vui lòng thử lại sau",status_code=400)
                self.assertNotIn("Content-Disposition",busy)
                self.assertContains(client.get("/people/",secure=True),"Fixture believer")
            with tenant_transaction(tid):
                self.assertEqual(AuditEvent.objects.filter(action="report.export").count(),exports_before)
            response=client.post(export_path,{"gender":"female","age_min":"0","age_max":"150"},secure=True)
            self.assertEqual(response.status_code,200)
            self.assertIn("attachment",response["Content-Disposition"])
            self.assertIn("no-store",response["Cache-Control"])
            with ZipFile(BytesIO(response.content)) as workbook:
                sheet=ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
                values=[e.text for e in sheet.iter() if e.tag.endswith("}t")]
                self.assertEqual(values.count("Fixture believer"),2)
                self.assertNotIn("Missing birth fixture",values)
                self.assertNotIn("0900000000",values)
                self.assertNotIn("Điện thoại",values)
                self.assertNotIn("Mới tin Chúa",values)
                self.assertIn("All ages fixture",values)
                self.assertIn("Hội Thánh",workbook.read("xl/worksheets/sheet2.xml").decode())
            with ZipFile(BytesIO(member_workbook([("name","Tên")],[{"name":"=1+1"},{"name":"+123"},{"name":"@SUM(A1)"},{"name":"a\\x00b"}],[]))) as workbook:
                root=ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
                self.assertFalse(any(e.tag.endswith("}f") for e in root.iter()))
                self.assertIn("=1+1",[e.text for e in root.iter() if e.tag.endswith("}t")])
            with tenant_transaction(tid):
                event=AuditEvent.objects.filter(action="report.export",object_kind="person_list").latest("pk")
                self.assertEqual(event.after["rows"],2)
                self.assertEqual((event.tenant_id,event.actor_id,event.object_id,event.result),
                                 (tid,operator.pk,str(tid),"success"))
                self.assertLessEqual(now,event.created_at)
                self.assertEqual(set(event.after),{"format","scope","cp_ids","filters","has_query","rows","fields"})
                self.assertEqual(event.after["format"],"xlsx")
                for secret in (raw,digest,op_raw,op_digest,data["phone"],data["address"]):
                    self.assertNotIn(secret,str(event.after))
                self.assertNotIn("address",event.after["fields"])
                self.assertNotIn("phone",event.after["fields"])
            view_group = create_business_group(raw,"Contact view for export fixture","church",[("person.view","contact")])
            view_grant = create_grant(raw,member.pk,view_group)
            response = client.post(export_path,{"branch":"outside","q":"Fixture believer"},secure=True)
            self.assertEqual(response.status_code,200)
            with ZipFile(BytesIO(response.content)) as workbook:
                sheet = workbook.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("0900000000",sheet)
                self.assertIn("Điện thoại",sheet)
                self.assertNotIn("Missing birth fixture",sheet)
            with tenant_transaction(tid):
                event=AuditEvent.objects.filter(action="report.export",object_kind="person_list").latest("pk")
                self.assertTrue(event.after["has_query"])
                self.assertNotIn("q",event.after["filters"])
            revoke_grant(raw,view_grant,"Fixture view revoke")
            from unittest.mock import patch
            with patch("tenancy.people.EXPORT_LIMIT",1):
                self.assertEqual(client.post(export_path,{},secure=True).status_code,400)
            revoke_grant(raw,export_grant,"Fixture export revoke")
            self.assertEqual(client.post(export_path,{},secure=True).status_code,403)
            with tenant_transaction(other):
                self.assertEqual(Person.objects.count(),0)
                foreign=Person.objects.create(tenant_id=other,full_name="Foreign fixture",normalized_name="foreign fixture")
            self.assertEqual(client.get(f"/people/{foreign.pk}/",secure=True).status_code,403)
            self.assertEqual(Person.objects.count(),0)
            from .organization import create_unit
            from .models import CpMembership, OrganizationUnit, AuditEvent
            cp = create_unit(op_raw,"cp",{"name":"Intake CP fixture"})
            cp2 = create_unit(op_raw,"cp",{"name":"Second intake CP fixture"})
            with tenant_transaction(other):
                foreign_cp = OrganizationUnit.objects.create(tenant_id=other,kind="cp",name="Foreign CP fixture")
            cp_data = {**data,"full_name":"CP intake fixture","phone":"","branch":str(cp)}
            with self.assertRaises(PermissionDenied):
                preview_intake(op_raw,cp_data)
            self.assertEqual(client.post("/people/create/",cp_data,secure=True).status_code,403)
            cp_group = create_business_group(raw,"Intake CP fixture rights","church",[("cp.allocate","")])
            cp_grant = create_grant(raw,member.pk,cp_group)
            self.assertContains(client.get("/people/create/",secure=True),"Intake CP fixture")
            self.assertNotContains(client.get("/people/create/",secure=True),"Foreign CP fixture")
            for invalid in (foreign_cp.pk,department,9223372036854775807):
                with self.assertRaises(ValidationError):
                    preview_intake(op_raw,{**cp_data,"branch":str(invalid)})
            preview = preview_intake(op_raw,cp_data)
            self.assertEqual(preview["branch_name"],"Intake CP fixture")
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),3)
                self.assertFalse(CpMembership.objects.exists())
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,{**cp_data,"branch":str(cp2)},preview["token"])
            revoke_grant(raw,cp_grant,"Intake CP fixture revoke")
            with self.assertRaises(PermissionDenied):
                confirm_intake(op_raw,cp_data,preview["token"])
            cp_grant = create_grant(raw,member.pk,cp_group)
            with tenant_transaction(tid):
                OrganizationUnit.objects.filter(pk=cp).update(active=False)
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,cp_data,preview["token"])
            with tenant_transaction(tid):
                OrganizationUnit.objects.filter(pk=cp).update(active=True)
                OrganizationUnit.objects.filter(pk=cp).update(name="Renamed intake CP fixture")
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,cp_data,preview["token"])
            page = client.post("/people/create/",cp_data,secure=True)
            self.assertContains(page,"Chi Phái dự kiến: Renamed intake CP fixture")
            proof = page.context["preview"]["token"]
            result = client.post("/people/create/",{**cp_data,"preview":proof},secure=True)
            self.assertEqual(result.status_code,302)
            with tenant_transaction(tid):
                person = Person.objects.get(full_name="CP intake fixture")
                self.assertEqual(CpMembership.objects.get(person=person).branch_id,cp)
                self.assertEqual(BnMembership.objects.get(person=person).department_id,department)
                self.assertEqual(list(PersonVersion.objects.filter(person=person).order_by("sequence").values_list("action","sequence")),
                                 [("intake",1),("cp.allocate",2)])
                self.assertTrue(AuditEvent.objects.filter(action="cp.allocate",object_id=str(person.pk)).exists())
                self.assertEqual(Person.objects.count(),4)
            self.assertEqual(list_people(op_raw,"","active",1,str(cp))["page"].paginator.count,1)
            self.assertEqual(list_people(op_raw,"","active",1,"outside")["page"].paginator.count,3)
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,cp_data,proof)
            from .member_import import COLUMNS, preview_import, confirm_import
            from .member_xlsx import member_workbook
            from django.core.files.uploadedfile import SimpleUploadedFile
            import_path="/people/import/"
            def excel(rows):
                return member_workbook(COLUMNS,rows,[])
            def upload(blob):
                return SimpleUploadedFile("fixture.xlsx",blob,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            rows=[{"full_name":"Excel one fixture","gender":"Nam","address":"Fixture address","branch":"Renamed intake CP fixture","birth_date":"2000-01-01"},
                  {"full_name":"Excel outside fixture","gender":"Nữ","address":"Fixture address"},
                  {"full_name":"Missing address fixture","gender":"Nam"},
                  {"full_name":"Wrong CP fixture","gender":"Nam","address":"Fixture address","branch":"Foreign CP fixture"},
                  {"full_name":"Fixture believer","gender":"Nữ","address":"Fixture address"},
                  {"full_name":"Repeated fixture","gender":"Nam","address":"Fixture address"},
                  {"full_name":"Repeated fixture","gender":"Nam","address":"Fixture address"}]
            blob=excel(rows)
            self.assertEqual(client.get(import_path,secure=True).status_code,403)
            importer=create_business_group(raw,"Import fixture rights","church",[("person.import","")])
            import_grant=create_grant(raw,member.pk,importer)
            self.assertEqual(client.get(import_path+"template/",secure=True).status_code,200)
            with saturated_excel():
                busy=client.post(import_path,{"file":upload(blob)},secure=True)
                self.assertContains(busy,"Vui lòng thử lại sau",status_code=400)
                self.assertIsNone(busy.context.get("preview"))
            page=client.post(import_path,{"file":upload(blob)},secure=True)
            self.assertContains(page,"Xem trước")
            preview=page.context["preview"]
            self.assertEqual(preview["count"],3)
            self.assertTrue(preview["rows"][1]["warning"])
            self.assertTrue(preview["rows"][4]["suspected"])
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),4)
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,blob,preview["token"],["6"],[])
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,blob,preview["token"],["4"],[])
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,excel(rows[:2]),preview["token"],["2"],[])
            revoke_grant(raw,import_grant,"Import revoked")
            with self.assertRaises(PermissionDenied):
                confirm_import(op_raw,blob,preview["token"],["2"],[])
            import_grant=create_grant(raw,member.pk,importer)
            with tenant_transaction(tid):
                imports_before=AuditEvent.objects.filter(action="person.import").count()
            with saturated_excel():
                busy=client.post(import_path,{"file":upload(blob),"preview":preview["token"],"selected":["2","3"]},secure=True)
                self.assertContains(busy,"Vui lòng thử lại sau",status_code=400)
                self.assertIsNone(busy.context.get("result"))
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),4)
                self.assertEqual(AuditEvent.objects.filter(action="person.import").count(),imports_before)
            result=client.post(import_path,{"file":upload(blob),"preview":preview["token"],"selected":["2","3"]},secure=True)
            self.assertContains(result,"Đã nhập 2 dòng")
            with tenant_transaction(tid):
                one=Person.objects.get(full_name="Excel one fixture")
                outside=Person.objects.get(full_name="Excel outside fixture")
                self.assertEqual(CpMembership.objects.get(person=one).branch_id,cp)
                self.assertFalse(CpMembership.objects.filter(person=outside).exists())
                self.assertEqual(BnMembership.objects.get(person=one).department_id,department)
                self.assertFalse(BnMembership.objects.filter(person=outside).exists())
                self.assertEqual(Person.objects.count(),6)
                from hashlib import sha256
                from django.core import signing
                marker=sha256(signing.loads(preview["token"],salt="person-import")["nonce"].encode("ascii")).hexdigest()
                event=AuditEvent.objects.get(action="person.import",after__confirmation_digest=marker)
                self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.object_id,event.result),
                                 (tid,operator.pk,"person_list",sha256(blob).hexdigest(),"success"))
                self.assertLessEqual(now,event.created_at)
                self.assertLessEqual(event.created_at,timezone.now())
                self.assertEqual(event.before,{})
                self.assertEqual(event.after,{"rows":len(rows),"saved":2,"skipped":len(rows)-2,"confirmation_digest":marker})
                for secret in (raw,digest,op_raw,op_digest,preview["token"],data["phone"],data["address"],"Excel one fixture"):
                    self.assertNotIn(secret,str(event.after))
                created=list(AuditEvent.objects.filter(action="person.create",object_id__in=[str(one.pk),str(outside.pk)]))
                self.assertEqual(len(created),2)
                for record in created:
                    self.assertEqual((record.tenant_id,record.actor_id,record.object_kind,record.result),
                                     (tid,operator.pk,"person","success"))
                    self.assertEqual(record.after["member_code"],Person.objects.get(pk=int(record.object_id)).member_code)
                self.assertEqual(AuditEvent.objects.filter(action="person.import").count(),imports_before+1)
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,blob,preview["token"],["2","3"],[])
            with self.assertRaises(ValidationError):
                preview_import(op_raw,b"not a spreadsheet")
            from zipfile import ZIP_DEFLATED
            from unittest.mock import patch
            from .member_import import parse_xlsx
            def altered(blob, name, change):
                output=BytesIO()
                with ZipFile(BytesIO(blob)) as source, ZipFile(output,"w",ZIP_DEFLATED) as target:
                    for item in source.infolist():
                        content=source.read(item.filename)
                        target.writestr(item.filename,change(content) if item.filename==name else content)
                return output.getvalue()
            for invalid in (
                altered(blob,"xl/worksheets/sheet1.xml",lambda x:x.replace(b"<sheetData>",b"<sheetData><f>1+1</f>")),
                altered(blob,"xl/worksheets/sheet1.xml",lambda x:b"<!DOCTYPE x>"+x),
                altered(blob,"xl/_rels/workbook.xml.rels",lambda x:x.replace(b"Target=",b'TargetMode="External" Target=',1)),
            ):
                with self.assertRaises(ValidationError):
                    parse_xlsx(invalid)
            with patch("tenancy.member_import.MAX_ROWS",1):
                with self.assertRaises(ValidationError):
                    parse_xlsx(blob)
            fresh=excel([{"full_name":"Rollback one fixture","gender":"Nam","address":"Fixture"},
                         {"full_name":"Rollback two fixture","gender":"Nam","address":"Fixture"}])
            proof=preview_import(op_raw,fresh)["token"]
            from .people import persist_intake
            def fail_second(principal, cleaned, confirmed):
                if cleaned["full_name"]=="Rollback two fixture":
                    raise DatabaseError("Fixture forced error")
                return persist_intake(principal,cleaned,confirmed)
            with patch("tenancy.member_import.persist_intake",side_effect=fail_second):
                with self.assertRaises(ValidationError):
                    confirm_import(op_raw,fresh,proof,["2","3"],[])
            with tenant_transaction(tid):
                self.assertFalse(Person.objects.filter(full_name__startswith="Rollback").exists())
            suspected_file=excel([rows[4]])
            # XLSX bytes include a timestamp; bind preview to the exact file.
            confirmed=preview_import(op_raw,suspected_file)
            self.assertEqual(confirm_import(op_raw,suspected_file,confirmed["token"],["2"],["2"])["saved"],1)
            # Successful confirmation is consumed even if the duplicate fingerprint
            # returns to its original value (e.g. after correction of an earlier intake).
            replay_blob=excel([{"full_name":"Replay fixture","gender":"Nam","address":"Fixture"}])
            with patch("tenancy.member_import.duplicates",return_value=[]):
                replay_proof=preview_import(op_raw,replay_blob)["token"]
                separate_proof=preview_import(op_raw,replay_blob)["token"]
                self.assertNotEqual(replay_proof,separate_proof)
                self.assertEqual(confirm_import(op_raw,replay_blob,replay_proof,["2"],[])["saved"],1)
                with self.assertRaisesMessage(ValidationError,"Lần xác nhận này đã được sử dụng"):
                    confirm_import(op_raw,replay_blob,replay_proof,["2"],[])
            from django.core import signing
            from hashlib import sha256
            signed=signing.loads(replay_proof,salt="person-import")
            marker=sha256(signed.pop("nonce").encode("ascii")).hexdigest()
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.filter(full_name="Replay fixture").count(),1)
                event=AuditEvent.objects.get(action="person.import",after__confirmation_digest=marker)
                self.assertEqual(event.after["saved"],1)
                self.assertNotIn(replay_proof,str(event.after))
            with self.assertRaisesMessage(ValidationError,"Xem trước cũ hoặc không hợp lệ"):
                confirm_import(op_raw,replay_blob,signing.dumps(signed,salt="person-import"),["2"],[])
            # A failed batch did not consume its confirmation; retry the same
            # signed preview once after the injected database failure is removed.
            self.assertEqual(confirm_import(op_raw,fresh,proof,["2","3"],[])["saved"],2)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.filter(full_name__startswith="Rollback").count(),2)
            # TC-TH-11c / TC-CP-03e: unknown, inactive and newly
            # deactivated CPs must never cause automatic CP creation or intake.
            branch_blob=excel([
                {"full_name":"Closed branch intake fixture","gender":"Nam","address":"Fixture","branch":"Second intake CP fixture"},
                {"full_name":"Unknown branch intake fixture","gender":"Nữ","address":"Fixture","branch":"Unknown branch fixture"},
            ])
            prior=preview_import(op_raw,branch_blob)
            self.assertEqual(prior["count"],1)
            with tenant_transaction(tid):
                OrganizationUnit.objects.filter(pk=cp2).update(active=False)
                units_before=list(OrganizationUnit.objects.order_by("pk").values())
                funds_before=list(Fund.objects.order_by("pk").values())
                people_before=list(Person.objects.order_by("pk").values())
                links_before=list(CpMembership.objects.order_by("pk").values())
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,branch_blob,prior["token"],["2"],[])
            reviewed=preview_import(op_raw,branch_blob)
            self.assertEqual(reviewed["count"],0)
            for row in reviewed["rows"]:
                self.assertIn("Chi Phái không tồn tại, ngừng hoạt động hoặc ngoài quyền.",row["errors"])
                with self.assertRaises(ValidationError):
                    confirm_import(op_raw,branch_blob,reviewed["token"],[str(row["number"])],[])
            with tenant_transaction(tid):
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values()),units_before)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),funds_before)
                self.assertEqual(list(Person.objects.order_by("pk").values()),people_before)
                self.assertEqual(list(CpMembership.objects.order_by("pk").values()),links_before)
            # TC-BN-10f: after normal promotion, a retired band is excluded
            # from the current rule set even for new manual and Excel intakes.
            from .models import AgeRuleVersion
            with tenant_transaction(tid):
                retired=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",
                    name="Retired intake band fixture",active=False)
                version=AgeRuleVersion.objects.get(state="current")
                version.retiring_department_ids=[retired.pk]
                version.save(update_fields=["retiring_department_ids"])
                existing_links=list(BnMembership.objects.order_by("pk").values())
            manual_data={**data,"full_name":"After retirement manual fixture","phone":"",
                "address":"After retirement manual address","new_believer":False}
            manual_id=confirm_intake(op_raw,manual_data,preview_intake(op_raw,manual_data)["token"])
            after_blob=excel([{"full_name":"After retirement Excel fixture","gender":"Nữ",
                "address":"After retirement Excel address","birth_date":"2000-01-01"}])
            after_preview=preview_import(op_raw,after_blob)
            self.assertEqual(after_preview["count"],1)
            self.assertEqual(confirm_import(op_raw,after_blob,after_preview["token"],["2"],[])["saved"],1)
            with tenant_transaction(tid):
                excel_id=Person.objects.get(full_name="After retirement Excel fixture").pk
                for person_id in (manual_id,excel_id):
                    self.assertEqual(BnMembership.objects.get(person_id=person_id,valid_to__isnull=True).department_id,department)
                self.assertFalse(BnMembership.objects.filter(department=retired).exists())
                self.assertEqual(list(BnMembership.objects.exclude(person_id__in=[manual_id,excel_id]).order_by("pk").values()),existing_links)
                self.assertFalse(OrganizationUnit.objects.get(pk=retired.pk).active)
            revoke_grant(raw,import_grant,"Import fixture complete")
            revoke_grant(raw,cp_grant,"Intake fixture complete")
            revoke_grant(raw,grant,"Fixture revoke")
            self.assertEqual(client.get("/people/",secure=True).status_code,403)


    def test_person_edits_state_and_history_projection(self):
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .departments import create_department, overview, confirm_initial
        from .people import preview_intake, confirm_intake, preview_edit, confirm_edit, person_history, list_people
        from .models import Person, MemberState, PersonVersion, NewBelieverPeriod, BnMembership
        owner, operator = [self.pending("person-edit-fixture-"+x) for x in ("owner","operator")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Edit fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate().isoformat()
            raw,digest=new_token()
            op_raw,op_digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            rights=[("org.view",""),("org.create",""),("org.update",""),("age.configure",""),("person.create",""),("audit.view","history"),
                ("person.search","identity"),("bn.supplement",""),
                ("person.view","identity"),("person.view","contact"),("person.view","spiritual"),("person.view","state"),
                ("person.view","state_reason"),("person.edit_identity","identity"),("person.edit_contact","contact"),
                ("person.edit_spiritual","spiritual"),("person.edit_state","state"),("person.edit_state","state_reason")]
            gid=create_business_group(raw,"Editor fixture","church",rights)
            grant=create_grant(raw,member.pk,gid)
            child=create_department(op_raw,{"name":"Child fixture","mode":"age","min_age":0,"max_age":15})
            adult=create_department(op_raw,{"name":"Adult fixture","mode":"age","min_age":16})
            confirm_initial(op_raw,overview(op_raw)["snapshot"])
            intake={"full_name":"Edit person fixture","gender":"female","address":"Old fixture address","state":"active",
                "birth_date":"2000-01-01","belief_date":"2025-01-01","new_believer":True,"effective_on":day}
            pk=confirm_intake(op_raw,intake,preview_intake(op_raw,intake)["token"])
            with tenant_transaction(tid):
                code=Person.objects.get(pk=pk).member_code
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,adult)
            from .departments import configure_age
            configure_age(op_raw,child,{"min_age":0,"max_age":39})
            configure_age(op_raw,adult,{"min_age":40})
            impact=overview(op_raw,day)["impact"]
            self.assertEqual(impact["counts"],{"people":1,"affected":1,"exceptions":0})
            self.assertEqual(impact["page"].object_list[0]["name"],"Edit person fixture")
            self.assertEqual(impact["page"].object_list[0]["after"],"Child fixture")
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            self.assertContains(client.get("/settings/age/?cutoff="+day,secure=True),"Edit person fixture")
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.filter(person_id=pk).count(),1)
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,adult)
            self.assertTrue(overview(op_raw,"invalid")["impact_error"])
            def edit(group,data):
                data={"effective_on":day,**data}
                token=preview_edit(op_raw,pk,group,data)["token"]
                return confirm_edit(op_raw,pk,group,data,token)
            with self.assertRaises(ValidationError):
                edit("state",{"state":"inactive"})
            inactive_preview=preview_edit(op_raw,pk,"state",{"effective_on":day,"state":"inactive","reason":"Fixture reason"})
            self.assertEqual(inactive_preview["state_effect"]["target"],"inactive")
            self.assertTrue(inactive_preview["state_effect"]["review_leadership"])
            edit("state",{"state":"inactive","reason":"Fixture reason"})
            self.assertEqual(overview(op_raw,day)["impact"]["counts"]["people"],0)
            with tenant_transaction(tid):
                self.assertTrue(PersonVersion.objects.filter(person_id=pk,action="person.state",after__state_impact__review_leadership=True).exists())
            self.assertEqual(list_people(op_raw,"","active",1)["page"].paginator.count,0)
            self.assertEqual(list_people(op_raw,"","inactive",1)["page"].paginator.count,1)
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,adult)
            edit("identity",{"full_name":"Edit person fixture","gender":"female","birth_date":"2015-01-01"})
            edit("state",{"state":"active"})
            dob={"effective_on":day,"full_name":"Edit person fixture","gender":"female","birth_date":"2000-01-01"}
            proposed=preview_edit(op_raw,pk,"identity",dob)
            self.assertTrue(proposed["allocation_changed"])
            self.assertIn(("Ban chính dự kiến","Adult fixture"),proposed["allocation_labels"])
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,child)
            # Preview alone cannot mutate the corrected DOB or allocation.
            contact={"effective_on":day,"address":"New fixture address","phone":"0100000000","email":""}
            token=preview_edit(op_raw,pk,"contact",contact)["token"]
            edit("spiritual",{"belief_date":"2025-01-01","baptism_date":"2025-02-01","new_believer":True})
            with self.assertRaises(ValidationError):
                confirm_edit(op_raw,pk,"contact",contact,token)
            before_recorded=timezone.now()
            edit("contact",{"address":"New fixture address","phone":"0100000000"})
            with tenant_transaction(tid):
                # TC-TH-14a: the contact version carries values before/after and both time axes.
                event=PersonVersion.objects.filter(person_id=pk).order_by("-sequence").first()
                self.assertEqual(event.before["address"],"Old fixture address")
                self.assertEqual(event.after["address"],"New fixture address")
                self.assertEqual(event.effective_on.isoformat(),day)
                self.assertGreaterEqual(event.recorded_at,before_recorded)
                self.assertLessEqual(event.recorded_at,timezone.now())
                self.assertEqual(event.actor_id,operator.pk)
                self.assertEqual(Person.objects.get(pk=pk).member_code,code)
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,child)
                self.assertEqual(BnMembership.objects.filter(person_id=pk).count(),2)
                self.assertTrue(NewBelieverPeriod.objects.filter(person_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(MemberState.objects.filter(person_id=pk).count(),3)
                self.assertEqual(list(PersonVersion.objects.filter(person_id=pk).order_by("sequence").values_list("sequence",flat=True)),list(range(1,7)))
            with self.assertRaises(ValidationError):
                confirm_edit(op_raw,pk,"identity",dob,proposed["token"])
            edit("identity",{"full_name":"Edit person fixture","gender":"female","birth_date":"2000-01-01"})
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=pk,valid_to__isnull=True).department_id,adult)
            # Explicitly ending the classification cannot erase or alter
            # the original prayer date, nor mutate membership or state.
            with tenant_transaction(tid):
                bn_before=list(BnMembership.objects.filter(person_id=pk).order_by("pk").values())
                state_before=list(MemberState.objects.filter(person_id=pk).order_by("pk").values())
                from .models import PersonCapacity
                capacity_before=list(PersonCapacity.objects.filter(person_id=pk).order_by("pk").values())
            for wrong_date in ("","2025-01-02"):
                with self.assertRaises(ValidationError):
                    edit("spiritual",{"belief_date":wrong_date,"baptism_date":"2025-02-01","new_believer":False})
            end_data={"effective_on":day,"belief_date":"2025-01-01","baptism_date":"2025-02-01","new_believer":False}
            end_preview=preview_edit(op_raw,pk,"spiritual",end_data)
            with tenant_transaction(tid):
                self.assertTrue(NewBelieverPeriod.objects.filter(person_id=pk,valid_to__isnull=True).exists())
            confirm_edit(op_raw,pk,"spiritual",end_data,end_preview["token"])
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.filter(person_id=pk).order_by("pk").values()),bn_before)
                self.assertEqual(list(MemberState.objects.filter(person_id=pk).order_by("pk").values()),state_before)
                self.assertEqual(list(PersonCapacity.objects.filter(person_id=pk).order_by("pk").values()),capacity_before)
                period=NewBelieverPeriod.objects.get(person_id=pk)
                self.assertIsNotNone(period.valid_to)
                event=PersonVersion.objects.filter(person_id=pk,action="person.spiritual").latest("sequence")
                self.assertTrue(event.before["new_believer"])
                self.assertFalse(event.after["new_believer"])
                self.assertEqual(event.after["belief_date"],"2025-01-01")
            death_preview=preview_edit(op_raw,pk,"state",{"effective_on":day,"state":"deceased"})
            self.assertEqual(death_preview["state_effect"]["target"],"deceased")
            edit("state",{"state":"deceased"})
            self.assertEqual(overview(op_raw,day)["impact"]["counts"]["people"],0)
            self.assertEqual(list_people(op_raw,"","active",1)["page"].paginator.count,0)
            deceased=list_people(op_raw,"","deceased",1)["page"].object_list
            self.assertEqual([row["pk"] for row in deceased],[pk])
            self.assertEqual(deceased[0]["member_code"],code)
            with self.assertRaises(ValidationError):
                edit("state",{"state":"active"})
            with tenant_transaction(tid):
                self.assertFalse(NewBelieverPeriod.objects.filter(person_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(str(Person.objects.get(pk=pk).belief_date),"2025-01-01")
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            self.assertContains(client.get(f"/people/{pk}/history/",secure=True),"New fixture address")
            self.assertContains(client.get(f"/people/{pk}/edit/contact/",secure=True),"New fixture address")
            from .departments import create_subgroup
            from .department_members import members, preview_group, confirm_group
            from .scope_policy import Scope
            from .models import SubgroupMembership
            group1=create_subgroup(op_raw,adult,{"name":"Manual group one","mode":"manual"})
            group2=create_subgroup(op_raw,adult,{"name":"Manual group two","mode":"manual"})
            age_group=create_subgroup(op_raw,adult,{"name":"Age group fixture","mode":"age","min_age":16})
            group_other=create_subgroup(op_raw,child,{"name":"Other group fixture","mode":"manual"})
            fresh={**intake,"full_name":"Group member fixture","address":"Private group address"}
            group_pk=confirm_intake(op_raw,fresh,preview_intake(op_raw,fresh)["token"])
            self.assertEqual(members(op_raw,adult,{})["page"].paginator.count,1)
            self.assertEqual(members(op_raw,adult,{"state":"deceased"})["page"].paginator.count,1)
            self.assertEqual(members(op_raw,adult,{"branch":"outside"})["page"].paginator.count,1)
            self.assertEqual([row["id"] for row in members(op_raw,adult,{})["page"].object_list],[group_pk])
            spiritual_filter_group=create_business_group(raw,"BN spiritual filter fixture","church",[("person.search","spiritual")])
            spiritual_filter_grant=create_grant(raw,member.pk,spiritual_filter_group)
            self.assertEqual([row["id"] for row in members(op_raw,adult,{"new_believer":"yes","branch":"outside","age_min":"16","group":"none"})["page"].object_list],[group_pk])
            self.assertEqual(members(op_raw,adult,{"new_believer":"no"})["page"].paginator.count,0)
            revoke_grant(raw,spiritual_filter_grant,"BN spiritual filter fixture complete")
            with self.assertRaises(PermissionDenied):
                members(op_raw,adult,{"new_believer":"yes"})
            from .women_members import pick_women, preview_supplement, confirm_supplement
            from .departments import designate_women
            from .models import OrganizationUnit
            women=create_department(op_raw,{"name":"Women fixture","mode":"women"})
            women2=create_department(op_raw,{"name":"Another women fixture","mode":"women"})
            manual=create_department(op_raw,{"name":"Manual unrelated fixture","mode":"manual"})
            with tenant_transaction(tid):
                self.assertTrue(OrganizationUnit.objects.get(pk=women).women_supplement)
                self.assertFalse(OrganizationUnit.objects.get(pk=manual).women_supplement)
            for invalid in (adult,manual):
                with self.assertRaises(PermissionDenied):
                    pick_women(op_raw,invalid,"Group member fixture")
            designate_women(op_raw,manual)
            self.assertEqual(len(pick_women(op_raw,manual,"Group member fixture")),1)
            male={**intake,"full_name":"Male supplement fixture","gender":"male","address":"Separate address"}
            male_pk=confirm_intake(op_raw,male,preview_intake(op_raw,male)["token"])
            self.assertEqual(pick_women(op_raw,women,"Male supplement fixture"),[])
            self.assertEqual(pick_women(op_raw,women,"Group member"),[])
            picked=pick_women(op_raw,women,"Group member fixture")
            self.assertEqual(len(picked),1)
            selection=picked[0]["selection"]
            join={"operation":"join","effective_on":day}
            leave={"operation":"leave","effective_on":day}
            wpath=f"/units/departments/{women}/women-members/"
            self.assertContains(client.get(wpath,secure=True),"Tham gia Phụ Nữ bổ sung")
            proof=preview_supplement(op_raw,women,selection,join)["token"]
            second_selection=pick_women(op_raw,women2,"Group member fixture")[0]["selection"]
            second_proof=preview_supplement(op_raw,women2,second_selection,join)["token"]
            with tenant_transaction(tid):
                self.assertFalse(BnMembership.objects.filter(person_id=group_pk,kind="supplement").exists())
            self.assertEqual(client.post(wpath,{"stage":"confirm","selection":selection,**join,"preview":proof},secure=True).status_code,302)
            with self.assertRaises(ValidationError):
                confirm_supplement(op_raw,women,selection,join,proof)
            self.assertEqual(pick_women(op_raw,women2,"Group member fixture"),[])
            with tenant_transaction(tid):
                supplement_before=list(BnMembership.objects.filter(person_id=group_pk,kind="supplement").order_by("pk").values())
                self.assertEqual(len(supplement_before),1)
                supplement_versions=list(PersonVersion.objects.filter(person_id=group_pk).order_by("pk").values())
            with self.assertRaises(ValidationError):
                confirm_supplement(op_raw,women2,second_selection,join,second_proof)
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.filter(person_id=group_pk,kind="supplement").order_by("pk").values()),supplement_before)
                self.assertEqual(list(PersonVersion.objects.filter(person_id=group_pk).order_by("pk").values()),supplement_versions)
            self.assertContains(client.get(f"/people/{group_pk}/",secure=True),"Women fixture")
            self.assertEqual(members(op_raw,women,{})["page"].paginator.count,1)
            with self.assertRaises(PermissionDenied):
                preview_supplement(op_raw,women2,selection,join)
            from .models import UnitOfficeRole,UnitOfficeAssignment,UnitOfficeWarning
            from .unit_offices import warning_rows,preview_warning,confirm_warning
            with tenant_transaction(tid):
                adult_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=adult,kind="head",name="Trưởng Ban",normalized_name="trưởng ban",actor_id=operator.pk)
                women_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=women,kind="head",name="Trưởng Ban",normalized_name="trưởng ban",actor_id=operator.pk)
                adult_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=adult,role=adult_role,person_id=group_pk,kind="head",valid_from=timezone.localdate(),actor_id=operator.pk)
                women_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=women,role=women_role,person_id=group_pk,kind="head",valid_from=timezone.localdate(),actor_id=operator.pk)
            # Correct DOB changes only the age-based primary; supplement stays.
            changed={"effective_on":day,"full_name":"Group member fixture","gender":"female","birth_date":"2015-01-01"}
            confirm_edit(op_raw,group_pk,"identity",changed,preview_edit(op_raw,group_pk,"identity",changed)["token"])
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=group_pk,kind="primary",valid_to__isnull=True).department_id,child)
                self.assertEqual(BnMembership.objects.get(person_id=group_pk,kind="supplement",valid_to__isnull=True).department_id,women)
                self.assertTrue(UnitOfficeWarning.objects.filter(assignment=adult_office,kind="bn_move").exists())
                self.assertFalse(UnitOfficeWarning.objects.filter(assignment=women_office).exists())
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=adult_office.pk).valid_to)
            changed["birth_date"]="2000-01-01"
            confirm_edit(op_raw,group_pk,"identity",changed,preview_edit(op_raw,group_pk,"identity",changed)["token"])
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.filter(person_id=group_pk,kind="supplement").order_by("pk").values()),supplement_before)
                self.assertEqual(BnMembership.objects.get(person_id=group_pk,kind="primary",valid_to__isnull=True).department_id,adult)
            women_group=create_subgroup(op_raw,women,{"name":"Women manual group","mode":"manual"})
            move={"group":str(women_group),"effective_on":day}
            # Separate group management right even at church level.
            group_right=create_business_group(raw,"Women group fixture","church",[("bn.assign_group","")])
            group_grant=create_grant(raw,member.pk,group_right)
            confirm_group(op_raw,women,group_pk,move,preview_group(op_raw,women,group_pk,move)["token"])
            revoke_grant(raw,group_grant,"Group fixture complete")
            selection=pick_women(op_raw,women,"Group member fixture")[0]["selection"]
            proof=preview_supplement(op_raw,women,selection,leave)["token"]
            self.assertContains(client.get(f"/people/{group_pk}/history/",secure=True),"Women fixture")
            revoke_grant(raw,grant,"Fixture revoke")
            with self.assertRaises(PermissionDenied):
                confirm_supplement(op_raw,women,selection,leave,proof)
            women_right=create_business_group(raw,"Women scope fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),("person.search","identity"),("bn.supplement","")])
            women_grant=create_grant(raw,member.pk,women_right,scope=Scope("unit",women))
            self.assertEqual(client.get(f"/units/departments/{women2}/women-members/",secure=True).status_code,403)
            self.assertContains(client.get(f"/people/{group_pk}/",secure=True),"Group member fixture")
            self.assertNotContains(client.get(f"/people/{group_pk}/",secure=True),"Private group address")
            self.assertNotContains(client.get(f"/people/{group_pk}/",secure=True),"Adult fixture")
            self.assertNotContains(client.get(f"/units/departments/{women}/members/",secure=True),"Private group address")
            # D-076: a woman in two departments cannot combine a contact
            # read grant in one department with an edit grant in the other.
            contact_read=create_business_group(raw,"Women contact read fixture","unit",[("person.view","contact")])
            contact_edit=create_business_group(raw,"Adult contact edit fixture","unit",[("person.edit_contact","contact")])
            read_grant=create_grant(raw,member.pk,contact_read,scope=Scope("unit",women))
            edit_grant=create_grant(raw,member.pk,contact_edit,scope=Scope("unit",adult))
            contact_data={"effective_on":day,"address":"Cross scope forbidden fixture","phone":"","email":""}
            self.assertContains(client.get(f"/people/{group_pk}/",secure=True),"Private group address")
            self.assertEqual(client.get(f"/people/{group_pk}/edit/contact/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                preview_edit(op_raw,group_pk,"contact",contact_data)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=group_pk).address,"Private group address")
            revoke_grant(raw,read_grant,"Cross-scope fixture complete")
            revoke_grant(raw,edit_grant,"Cross-scope fixture complete")
            with self.assertRaises(PermissionDenied):
                designate_women(op_raw,adult)
            confirm_supplement(op_raw,women,selection,leave,preview_supplement(op_raw,women,selection,leave)["token"])
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=group_pk,kind="primary",valid_to__isnull=True).department_id,adult)
                self.assertFalse(BnMembership.objects.filter(person_id=group_pk,kind="supplement",valid_to__isnull=True).exists())
                self.assertFalse(SubgroupMembership.objects.filter(person_id=group_pk,department_id=women,valid_to__isnull=True).exists())
            with tenant_transaction(tid):
                warning=UnitOfficeWarning.objects.get(assignment=women_office,kind="bn_move")
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=women_office.pk).valid_to)
            with self.assertRaises(PermissionDenied):
                warning_rows(op_raw,women)
            review_group=create_business_group(raw,"Women leadership review fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),("leadership.review","")])
            review_grant=create_grant(raw,member.pk,review_group,scope=Scope("unit",women))
            self.assertEqual(warning_rows(op_raw,women)["count"],1)
            with self.assertRaises(PermissionDenied):
                warning_rows(op_raw,adult)
            with self.assertRaises(PermissionDenied):
                warning_rows(op_raw,women,history=True)
            decision={"resolution":"Xác nhận tiếp tục theo ngoại lệ fixture"}
            proof=preview_warning(op_raw,women,warning.pk,decision)["token"]
            revoke_grant(raw,review_grant,"Revoke warning review fixture")
            with self.assertRaises(PermissionDenied):
                confirm_warning(op_raw,women,warning.pk,decision,proof)
            review_grant=create_grant(raw,member.pk,review_group,scope=Scope("unit",women))
            confirm_warning(op_raw,women,warning.pk,decision,preview_warning(op_raw,women,warning.pk,decision)["token"])
            with tenant_transaction(tid):
                self.assertIsNotNone(UnitOfficeWarning.objects.get(pk=warning.pk).resolved_at)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=women_office.pk).valid_to)
            revoke_grant(raw,review_grant,"Warning review fixture complete")
            revoke_grant(raw,women_grant,"Women fixture complete")
            # Male fixture belongs to adult and remains outside the subsequent
            # subgroup test selection; filter counts below use its active state.
            grant=create_grant(raw,member.pk,gid)
            # TC-BN-02b: even a well-formed selection cannot link an external
            # or foreign person as a Ban viên. The server must recheck the source.
            from django.core import signing
            from .women_members import PICK_SALT
            from .models import PersonCapacity
            foreign_owner=self.pending("women-source-other-fixture")
            foreign_tid=activate_registration(begin_registration(foreign_owner.pk,"Foreign women fixture","Fixture").request_id,foreign_owner.pk).tenant_id
            with tenant_transaction(foreign_tid):
                foreign_person=Person.objects.create(tenant_id=foreign_tid,full_name="Foreign woman fixture",
                    normalized_name="foreign woman fixture",gender="female",address="Fixture",member_code="TH-WOMEN-FOREIGN")
                PersonCapacity.objects.create(tenant_id=foreign_tid,person=foreign_person,kind="official",
                    valid_from=timezone.localdate(),actor=foreign_owner)
                MemberState.objects.create(tenant_id=foreign_tid,person=foreign_person,state="active",
                    valid_from=timezone.localdate(),actor=foreign_owner)
            with tenant_transaction(tid):
                external=Person.objects.create(tenant_id=tid,full_name="External woman fixture",
                    normalized_name="external woman fixture",gender="female",address="Fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=external,kind="external",
                    valid_from=timezone.localdate(),actor=operator)
                bn_before=list(BnMembership.objects.order_by("pk").values())
            for rejected in (external,foreign_person):
                self.assertEqual(pick_women(op_raw,women2,rejected.full_name),[])
                signed=signing.dumps({"tenant":tid,"actor":operator.pk,"unit":women2,"person":rejected.pk},salt=PICK_SALT)
                with self.assertRaises(PermissionDenied):
                    preview_supplement(op_raw,women2,signed,join)
                with self.assertRaises(PermissionDenied):
                    confirm_supplement(op_raw,women2,signed,join,"invalid")
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),bn_before)
            with tenant_transaction(foreign_tid):
                self.assertFalse(BnMembership.objects.exists())
            # TC-BN-10c: close a real supplementary department after explicit
            # membership exit and genuine finance lock/settlement, preserving primary membership.
            from .organization import preview_disable_unit,confirm_disable_unit
            from finance.periods import preview_period,confirm_period
            from finance.unit_settlement import preview_unit_settlement,confirm_unit_settlement
            disable_gid=create_business_group(raw,"Women closure fixture","church",[("org.disable","")])
            disable_grant=create_grant(raw,member.pk,disable_gid)
            closure={"effective_on":day,"reason":"Fixture closure"}
            women_selection=pick_women(op_raw,women2,"Group member fixture")[0]["selection"]
            confirm_supplement(op_raw,women2,women_selection,join,preview_supplement(op_raw,women2,women_selection,join)["token"])
            self.assertTrue(any("Ban viên" in reason for reason in preview_disable_unit(op_raw,women2,closure)["blockers"]))
            with tenant_transaction(tid):
                primary_before=list(BnMembership.objects.filter(person_id=group_pk,kind="primary").values())
            women_selection=pick_women(op_raw,women2,"Group member fixture")[0]["selection"]
            confirm_supplement(op_raw,women2,women_selection,leave,preview_supplement(op_raw,women2,women_selection,leave)["token"])
            stale_join=pick_women(op_raw,women2,"Group member fixture")[0]["selection"]
            with tenant_transaction(tid):
                fund=Fund.objects.get(unit_id=women2)
                fund.start_date=timezone.localdate()
                fund.save(update_fields=["start_date"])
                finance_group=PermissionGroup.objects.create(tenant_id=tid,name="Women settlement fixture",scope_types=["fund"])
                for action in ("finance.lock","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=finance_group,action_code=action,field_group="")
                finance_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=finance_group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            period={"month":timezone.localdate().replace(day=1).isoformat()}
            confirm_period(op_raw,fund.pk,"lock",period,preview_period(op_raw,fund.pk,"lock",period)["token"])
            settlement={"close_date":day,"reason":"Fixture settlement"}
            confirm_unit_settlement(op_raw,fund.pk,settlement,preview_unit_settlement(op_raw,fund.pk,settlement)["token"])
            with tenant_transaction(tid):
                finance_grant.revoked_at=timezone.now()
                finance_grant.save(update_fields=["revoked_at"])
            closure_proof=preview_disable_unit(op_raw,women2,closure)
            self.assertTrue(closure_proof["token"],closure_proof["blockers"])
            confirm_disable_unit(op_raw,women2,closure,closure_proof["token"])
            with self.assertRaises(PermissionDenied):
                preview_supplement(op_raw,women2,stale_join,join)
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.get(pk=women2).active)
                self.assertEqual(list(BnMembership.objects.filter(person_id=group_pk,kind="primary").values()),primary_before)
                self.assertFalse(BnMembership.objects.filter(department_id=women2,valid_to__isnull=True).exists())
                self.assertTrue(BnMembership.objects.filter(department_id=women2,person_id=group_pk,valid_to__isnull=False).exists())
            revoke_grant(raw,disable_grant,"Women closure fixture complete")
            inactive={"effective_on":day,"state":"inactive","reason":"Fixture"}
            confirm_edit(op_raw,male_pk,"state",inactive,preview_edit(op_raw,male_pk,"state",inactive)["token"])
            revoke_grant(raw,grant,"Fixture revoke")
            unit_group=create_business_group(raw,"BN scoped fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),
                ("person.search","identity"),("bn.assign_group","")])
            unit_grant=create_grant(raw,member.pk,unit_group,scope=Scope("unit",adult))
            path=f"/units/departments/{adult}/members/"
            self.assertContains(client.get(path,secure=True),"Group member fixture")
            self.assertNotContains(client.get(path,secure=True),"Private group address")
            self.assertNotContains(client.get(path,secure=True),"Edit person fixture")
            self.assertEqual(client.get(f"/units/departments/{child}/members/",secure=True).status_code,403)
            self.assertEqual(client.get(path+"?new_believer=yes",secure=True).status_code,403)
            self.assertEqual(client.get(path+"?branch=outside",secure=True).status_code,403)
            self.assertEqual(client.get(path+str(pk)+"/group/",secure=True).status_code,400)
            self.assertEqual(client.get(path+"?group="+str(group_other),secure=True).status_code,403)
            self.assertEqual(members(op_raw,adult,{"gender":"female","age_min":"16"})["page"].paginator.count,1)
            for invalid in (age_group,group_other):
                with self.assertRaises(ValidationError):
                    preview_group(op_raw,adult,group_pk,{"group":str(invalid),"effective_on":day})
            data={"group":str(group1),"effective_on":day}
            move_path=path+str(group_pk)+"/group/"
            page=client.post(move_path,data,secure=True)
            self.assertContains(page,"Manual group one")
            proof=page.context["preview"]["token"]
            with tenant_transaction(tid):
                self.assertFalse(SubgroupMembership.objects.filter(person_id=group_pk,department_id=adult).exists())
                self.assertEqual(SubgroupMembership.objects.filter(person_id=group_pk,department_id=women,valid_to__isnull=False).count(),1)
            self.assertEqual(client.post(move_path,{**data,"preview":proof},secure=True).status_code,302)
            with self.assertRaises(ValidationError):
                confirm_group(op_raw,adult,group_pk,data,proof)
            data={"group":str(group2),"effective_on":day}
            proof=preview_group(op_raw,adult,group_pk,data)["token"]
            revoke_grant(raw,unit_grant,"Remove scoped fixture")
            with self.assertRaises(PermissionDenied):
                confirm_group(op_raw,adult,group_pk,data,proof)
            unit_grant=create_grant(raw,member.pk,unit_group,scope=Scope("unit",adult))
            confirm_group(op_raw,adult,group_pk,data,preview_group(op_raw,adult,group_pk,data)["token"])
            self.assertEqual(members(op_raw,adult,{"group":str(group2)})["page"].paginator.count,1)
            data={"group":"","effective_on":day}
            confirm_group(op_raw,adult,group_pk,data,preview_group(op_raw,adult,group_pk,data)["token"])
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=group_pk,valid_to__isnull=True).department_id,adult)
                self.assertEqual(SubgroupMembership.objects.filter(person_id=group_pk,department_id=adult).count(),2)
                self.assertFalse(SubgroupMembership.objects.filter(person_id=group_pk,valid_to__isnull=True).exists())
            self.assertEqual(members(op_raw,adult,{"group":"none"})["page"].paginator.count,1)
            revoke_grant(raw,unit_grant,"Fixture complete")
            self.assertEqual(client.get(path,secure=True).status_code,403)
            bn_profile_group=create_business_group(raw,"BN profile fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),
                ("person.search","identity"),("person.view","contact"),("person.edit_contact","contact"),
                ("audit.view","history"),("report.export",""),("report.export","identity"),("report.export","state")])
            bn_grant=create_grant(raw,member.pk,bn_profile_group,scope=Scope("unit",adult))
            profile=f"/people/{group_pk}/"
            history=path+str(group_pk)+"/history/"
            self.assertContains(client.get(profile,secure=True),"Private group address")
            self.assertNotContains(client.get(profile,secure=True),"Women fixture")
            self.assertEqual(client.get(profile+"edit/identity/",secure=True).status_code,403)
            self.assertEqual(client.get(profile+"edit/spiritual/",secure=True).status_code,403)
            self.assertEqual(client.get(profile+"edit/state/",secure=True).status_code,403)
            inactive_rows=members(op_raw,adult,{"state":"inactive"})["page"].object_list
            self.assertEqual([row["id"] for row in inactive_rows],[male_pk])
            self.assertNotIn("reason",inactive_rows[0])
            self.assertNotIn("note",inactive_rows[0])
            reason_group=create_business_group(raw,"BN reason fixture","unit",[("person.view","state_reason")])
            wrong_reason=create_grant(raw,member.pk,reason_group,scope=Scope("unit",child))
            self.assertNotIn("reason",members(op_raw,adult,{"state":"inactive"})["page"].object_list[0])
            revoke_grant(raw,wrong_reason,"Wrong reason scope fixture")
            right_reason=create_grant(raw,member.pk,reason_group,scope=Scope("unit",adult))
            self.assertEqual(members(op_raw,adult,{"state":"inactive"})["page"].object_list[0]["reason"],"Fixture")
            revoke_grant(raw,right_reason,"Reason fixture complete")
            data={"effective_on":day,"address":"BN updated fixture address","phone":"","email":""}
            with self.assertRaises(ValidationError):
                preview_edit(op_raw,group_pk,"contact",{**data,"full_name":"Forbidden identity fixture"})
            proof=preview_edit(op_raw,group_pk,"contact",data)["token"]
            confirm_edit(op_raw,group_pk,"contact",data,proof)
            self.assertContains(client.get(profile,secure=True),"BN updated fixture address")
            self.assertContains(client.get(path,secure=True),"BN updated fixture address")
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=group_pk).full_name,"Group member fixture")
                self.assertEqual(Person.objects.get(pk=group_pk).address,"BN updated fixture address")
            self.assertContains(client.get(history,secure=True),"BN updated fixture address")
            self.assertNotContains(client.get(history,secure=True),"Women manual group")
            self.assertContains(client.get(path+"history/",secure=True),"Lịch sử thành viên")
            self.assertEqual(client.get(f"/units/departments/{women}/members/{group_pk}/history/",secure=True).status_code,403)
            # Multiple grants remain independent; no rights flow into an ungranted Ban.
            second_bn_grant=create_grant(raw,member.pk,bn_profile_group,scope=Scope("unit",child))
            self.assertEqual(client.get(path,secure=True).status_code,200)
            self.assertEqual(client.get(f"/units/departments/{child}/members/",secure=True).status_code,200)
            self.assertEqual(client.get(f"/units/departments/{women}/members/",secure=True).status_code,403)
            revoke_grant(raw,second_bn_grant,"End second Ban fixture")
            self.assertEqual(client.get(f"/units/departments/{child}/members/",secure=True).status_code,403)
            self.assertEqual(client.get(path,secure=True).status_code,200)
            response=client.post(path+"export/",{"gender":"female"},secure=True)
            self.assertEqual(response.status_code,200)
            from zipfile import ZipFile
            from io import BytesIO
            with ZipFile(BytesIO(response.content)) as book:
                sheet=book.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Group member fixture",sheet)
                self.assertNotIn("BN updated fixture address",sheet)
                self.assertNotIn("Male supplement fixture",sheet)
                self.assertNotIn("Women fixture",sheet)
            self.assertEqual(client.post(path+"export/",{"new_believer":"yes"},secure=True).status_code,403)
            contact_export=create_business_group(raw,"BN contact export fixture","unit",[("report.export","contact")])
            export_grant=create_grant(raw,member.pk,contact_export,scope=Scope("unit",adult))
            response=client.post(path+"export/",{"gender":"female"},secure=True)
            with ZipFile(BytesIO(response.content)) as book:
                self.assertIn("BN updated fixture address",book.read("xl/worksheets/sheet1.xml").decode())
            revoke_grant(raw,export_grant,"Fixture export done")
            church_grant=create_grant(raw,member.pk,gid)
            changed={"effective_on":day,"full_name":"Group member fixture","gender":"female","birth_date":"2015-01-01"}
            confirm_edit(op_raw,group_pk,"identity",changed,preview_edit(op_raw,group_pk,"identity",changed)["token"])
            later={**data,"address":"Later private BN address"}
            confirm_edit(op_raw,group_pk,"contact",later,preview_edit(op_raw,group_pk,"contact",later)["token"])
            revoke_grant(raw,church_grant,"Fixture transfer done")
            self.assertEqual(client.get(profile,secure=True).status_code,403)
            self.assertContains(client.get(history,secure=True),"BN updated fixture address")
            self.assertNotContains(client.get(history,secure=True),"Later private BN address")
            self.assertNotContains(client.get(history,secure=True),"Hồ sơ hiện tại")
            revoke_grant(raw,bn_grant,"Fixture BN rights done")
            self.assertEqual(client.get(history,secure=True).status_code,403)
            self.assertEqual(client.post(path+"export/",{},secure=True).status_code,403)
            narrow=create_business_group(raw,"History identity fixture","church",[("audit.view","history"),("person.view","identity")])
            narrow_grant=create_grant(raw,member.pk,narrow)
            self.assertNotContains(client.get(f"/people/{pk}/history/",secure=True),"New fixture address")
            self.assertNotContains(client.get(f"/people/{pk}/history/",secure=True),"Fixture reason")
            self.assertEqual(client.get(f"/people/{pk}/edit/contact/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/{pk}/edit/state/",secure=True).status_code,403)
            revoke_grant(raw,narrow_grant,"History fixture complete")
            # TC-TH-05b: list state and history are independent permissions;
            # identity search must not expose a reason or other field groups.
            list_right=create_business_group(raw,"State list fixture","church",[
                ("person.view","identity"),("person.view","state"),("person.search","identity")])
            list_grant=create_grant(raw,member.pk,list_right)
            # TC-TH-05a: omitting the state filter must not expose inactive or deceased members.
            default_list = client.get("/people/", secure=True)
            self.assertContains(default_list, "Group member fixture")
            self.assertNotContains(default_list, "Male supplement fixture")
            self.assertNotContains(default_list, "Edit person fixture")
            for state,expected in (("active",group_pk),("inactive",male_pk),("deceased",pk)):
                self.assertEqual([row["pk"] for row in list_people(op_raw,"",state,1)["page"].object_list],[expected])
                self.assertEqual(client.get(f"/people/{expected}/history/",secure=True).status_code,403)
            self.assertNotContains(client.get("/people/?state=inactive",secure=True),"Fixture reason")
            self.assertNotContains(client.get(f"/people/{male_pk}/",secure=True),"Fixture reason")
            self.assertEqual(client.get("/people/?new_believer=yes",secure=True).status_code,403)
            history_right=create_business_group(raw,"State history fixture","church",[("audit.view","history")])
            history_grant=create_grant(raw,member.pk,history_right)
            self.assertContains(client.get(f"/people/{pk}/history/",secure=True),"Qua đời")
            self.assertNotContains(client.get(f"/people/{pk}/history/",secure=True),"Fixture reason")
            revoke_grant(raw,history_grant,"State history fixture complete")
            self.assertEqual(client.get(f"/people/{pk}/history/",secure=True).status_code,403)
            revoke_grant(raw,list_grant,"State list fixture complete")
            # A returning inactive member keeps the old interval until the
            # authorized state transition, then uses the promoted rule set.
            from .models import AgeRule,AgeRuleVersion
            with tenant_transaction(tid):
                old_version=AgeRuleVersion.objects.get(state="current")
                old_rules=list(AgeRule.objects.filter(version=old_version).order_by("pk").values())
                old_link=BnMembership.objects.get(person_id=male_pk,valid_to__isnull=True,kind="primary")
                self.assertEqual(old_link.department_id,adult)
                old_version.state="retired"
                old_version.save(update_fields=["state"])
                number=AgeRuleVersion.objects.order_by("-number").values_list("number",flat=True).first()+1
                promoted=AgeRuleVersion.objects.create(tenant_id=tid,number=number,state="current",
                    effective_on=timezone.localdate(),retiring_department_ids=[adult])
                AgeRule.objects.create(tenant_id=tid,version=promoted,department_id=child,min_age=0)
            returning_grant=create_grant(raw,member.pk,gid)
            returning={"effective_on":day,"state":"active"}
            reviewed=preview_edit(op_raw,male_pk,"state",returning)
            with tenant_transaction(tid):
                self.assertIsNone(BnMembership.objects.get(pk=old_link.pk).valid_to)
            confirm_edit(op_raw,male_pk,"state",returning,reviewed["token"])
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=male_pk,kind="primary",valid_to__isnull=True).department_id,child)
                self.assertIsNotNone(BnMembership.objects.get(pk=old_link.pk).valid_to)
                self.assertEqual(list(AgeRule.objects.filter(version=old_version).order_by("pk").values()),old_rules)
                self.assertEqual(MemberState.objects.get(person_id=male_pk,valid_to__isnull=True).state,"active")
            revoke_grant(raw,returning_grant,"Retired band return fixture complete")
            # TC-TH-13d: no dedicated care/visitation module or routes in
            # the current MVP, only the approved spiritual classification.
            from django.apps import apps
            from django.urls import get_resolver,URLResolver
            from unicodedata import normalize,combining
            def route_strings(patterns):
                for pattern in patterns:
                    yield str(pattern.pattern)
                    if isinstance(pattern,URLResolver):
                        yield from route_strings(pattern.url_patterns)
                    else:
                        yield pattern.name or ""
            def words(value):
                return "".join(c for c in normalize("NFD",value.lower()) if not combining(c)).replace("đ","d").replace("_","-")
            for entry in list(route_strings(get_resolver().url_patterns))+[app.name for app in apps.get_app_configs()]:
                for excluded in ("pastoral-care","visitation","thăm-viếng","chăm-sóc","new-believer-care"):
                    self.assertNotIn(words(excluded),words(entry))
            self.assertEqual(client.get("/people/care/",secure=True).status_code,404)
            self.assertEqual(client.get("/people/visitation/",secure=True).status_code,404)

    def test_chi_phai_transfer_preview_lists_and_isolation(self):
        from django.core.exceptions import PermissionDenied, ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .chi_phai import confirm_bulk, confirm_move, preview_bulk, preview_move
        from .grants import create_business_group, create_grant, revoke_grant
        from .models import CpMembership, MemberState, OrganizationUnit, PersonVersion, AuditEvent
        from .organization import create_unit
        from datetime import date
        from finance.models import FinCategory, FinEntry, FinEntryRevision
        from finance.reports import fund_report
        from .people import confirm_intake, list_people, preview_intake

        owner, operator, other_owner = [self.pending("cp-move-fixture-" + x) for x in ("owner", "operator", "other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Branch church", "Fixture").request_id, owner.pk).tenant_id
            other_tid = activate_registration(begin_registration(other_owner.pk, "Other church", "Fixture").request_id, other_owner.pk).tenant_id
            with tenant_transaction(other_tid):
                foreign = OrganizationUnit.objects.create(tenant_id=other_tid, kind="cp", name="Foreign CP")
            now = timezone.now()
            day = timezone.localdate().isoformat()
            raw, digest = new_token()
            op_raw, op_digest = new_token()
            owner.refresh_from_db()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                                       created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id, operator.account_state, operator.is_active = tid, User.State.ACTIVE, True
                operator.save(update_fields=["active_tenant", "account_state", "is_active"])
                member = TenantAccount.objects.create(tenant_id=tid, account=operator, active=True)
            AuthSession.objects.create(account=operator, digest=op_digest, epoch=operator.session_epoch, created_at=now, last_seen=now)
            base = create_business_group(raw, "Branch viewer", "church", [
                ("org.view", ""), ("org.create", ""), ("person.create", ""),
                ("person.view", "identity"), ("person.view", "state"), ("audit.view", "history"),
            ])
            mover = create_business_group(raw, "Branch mover", "church", [("cp.allocate", ""), ("cp.transfer", "")])
            base_grant = create_grant(raw, member.pk, base)
            move_grant = create_grant(raw, member.pk, mover)
            first = create_unit(op_raw, "cp", {"name": "Branch One"})
            second = create_unit(op_raw, "cp", {"name": "Branch Two"})
            data = {"full_name": "Fixture member", "gender": "male", "address": "Fixture", "state": "active", "effective_on": day}
            pk = confirm_intake(op_raw, data, preview_intake(op_raw, data)["token"])

            def count(branch):
                return list_people(op_raw, "", "active", 1, str(branch))["page"].paginator.count

            def choice(branch):
                return {"branch": str(branch), "effective_on": day}

            self.assertEqual(count("outside"), 1)
            client = Client()
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.filter(kind="unit").count(),2)
                self.assertEqual(set(Fund.objects.filter(kind="unit").values_list("unit_id",flat=True)),{first,second})
                for unit_id,opening,amount in ((first,1000,300),(second,5000,700)):
                    fund=Fund.objects.get(unit_id=unit_id)
                    fund.start_date=date.fromisoformat(day)
                    fund.opening_amount=opening
                    fund.save(update_fields=["start_date","opening_amount"])
                    category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="CP receipt fixture")
                    receipt=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                        code="CP-RECEIPT",event_date=date.fromisoformat(day),amount=amount,method="cash",content="Fixture",creator=owner)
                    FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=receipt,category=category,
                        sequence=1,action="create",actor=owner)
                finance_models=(Fund,FinCategory,FinEntry,FinEntryRevision)
                finance_before={model:list(model.objects.order_by("pk").values()) for model in finance_models}
                fund_before=finance_before[Fund]
            client.cookies["echurch_auth"] = op_raw
            path = f"/people/{pk}/chi-phai/"
            self.assertContains(client.get(path, secure=True), "Branch One")
            response = client.post(path, choice(first), secure=True)
            self.assertContains(response, "Ngoài Chi Phái → Branch One")
            check_browser_settings(self,{"U06-preview":response},{"U06-preview":"Ngoài Chi Phái → Branch One"})
            token = response.context["preview"]["token"]
            self.assertEqual(count("outside"), 1)
            self.assertRedirects(client.post(path, {**choice(first), "preview": token}, secure=True),
                                 f"/people/{pk}/", fetch_redirect_response=False)
            self.assertEqual((count(first), count("outside")), (1, 0))
            same = preview_move(op_raw, pk, choice(first))
            self.assertFalse(confirm_move(op_raw, pk, choice(first), same["token"]))
            with self.assertRaises(ValidationError):
                preview_move(op_raw, pk, choice(foreign.pk))
            with self.assertRaises(PermissionDenied):
                count(foreign.pk)
            transfer = preview_move(op_raw, pk, choice(second))
            self.assertTrue(transfer["moving"])
            with self.assertRaises(ValidationError):
                confirm_move(op_raw, pk, choice(second), transfer["token"])
            self.assertTrue(confirm_move(op_raw, pk, choice(second), transfer["token"], confirmed=True))
            with self.assertRaises(ValidationError):
                confirm_move(op_raw, pk, choice(second), transfer["token"], confirmed=True)
            self.assertEqual((count(first), count(second)), (0, 1))
            back = preview_move(op_raw, pk, choice(first))
            with tenant_transaction(tid):
                OrganizationUnit.objects.filter(pk=first).update(active=False)
            with self.assertRaises(ValidationError):
                confirm_move(op_raw, pk, choice(first), back["token"], confirmed=True)
            outbound = preview_move(op_raw, pk, choice(""))
            self.assertTrue(confirm_move(op_raw, pk, choice(""), outbound["token"], confirmed=True))
            self.assertEqual((count(second), count("outside")), (0, 1))
            self.assertContains(client.get(f"/people/{pk}/history/", secure=True), "Branch Two")
            with tenant_transaction(tid):
                self.assertEqual(CpMembership.objects.filter(person_id=pk).count(), 2)
                self.assertFalse(CpMembership.objects.filter(person_id=pk, valid_to__isnull=True).exists())
                self.assertEqual(PersonVersion.objects.filter(person_id=pk, action__in=["cp.allocate", "cp.transfer"]).count(), 3)
                events=list(AuditEvent.objects.filter(object_kind="person", object_id=str(pk),
                    action__in=["cp.allocate", "cp.transfer"]).order_by("pk"))
                self.assertEqual([(e.action,e.before["branch_id"],e.after["branch_id"]) for e in events],
                    [("cp.allocate",None,first),("cp.transfer",first,second),("cp.transfer",second,None)])
                for event in events:
                    self.assertEqual((event.tenant_id,event.actor_id,event.result),(tid,operator.pk,"success"))
                    self.assertGreaterEqual(event.created_at,now)
                    self.assertEqual(event.after,{"branch_id":event.after["branch_id"],"effective_on":day})
                    self.assertNotIn(op_raw,repr((event.before,event.after,event.reason)))
                self.assertEqual(MemberState.objects.get(person_id=pk, valid_to__isnull=True).state, "active")
                self.assertEqual(list(Fund.objects.order_by("pk").values()),fund_before)
                for model in finance_models:
                    self.assertEqual(list(model.objects.order_by("pk").values()),finance_before[model])
                self.assertEqual(Fund.objects.filter(kind="unit").count(),2)
            data["full_name"] = "Another member fixture"
            pk2 = confirm_intake(op_raw, data, preview_intake(op_raw, data)["token"])
            selected = [str(pk), str(pk2)]
            bulk_path = "/people/chi-phai/bulk/"
            self.assertContains(client.get(bulk_path, secure=True), "Another member fixture")
            invalid = preview_bulk(op_raw, [str(pk), str(2**62)], choice(second))
            self.assertIsNone(invalid["token"])
            self.assertNotIn("name", invalid["rows"][-1])
            with self.assertRaises(ValidationError):
                preview_bulk(op_raw, [str(pk)] * 2, choice(second))
            review = client.post(bulk_path, {**choice(second), "member": selected}, secure=True)
            self.assertContains(review, "Xem trước, chưa lưu")
            self.assertEqual(count("outside"), 2)
            proof = review.context["preview"]["token"]
            result = client.post(bulk_path, {**choice(second), "member": selected, "preview": proof}, secure=True)
            self.assertContains(result, "Đã lưu Ngoài Chi Phái → Branch Two", count=2)
            self.assertEqual((count(second), count("outside")), (2, 0))
            with self.assertRaises(ValidationError):
                confirm_bulk(op_raw, selected, choice(second), proof)
            same_batch = preview_bulk(op_raw, selected, choice(second))
            self.assertTrue(all(not row["saved"] for row in confirm_bulk(op_raw, selected, choice(second), same_batch["token"])))
            moving_batch = preview_bulk(op_raw, selected, choice(""))
            with self.assertRaises(ValidationError):
                confirm_bulk(op_raw, selected, choice(""), moving_batch["token"])
            one = preview_move(op_raw, pk2, choice(""))
            self.assertTrue(confirm_move(op_raw, pk2, choice(""), one["token"], confirmed=True))
            with self.assertRaises(ValidationError):
                confirm_bulk(op_raw, selected, choice(""), moving_batch["token"], confirmed=True)
            self.assertEqual((count(second), count("outside")), (1, 1))
            rest = preview_bulk(op_raw, selected, choice(""))
            results = confirm_bulk(op_raw, selected, choice(""), rest["token"], confirmed=True)
            self.assertEqual(sum(row["saved"] for row in results), 1)
            self.assertEqual((count(second), count("outside")), (0, 2))

            # Scoped grants never expose another branch or Ngoài Chi Phái.
            from .scope_policy import Scope
            from .people import person_detail, preview_edit, confirm_edit
            place = preview_move(op_raw, pk, choice(second))
            self.assertTrue(confirm_move(op_raw, pk, choice(second), place["token"]))
            scoped_group = create_business_group(raw, "CP scoped fixture", "unit", [
                ("person.view", "identity"), ("person.view", "state"), ("person.view", "contact"),
                ("person.search", "identity"), ("person.edit_contact", "contact"), ("org.view", ""),
            ])
            scoped_grant = create_grant(raw, member.pk, scoped_group, scope=Scope("unit", second))
            denied = preview_move(op_raw, pk2, choice(second))
            revoke_grant(raw, move_grant, "Removed fixture permission")
            with self.assertRaises(PermissionDenied):
                confirm_move(op_raw, pk2, choice(second), denied["token"])
            self.assertEqual(count("outside"), 1)
            # A third member belongs to a different active CP.
            third = create_unit(op_raw, "cp", {"name":"Branch Three"})
            data["full_name"] = "Third scoped fixture"
            pk3 = confirm_intake(op_raw, data, preview_intake(op_raw, data)["token"])
            # Temporarily use a separate church mover grant to establish fixtures.
            fixture_grant = create_grant(raw, member.pk, mover)
            initial = preview_move(op_raw, pk3, choice(third))
            self.assertTrue(confirm_move(op_raw, pk3, choice(third), initial["token"]))
            revoke_grant(raw, fixture_grant, "Fixture setup complete")
            revoke_grant(raw, base_grant, "Keep CP scope only")
            with tenant_transaction(tid):
                allowed_fund=Fund.objects.get(unit_id=second)
                denied_fund=Fund.objects.get(unit_id=third)
                report_group=PermissionGroup.objects.create(tenant_id=tid,name="CP fund monitor fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=report_group,action_code="finance.monitor",field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=report_group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=allowed_fund)
            self.assertEqual(fund_report(op_raw,allowed_fund.pk,date.fromisoformat(day),date.fromisoformat(day))["totals"]["closing"],5700)
            with self.assertRaises(PermissionDenied):
                fund_report(op_raw,denied_fund.pk,date.fromisoformat(day),date.fromisoformat(day))
            self.assertEqual(count(second), 1)
            self.assertEqual(list_people(op_raw, "Another", "active", 1)["page"].paginator.count, 0)
            from django.test.utils import CaptureQueriesContext
            with CaptureQueriesContext(connection) as scoped_queries:
                scoped_list = list_people(op_raw, "", "active", 1)
            self.assertEqual(scoped_list["page"].paginator.count, 1)
            self.assertNotIn("new_believer", scoped_list["page"].object_list[0])
            from .models import NewBelieverPeriod
            # The mandatory RLS catalog guard mentions all tenant table names.
            # Match actual reads of spiritual rows, not the pg_class guard.
            table_read = f'FROM "{NewBelieverPeriod._meta.db_table}"'
            self.assertFalse(any(table_read in query["sql"] for query in scoped_queries))
            for branch in ("outside", str(first), str(foreign.pk)):
                with self.assertRaises(PermissionDenied):
                    count(branch)
            self.assertContains(client.get(f"/people/{pk}/", secure=True), "Fixture member")
            self.assertNotContains(client.get(f"/people/{pk}/", secure=True), "Ngày tin Chúa")
            self.assertEqual(client.get(f"/people/{pk2}/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/people/{pk}/edit/identity/", secure=True).status_code, 403)
            contact = {"address":"New fixture address", "phone":"", "email":"", "effective_on":day,
                       "correction_reason":""}
            proof = preview_edit(op_raw, pk, "contact", contact)
            self.assertEqual(confirm_edit(op_raw, pk, "contact", contact, proof["token"]), pk)
            self.assertIn(("Địa chỉ", "New fixture address"), person_detail(op_raw, pk)["fields"])
            self.assertContains(client.get("/people/",secure=True), "New fixture address")
            self.assertNotContains(client.get("/people/",secure=True), "Third scoped fixture")
            self.assertEqual(list_people(op_raw,"","active",1,gender="male")["page"].paginator.count,1)
            self.assertEqual(client.get("/people/?new_believer=no",secure=True).status_code,403)
            self.assertEqual(list_people(op_raw,"","active",1,age_min="0")["page"].paginator.count,0)
            from io import BytesIO
            from zipfile import ZipFile
            export_group = create_business_group(raw, "CP export fixture", "unit", [
                ("report.export", ""), ("report.export", "identity"), ("report.export", "state")])
            wrong_export = create_grant(raw, member.pk, export_group, scope=Scope("unit", third))
            self.assertEqual(client.post("/people/export/", {}, secure=True).status_code,403)
            revoke_grant(raw, wrong_export, "Wrong scope")
            cp_export = create_grant(raw, member.pk, export_group, scope=Scope("unit", second))
            response=client.post("/people/export/", {}, secure=True)
            self.assertEqual(response.status_code,200)
            with ZipFile(BytesIO(response.content)) as workbook:
                sheet=workbook.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Fixture member",sheet)
                self.assertNotIn("Third scoped fixture",sheet)
                self.assertNotIn("Another member fixture",sheet)
                self.assertNotIn("New fixture address",sheet)
            self.assertEqual(client.post("/people/export/",{"branch":str(third)},secure=True).status_code,403)
            self.assertEqual(client.post("/people/export/",{"branch":"outside"},secure=True).status_code,403)
            filtered=client.post("/people/export/",{"branch":str(second),"q":"Fixture member","state":"active"},secure=True)
            self.assertEqual(filtered.status_code,200)
            with ZipFile(BytesIO(filtered.content)) as book:
                sheet=book.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Fixture member",sheet)
                self.assertNotIn("Third scoped fixture",sheet)
                self.assertNotIn("Another member fixture",sheet)
            denied_rows=client.post("/people/export/",{"branch":str(second),"q":"Third scoped fixture"},secure=True)
            self.assertEqual(denied_rows.status_code,200)
            with ZipFile(BytesIO(denied_rows.content)) as book:
                self.assertNotIn("Third scoped fixture",book.read("xl/worksheets/sheet1.xml").decode())
            revoke_grant(raw, cp_export, "Remove CP export")
            self.assertEqual(client.post("/people/export/",{},secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/{pk}/history/", secure=True).status_code, 403)
            history_group = create_business_group(raw, "CP scoped history fixture", "unit", [("audit.view", "history")])
            wrong_scope_history = create_grant(raw, member.pk, history_group, scope=Scope("unit", third))
            self.assertEqual(client.get(f"/people/{pk}/history/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/people/{pk3}/history/", secure=True).status_code, 403)
            revoke_grant(raw, wrong_scope_history, "No cross-scope combination")
            history_grant = create_grant(raw, member.pk, history_group, scope=Scope("unit", second))
            history_path = f"/people/chi-phai/history/{second}/"
            self.assertContains(client.get(f"/people/{pk}/history/", secure=True), "New fixture address")
            self.assertNotContains(client.get(f"/people/{pk}/history/", secure=True), "Branch One")
            self.assertNotContains(client.get(f"/people/{pk}/history/", secure=True), "Ngày tin Chúa")
            self.assertContains(client.get(history_path, secure=True), "Lịch sử thành viên")
            self.assertEqual(client.get(f"/people/chi-phai/history/{third}/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/people/{pk3}/history/", secure=True).status_code, 403)
            with self.assertRaises(PermissionDenied):
                preview_edit(op_raw, pk2, "contact", contact)
            from .chi_phai import pick_members, preview_scoped, confirm_scoped
            scoped_move_group = create_business_group(raw, "CP scoped mover fixture", "unit", [
                ("cp.allocate", ""), ("cp.transfer", ""),
            ])
            scoped_move_grant = create_grant(raw, member.pk, scoped_move_group, scope=Scope("unit", second))
            scoped_path = f"/people/chi-phai/scope/{second}/"
            self.assertContains(client.get(scoped_path, secure=True), "Branch Two")
            self.assertEqual(client.get(f"/people/chi-phai/scope/{first}/", secure=True).status_code, 403)
            self.assertEqual(pick_members(op_raw, second, "Another"), [])
            picked = pick_members(op_raw, second, "Another member fixture")
            self.assertEqual(len(picked), 1)
            self.assertEqual(set(picked[0]), {"name", "code", "selection"})
            multiple = pick_members(op_raw, second, "Fixture member\nAnother member fixture")
            self.assertEqual({row["name"] for row in multiple}, {"Fixture member", "Another member fixture"})
            page = client.post(scoped_path, {"stage":"pick", "q":"Another member fixture"}, secure=True)
            self.assertContains(page, "Another member fixture")
            self.assertNotContains(page, "New fixture address")
            self.assertEqual(client.get(f"/people/{pk2}/", secure=True).status_code, 403)
            selected_cp = [picked[0]["selection"]]
            inbound = {"direction":"in", "effective_on":day}
            outbound = {"direction":"out", "effective_on":day}
            with self.assertRaises(PermissionDenied):
                preview_scoped(op_raw, second, selected_cp, outbound)
            page = client.post(scoped_path, {"stage":"preview", "member":selected_cp, **inbound}, secure=True)
            self.assertContains(page, "Ngoài Chi Phái → Branch Two")
            preview = page.context["preview"]
            self.assertEqual(count(second), 1)
            result = client.post(scoped_path, {"stage":"confirm", "member":selected_cp, **inbound, "preview":preview["token"]}, secure=True)
            self.assertContains(result, "Đã lưu Ngoài Chi Phái → Branch Two")
            self.assertEqual(count(second), 2)
            with self.assertRaises(PermissionDenied):
                confirm_scoped(op_raw, second, selected_cp, inbound, preview["token"])
            self.assertContains(client.get(f"/people/{pk2}/", secure=True), "Another member fixture")
            leave = preview_scoped(op_raw, second, selected_cp, outbound)
            with self.assertRaises(ValidationError):
                confirm_scoped(op_raw, second, selected_cp, outbound, leave["token"])
            self.assertTrue(confirm_scoped(op_raw, second, selected_cp, outbound, leave["token"], True)[0]["saved"])
            self.assertEqual(client.get(f"/people/{pk2}/", secure=True).status_code, 403)
            self.assertEqual(client.get(f"/people/{pk3}/", secure=True).status_code, 403)
            third_pick = pick_members(op_raw, second, "Third scoped fixture")
            self.assertEqual(len(third_pick), 1)
            third_selection = [third_pick[0]["selection"]]
            self.assertEqual(client.get(f"/people/chi-phai/scope/{third}/", secure=True).status_code, 403)
            move_third = preview_scoped(op_raw, second, third_selection, inbound)
            self.assertTrue(move_third["moving"])
            self.assertEqual(move_third["rows"][0]["old"], "Branch Three")
            with self.assertRaises(ValidationError):
                confirm_scoped(op_raw, second, third_selection, inbound, move_third["token"])
            self.assertTrue(confirm_scoped(op_raw, second, third_selection, inbound, move_third["token"], True)[0]["saved"])
            self.assertEqual(count(second), 2)
            third_leave = preview_scoped(op_raw, second, third_selection, outbound)
            self.assertTrue(confirm_scoped(op_raw, second, third_selection, outbound, third_leave["token"], True)[0]["saved"])
            self.assertEqual(client.get(f"/people/{pk3}/", secure=True).status_code, 403)
            # Historical membership survives leaving, but subsequent profile edits
            # and the other branch's name must not become visible.
            former = client.get(f"/people/{pk3}/history/", secure=True)
            self.assertContains(former, "Branch Two")
            self.assertNotContains(former, "Branch Three")
            self.assertNotContains(former, "Hồ sơ hiện tại")
            self.assertContains(client.get(history_path, secure=True), f"/people/{pk3}/history/")
            church_contact = create_business_group(raw, "Church contact fixture", "church", [
                ("person.view", "contact"), ("person.edit_contact", "contact")])
            contact_grant = create_grant(raw, member.pk, church_contact)
            changed = {**contact, "address":"Later private contact"}
            proof = preview_edit(op_raw, pk3, "contact", changed)
            confirm_edit(op_raw, pk3, "contact", changed, proof["token"])
            revoke_grant(raw, contact_grant, "Fixture setup complete")
            self.assertNotContains(client.get(f"/people/{pk3}/history/", secure=True), "Later private contact")
            from .people import person_history
            historical=person_history(op_raw,pk3,1)
            self.assertFalse(historical.can_current)
            self.assertTrue(historical.partial_scope)
            self.assertTrue(historical.object_list)
            for event in historical.object_list:
                self.assertIsNotNone(event["recorded"])
                self.assertIsNotNone(event["effective"])
                self.assertNotIn("Branch Three",repr(event["fields"]))
                self.assertNotIn("Later private contact",repr(event["fields"]))
            self.assertEqual(client.get(f"/people/{pk3}/edit/contact/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/{pk3}/",secure=True).status_code,403)
            revoke_grant(raw, history_grant, "Remove CP history")
            self.assertEqual(client.get(f"/people/{pk3}/history/", secure=True).status_code, 403)
            self.assertEqual(client.get(history_path, secure=True).status_code, 403)
            pending = preview_scoped(op_raw, second, selected_cp, inbound)
            revoke_grant(raw, scoped_move_grant, "Remove CP move access")
            with self.assertRaises(PermissionDenied):
                confirm_scoped(op_raw, second, selected_cp, inbound, pending["token"])
            self.assertEqual(count(second), 1)
            revoke_grant(raw, scoped_grant, "Remove CP access")
            with self.assertRaises(PermissionDenied):
                person_detail(op_raw, pk)
            with self.assertRaises(PermissionDenied):
                list_people(op_raw, "", "active", 1)


    def test_base_attendance_independent_scopes_and_death(self):
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token, normalize_identity
        from .base_attendance import pick_person, preview_move, confirm_move, list_attendance
        from .grants import create_business_group, create_grant, revoke_grant
        from .models import BaseAttendance, Person, PersonCapacity, MemberState, OrganizationUnit
        from .organization import create_unit
        from .people import confirm_intake, preview_intake, preview_edit, confirm_edit, list_people
        from .scope_policy import Scope

        owner,operator,other_owner=[self.pending("attendance-fixture-"+s) for s in ("owner","operator","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Attendance church","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Foreign attendance church","Fixture").request_id,other_owner.pk).tenant_id
            now=timezone.now()
            day=timezone.localdate().isoformat()
            raw,digest=new_token()
            op_raw,op_digest=new_token()
            owner.refresh_from_db()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=OrganizationUnit.objects.create(tenant_id=other,kind="hn",name="Foreign base fixture")
                foreign_person=Person.objects.create(tenant_id=other,full_name="Foreign person fixture",normalized_name="foreign person fixture")
                PersonCapacity.objects.create(tenant_id=other,person=foreign_person,kind="external",valid_from=timezone.localdate(),actor_id=other_owner.pk)
            with tenant_transaction(tid):
                operator.active_tenant_id,operator.account_state,operator.is_active=tid,User.State.ACTIVE,True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            rights=[("org.view",""),("person.view","identity"),("person.view","state"),("person.search","identity"),("base.attendance",""),("audit.view","history")]
            church_group=create_business_group(raw,"Attendance church fixture","church",rights+[
                ("org.create",""),("person.create",""),("person.view","contact"),("person.view","state_reason"),
                ("person.edit_state","state"),("person.edit_state","state_reason")])
            church_grant=create_grant(raw,member.pk,church_group)
            hn=create_unit(op_raw,"hn",{"name":"HN fixture"})
            dn=create_unit(op_raw,"dn",{"name":"DN fixture"})
            cp=create_unit(op_raw,"cp",{"name":"CP unrelated fixture"})
            data={"full_name":"Attendance member fixture","gender":"female","address":"Private attendance address","state":"active","effective_on":day}
            pk=confirm_intake(op_raw,data,preview_intake(op_raw,data)["token"])
            with tenant_transaction(tid):
                external=Person.objects.create(tenant_id=tid,full_name="External attendance fixture",normalized_name=normalize_identity("External attendance fixture"))
                PersonCapacity.objects.create(tenant_id=tid,person=external,kind="external",valid_from=timezone.localdate(),actor_id=owner.pk)
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            path=f"/units/{hn}/attendance/"
            join={"operation":"join","effective_on":day,"note":"Fixture start"}
            leave={"operation":"leave","effective_on":day,"note":"Fixture leave"}
            self.assertContains(client.get(f"/units/{hn}/",secure=True),"Danh sách người sinh hoạt")
            self.assertEqual(client.get(f"/units/{cp}/attendance/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/units/{foreign.pk}/attendance/",secure=True).status_code,403)
            self.assertEqual(pick_person(op_raw,hn,"Foreign person fixture"),[])
            def move(unit,name,data):
                selection=pick_person(op_raw,unit,name)[0]["selection"]
                proof=preview_move(op_raw,unit,selection,data)["token"]
                return confirm_move(op_raw,unit,selection,data,proof)
            selection=pick_person(op_raw,hn,"Attendance member fixture")[0]["selection"]
            proof=preview_move(op_raw,hn,selection,join)["token"]
            with tenant_transaction(tid):
                self.assertFalse(BaseAttendance.objects.exists())
            confirm_move(op_raw,hn,selection,join,proof)
            with self.assertRaises(ValidationError):
                confirm_move(op_raw,hn,selection,join,proof)
            move(dn,"Attendance member fixture",join)
            move(hn,"External attendance fixture",join)
            self.assertEqual(list_attendance(op_raw,hn,{})["page"].paginator.count,2)
            self.assertEqual(list_attendance(op_raw,hn,{"capacity":"external"})["page"].paginator.count,1)
            self.assertEqual(list_people(op_raw,"","active",1)["page"].paginator.count,1)
            # TC-TH-08a/b: official and external projections use one source,
            # but external attendance does not increase official totals.
            roster=list_attendance(op_raw,hn,{})["page"].object_list
            self.assertEqual({row["id"]:row["official"] for row in roster},{pk:True,external.pk:False})
            self.assertEqual([row["id"] for row in list_attendance(op_raw,hn,{"capacity":"official"})["page"].object_list],[pk])
            self.assertEqual([row["pk"] for row in list_people(op_raw,"","active",1)["page"].object_list],[pk])
            move(hn,"Attendance member fixture",leave)
            self.assertEqual(list_attendance(op_raw,hn,{"state":"inactive"})["page"].paginator.count,1)
            self.assertNotContains(client.get(path+"?state=inactive",secure=True),"Private attendance address")
            self.assertContains(client.get(path+"?state=inactive",secure=True),"Attendance member fixture")
            self.assertEqual(list_attendance(op_raw,dn,{})["page"].paginator.count,1)
            with tenant_transaction(tid):
                self.assertEqual(MemberState.objects.get(person_id=pk,valid_to__isnull=True).state,"active")
            move(hn,"Attendance member fixture",join)
            self.assertEqual(list_attendance(op_raw,hn,{"state":"inactive"})["page"].paginator.count,0)
            self.assertContains(client.get(path+str(pk)+"/history/",secure=True),"Fixture leave")
            revoke_grant(raw,church_grant,"Fixture restrict")
            scoped_group=create_business_group(raw,"Attendance unit fixture","unit",rights)
            scoped_grant=create_grant(raw,member.pk,scoped_group,scope=Scope("unit",hn))
            self.assertContains(client.get(path,secure=True),"Attendance member fixture")
            self.assertNotContains(client.get(path,secure=True),"Private attendance address")
            self.assertNotContains(client.get(path+str(pk)+"/history/",secure=True),"Fixture leave")
            self.assertContains(client.get(f"/people/{pk}/",secure=True),"Attendance member fixture")
            self.assertNotContains(client.get(f"/people/{pk}/",secure=True),"Private attendance address")
            self.assertEqual(client.get(f"/people/{pk}/edit/contact/",secure=True).status_code,403)
            # TC-USR-04b: exact base rights cannot create official people or open merge.
            with tenant_transaction(tid):
                people_before=list(Person.objects.order_by("pk").values())
            with self.assertRaises(PermissionDenied):
                preview_intake(op_raw,dict(data,full_name="Denied unit intake fixture"))
            self.assertEqual(client.get(f"/people/{pk}/merge/",secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertEqual(list(Person.objects.order_by("pk").values()),people_before)
            # Unit manager cannot edit official church state, even with
            # state visibility and valid attendance rights.
            state_change={"effective_on":day,"state":"inactive","reason":"Forbidden unit fixture"}
            self.assertEqual(client.get(f"/people/{pk}/edit/state/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                preview_edit(op_raw,pk,"state",state_change)
            with tenant_transaction(tid):
                self.assertEqual(MemberState.objects.get(person_id=pk,valid_to__isnull=True).state,"active")
            self.assertEqual(client.post(path+"export/",{},secure=True).status_code,403)
            self.assertContains(client.get(path+f"external/{external.pk}/",secure=True),"External attendance fixture")
            self.assertEqual(client.get(f"/units/{dn}/attendance/external/{external.pk}/",secure=True).status_code,403)
            export_group=create_business_group(raw,"Base export fixture","unit",rights+[
                ("person.view","contact"),("person.edit_contact","contact"),("report.export",""),
                ("report.export","identity"),("report.export","state"),("report.export","contact")])
            export_grant=create_grant(raw,member.pk,export_group,scope=Scope("unit",hn))
            self.assertContains(client.get(f"/people/{pk}/",secure=True),"Private attendance address")
            self.assertEqual(client.get(f"/people/{pk}/edit/identity/",secure=True).status_code,403)
            change={"address":"Updated base contact fixture","phone":"","email":"","effective_on":day}
            token=preview_edit(op_raw,pk,"contact",change)["token"]
            confirm_edit(op_raw,pk,"contact",change,token)
            self.assertContains(client.get(path+str(pk)+"/history/",secure=True),"Updated base contact fixture")
            from zipfile import ZipFile
            from io import BytesIO
            exported=client.post(path+"export/",{"capacity":"official"},secure=True)
            self.assertEqual(exported.status_code,200)
            with ZipFile(BytesIO(exported.content)) as archive:
                sheet=archive.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Updated base contact fixture",sheet)
                self.assertNotIn("External attendance fixture",sheet)
            self.assertEqual(client.post(f"/units/{dn}/attendance/export/",{},secure=True).status_code,403)
            move(hn,"Attendance member fixture",leave)
            self.assertEqual(client.get(f"/people/{pk}/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/{pk}/edit/contact/",secure=True).status_code,403)
            self.assertContains(client.get(path+str(pk)+"/history/",secure=True),"Updated base contact fixture")
            move(hn,"Attendance member fixture",join)
            revoke_grant(raw,export_grant,"Fixture revoke export")

            self.assertEqual(client.get(f"/units/{dn}/attendance/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/units/{dn}/attendance/{pk}/history/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                preview_move(op_raw,dn,selection,leave)
            selected=pick_person(op_raw,hn,"Attendance member fixture")[0]["selection"]
            proof=preview_move(op_raw,hn,selected,leave)["token"]
            revoke_grant(raw,scoped_grant,"Fixture revoke")
            with self.assertRaises(PermissionDenied):
                confirm_move(op_raw,hn,selected,leave,proof)
            church_grant=create_grant(raw,member.pk,church_group)
            state={"state":"deceased","reason":"","note":"","effective_on":day}
            proof=preview_edit(op_raw,pk,"state",state)["token"]
            confirm_edit(op_raw,pk,"state",state,proof)
            self.assertEqual(list_attendance(op_raw,hn,{"capacity":"official"})["page"].paginator.count,0)
            self.assertEqual(list_attendance(op_raw,dn,{})["page"].paginator.count,0)
            self.assertEqual(list_attendance(op_raw,dn,{"state":"inactive"})["page"].paginator.count,1)
            self.assertEqual(pick_person(op_raw,hn,"Attendance member fixture"),[])
            with tenant_transaction(tid):
                self.assertEqual(BaseAttendance.objects.filter(person_id=pk).count(),4)
                self.assertFalse(BaseAttendance.objects.filter(person_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(BaseAttendance.objects.filter(person_id=external.pk,valid_to__isnull=True).count(),1)
            with tenant_transaction(other):
                self.assertFalse(BaseAttendance.objects.exists())
            from .external_people import preview_external, confirm_external, preview_promotion, confirm_promotion
            rights_group=create_business_group(raw,"External profile fixture","unit",rights+[
                ("person.external_manage",""),("person.view","contact"),("person.edit_contact","contact"),("person.view","state_reason")])
            revoke_grant(raw,church_grant,"External fixture restrict")
            ext_grant=create_grant(raw,member.pk,rights_group,scope=Scope("unit",hn))
            ext_path=path+"external/create/"
            ext_data={"full_name":"New external fixture","effective_on":day}
            self.assertContains(client.get(ext_path,secure=True),"Tạo hồ sơ bổ sung")
            with self.assertRaises(ValidationError):
                preview_external(op_raw,hn,None,{**ext_data,"full_name":""})
            self.assertEqual(pick_person(op_raw,hn,"Foreign person fixture"),[])
            with self.assertRaises(PermissionDenied):
                preview_external(op_raw,hn,foreign_person.pk,ext_data)
            preview=preview_external(op_raw,hn,None,ext_data)
            with tenant_transaction(tid):
                self.assertFalse(Person.objects.filter(full_name="New external fixture").exists())
            new_pk=confirm_external(op_raw,hn,None,ext_data,preview["token"])
            with tenant_transaction(tid):
                p=Person.objects.get(pk=new_pk)
                self.assertEqual((p.gender,p.address,p.phone,p.external_church,p.note),("","","","",""))
                self.assertIsNone(p.birth_date)
                self.assertIsNone(p.member_code)
                self.assertEqual(PersonCapacity.objects.get(person=p,valid_to__isnull=True).kind,"external")
                self.assertFalse(MemberState.objects.filter(person=p).exists())
            with self.assertRaises(ValidationError):
                confirm_external(op_raw,hn,None,ext_data,preview["token"])
            self.assertEqual(list_attendance(op_raw,hn,{"capacity":"external"})["page"].paginator.count,2)
            with self.assertRaises(PermissionDenied):
                preview_external(op_raw,dn,new_pk,ext_data)
            with self.assertRaises(PermissionDenied):
                preview_promotion(op_raw,new_pk,data)
            self.assertEqual(client.get(f"/people/external/{new_pk}/promote/",secure=True).status_code,403)
            duplicate=preview_external(op_raw,hn,None,ext_data)
            self.assertTrue(duplicate["suspected"])
            with self.assertRaises(ValidationError):
                confirm_external(op_raw,hn,None,ext_data,duplicate["token"],True)
            edit_data={**ext_data,"address":"External address fixture","phone":"0123456789","external_church":"Other church text"}
            proof=preview_external(op_raw,hn,new_pk,edit_data)["token"]
            confirm_external(op_raw,hn,new_pk,edit_data,proof)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=new_pk).address,"External address fixture")
                self.assertIsNone(Person.objects.get(pk=new_pk).member_code)
            revoke_grant(raw,ext_grant,"External fixture restrict")
            church_grant=create_grant(raw,member.pk,church_group)
            promote_group=create_business_group(raw,"Promote fixture","church",[("person.external_manage",""),("person.change_capacity",""),("cp.allocate",""),
                ("org.update",""),("age.configure",""),("person.view","spiritual"),("person.edit_spiritual","spiritual")])
            promote_grant=create_grant(raw,member.pk,promote_group)
            with self.assertRaises(PermissionDenied):
                preview_promotion(op_raw,foreign_person.pk,data)
            from .external_people import external_list
            self.assertEqual(external_list(op_raw,{"q":"Foreign person fixture"})["page"].paginator.count,0)
            with tenant_transaction(tid):
                before_people=list(Person.objects.order_by("pk").values())
            move(dn,"New external fixture",join)
            with tenant_transaction(tid):
                self.assertEqual(list(Person.objects.order_by("pk").values()),before_people)
                self.assertEqual(set(BaseAttendance.objects.filter(person_id=new_pk,valid_to__isnull=True).values_list("unit_id",flat=True)),{hn,dn})
            self.assertEqual([row["id"] for row in list_attendance(op_raw,dn,{"capacity":"external"})["page"].object_list],[new_pk])
            from .departments import create_department, create_subgroup, overview, confirm_initial
            from .models import BnMembership, SubgroupMembership, NewBelieverPeriod
            dept=create_department(op_raw,{"name":"Capacity age fixture","mode":"age","min_age":0})
            subgroup=create_subgroup(op_raw,dept,{"name":"Capacity subgroup fixture","mode":"age","min_age":0})
            confirm_initial(op_raw,overview(op_raw)["snapshot"])
            official={"full_name":"New external fixture","gender":"female","address":"External address fixture","phone":"0123456789","effective_on":day,"state":"active","branch":str(cp),
                      "birth_date":"2000-01-01"}
            first_intake={**official,"belief_date":"2025-01-01","new_believer":"on"}
            with self.assertRaises(ValidationError):
                preview_promotion(op_raw,new_pk,{**official,"address":""})
            impact_promotion=preview_promotion(op_raw,new_pk,first_intake)
            self.assertIn(("Ban chính dự kiến","Capacity age fixture"),impact_promotion["allocation_labels"])
            self.assertIn(("Ban con dự kiến","Capacity subgroup fixture"),impact_promotion["allocation_labels"])
            self.assertFalse(impact_promotion["allocation_warning"])
            proof=impact_promotion["token"]
            revoke_grant(raw,promote_grant,"Fixture revoke before promotion")
            with self.assertRaises(PermissionDenied):
                confirm_promotion(op_raw,new_pk,first_intake,proof)
            promote_grant=create_grant(raw,member.pk,promote_group)
            self.assertContains(client.get(f"/people/external/{new_pk}/promote/",secure=True),"Tiếp nhận Tín Hữu chính thức")
            self.assertEqual(confirm_promotion(op_raw,new_pk,first_intake,preview_promotion(op_raw,new_pk,first_intake)["token"]),new_pk)
            with tenant_transaction(tid):
                self.assertTrue(Person.objects.get(pk=new_pk).member_code.startswith("TH-"))
                self.assertEqual(PersonCapacity.objects.filter(person_id=new_pk).count(),2)
                self.assertEqual(PersonCapacity.objects.get(person_id=new_pk,valid_to__isnull=True).kind,"official")
                self.assertEqual(BaseAttendance.objects.filter(person_id=new_pk,valid_to__isnull=True).count(),2)
            self.assertEqual(list_people(op_raw,"","active",1)["page"].paginator.count,1)
            self.assertEqual(list_attendance(op_raw,dn,{"capacity":"official"})["page"].paginator.count,1)
            with self.assertRaises(PermissionDenied):
                confirm_promotion(op_raw,new_pk,official,proof)
            from .external_people import preview_demotion,confirm_demotion
            from .models import CpMembership,PersonVersion
            demote={"effective_on":day,"confirmed":"on"}
            with self.assertRaises(ValidationError):
                preview_demotion(op_raw,new_pk,demote)
            with tenant_transaction(tid):
                original_code=Person.objects.get(pk=new_pk).member_code
                self.assertEqual(BnMembership.objects.get(person_id=new_pk,valid_to__isnull=True).department_id,dept)
                self.assertEqual(SubgroupMembership.objects.get(person_id=new_pk,valid_to__isnull=True).subgroup_id,subgroup)
            from .families import preview as preview_family,confirm as confirm_family
            from .models import Family,FamilyMember,FamilyRepresentative
            family_group=create_business_group(raw,"Capacity family fixture","church",[
                ("person.view","family"),("family.view","family"),("family.manage","family"),("person.search","identity"),
                ("report.view",""),("family.stats","family")])
            family_grant=create_grant(raw,member.pk,family_group)
            family_data={"name":"Capacity family fixture","declaration":"unknown","roster":original_code+" | representative"}
            family_pk=confirm_family(op_raw,None,family_data,preview_family(op_raw,None,family_data)["token"])
            # TC-STAT-09m: count the household while its sole official member remains eligible.
            from .families import family_summary
            from .models import FamilyVersion
            before=family_summary(op_raw,state="all")
            self.assertEqual((before["total"],before["linked_people"],before["stats"]["unknown"]),(1,1,1))
            from .models import DeaconMembership,BtsAssignment,DeaconWarning,UnitOfficeRole,UnitOfficeAssignment,UnitOfficeWarning
            with tenant_transaction(tid):
                bn_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=dept,kind="head",name="Trưởng Ban",normalized_name="trưởng ban",actor_id=operator.pk)
                bn_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=dept,role=bn_role,person_id=new_pk,kind="head",valid_from=timezone.localdate(),actor_id=operator.pk)
                base_role=UnitOfficeRole.objects.create(tenant_id=tid,unit_id=hn,kind="head",name="Người phụ trách",normalized_name="người phụ trách",actor_id=operator.pk)
                capacity_base_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit_id=hn,role=base_role,person_id=new_pk,kind="head",valid_from=timezone.localdate(),actor_id=operator.pk)
                deacon=DeaconMembership.objects.create(tenant_id=tid,person_id=new_pk,valid_from=timezone.localdate(),actor_id=operator.pk)
                bts=BtsAssignment.objects.create(tenant_id=tid,deacon=deacon,kind="secretary",valid_from=timezone.localdate(),actor_id=operator.pk)
            inactive={"state":"inactive","reason":"Chuyển Hội Thánh khác","effective_on":day}
            confirm_edit(op_raw,new_pk,"state",inactive,preview_edit(op_raw,new_pk,"state",inactive)["token"])
            self.assertEqual(list_people(op_raw,"","inactive",1)["page"].paginator.count,1)
            self.assertEqual(list_attendance(op_raw,dn,{"capacity":"official"})["page"].paginator.count,1)
            self.assertEqual(list_attendance(op_raw,hn,{"capacity":"official"})["page"].paginator.count,1)
            with tenant_transaction(tid):
                self.assertEqual(BaseAttendance.objects.filter(person_id=new_pk,valid_to__isnull=True).count(),2)
                current_state=MemberState.objects.get(person_id=new_pk,valid_to__isnull=True)
                self.assertEqual((current_state.state,current_state.reason,current_state.note),("inactive","Chuyển Hội Thánh khác",""))
                self.assertEqual(current_state.valid_from.isoformat(),day)
            inactive_summary=family_summary(op_raw,state="all")
            self.assertEqual((inactive_summary["total"],inactive_summary["linked_people"]),(1,1))
            preview=preview_demotion(op_raw,new_pk,demote)
            self.assertEqual(preview["bases"],2)
            self.assertTrue(preview["review_church_leadership"])
            self.assertTrue(preview["review_unit_leadership"])
            revoke_grant(raw,promote_grant,"Fixture revoke demotion")
            with self.assertRaises(PermissionDenied):
                confirm_demotion(op_raw,new_pk,demote,preview["token"])
            promote_grant=create_grant(raw,member.pk,promote_group)
            dpath=f"/people/{new_pk}/demote/"
            self.assertContains(client.get(dpath,secure=True),"Chuyển tư cách")
            proof=preview_demotion(op_raw,new_pk,demote)["token"]
            self.assertEqual(client.post(dpath,{**demote,"preview":proof},secure=True).status_code,302)
            with self.assertRaises(PermissionDenied):
                confirm_demotion(op_raw,new_pk,demote,proof)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=new_pk).member_code,original_code)
                self.assertEqual(PersonCapacity.objects.get(person_id=new_pk,valid_to__isnull=True).kind,"external")
                self.assertFalse(MemberState.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
                self.assertIsNone(DeaconMembership.objects.get(pk=deacon.pk).valid_to)
                self.assertIsNone(BtsAssignment.objects.get(pk=bts.pk).valid_to)
                self.assertEqual(set(DeaconWarning.objects.filter(deacon=deacon).values_list("kind",flat=True)),{"inactive","capacity"})
                self.assertEqual(DeaconWarning.objects.get(deacon=deacon,kind="capacity").affected_offices[0]["id"],bts.pk)
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=bn_office.pk).valid_to)
                self.assertEqual(set(UnitOfficeWarning.objects.filter(assignment=bn_office).values_list("kind",flat=True)),{"inactive","capacity"})
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=capacity_base_office.pk).valid_to)
                self.assertEqual(set(UnitOfficeWarning.objects.filter(assignment=capacity_base_office).values_list("kind",flat=True)),{"inactive","capacity"})
                from .unit_offices import base_eligibility
                self.assertIsNone(base_eligibility(tid,Person.objects.get(pk=new_pk),timezone.localdate()))
                self.assertFalse(FamilyMember.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
                self.assertFalse(FamilyRepresentative.objects.filter(family_id=family_pk,valid_to__isnull=True).exists())
                self.assertEqual(Family.objects.get(pk=family_pk).closed_on,timezone.localdate())
                closure_version=FamilyVersion.objects.get(family_id=family_pk,action="family.capacity")
                self.assertEqual(closure_version.effective_on,timezone.localdate())
                self.assertIsNone(closure_version.before["closed_on"])
                self.assertEqual(closure_version.after["closed_on"],day)
                self.assertFalse(CpMembership.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
                self.assertFalse(BnMembership.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
                self.assertFalse(SubgroupMembership.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
                self.assertEqual(NewBelieverPeriod.objects.filter(person_id=new_pk,valid_to__isnull=True).count(),1)
                self.assertEqual(BaseAttendance.objects.filter(person_id=new_pk,valid_to__isnull=True).count(),2)
            after=family_summary(op_raw,state="all")
            self.assertEqual((after["total"],after["linked_people"],after["stats"]["unknown"]),(0,0,0))
            self.assertIsNone(after["stats"]["rate"])
            self.assertEqual(list_people(op_raw,"","inactive",1)["page"].paginator.count,0)
            self.assertEqual(list_attendance(op_raw,dn,{"capacity":"external"})["page"].paginator.count,1)
            self.assertContains(client.get(f"/people/{new_pk}/history/",secure=True),"Hồ sơ bổ sung")
            self.assertContains(client.get("/people/external/",secure=True),"Tái tiếp nhận")
            # A former member retains the code but is not eligible for a
            # current family roster until officially readmitted.
            with self.assertRaises(ValidationError):
                preview_family(op_raw,None,family_data)
            with self.assertRaises(PermissionDenied):
                preview_promotion(op_raw,new_pk,{**official,"belief_date":"2024-01-01"})
            proof=preview_promotion(op_raw,new_pk,official)["token"]
            self.assertEqual(confirm_promotion(op_raw,new_pk,official,proof),new_pk)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=new_pk).member_code,original_code)
                self.assertEqual(PersonCapacity.objects.filter(person_id=new_pk).count(),4)
                self.assertEqual(MemberState.objects.get(person_id=new_pk,valid_to__isnull=True).state,"active")
                self.assertEqual(CpMembership.objects.filter(person_id=new_pk).count(),2)
                self.assertEqual(BnMembership.objects.filter(person_id=new_pk).count(),2)
                self.assertEqual(SubgroupMembership.objects.filter(person_id=new_pk).count(),2)
                self.assertEqual(NewBelieverPeriod.objects.filter(person_id=new_pk).count(),1)
                self.assertEqual(Person.objects.get(pk=new_pk).belief_date.isoformat(),"2025-01-01")
                self.assertEqual(BaseAttendance.objects.filter(person_id=new_pk,valid_to__isnull=True).count(),2)
                self.assertEqual(PersonVersion.objects.filter(person_id=new_pk,action="person.change_capacity").count(),3)
                self.assertFalse(FamilyMember.objects.filter(person_id=new_pk,valid_to__isnull=True).exists())
            self.assertEqual(family_summary(op_raw,state="all")["total"],0)
            revoke_grant(raw,family_grant,"Capacity family fixture complete")
            revoke_grant(raw,promote_grant,"Promotion fixture done")

    def test_family_report_three_departments_and_representative(self):
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .people import preview_intake, confirm_intake, preview_edit, confirm_edit
        from .models import Person, Family, FamilyMember, FamilyRepresentative, FamilyVersion
        from .families import preview, confirm, detail
        owner, operator, other_owner = [self.pending("family-report-regression-"+x) for x in ("owner","operator","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Family fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Other family fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate().isoformat()
            raw,digest=new_token()
            op_raw,op_digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            rights=[("person.create",""),("person.view","identity"),("person.search","identity"),("person.view","state"),
                ("person.edit_state","state"),("person.edit_state","state_reason"),("person.view","state_reason"),
                ("family.view","family"),("person.view","family"),("family.manage","family"),("audit.view","history"),("org.view",""),("family.stats","family"),("report.view","")]
            gid=create_business_group(raw,"Family editor fixture","church",rights)
            grant=create_grant(raw,member.pk,gid)
            def intake(name,gender):
                data={"full_name":name,"gender":gender,"address":"Address "+name,"state":"active","effective_on":day}
                return confirm_intake(op_raw,data,preview_intake(op_raw,data)["token"])
            from .families import family_summary
            from .statistics import population_summary
            from .models import OrganizationUnit, BnMembership, PersonCapacity, MemberState
            from datetime import timedelta
            mother=intake("Report fixture mother","female")
            child1=intake("Report fixture child one","male")
            child2=intake("Report fixture child two","female")
            people=[mother,child1,child2]
            with tenant_transaction(tid):
                codes=dict(Person.objects.filter(pk__in=people).values_list("pk","member_code"))
                departments=[OrganizationUnit.objects.create(tenant_id=tid,kind="bn",
                    name="Report fixture BN "+str(i),department_mode="manual") for i in range(3)]
                for person in people:
                    BnMembership.objects.create(tenant_id=tid,person_id=person,department=departments[0],
                        kind="primary",valid_from=timezone.localdate(),actor_id=operator.pk)
            data={"name":"Report fixture household","declaration":"yes","unbelieving_count":"1",
                "roster":codes[mother]+" | representative\n"+codes[child1]+" | child\n"+codes[child2]+" | child"}
            pk=confirm(op_raw,None,data,preview(op_raw,None,data)["token"])
            summary=family_summary(op_raw)
            self.assertEqual((summary["total"],summary["linked_people"],summary["stats"]["declared"]),(1,3,1))
            self.assertEqual(population_summary(op_raw)["total"],3)
            same_department=family_summary(op_raw,scope=departments[0].pk)
            self.assertEqual((same_department["total"],same_department["linked_people"]),(1,3))
            with tenant_transaction(tid):
                stable=Family.objects.get(pk=pk).code
            changed={**data,"roster":codes[child1]+" | representative\n"+codes[mother]+" | mother\n"+codes[child2]+" | other"}
            confirm(op_raw,pk,changed,preview(op_raw,pk,changed)["token"])
            self.assertEqual(family_summary(op_raw),summary)
            with tenant_transaction(tid):
                self.assertEqual(Family.objects.get(pk=pk).code,stable)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=pk,valid_to__isnull=True).member.person_id,child1)
            changed={**changed,"unbelieving_count":"2"}
            confirm(op_raw,pk,changed,preview(op_raw,pk,changed)["token"])
            # Preserve effective source intervals rather than count organizational rows.
            with tenant_transaction(tid):
                for person,department in zip(people[1:],departments[1:]):
                    BnMembership.objects.filter(person_id=person,kind="primary",valid_to__isnull=True).update(
                        valid_to=timezone.localdate(),to_sequence=2)
                    BnMembership.objects.create(tenant_id=tid,person_id=person,department=department,
                        kind="primary",valid_from=timezone.localdate(),from_sequence=2,actor_id=operator.pk)
            for department in departments:
                row=family_summary(op_raw,scope=department.pk)
                self.assertEqual((row["total"],row["linked_people"],row["stats"]["declared"]),(1,1,2))
            church=family_summary(op_raw)
            self.assertEqual((church["total"],church["linked_people"],church["stats"]["declared"]),(1,3,2))
            self.assertEqual(population_summary(op_raw)["total"],3)
            # The representative dies; active-member selection remains unchanged when a successor is selected.
            state_data={"state":"deceased","reason":"","effective_on":day}
            confirm_edit(op_raw,child1,"state",state_data,preview_edit(op_raw,child1,"state",state_data)["token"])
            self.assertTrue(detail(op_raw,pk,1)["waiting"])
            waiting=family_summary(op_raw)
            self.assertEqual((waiting["total"],waiting["linked_people"],waiting["stats"]["declared"]),(1,2,2))
            successor={**changed,"roster":codes[mother]+" | representative\n"+codes[child1]+" | child\n"+codes[child2]+" | child"}
            confirm(op_raw,pk,successor,preview(op_raw,pk,successor)["token"])
            self.assertFalse(detail(op_raw,pk,1)["waiting"])
            self.assertEqual(family_summary(op_raw),waiting)
            # TC-TH-15i/j: death is recorded, no automatic successor, then explicit succession retains history.
            from .models import PersonVersion
            with tenant_transaction(tid):
                self.assertTrue(MemberState.objects.filter(person_id=child1,state="deceased",valid_to__isnull=True).exists())
                self.assertTrue(PersonVersion.objects.filter(person_id=child1,action="person.state",effective_on=timezone.localdate()).exists())
                self.assertEqual(FamilyRepresentative.objects.filter(family_id=pk,valid_to__isnull=True).count(),1)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=pk,valid_to__isnull=True).member.person_id,mother)
                self.assertTrue(FamilyRepresentative.objects.filter(family_id=pk,member__person_id=child1,valid_to__isnull=False).exists())
            with tenant_transaction(tid):
                self.assertEqual(Family.objects.get(pk=pk).code,stable)
            for declaration,number,expected in (("no","",(1,0,0)),("unknown","",(0,1,0))):
                variant={**successor,"declaration":declaration,"unbelieving_count":number}
                confirm(op_raw,pk,variant,preview(op_raw,pk,variant)["token"])
                stats=family_summary(op_raw)["stats"]
                self.assertEqual((stats["no"],stats["unknown"],stats["declared"]),expected)
            intake("Unlinked fixture","male")
            current=family_summary(op_raw)
            self.assertEqual((current["total"],current["linked_people"],current["unlinked_people"]),(1,2,1))
            # Synthetic legacy source with a valid link but no historical declaration snapshot.
            past=timezone.localdate()-timedelta(days=2)
            with tenant_transaction(tid):
                legacy=Person.objects.create(tenant_id=tid,member_code="LEGACY-FAMILY-FIXTURE",full_name="Legacy fixture",
                    normalized_name="legacy fixture",gender="male",address="Fixture")
                common=dict(tenant_id=tid,person=legacy,valid_from=past,actor=operator)
                PersonCapacity.objects.create(**common,kind="official")
                MemberState.objects.create(**common,state="active")
                legacy_family=Family.objects.create(tenant_id=tid,code="LEGACY-HOUSE-FIXTURE",name="Legacy household fixture",
                    declaration="yes",unbelieving_count=7)
                FamilyMember.objects.create(**common,family=legacy_family,relationship="representative")
            historic=family_summary(op_raw,past)
            self.assertEqual((historic["total"],historic["stats"]["history_missing"],historic["stats"]["declared"]),(1,1,0))
            self.assertIsNone(historic["stats"]["rate"])
            self.assertFalse(historic["complete"])
            self.assertIn("declaration_history_missing",historic["warnings"])
            with tenant_transaction(other):
                self.assertFalse(Family.objects.exists())

    def test_member_intake_household_defaults_and_circumstances(self):
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .people import preview_intake, confirm_intake, person_detail, list_people, preview_edit, confirm_edit
        from .models import Person, Family, FamilyMember, FamilyRepresentative, OrganizationUnit, CpMembership
        owner, operator, other_owner = [self.pending("household-intake-fixture-"+x) for x in ("owner","operator","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Household fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Other household fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate().isoformat()
            raw,digest=new_token()
            op_raw,op_digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Household CP fixture")
            with tenant_transaction(other):
                foreign=Family.objects.create(tenant_id=other,code="GD-FOREIGN",name="Foreign household fixture")
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            gid=create_business_group(raw,"Household intake rights","church",[
                ("person.create",""),("person.view","identity"),("person.view","state"),("person.search","identity"),
                ("person.view","contact"),("person.edit_contact","contact"),("org.view",""),("cp.allocate",""),
                ("family.view","family"),("person.view","family"),("family.manage","family"),
                ("person.edit_spiritual","spiritual"),("person.view","spiritual"),("person.search","spiritual")])
            grant=create_grant(raw,member.pk,gid)
            base={"full_name":"Representative fixture","gender":"female","address":"Fixture shared address",
                  "state":"active","effective_on":day,"phone":"0900000000","branch":str(cp.pk),
                  "family_mode":"new","new_believer":True}
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            self.assertContains(client.get("/people/create/",secure=True),"Tạo gia đình mới")
            rep=confirm_intake(op_raw,base,preview_intake(op_raw,base)["token"])
            with tenant_transaction(tid):
                family=Family.objects.get()
                self.assertEqual(FamilyRepresentative.objects.get(family=family).member.person_id,rep)
                self.assertIsNone(Person.objects.get(pk=rep).belief_date)
            child={**base,"full_name":"Child fixture","gender":"male","address":"","phone":"","branch":"",
                   "family_mode":"existing","family_id":str(family.pk),"relationship":"child",
                   "new_believer":False,"elderly_alone":True,"hardship":True}
            with self.assertRaises(ValidationError):
                preview_intake(op_raw,{**child,"family_id":str(foreign.pk)})
            preview=preview_intake(op_raw,child)
            self.assertEqual(preview["inherited_phone"],"0900000000")
            self.assertFalse(preview["suspected"])
            pk=confirm_intake(op_raw,child,preview["token"])
            with tenant_transaction(tid):
                obj=Person.objects.get(pk=pk)
                self.assertEqual(obj.phone,"")
                self.assertEqual(obj.address,"Fixture shared address")
                self.assertTrue(obj.inherit_family_address)
                self.assertTrue(obj.elderly_alone and obj.hardship)
                self.assertEqual(CpMembership.objects.get(person=obj).branch_id,cp.pk)
                self.assertEqual(FamilyMember.objects.get(person=obj).relationship,"child")
            fields=dict(person_detail(op_raw,pk)["fields"])
            self.assertEqual(fields["Điện thoại"],"0900000000")
            self.assertIn("Hoàn cảnh khó khăn",fields["Hoàn cảnh đặc biệt"])
            edit={"address":"New fixture address","phone":"0900000001","effective_on":day}
            confirm_edit(op_raw,rep,"contact",edit,preview_edit(op_raw,rep,"contact",edit)["token"])
            fields=dict(person_detail(op_raw,pk)["fields"])
            self.assertEqual(fields["Địa chỉ"],"New fixture address")
            self.assertEqual(fields["Điện thoại"],"0900000001")
            listing=list_people(op_raw,"","active",1,circumstance="hardship")
            self.assertEqual(listing["page"].paginator.count,1)
            self.assertEqual(listing["page"].object_list[0]["pk"],pk)
            revoke_grant(raw,grant,"household fixture permission revoked")
            with self.assertRaises(PermissionDenied):
                preview_intake(op_raw,child)


    def test_family_roster_reverse_lookup_and_representative_lifecycle(self):
        from django.core.exceptions import ValidationError
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group, create_grant, revoke_grant
        from .people import preview_intake, confirm_intake, preview_edit, confirm_edit
        from .models import Person, Family, FamilyMember, FamilyRepresentative, FamilyVersion
        from .families import preview, confirm, detail
        owner, operator, other_owner = [self.pending("family-fixture-"+x) for x in ("owner","operator","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Family fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Other family fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate().isoformat()
            raw,digest=new_token()
            op_raw,op_digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            AuthSession.objects.create(account=operator,digest=op_digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            rights=[("person.create",""),("person.view","identity"),("person.search","identity"),("person.view","state"),
                ("person.edit_state","state"),("person.edit_state","state_reason"),("person.view","state_reason"),
                ("family.view","family"),("person.view","family"),("family.manage","family"),("audit.view","history"),("org.view",""),("family.stats","family"),("report.view","")]
            gid=create_business_group(raw,"Family editor fixture","church",rights)
            grant=create_grant(raw,member.pk,gid)
            def intake(name,gender):
                data={"full_name":name,"gender":gender,"address":"Address "+name,"state":"active","effective_on":day}
                return confirm_intake(op_raw,data,preview_intake(op_raw,data)["token"])
            mother=intake("Fixture mother","female")
            child=intake("Fixture child","male")
            with tenant_transaction(tid):
                code_m=Person.objects.get(pk=mother).member_code
                code_c=Person.objects.get(pk=child).member_code
            data={"name":"Fixture family","address":"Fixture family address","declaration":"yes","unbelieving_count":"1",
                "roster":code_m+" | representative\n"+code_c+" | child"}
            with self.assertRaises(PermissionDenied):
                preview(raw,None,data)
            with self.assertRaises(ValidationError):
                preview(op_raw,None,{**data,"unbelieving_count":"0"})
            proof=preview(op_raw,None,data)["token"]
            with tenant_transaction(tid):
                self.assertFalse(Family.objects.exists())
            pk=confirm(op_raw,None,data,proof)
            with tenant_transaction(tid):
                self.assertEqual(FamilyMember.objects.filter(family_id=pk,valid_to__isnull=True).count(),2)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=pk,valid_to__isnull=True).member.person_id,mother)
                stable=Family.objects.get(pk=pk).code
            with self.assertRaises(ValidationError):
                preview(op_raw,None,data)
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            self.assertContains(client.get(f"/people/{child}/",secure=True),"Fixture mother")
            self.assertContains(client.get(f"/people/{child}/",secure=True),"Fixture family")
            browser_page=client.get(f"/people/families/{pk}/",secure=True)
            self.assertContains(browser_page,"Fixture child")
            check_browser_settings(self,{"U05":browser_page},{"U05":"Fixture child"})
            from .families import family_list, family_summary
            from .models import OrganizationUnit,CpMembership,BnMembership,BaseAttendance
            from .scope_policy import Scope
            with tenant_transaction(tid):
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Family CP fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="Family BN fixture",department_mode="manual")
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Family HN fixture")
                dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="Family DN fixture")
                CpMembership.objects.create(tenant_id=tid,person_id=mother,branch=cp,valid_from=timezone.localdate(),actor_id=operator.pk)
                for person_id in (mother,child):
                    BnMembership.objects.create(tenant_id=tid,person_id=person_id,department=bn,kind="primary",valid_from=timezone.localdate(),actor_id=operator.pk)
                BaseAttendance.objects.create(tenant_id=tid,person_id=mother,unit=hn,valid_from=timezone.localdate(),actor_id=operator.pk)
                BaseAttendance.objects.create(tenant_id=tid,person_id=child,unit=dn,valid_from=timezone.localdate(),actor_id=operator.pk)
            for scope in ("church","outside",str(cp.pk),str(bn.pk),str(hn.pk),str(dn.pk)):
                listed=family_list(op_raw,1,{"scope":scope})
                self.assertEqual(listed["page"].paginator.count,1)
                if scope in ("church",str(bn.pk)):
                    self.assertEqual(listed["stats"],{"total":1,"yes":1,"no":0,"unknown":0,"missing":0,"declared":1,"rate":100.0})
                else:
                    self.assertIsNone(listed["stats"])
            for selected in ("church","outside",cp.pk,bn.pk,hn.pk,dn.pk):
                summary=family_summary(op_raw,scope=selected)
                self.assertEqual(summary["total"],1)
                if selected in ("church",bn.pk):
                    self.assertEqual(summary["stats"]["declared"],1)
                    self.assertEqual(summary["stats"]["yes"],1)
                else:
                    self.assertIsNone(summary["stats"])
            self.assertEqual(family_summary(op_raw)["linked_people"],2)
            self.assertIsNone(family_summary(op_raw,state="deceased")["stats"]["rate"])
            self.assertEqual(family_summary(op_raw,gender="male")["total"],1)
            report_url="/reports/family/"
            params={"scope":"church","day":day}
            self.assertEqual(client.get(report_url,params,secure=True).status_code,403)
            self.assertNotContains(client.get("/reports/",{"group":"Gia đình"},secure=True),report_url)
            detail_gid=create_business_group(raw,"Family report detail fixture","church",[("report.detail",""),("report.detail","family")])
            detail_grant=create_grant(raw,member.pk,detail_gid)
            result=client.get(report_url,params,secure=True)
            self.assertContains(result,"Fixture mother")
            self.assertContains(result,"Fixture child")
            self.assertEqual(result.context["detail"]["page"].paginator.count,1)
            self.assertContains(client.get("/reports/",{"group":"Gia đình"},secure=True),report_url)
            self.assertContains(client.get("/reports/",{"group":"Gia đình"},secure=True),"metric=yes")
            for metric,count in (("yes",1),("no",0),("unknown",0),("missing",0),("declared",1)):
                result=client.get(report_url,dict(params,metric=metric),secure=True)
                self.assertEqual(result.status_code,200)
                self.assertEqual(result.context["detail"]["page"].paginator.count,count)
            result=client.get(report_url,dict(params,metric="declared"),secure=True)
            self.assertEqual(result.context["detail"]["declared_total"],1)
            self.assertEqual(result.context["detail"]["page"].object_list[0]["declared"],1)
            self.assertNotContains(result,"Fixture family address")
            for selected in (cp.pk,hn.pk,dn.pk,"outside"):
                self.assertEqual(client.get(report_url,dict(params,scope=selected,metric="yes"),secure=True).status_code,403)
            result=client.get(report_url,dict(params,scope=bn.pk,gender="male",metric="yes"),secure=True)
            self.assertContains(result,"Fixture child")
            self.assertNotContains(result,"Fixture mother")
            self.assertEqual(result.context["detail"]["page"].paginator.count,1)

            for selected in (cp.pk,hn.pk,"outside"):
                result=client.get(report_url,dict(params,scope=selected),secure=True)
                self.assertEqual(result.context["detail"]["page"].paginator.count,1)
                self.assertNotContains(result,"Fixture family address")
                self.assertNotContains(result,"Fixture child" if selected!="outside" else "Fixture mother")
            result=client.get(report_url,dict(params,scope=bn.pk,gender="male"),secure=True)
            self.assertContains(result,"Fixture child")
            self.assertNotContains(result,"Fixture mother")
            self.assertEqual(result.context["detail"]["page"].paginator.count,1)
            result=client.get(report_url,dict(params,state="deceased"),secure=True)
            self.assertEqual(result.context["detail"]["page"].paginator.count,0)
            self.assertEqual(client.get(report_url,dict(params,scope=99999999),secure=True).status_code,403)
            revoke_grant(raw,detail_grant,"Report detail revoked")
            self.assertEqual(client.get(report_url,params,secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                family_summary(raw)
            self.assertEqual(family_list(op_raw,1,{"scope":str(cp.pk),"q":"Fixture child"})["page"].paginator.count,0)
            self.assertEqual(family_list(op_raw,1,{"scope":str(bn.pk),"q":"Fixture child"})["page"].paginator.count,1)
            self.assertIsNone(family_list(op_raw,1,{"scope":"church","q":"No match"})["stats"]["rate"])
            cp_view=detail(op_raw,pk,1,{"scope":str(cp.pk)})
            self.assertEqual([m["id"] for m in cp_view["members"]],[mother])
            self.assertIsNone(cp_view["count"])
            self.assertFalse(cp_view["show_address"])
            self.assertNotContains(client.get(f"/people/families/{pk}/?scope={cp.pk}",secure=True),"Fixture child")
            self.assertNotContains(client.get(f"/people/families/{pk}/?scope={cp.pk}",secure=True),"Fixture family address")
            scope_group=create_business_group(raw,"Scoped family fixture","unit",[
                ("org.view",""),("family.view","family"),("person.view","identity"),("person.view","state"),("person.view","family")])
            scope_grant=create_grant(raw,member.pk,scope_group,scope=Scope("unit",hn.pk))
            revoke_grant(raw,grant,"Test scoped only")
            with self.assertRaises(PermissionDenied):
                family_summary(op_raw,scope=hn.pk)
            with self.assertRaises(PermissionDenied):
                family_summary(op_raw)
            self.assertEqual(family_list(op_raw,1,{"scope":str(hn.pk)})["page"].paginator.count,1)
            self.assertIsNone(family_list(op_raw,1,{"scope":str(hn.pk)})["stats"])
            self.assertEqual(client.get(f"/people/families/?scope={dn.pk}",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/families/?scope={hn.pk}&q=Fixture+child",secure=True).status_code,403)
            self.assertNotContains(client.get(f"/people/{mother}/",secure=True),"Fixture child")
            self.assertNotContains(client.get(f"/people/{mother}/",secure=True),"Số người chưa tin Chúa")
            self.assertEqual(client.get(f"/people/families/{pk}/",secure=True).status_code,403)
            revoke_grant(raw,scope_grant,"Scoped fixture complete")
            # TC-STAT-08: a church export grant may not borrow the unit's
            # family read authority, and unit export must work on that source.
            family_read_gid=create_business_group(raw,"Family report source fixture","unit",[
                ("org.view",""),("report.view",""),("family.view","family"),("person.view","identity"),
                ("person.view","state"),("person.view","family")])
            family_read_grant=create_grant(raw,member.pk,family_read_gid,scope=Scope("unit",hn.pk))
            church_export_gid=create_business_group(raw,"Unrelated church export fixture","church",[
                ("org.view",""),("report.view",""),("report.export",""),("report.export","identity"),
                ("report.export","state"),("report.export","family")])
            church_export_grant=create_grant(raw,member.pk,church_export_gid)
            report_params={"scope":str(hn.pk),"group":"Gia đình","day":day}
            self.assertContains(client.get("/reports/",report_params,secure=True),"Gia đình")
            self.assertNotContains(client.get("/reports/",report_params,secure=True),"Xuất Excel nhóm đang xem")
            self.assertEqual(client.post("/reports/export/",report_params,secure=True).status_code,403)
            unit_export_gid=create_business_group(raw,"Exact family report export fixture","unit",[
                ("report.export",""),("report.export","identity"),("report.export","state"),("report.export","family")])
            unit_export_grant=create_grant(raw,member.pk,unit_export_gid,scope=Scope("unit",hn.pk))
            self.assertContains(client.get("/reports/",report_params,secure=True),"Xuất Excel nhóm đang xem")
            # TC-STAT-08e/g: exact scoped workbook rows, metadata and audit record.
            from io import BytesIO
            from zipfile import ZipFile
            from xml.etree import ElementTree as ET
            from .models import AuditEvent
            with tenant_transaction(tid):
                exports_before=AuditEvent.objects.filter(action="report.export",object_kind="statistics_report").count()
            exported=client.post("/reports/export/",report_params,secure=True)
            self.assertEqual(exported.status_code,200)
            self.assertIn("spreadsheetml",exported["Content-Type"])
            ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            with ZipFile(BytesIO(exported.content)) as book:
                def sheet_rows(index):
                    root=ET.fromstring(book.read(f"xl/worksheets/sheet{index}.xml"))
                    return [["".join(c.itertext()) for c in row.findall("s:c",ns)]
                            for row in root.findall(".//s:row",ns)]
                rows=sheet_rows(1)
                meta=dict(sheet_rows(2))
            self.assertEqual(rows[0],["Chỉ tiêu","Giá trị"])
            self.assertEqual(dict(rows[1:]),{"Gia đình":"1","Tín Hữu liên kết":"1","Tín Hữu chưa liên kết":"0"})
            self.assertEqual((meta["Hội Thánh"],meta["Phạm vi"],meta["Nhóm"],meta["Ngày thống kê"]),
                ("Family fixture",hn.name,"Gia đình",day))
            self.assertTrue(meta["Thời điểm xuất"])
            for hidden in ("Fixture child","Fixture family address",code_c,"Số người đã khai báo"):
                self.assertNotIn(hidden,str(rows))
            with tenant_transaction(tid):
                events=AuditEvent.objects.filter(action="report.export",object_kind="statistics_report")
                self.assertEqual(events.count(),exports_before+1)
                event=events.latest("pk")
                self.assertEqual((event.actor_id,event.result),(operator.pk,"success"))
                self.assertEqual({k:event.after[k] for k in ("scope","group","as_of","format","rows")},
                    {"scope":str(hn.pk),"group":"Gia đình","as_of":day,"format":"xlsx","rows":3})
            # TC-STAT-08i: bootstrap administrator has no implicit report export.
            admin_client=Client()
            admin_client.cookies["echurch_auth"]=raw
            self.assertEqual(admin_client.post("/reports/export/",report_params,secure=True).status_code,403)
            # TC-STAT-08f: expiry denies delivery even with still-valid read permission.
            with tenant_transaction(tid):
                active_grant=AccessGrant.objects.get(pk=unit_export_grant)
                active_grant.expires_at=timezone.now()
                active_grant.save(update_fields=["expires_at"])
            self.assertContains(client.get("/reports/",report_params,secure=True),"Gia đình")
            self.assertEqual(client.post("/reports/export/",report_params,secure=True).status_code,403)
            with tenant_transaction(tid):
                self.assertEqual(AuditEvent.objects.filter(action="report.export",object_kind="statistics_report",result="success").count(),exports_before+1)
                active_grant.expires_at=None
                active_grant.save(update_fields=["expires_at"])
            revoke_grant(raw,unit_export_grant,"Exact export revoked")
            self.assertEqual(client.post("/reports/export/",report_params,secure=True).status_code,403)
            revoke_grant(raw,family_read_grant,"Family source fixture complete")
            revoke_grant(raw,church_export_grant,"Church export fixture complete")

            # TC-TH-15f: verify each exact CP/HN/DN grant separately,
            # including real XLSX output, without borrowing church rights.
            from io import BytesIO
            from zipfile import ZipFile
            family_scope_group=create_business_group(raw,"Family scope export fixture","unit",[
                ("org.view",""),("family.view","family"),("person.view","family"),
                ("person.view","identity"),("person.view","state"),("person.search","identity"),
                ("report.export",""),("report.export","identity"),("report.export","state")])
            for unit,visible,hidden,visible_name,hidden_name,hidden_code in (
                    (cp,mother,child,"Fixture mother","Fixture child",code_c),
                    (hn,mother,child,"Fixture mother","Fixture child",code_c),
                    (dn,child,mother,"Fixture child","Fixture mother",code_m)):
                unit_grant=create_grant(raw,member.pk,family_scope_group,scope=Scope("unit",unit.pk))
                scoped_params={"scope":str(unit.pk)}
                scoped_view=detail(op_raw,pk,1,scoped_params)
                self.assertEqual([row["id"] for row in scoped_view["members"]],[visible])
                self.assertFalse(scoped_view["show_address"])
                self.assertFalse(scoped_view["can_manage"])
                self.assertNotIn("history",scoped_view)
                self.assertIsNone(family_list(op_raw,1,scoped_params)["stats"])
                self.assertEqual(family_list(op_raw,1,{**scoped_params,"q":hidden_name})["page"].paginator.count,0)
                self.assertContains(client.get(f"/people/{visible}/",secure=True),"Fixture family")
                self.assertNotContains(client.get(f"/people/{visible}/",secure=True),hidden_name)
                self.assertEqual(client.get(f"/people/{hidden}/",secure=True).status_code,403)
                url=f"/people/families/{pk}/?scope={unit.pk}"
                self.assertNotContains(client.get(url,secure=True),hidden_name)
                self.assertNotContains(client.get(url,secure=True),"Fixture family address")
                self.assertEqual(client.get(f"/people/families/{pk}/",secure=True).status_code,403)
                export_path="/people/export/" if unit.kind=="cp" else f"/units/{unit.pk}/attendance/export/"
                filters={"branch":str(unit.pk)} if unit.kind=="cp" else {"capacity":"official"}
                result=client.post(export_path,filters,secure=True)
                self.assertEqual(result.status_code,200)
                with ZipFile(BytesIO(result.content)) as book:
                    sheet=book.read("xl/worksheets/sheet1.xml").decode()
                    self.assertIn(visible_name,sheet)
                    self.assertNotIn(hidden_name,sheet)
                    self.assertNotIn(hidden_code,sheet)
                    self.assertNotIn("Fixture family address",sheet)
                revoke_grant(raw,unit_grant,"Family scope export fixture complete")
                self.assertEqual(client.get(url,secure=True).status_code,403)
                self.assertEqual(client.post(export_path,filters,secure=True).status_code,403)
            grant=create_grant(raw,member.pk,gid)
            from .families import pick_members,preview_transfer,confirm_transfer
            destination_person=intake("Fixture destination","female")
            with tenant_transaction(tid):
                dest_person_code=Person.objects.get(pk=destination_person).member_code
            dest_data={"name":"Fixture second family","declaration":"yes","unbelieving_count":"",
                       "roster":dest_person_code+" | representative"}
            self.assertEqual(pick_members(op_raw,pk,"Fixture destination")[0]["member_code"],dest_person_code)
            self.assertEqual(pick_members(op_raw,None,"Fixture mother"),[])
            dest_id=confirm(op_raw,None,dest_data,preview(op_raw,None,dest_data)["token"])
            with tenant_transaction(tid):
                dest_code=Family.objects.get(pk=dest_id).code
            transfer={"member_code":code_m,"destination_code":dest_code,"relationship":"other"}
            with self.assertRaises(ValidationError):
                preview_transfer(op_raw,pk,transfer)
            totals=family_list(op_raw,1,{"scope":"church"})["stats"]
            self.assertEqual((totals["total"],totals["yes"],totals["missing"],totals["declared"]),(2,2,1,1))
            summary=family_summary(op_raw)
            self.assertEqual((summary["total"],summary["stats"]["yes"],summary["stats"]["missing"],
                summary["stats"]["declared"]),(2,2,1,1))
            from datetime import date, timedelta
            with patch("django.utils.timezone.localdate",return_value=timezone.localdate()+timedelta(days=1)):
                historical=family_summary(op_raw,day=date.fromisoformat(day))
                self.assertEqual(historical["stats"]["declared"],1)
                self.assertEqual(historical["stats"]["history_missing"],0)
                self.assertEqual(historical["total"],2)
            # D-094 / TC-TH-15l: importing people must not create, merge,
            # relink or modify either existing family, even with matching
            # addresses or a confirmed different person with the same name.
            from .member_import import COLUMNS, preview_import, confirm_import
            from .member_xlsx import member_workbook
            from .models import PersonVersion

            def family_database_snapshot():
                with tenant_transaction(tid):
                    return {
                        model.__name__: list(model.objects.order_by("pk").values())
                        for model in (Family, FamilyMember, FamilyRepresentative, FamilyVersion)
                    }

            def linked_source_snapshot():
                with tenant_transaction(tid):
                    return {
                        model.__name__: list(model.objects.filter(
                            person_id__in=(mother, child, destination_person)).order_by("pk").values())
                        for model in (CpMembership, BnMembership, BaseAttendance, PersonVersion)
                    }

            with tenant_transaction(tid):
                person_before=list(Person.objects.order_by("pk").values())
            families_before=family_database_snapshot()
            relations_before=linked_source_snapshot()
            rows=[
                {"full_name":"Import shared address fixture","gender":"Nữ","address":"Address Fixture mother"},
                {"full_name":"Fixture destination","gender":"Nữ","address":"Address Fixture destination"},
            ]
            blob=member_workbook(COLUMNS,rows,[])
            import_right=create_business_group(raw,"Family import fixture","church",[("person.import","")])
            import_grant=create_grant(raw,member.pk,import_right)
            # Family columns are not part of the approved import template.
            invalid=member_workbook((*COLUMNS,("family_code","Mã gia đình")),
                [{**rows[0],"family_code":stable}],[])
            with self.assertRaises(ValidationError):
                preview_import(op_raw,invalid)
            reviewed=preview_import(op_raw,blob)
            self.assertEqual(reviewed["count"],2)
            self.assertFalse(reviewed["rows"][0]["suspected"])
            self.assertTrue(reviewed["rows"][1]["suspected"])
            self.assertNotIn(stable,str(reviewed["rows"]))
            self.assertNotIn(dest_code,str(reviewed["rows"]))
            self.assertEqual(family_database_snapshot(),families_before)
            self.assertEqual(linked_source_snapshot(),relations_before)
            with tenant_transaction(tid):
                self.assertEqual(list(Person.objects.order_by("pk").values()),person_before)
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,blob,reviewed["token"],["2","3"],[])
            self.assertEqual(family_database_snapshot(),families_before)
            # Unit-only family access cannot be used to import official people.
            scope_grant=create_grant(raw,member.pk,scope_group,scope=Scope("unit",hn.pk))
            revoke_grant(raw,grant,"Fixture restrict to unit")
            revoke_grant(raw,import_grant,"Fixture revoke import")
            with self.assertRaises(PermissionDenied):
                preview_import(op_raw,blob)
            with self.assertRaises(PermissionDenied):
                confirm_import(op_raw,blob,reviewed["token"],["2","3"],["3"])
            self.assertEqual(client.get("/people/import/",secure=True).status_code,403)
            self.assertEqual(family_database_snapshot(),families_before)
            revoke_grant(raw,scope_grant,"Fixture restore church scope")
            grant=create_grant(raw,member.pk,gid)
            import_grant=create_grant(raw,member.pk,import_right)
            result=confirm_import(op_raw,blob,reviewed["token"],["2","3"],["3"])
            self.assertEqual(result["saved"],2)
            self.assertEqual(family_database_snapshot(),families_before)
            self.assertEqual(linked_source_snapshot(),relations_before)
            self.assertEqual(family_list(op_raw,1,{"scope":"church"})["stats"],totals)
            with tenant_transaction(tid):
                old_ids=[row["id"] for row in person_before]
                self.assertEqual(list(Person.objects.filter(pk__in=old_ids).order_by("pk").values()),person_before)
                imported=list(Person.objects.exclude(pk__in=old_ids).order_by("pk"))
                self.assertEqual(len(imported),2)
                self.assertEqual({p.full_name for p in imported},{"Import shared address fixture","Fixture destination"})
                self.assertFalse(FamilyMember.objects.filter(person_id__in=[p.pk for p in imported]).exists())
                self.assertEqual(Person.objects.filter(full_name="Fixture destination").count(),2)
            with tenant_transaction(other):
                self.assertFalse(Person.objects.exists())
                self.assertFalse(Family.objects.exists())
            with self.assertRaises(ValidationError):
                confirm_import(op_raw,blob,reviewed["token"],["2","3"],["3"])
            self.assertEqual(family_database_snapshot(),families_before)
            revoke_grant(raw,import_grant,"Family import fixture complete")
            def edit_state(person,state,reason=""):
                d={"state":state,"reason":reason,"effective_on":day}
                return confirm_edit(op_raw,person,"state",d,preview_edit(op_raw,person,"state",d)["token"])
            edit_state(mother,"inactive","Fixture inactive")
            self.assertFalse(detail(op_raw,pk,1)["waiting"])
            self.assertEqual(family_list(op_raw,1,{"scope":str(cp.pk)})["page"].paginator.count,0)
            self.assertEqual(family_list(op_raw,1,{"scope":str(hn.pk)})["page"].paginator.count,1)
            self.assertEqual(family_list(op_raw,1,{"scope":str(cp.pk),"state":"inactive"})["page"].paginator.count,1)
            changed={**data,"roster":code_m+" | mother\n"+code_c+" | representative"}
            confirm(op_raw,pk,changed,preview(op_raw,pk,changed)["token"])
            with tenant_transaction(tid):
                self.assertEqual(Family.objects.get(pk=pk).code,stable)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=pk,valid_to__isnull=True).member.person_id,child)
                self.assertEqual(FamilyRepresentative.objects.filter(family_id=pk).count(),2)
            edit_state(child,"deceased")
            self.assertTrue(detail(op_raw,pk,1)["waiting"])
            waiting=family_summary(op_raw,state="all")
            self.assertEqual(waiting["total"],2)
            self.assertEqual(waiting["stats"]["declared"],1)
            self.assertContains(client.get(f"/people/{mother}/",secure=True),"Chờ chọn Người đại diện")
            transfer_preview=preview_transfer(op_raw,pk,transfer)
            self.assertFalse(transfer_preview["closing"])
            self.assertContains(client.post(f"/people/families/{pk}/transfer/",transfer,secure=True),"Fixture second family")
            with tenant_transaction(tid):
                self.assertEqual(FamilyMember.objects.get(person_id=mother,valid_to__isnull=True).family_id,pk)
            self.assertEqual(confirm_transfer(op_raw,pk,transfer,transfer_preview["token"]),dest_id)
            with self.assertRaises(ValidationError):
                confirm_transfer(op_raw,pk,transfer,transfer_preview["token"])
            with tenant_transaction(tid):
                self.assertEqual(FamilyMember.objects.get(person_id=mother,valid_to__isnull=True).family_id,dest_id)
                self.assertEqual(FamilyMember.objects.filter(person_id=mother,valid_to__isnull=True).count(),1)
                self.assertEqual(CpMembership.objects.get(person_id=mother,valid_to__isnull=True).branch_id,cp.pk)
                self.assertEqual(Family.objects.get(pk=pk).unbelieving_count,1)
                self.assertIsNone(Family.objects.get(pk=dest_id).unbelieving_count)
            self.assertContains(client.get(f"/people/families/{pk}/",secure=True),"Chuyển thành viên đi")
            self.assertContains(client.get(f"/people/families/{dest_id}/",secure=True),"Tiếp nhận thành viên")
            with tenant_transaction(tid):
                self.assertFalse(FamilyRepresentative.objects.filter(family_id=pk,valid_to__isnull=True).exists())
                self.assertEqual(FamilyMember.objects.filter(family_id=pk,valid_to__isnull=True).count(),1)
            with tenant_transaction(other):
                self.assertFalse(Family.objects.exists())
                foreign=Family.objects.create(tenant_id=other,code="GD-foreign-fixture",name="Foreign fixture")
            self.assertEqual(client.get(f"/people/families/{foreign.pk}/",secure=True).status_code,403)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FamilyVersion.objects.filter(family_id=pk).update(action="illegal")
            closed={**data,"roster":"","declaration":"unknown","unbelieving_count":""}
            confirm(op_raw,pk,closed,preview(op_raw,pk,closed)["token"])
            with tenant_transaction(tid):
                self.assertIsNotNone(Family.objects.get(pk=pk).closed_on)
                self.assertFalse(FamilyMember.objects.filter(family_id=pk,valid_to__isnull=True).exists())
            self.assertEqual(family_summary(op_raw,state="all")["total"],1)
            # FR-TH-15h: split into a new household atomically, with explicit roles.
            from .families import preview_split,confirm_split
            from .models import PersonVersion
            split_parent=intake("Split fixture parent","female")
            split_adult=intake("Split fixture adult","male")
            split_child=intake("Split fixture child","female")
            with tenant_transaction(tid):
                codes=dict(Person.objects.filter(pk__in=[split_parent,split_adult,split_child]).values_list("pk","member_code"))
            source_data={"name":"Split fixture source","declaration":"yes","unbelieving_count":"2",
                         "roster":codes[split_parent]+" | representative\n"+codes[split_adult]+" | child\n"+codes[split_child]+" | grandchild"}
            source_id=confirm(op_raw,None,source_data,preview(op_raw,None,source_data)["token"])
            split_data={"name":"Split fixture new family","declaration":"unknown","unbelieving_count":"",
                        "roster":codes[split_adult]+" | representative\n"+codes[split_child]+" | child"}
            split_path=f"/people/families/{source_id}/split/"
            self.assertContains(client.get(split_path,secure=True),"Split fixture adult")
            self.assertEqual(client.get(f"/people/families/{foreign.pk}/split/",secure=True).status_code,403)
            with self.assertRaises(PermissionDenied):
                preview_split(raw,source_id,split_data)
            for invalid in (
                {**split_data,"roster":codes[split_parent]+" | representative"},
                {**split_data,"roster":codes[split_child]+" | child"},
                {**split_data,"roster":dest_person_code+" | representative"},
                {**split_data,"roster":source_data["roster"]},
                {**split_data,"declaration":"yes","unbelieving_count":"0"},
            ):
                with self.assertRaises(ValidationError):
                    preview_split(op_raw,source_id,invalid)
            with tenant_transaction(tid):
                CpMembership.objects.create(tenant_id=tid,person_id=split_adult,branch=cp,valid_from=timezone.localdate(),actor_id=operator.pk)
                BnMembership.objects.create(tenant_id=tid,person_id=split_adult,department=bn,kind="primary",valid_from=timezone.localdate(),actor_id=operator.pk)
                BaseAttendance.objects.create(tenant_id=tid,person_id=split_adult,unit=hn,valid_from=timezone.localdate(),actor_id=operator.pk)
                source_code=Family.objects.get(pk=source_id).code
            self.assertContains(client.post(split_path,split_data,secure=True),"Xác nhận tách hộ")
            proof=preview_split(op_raw,source_id,split_data)["token"]
            with tenant_transaction(tid):
                self.assertFalse(Family.objects.filter(name=split_data["name"]).exists())
                self.assertEqual(FamilyMember.objects.filter(family_id=source_id,valid_to__isnull=True).count(),3)
            with self.assertRaises(ValidationError):
                confirm_split(op_raw,source_id,{**split_data,"name":"Changed name"},proof)
            revoke_grant(raw,grant,"Split fixture revoke")
            with self.assertRaises(PermissionDenied):
                confirm_split(op_raw,source_id,split_data,proof)
            grant=create_grant(raw,member.pk,gid)
            proof=preview_split(op_raw,source_id,split_data)["token"]
            # Simulated second-member write error must roll back all prior writes.
            original_create=FamilyMember.objects.create
            def fail_second(**kwargs):
                if kwargs.get("person").pk==max(split_adult,split_child):
                    raise RuntimeError("fixture split rollback")
                return original_create(**kwargs)
            with patch("tenancy.families.FamilyMember.objects.create",side_effect=fail_second):
                with self.assertRaises(RuntimeError):
                    confirm_split(op_raw,source_id,split_data,proof)
            with tenant_transaction(tid):
                self.assertFalse(Family.objects.filter(name=split_data["name"]).exists())
                self.assertEqual(FamilyMember.objects.filter(family_id=source_id,valid_to__isnull=True).count(),3)
            split_id=confirm_split(op_raw,source_id,split_data,proof)
            with self.assertRaises(ValidationError):
                confirm_split(op_raw,source_id,split_data,proof)
            with tenant_transaction(tid):
                self.assertEqual(Family.objects.get(pk=source_id).code,source_code)
                self.assertEqual(Family.objects.get(pk=source_id).unbelieving_count,2)
                self.assertIsNone(Family.objects.get(pk=split_id).unbelieving_count)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=split_id,valid_to__isnull=True).member.person_id,split_adult)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=source_id,valid_to__isnull=True).member.person_id,split_parent)
                self.assertEqual(FamilyMember.objects.filter(family_id=source_id,valid_to__isnull=True).count(),1)
                for pid in (split_adult,split_child):
                    self.assertEqual(FamilyMember.objects.get(person_id=pid,valid_to__isnull=True).family_id,split_id)
                    self.assertEqual(FamilyMember.objects.filter(person_id=pid).count(),2)
                    self.assertTrue(PersonVersion.objects.filter(person_id=pid,action="family.split").exists())
                self.assertEqual(CpMembership.objects.get(person_id=split_adult,valid_to__isnull=True).branch_id,cp.pk)
                self.assertEqual(BnMembership.objects.get(person_id=split_adult,valid_to__isnull=True).department_id,bn.pk)
                self.assertEqual(BaseAttendance.objects.get(person_id=split_adult,valid_to__isnull=True).unit_id,hn.pk)
                self.assertTrue(FamilyVersion.objects.filter(family_id=source_id,action="family.split_out").exists())
                self.assertTrue(FamilyVersion.objects.filter(family_id=split_id,action="family.split_in").exists())
            self.assertContains(client.get(f"/people/{split_adult}/",secure=True),split_data["name"])
            self.assertContains(client.get(f"/people/families/{split_id}/",secure=True),"Tách hộ — tạo gia đình mới")
            # TC-BN-07e: family lookup and member export must not expose
            # relatives who are outside the assigned department.
            bn_family_right=create_business_group(raw,"BN family lookup fixture","unit",[
                ("org.view",""),("family.view","family"),("person.view","identity"),
                ("person.view","state"),("person.view","family"),("person.search","identity"),
                ("report.export",""),("report.export","identity"),("report.export","state")])
            bn_family_grant=create_grant(raw,member.pk,bn_family_right,scope=Scope("unit",bn.pk))
            revoke_grant(raw,grant,"Fixture restrict to BN")
            scoped=detail(op_raw,split_id,1,{"scope":str(bn.pk)})
            self.assertEqual([row["id"] for row in scoped["members"]],[split_adult])
            self.assertFalse(scoped["show_address"])
            self.assertFalse(scoped["can_manage"])
            self.assertNotIn("history",scoped)
            self.assertIsNone(family_list(op_raw,1,{"scope":str(bn.pk)})["stats"])
            self.assertEqual(family_list(op_raw,1,{"scope":str(bn.pk),"q":"Split fixture child"})["page"].paginator.count,0)
            self.assertContains(client.get(f"/people/{split_adult}/",secure=True),split_data["name"])
            self.assertNotContains(client.get(f"/people/{split_adult}/",secure=True),"Split fixture child")
            self.assertEqual(client.get(f"/people/{split_child}/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/families/{split_id}/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/families/{foreign.pk}/?scope={bn.pk}",secure=True).status_code,403)
            scoped_url=f"/people/families/{split_id}/?scope={bn.pk}"
            self.assertNotContains(client.get(scoped_url,secure=True),"Split fixture child")
            self.assertEqual(client.get(f"/people/families/{source_id}/?scope={bn.pk}",secure=True).status_code,403)
            from io import BytesIO
            from zipfile import ZipFile
            exported=client.post(f"/units/departments/{bn.pk}/members/export/",{},secure=True)
            self.assertEqual(exported.status_code,200)
            with ZipFile(BytesIO(exported.content)) as book:
                sheet=book.read("xl/worksheets/sheet1.xml").decode()
                self.assertIn("Split fixture adult",sheet)
                self.assertNotIn("Split fixture child",sheet)
                self.assertNotIn(codes[split_child],sheet)
            revoke_grant(raw,bn_family_grant,"Fixture BN lookup revoke")
            self.assertEqual(client.get(scoped_url,secure=True).status_code,403)
            self.assertEqual(client.get(f"/people/families/{pk}/",secure=True).status_code,403)
            # TC-TH-15a/c/g: a wife and two children are the official
            # members; the unbelieving spouse is a count, never a Person.
            grant=create_grant(raw,member.pk,gid)
            wife=intake("Lifecycle wife fixture","female")
            first_child=intake("Lifecycle first child fixture","male")
            second_child=intake("Lifecycle second child fixture","female")
            from .models import PersonCapacity
            with tenant_transaction(tid):
                lifecycle_codes=dict(Person.objects.filter(pk__in=[wife,first_child,second_child]).values_list("pk","member_code"))
                person_count=Person.objects.count()
                external=Person.objects.create(tenant_id=tid,full_name="Lifecycle external fixture",
                    normalized_name="lifecycle external fixture")
                PersonCapacity.objects.create(tenant_id=tid,person=external,kind="external",
                    valid_from=timezone.localdate(),actor_id=operator.pk)
            with tenant_transaction(other):
                foreign_person=Person.objects.create(tenant_id=other,member_code="TH-foreign-family-fixture",
                    full_name="Lifecycle foreign fixture",normalized_name="lifecycle foreign fixture",
                    gender="male",address="Foreign fixture")
                PersonCapacity.objects.create(tenant_id=other,person=foreign_person,kind="official",
                    valid_from=timezone.localdate(),actor_id=other_owner.pk)
            roster="\n".join(lifecycle_codes[pid]+" | "+role for pid,role in
                ((wife,"representative"),(first_child,"child"),(second_child,"child")))
            lifecycle={"name":"Lifecycle family fixture","declaration":"yes","unbelieving_count":"1","roster":roster}
            for invalid in (
                {**lifecycle,"unbelieving_count":"0"},
                {**lifecycle,"unbelieving_count":"-1"},
                {**lifecycle,"unbelieving_count":"1.5"},
                {**lifecycle,"declaration":"no","unbelieving_count":"1"},
                {**lifecycle,"declaration":"unknown","unbelieving_count":"0"},
                {**lifecycle,"roster":foreign_person.member_code+" | representative"},
                {**lifecycle,"roster":"TH-missing-family-fixture | representative"},
                {**lifecycle,"roster":lifecycle_codes[wife]+" | child"},
                {**lifecycle,"roster":roster+"\n"+lifecycle_codes[first_child]+" | child"},
            ):
                with self.assertRaises(ValidationError):
                    preview(op_raw,None,invalid)
            self.assertEqual(pick_members(op_raw,None,"Lifecycle external fixture"),[])
            self.assertEqual(pick_members(op_raw,None,"Lifecycle foreign fixture"),[])
            lifecycle_id=confirm(op_raw,None,lifecycle,preview(op_raw,None,lifecycle)["token"])
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),person_count+1)
                self.assertEqual(FamilyMember.objects.filter(family_id=lifecycle_id,valid_to__isnull=True).count(),3)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=lifecycle_id,valid_to__isnull=True).member.person_id,wife)
                lifecycle_code=Family.objects.get(pk=lifecycle_id).code
            for pid in (wife,first_child,second_child):
                self.assertContains(client.get(f"/people/{pid}/",secure=True),lifecycle_code)
            self.assertEqual(family_list(op_raw,1,{"scope":"church","q":"Lifecycle family fixture"})["page"].paginator.count,1)
            # The three declarations are distinct; missing number is not zero.
            for declaration,count,expected in (("yes","",None),("no","",0),("unknown","",None),("yes","1",1)):
                changed={**lifecycle,"declaration":declaration,"unbelieving_count":count}
                confirm(op_raw,lifecycle_id,changed,preview(op_raw,lifecycle_id,changed)["token"])
                with tenant_transaction(tid):
                    family=Family.objects.get(pk=lifecycle_id)
                    self.assertEqual((family.code,family.declaration,family.unbelieving_count),(lifecycle_code,declaration,expected))
            # TC-TH-15m/d: inactivity preserves representative and membership;
            # explicit replacement preserves stable code and recorded relationships.
            edit_state(wife,"inactive","Lifecycle moved away fixture")
            with tenant_transaction(tid):
                self.assertEqual(FamilyRepresentative.objects.get(family_id=lifecycle_id,valid_to__isnull=True).member.person_id,wife)
                self.assertEqual(FamilyMember.objects.filter(family_id=lifecycle_id,valid_to__isnull=True).count(),3)
            replacement={**lifecycle,"roster":"\n".join(lifecycle_codes[pid]+" | "+role for pid,role in
                ((wife,"mother"),(first_child,"representative"),(second_child,"other")))}
            confirm(op_raw,lifecycle_id,replacement,preview(op_raw,lifecycle_id,replacement)["token"])
            with tenant_transaction(tid):
                self.assertEqual(Family.objects.get(pk=lifecycle_id).code,lifecycle_code)
                self.assertEqual(FamilyRepresentative.objects.get(family_id=lifecycle_id,valid_to__isnull=True).member.person_id,first_child)
                self.assertEqual(FamilyRepresentative.objects.filter(family_id=lifecycle_id).count(),2)
                self.assertEqual(dict(FamilyMember.objects.filter(family_id=lifecycle_id,valid_to__isnull=True).values_list("person_id","relationship")),
                    {wife:"mother",first_child:"representative",second_child:"other"})
                self.assertEqual(FamilyVersion.objects.filter(family_id=lifecycle_id).count(),6)
            # TC-TH-04c/d, TC-CP-03d/f and TC-TH-15e:
            # exercise the actual CP transfer and DOB-correction services
            # on a member with an existing family and base attendance.
            from .departments import create_department,overview,confirm_initial
            from .organization import create_unit
            from .chi_phai import preview_move,confirm_move
            relationship_group=create_business_group(raw,"Integrated relationship fixture","church",[
                ("org.create",""),("org.update",""),("age.configure",""),("cp.allocate",""),("cp.transfer",""),
                ("person.edit_identity","identity"),("person.view","contact"),("person.edit_contact","contact")])
            relationship_grant=create_grant(raw,member.pk,relationship_group)
            young=create_department(op_raw,{"name":"Lifecycle young fixture","mode":"age","min_age":0,"max_age":15})
            adult=create_department(op_raw,{"name":"Lifecycle adult fixture","mode":"age","min_age":16})
            confirm_initial(op_raw,overview(op_raw)["snapshot"])
            second_cp=create_unit(op_raw,"cp",{"name":"Lifecycle second CP fixture"})
            from .people import list_people,person_detail
            from .department_members import members,preview_group
            from .departments import create_subgroup
            from finance.models import Fund
            manual_group=create_subgroup(op_raw,young,{"name":"Lifecycle manual subgroup fixture","mode":"manual"})
            with tenant_transaction(other):
                foreign_bn=OrganizationUnit.objects.create(tenant_id=other,kind="bn",name="Lifecycle foreign BN",department_mode="manual")
            with tenant_transaction(tid):
                people_ids=list(Person.objects.order_by("pk").values_list("pk","member_code"))
                units_before=list(OrganizationUnit.objects.order_by("pk").values())
                funds_before=list(Fund.objects.order_by("pk").values())
                BaseAttendance.objects.create(tenant_id=tid,person_id=second_child,unit=hn,
                    valid_from=timezone.localdate(),actor_id=operator.pk)
            family_before=family_database_snapshot()
            def relation_rows(model):
                with tenant_transaction(tid):
                    return list(model.objects.filter(person_id=second_child).order_by("pk").values())
            base_before=relation_rows(BaseAttendance)
            def correct_birth(birth):
                data={"effective_on":day,"full_name":"Lifecycle second child fixture","gender":"female","birth_date":birth}
                return confirm_edit(op_raw,second_child,"identity",data,preview_edit(op_raw,second_child,"identity",data)["token"])
            def move_cp(branch):
                data={"branch":str(branch),"effective_on":day}
                proof=preview_move(op_raw,second_child,data)
                self.assertTrue(confirm_move(op_raw,second_child,data,proof["token"],confirmed=True))
            correct_birth("2000-01-01")
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=second_child,valid_to__isnull=True,kind="primary").department_id,adult)
            move_cp(cp.pk)
            bn_before=relation_rows(BnMembership)
            move_cp(second_cp)
            self.assertEqual(relation_rows(BnMembership),bn_before)
            self.assertEqual(relation_rows(BaseAttendance),base_before)
            self.assertEqual(family_database_snapshot(),family_before)
            cp_before=relation_rows(CpMembership)
            correct_birth(timezone.localdate().replace(month=1,day=1).isoformat())
            with tenant_transaction(tid):
                self.assertEqual(BnMembership.objects.get(person_id=second_child,valid_to__isnull=True,kind="primary").department_id,young)
            self.assertEqual(relation_rows(CpMembership),cp_before)
            self.assertEqual(relation_rows(BaseAttendance),base_before)
            self.assertEqual(family_database_snapshot(),family_before)
            contact={"effective_on":day,"address":"Lifecycle changed contact fixture","phone":"","email":""}
            confirm_edit(op_raw,second_child,"contact",contact,preview_edit(op_raw,second_child,"contact",contact)["token"])
            self.assertEqual(relation_rows(CpMembership),cp_before)
            # TC-BN-02a/d, TH-05d: one source ID and code in both projections,
            # including the changed contact; no copied profile.
            cp_rows=list_people(op_raw,"Lifecycle second child fixture","active",1,str(second_cp))["page"].object_list
            bn_rows=members(op_raw,young,{"q":"Lifecycle second child fixture"})["page"].object_list
            self.assertEqual(len(cp_rows),1)
            self.assertEqual(len(bn_rows),1)
            self.assertEqual((cp_rows[0]["pk"],cp_rows[0]["member_code"],cp_rows[0]["address"]),
                (second_child,lifecycle_codes[second_child],contact["address"]))
            self.assertEqual((bn_rows[0]["id"],bn_rows[0]["code"],bn_rows[0]["address"]),
                (second_child,lifecycle_codes[second_child],contact["address"]))
            self.assertIn(("Địa chỉ",contact["address"]),person_detail(op_raw,second_child)["fields"])
            self.assertEqual(bn_rows[0]["cp"],"Lifecycle second CP fixture")
            # Only current official members of the exact department may
            # participate in manual group assignment; no cross-tenant link.
            assign_group=create_business_group(raw,"Lifecycle subgroup fixture","church",[("bn.assign_group","")])
            assign_grant=create_grant(raw,member.pk,assign_group)
            group_data={"group":str(manual_group),"effective_on":day}
            from .models import SubgroupMembership
            with tenant_transaction(tid):
                subgroup_before=list(SubgroupMembership.objects.order_by("pk").values())
            for denied in (external.pk,foreign_person.pk,first_child):
                with self.assertRaises(PermissionDenied):
                    preview_group(op_raw,young,denied,group_data)
            with self.assertRaises(PermissionDenied):
                members(op_raw,foreign_bn.pk,{})
            with tenant_transaction(tid):
                self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),subgroup_before)
                self.assertEqual(list(Person.objects.order_by("pk").values_list("pk","member_code")),people_ids)
            revoke_grant(raw,assign_grant,"Lifecycle group fixture complete")
            bn_before=relation_rows(BnMembership)
            move_cp("")
            with tenant_transaction(tid):
                self.assertFalse(CpMembership.objects.filter(person_id=second_child,valid_to__isnull=True).exists())
                self.assertEqual(CpMembership.objects.filter(person_id=second_child).count(),2)
            self.assertEqual(relation_rows(BnMembership),bn_before)
            self.assertEqual(relation_rows(BaseAttendance),base_before)
            self.assertEqual(family_database_snapshot(),family_before)
            self.assertContains(client.get(f"/people/{second_child}/",secure=True),lifecycle_code)
            outside=list_people(op_raw,"Lifecycle second child fixture","active",1,"outside")["page"].object_list
            self.assertEqual([row["pk"] for row in outside],[second_child])
            self.assertEqual(members(op_raw,young,{"q":"Lifecycle second child fixture"})["page"].object_list[0]["cp"],"Ngoài Chi Phái")
            with tenant_transaction(tid):
                self.assertEqual(list(OrganizationUnit.objects.order_by("pk").values()),units_before)
                self.assertEqual(list(Fund.objects.order_by("pk").values()),funds_before)
                self.assertEqual(list(Person.objects.order_by("pk").values_list("pk","member_code")),people_ids)
                self.assertEqual(Tenant.objects.get().pk,tid)
            revoke_grant(raw,relationship_grant,"Integrated relationship fixture complete")
            revoke_grant(raw,grant,"Lifecycle fixture complete")


    def test_private_images_quota_validation_and_live_permissions(self):
        import io
        import os
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import Client,override_settings
        from accounts.models import AuthSession,TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group,create_grant,revoke_grant
        from .people import preview_intake,confirm_intake
        from .models import PrivateFile,Person,OrganizationUnit,CpMembership
        from .private_files import put,download,remove,meta,MAX_BYTES,filename
        from .scope_policy import Scope
        from unittest.mock import patch
        owner,operator,stranger=[self.pending("private-fixture-"+v) for v in ("owner","operator","stranger")]
        with TemporaryDirectory() as root,self.runtime(),override_settings(ECHURCH_PRIVATE_ROOT=root):
            tid=activate_registration(begin_registration(owner.pk,"Private fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Private other fixture","Fixture").request_id,stranger.pk).tenant_id
            now=timezone.now()
            def login_admin(account):
                account.refresh_from_db()
                raw,digest=new_token()
                TotpDevice.objects.create(account=account,encrypted_secret="fixture",confirmed_at=now)
                AuthSession.objects.create(account=account,digest=digest,epoch=account.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
                return raw
            raw=login_admin(owner)
            stranger_raw=login_admin(stranger)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            op_raw,digest=new_token()
            AuthSession.objects.create(account=operator,digest=digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            gid=create_business_group(raw,"Private image editor fixture","church",[
                ("org.view",""),("org.update",""),("file.download",""),("person.view","identity"),
                ("person.view","state"),("person.create",""),("person.edit_identity","identity")])
            grant=create_grant(raw,member.pk,gid)
            def file(name="fixture.png",content_type="image/png",trailer=b""):
                out=io.BytesIO()
                Image.new("RGBA",(16,16),(1,2,3,100)).save(out,format="PNG")
                return SimpleUploadedFile(name,out.getvalue()+trailer,content_type=content_type)
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            with self.assertRaises(PermissionDenied):
                put(raw,"church_logo",None,file())
            with self.assertRaises(ValidationError):
                put(op_raw,"church_logo",None,file("malicious.svg"))
            with self.assertRaises(ValidationError):
                put(op_raw,"church_logo",None,file("wrong.jpg","image/jpeg"))
            with self.assertRaises(ValidationError):
                put(op_raw,"church_logo",None,SimpleUploadedFile("bad.png",b"not image",content_type="image/png"))
            with self.assertRaises(ValidationError):
                put(op_raw,"church_logo",None,SimpleUploadedFile("large.png",b"x"*(MAX_BYTES+1),content_type="image/png"))
            with override_settings(ECHURCH_PRIVATE_ROOT=""):
                with self.assertRaises(ValidationError):
                    put(op_raw,"church_logo",None,file())
            self.assertEqual(list(Path(root).iterdir()),[])
            self.assertEqual(client.post("/files/images/edit/church_logo/",{"action":"upload","image":file(trailer=b"discard-this")},secure=True).status_code,302)
            with tenant_transaction(tid):
                row=PrivateFile.objects.get(kind="church_logo")
                key=row.storage_key
                self.assertEqual(os.stat(Path(root)/filename(key)).st_mode&0o777,0o600)
            response=client.get(f"/files/images/{key}/",secure=True)
            self.assertEqual(response.status_code,200)
            self.assertIn("no-store",response["Cache-Control"])
            self.assertEqual(response["X-Content-Type-Options"],"nosniff")
            self.assertNotIn(b"discard-this",response.content)
            with Image.open(io.BytesIO(response.content)) as image:
                self.assertEqual(image.mode,"RGBA")
            self.assertContains(client.get("/settings/church/",secure=True),str(key))
            with self.assertRaises(PermissionDenied):
                download(stranger_raw,key)
            with tenant_transaction(other):
                self.assertFalse(PrivateFile.objects.filter(storage_key=key).exists())
            used=meta(op_raw,"church_logo")["quota"]["used"]
            with patch("tenancy.private_files.QUOTA_BYTES",used):
                self.assertEqual(meta(op_raw,"church_logo")["quota"]["warning"],90)
                with self.assertRaises(ValidationError):
                    put(op_raw,"church_image",None,file())
                self.assertEqual(download(op_raw,key),response.content)
            new_key=put(op_raw,"church_logo",None,file())
            self.assertNotEqual(new_key,key)
            with self.assertRaises(PermissionDenied):
                download(op_raw,key)
            self.assertTrue((Path(root)/filename(key)).exists())
            avatar=put(op_raw,"avatar",None,file())
            self.assertContains(client.get("/auth/profile/",secure=True),str(avatar))
            with self.assertRaises(PermissionDenied):
                download(raw,avatar)
            data={"full_name":"Private person fixture","gender":"female","address":"Fixture",
                  "state":"active","effective_on":timezone.localdate().isoformat()}
            pid=confirm_intake(op_raw,data,preview_intake(op_raw,data)["token"])
            photo=put(op_raw,"person_photo",pid,file())
            self.assertContains(client.get(f"/people/{pid}/",secure=True),str(photo))
            with tenant_transaction(tid):
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Private CP fixture")
                CpMembership.objects.create(tenant_id=tid,person_id=pid,branch=cp,valid_from=timezone.localdate(),actor_id=operator.pk)
            scoped=create_business_group(raw,"Private CP viewer fixture","unit",[
                ("org.view",""),("person.view","identity"),("person.view","state"),("file.download","")])
            scope_grant=create_grant(raw,member.pk,scoped,scope=Scope("unit",cp.pk))
            revoke_grant(raw,grant,"Private fixture scope")
            self.assertEqual(client.get(f"/files/images/{photo}/",secure=True).status_code,200)
            self.assertEqual(client.get(f"/files/images/{new_key}/",secure=True).status_code,403)
            self.assertEqual(client.get(f"/files/images/person/{pid}/",secure=True).status_code,403)
            revoke_grant(raw,scope_grant,"Private fixture revoke")
            self.assertEqual(client.get(f"/files/images/{photo}/",secure=True).status_code,403)
            identity_only=create_business_group(raw,"Private CP incomplete fixture","unit",[
                ("org.view",""),("person.view","identity"),("file.download","")])
            identity_grant=create_grant(raw,member.pk,identity_only,scope=Scope("unit",cp.pk))
            self.assertEqual(client.get(f"/files/images/{photo}/",secure=True).status_code,403)
            revoke_grant(raw,identity_grant,"Private fixture incomplete scope")
            edit_only=create_business_group(raw,"Private editor without download fixture","church",[
                ("org.view",""),("org.update",""),("person.view","identity"),("person.edit_identity","identity")])
            edit_grant=create_grant(raw,member.pk,edit_only)
            edit_page=client.get(f"/files/images/person/{pid}/",secure=True)
            self.assertContains(edit_page,"Bỏ ảnh")
            self.assertNotContains(edit_page,str(photo))
            self.assertEqual(client.get(f"/files/images/{photo}/",secure=True).status_code,403)
            revoke_grant(raw,edit_grant,"Private fixture edit only")

            self.assertEqual(client.get(f"/files/images/{avatar}/",secure=True).status_code,200)
            grant=create_grant(raw,member.pk,gid)
            original=Path(root)/filename(new_key)
            original.write_bytes(b"tampered")
            with self.assertRaises(PermissionDenied):
                download(op_raw,new_key)
            remove(op_raw,"church_logo",None)
            with self.assertRaises(PermissionDenied):
                download(op_raw,new_key)
            self.assertTrue(original.exists())
            # D-104: review-only inventory, including retired and other-tenant links.
            from datetime import timedelta
            from hashlib import sha256
            from .private_files import storage_inventory
            from .maintenance import retention_inventory
            orphan=Path(root)/filename(uuid.uuid4())
            recent=Path(root)/filename(uuid.uuid4())
            other_key=uuid.uuid4()
            other_file=Path(root)/filename(other_key)
            missing_key=uuid.uuid4()
            for path in (orphan,recent,other_file):
                path.write_bytes(b"fixture")
                path.chmod(0o600)
            old=(now-timedelta(days=8)).timestamp()
            for path in (orphan,other_file,Path(root)/filename(key),original):
                os.utime(path,(old,old))
            with tenant_transaction(other):
                PrivateFile.objects.create(tenant_id=other,kind="church_logo",storage_key=other_key,
                    size=7,digest=sha256(b"fixture").hexdigest(),uploader_id=stranger.pk)
                PrivateFile.objects.create(tenant_id=other,kind="church_image",storage_key=missing_key,
                    size=7,digest=sha256(b"fixture").hexdigest(),uploader_id=stranger.pk)
            link=Path(root)/filename(uuid.uuid4())
            link.symlink_to(orphan)
            with override_settings(ECHURCH_PRIVATE_ROOT=""):
                self.assertIsNone(storage_inventory(now=now))
            before=set(Path(root).iterdir())
            counts=storage_inventory(now=now)
            self.assertEqual(counts,{"old_unlinked_review":1,"missing_linked_review":1,"unsafe_linked_review":1})
            self.assertEqual(retention_inventory(now=now)["private_file_review"],counts)
            self.assertEqual(set(Path(root).iterdir()),before)
            self.assertEqual(other_file.read_bytes(),b"fixture")
            self.assertEqual(orphan.read_bytes(),b"fixture")
            with tenant_transaction(other):
                self.assertEqual(PrivateFile.objects.count(),2)
            with tenant_transaction(tid):
                self.assertTrue(PrivateFile.objects.filter(storage_key=key,retired_at__isnull=False).exists())
            revoke_grant(raw,grant,"Private fixture finished")


    def test_person_merge_preserves_alias_history_and_blocks_family_conflict(self):
        from django.test import Client
        from django.core.exceptions import ValidationError
        from accounts.models import AuthSession,TotpDevice
        from accounts.security import new_token
        from .grants import create_business_group,create_grant,revoke_grant
        from .people import preview_intake,confirm_intake,list_people
        from .person_merge import candidates,preview,confirm
        from .families import preview as family_preview,confirm as family_confirm
        from .models import Person,PersonMerge,PersonCapacity,PersonVersion,FamilyMember,Family,BaseAttendance,OrganizationUnit
        owner,operator,stranger=[self.pending("merge-fixture-"+v) for v in ("owner","operator","stranger")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Merge fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Other merge fixture","Fixture").request_id,stranger.pk).tenant_id
            now=timezone.now()
            day=timezone.localdate().isoformat()
            owner.refresh_from_db()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                operator.active_tenant_id=tid
                operator.account_state=User.State.ACTIVE
                operator.is_active=True
                operator.save(update_fields=["active_tenant","account_state","is_active"])
                member=TenantAccount.objects.create(tenant_id=tid,account=operator,active=True)
            op_raw,digest=new_token()
            AuthSession.objects.create(account=operator,digest=digest,epoch=operator.session_epoch,created_at=now,last_seen=now)
            rights=[("person.merge",""),("person.create",""),("person.search","identity"),("org.view",""),("person.external_manage",""),("file.download",""),("person.edit_identity","identity"),("person.delete",""),
                ("audit.view","history"),("person.edit_contact","contact"),("base.attendance",""),
                ("family.view","family"),("family.manage","family"),("person.view","family")]
            rights.extend(("person.view",g) for g in ("identity","contact","spiritual","state","state_reason"))
            gid=create_business_group(raw,"Merge operator fixture","church",rights)
            grant=create_grant(raw,member.pk,gid)
            def intake(name,address):
                d={"full_name":name,"address":address,"gender":"female","state":"active","effective_on":day}
                return confirm_intake(op_raw,d,preview_intake(op_raw,d)["token"],True)
            main=intake("Duplicate fixture","Main address")
            dup=intake("Duplicate fixture","Source address")
            rep=intake("Family representative fixture","Other address")
            with tenant_transaction(tid):
                main_code=Person.objects.get(pk=main).member_code
                dup_code=Person.objects.get(pk=dup).member_code
                rep_code=Person.objects.get(pk=rep).member_code
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Merge base fixture")
                BaseAttendance.objects.create(tenant_id=tid,person_id=dup,unit=hn,valid_from=timezone.localdate(),actor_id=operator.pk)
                count_before=PersonVersion.objects.filter(person_id=dup).count()
                old_versions=list(PersonVersion.objects.filter(person_id__in=(main,dup)).order_by("pk").values())
            self.assertEqual(candidates(op_raw,main)["candidates"][0]["id"],dup)
            with self.assertRaises(PermissionDenied):
                candidates(raw,main)
            family_data={"name":"Merge source family","declaration":"yes","unbelieving_count":"2",
                         "roster":dup_code+" | representative"}
            family_id=family_confirm(op_raw,None,family_data,family_preview(op_raw,None,family_data)["token"])
            data={"reason":"Verified fixture same person","confirmed":"on","choose_address":"duplicate"}
            with self.assertRaises(ValidationError):
                preview(op_raw,main,dup,data)
            with tenant_transaction(tid):
                self.assertFalse(PersonMerge.objects.exists())
            family_data["roster"]=rep_code+" | representative\n"+dup_code+" | child"
            family_confirm(op_raw,family_id,family_data,family_preview(op_raw,family_id,family_data)["token"])
            p=preview(op_raw,main,dup,data)
            client=Client()
            client.cookies["echurch_auth"]=op_raw
            self.assertContains(client.get(f"/people/{main}/merge/",secure=True),dup_code)
            self.assertContains(client.post(f"/people/{main}/merge/{dup}/",data,secure=True),"Xác nhận hợp nhất")
            with tenant_transaction(tid):
                self.assertFalse(PersonMerge.objects.exists())
            revoke_grant(raw,grant,"Merge permission revoked")
            with self.assertRaises(PermissionDenied):
                confirm(op_raw,main,dup,data,p["token"])
            grant=create_grant(raw,member.pk,gid)
            p=preview(op_raw,main,dup,data)
            from .models import AuditEvent
            with tenant_transaction(tid):
                merge_audits=AuditEvent.objects.filter(action="person.merge",object_kind="person",object_id=str(main))
                self.assertFalse(merge_audits.exists())
            merge_started=timezone.now()
            self.assertEqual(confirm(op_raw,main,dup,data,p["token"]),main)
            with self.assertRaises(PermissionDenied):
                confirm(op_raw,main,dup,data,p["token"])
            with tenant_transaction(tid):
                event=merge_audits.get()
                alias=PersonMerge.objects.get(duplicate_id=dup)
                self.assertEqual((event.actor_id,event.tenant_id,event.result),(operator.pk,tid,"success"))
                self.assertGreaterEqual(event.created_at,merge_started)
                self.assertLessEqual(event.created_at,timezone.now())
                self.assertEqual(event.before,{})
                self.assertEqual(event.after,{"merge_id":alias.pk})
                self.assertEqual(event.reason,"")
                for secret in (op_raw,raw,p["token"]):
                    self.assertNotIn(secret,repr((event.before,event.after,event.reason)))
                self.assertEqual(Person.objects.get(pk=main).member_code,main_code)
                self.assertEqual(Person.objects.get(pk=main).address,"Source address")
                self.assertEqual(Person.objects.get(pk=dup).member_code,dup_code)
                self.assertEqual(PersonMerge.objects.get(duplicate_id=dup).canonical_id,main)
                self.assertFalse(PersonCapacity.objects.filter(person_id=dup,valid_to__isnull=True).exists())
                self.assertGreater(PersonVersion.objects.filter(person_id=dup).count(),count_before)
                self.assertEqual(list(PersonVersion.objects.filter(pk__in=[v["id"] for v in old_versions]).order_by("pk").values()),old_versions)
                self.assertTrue(BaseAttendance.objects.filter(person_id=main,unit=hn,valid_to__isnull=True).exists())
                self.assertFalse(BaseAttendance.objects.filter(person_id=dup,valid_to__isnull=True).exists())
                self.assertTrue(FamilyMember.objects.filter(person_id=main,family_id=family_id,valid_to__isnull=True).exists())
                self.assertFalse(FamilyMember.objects.filter(person_id=dup,valid_to__isnull=True).exists())
                self.assertEqual(Family.objects.get(pk=family_id).unbelieving_count,2)
            self.assertEqual(list_people(op_raw,dup_code,"active",1)["page"].paginator.count,1)
            self.assertContains(client.get(f"/people/{main}/",secure=True),dup_code)
            self.assertContains(client.get(f"/people/{dup}/history/",secure=True),"Đã hợp nhất")
            with tenant_transaction(other):
                self.assertFalse(PersonMerge.objects.exists())
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                PersonMerge.objects.filter(duplicate_id=dup).update(canonical_id=rep)
            from .external_people import preview_external,confirm_external,external_list
            from .private_files import put,download,filename
            from .models import PrivateFile,CpMembership
            from django.core.files.uploadedfile import SimpleUploadedFile
            from django.test import override_settings
            from tempfile import TemporaryDirectory
            from pathlib import Path
            from PIL import Image
            import io
            def external(name,address):
                d={"full_name":name,"gender":"female","address":address,"effective_on":day}
                return confirm_external(op_raw,None,None,d,preview_external(op_raw,None,None,d)["token"],True)
            ext=external("Duplicate fixture","Source address")
            self.assertIn(ext,[row["id"] for row in candidates(op_raw,main)["candidates"]])
            with self.assertRaises(ValidationError):
                preview(op_raw,ext,main,{"reason":"Wrong direction","confirmed":"on"})
            with tenant_transaction(tid):
                BaseAttendance.objects.create(tenant_id=tid,person_id=ext,unit=hn,valid_from=timezone.localdate(),actor_id=operator.pk)
            ext_data={"reason":"Verified external fixture","confirmed":"on"}
            proof=preview(op_raw,main,ext,ext_data)
            self.assertEqual(confirm(op_raw,main,ext,ext_data,proof["token"]),main)
            with tenant_transaction(tid):
                self.assertEqual(PersonCapacity.objects.get(person_id=main,valid_to__isnull=True).kind,"official")
                self.assertFalse(PersonCapacity.objects.filter(person_id=ext,valid_to__isnull=True).exists())
                self.assertEqual(BaseAttendance.objects.filter(person_id=main,unit=hn,valid_to__isnull=True).count(),1)
            self.assertContains(client.get(f"/people/{ext}/history/",secure=True),"Đã hợp nhất")
            outside1=external("External merge fixture","")
            outside2=external("External merge fixture","")
            d={"reason":"External consolidation","confirmed":"on"}
            self.assertEqual(confirm(op_raw,outside1,outside2,d,preview(op_raw,outside1,outside2,d)["token"]),outside1)
            with tenant_transaction(tid):
                self.assertEqual(PersonCapacity.objects.get(person_id=outside1,valid_to__isnull=True).kind,"external")
                self.assertIsNone(Person.objects.get(pk=outside1).member_code)
            self.assertContains(client.get("/people/external/",secure=True),"Đối chiếu / hợp nhất")
            # TC-TH-12/FR-MV-02: transfer current ministry assignments to
            # the canonical profile without rewriting completed intervals.
            from .ministry import preview as role_preview,confirm as role_confirm
            from .models import MinistryAssignment,AuditEvent
            role_main=external("Ministry merge fixture","")
            role_dup=external("Ministry merge fixture","")
            role_group=create_business_group(raw,"Ministry merge rights fixture","church",[
                ("leadership.assign",""),("leadership.end","")])
            role_grant=create_grant(raw,member.pk,role_group)
            def assign(person,kind,title):
                values={"person_id":person,"kind":kind,"title":title,"effective_on":day}
                return role_confirm(op_raw,"assign",None,values,role_preview(op_raw,"assign",None,values)["token"])
            existing=assign(role_main,"assistant","Shared role fixture")
            duplicate=assign(role_dup,"assistant","Shared role fixture")
            pastor=assign(role_dup,"pastor","Pastor fixture")
            past=assign(role_dup,"staff","Former service fixture")
            end_data={"effective_on":day}
            role_confirm(op_raw,"end",past,end_data,role_preview(op_raw,"end",past,end_data)["token"])
            with tenant_transaction(tid):
                old_history=MinistryAssignment.objects.filter(pk=past).values().get()
                existing_role=MinistryAssignment.objects.filter(pk=existing).values().get()
            role_data={"reason":"Confirmed ministry duplicate fixture","confirmed":"on"}
            stale=preview(op_raw,role_main,role_dup,role_data)["token"]
            extra=assign(role_dup,"staff","Additional fixture")
            with self.assertRaises(ValidationError):
                confirm(op_raw,role_main,role_dup,role_data,stale)
            revoke_grant(raw,role_grant,"Role rights revoked fixture")
            with self.assertRaises(PermissionDenied):
                preview(op_raw,role_main,role_dup,role_data)
            role_grant=create_grant(raw,member.pk,role_group)
            with tenant_transaction(tid):
                grants_before=list(AccessGrant.objects.order_by("pk").values())
            proof=preview(op_raw,role_main,role_dup,role_data)
            self.assertTrue(any("Mục vụ" in item for item in proof["summary"]))
            self.assertEqual(confirm(op_raw,role_main,role_dup,role_data,proof["token"]),role_main)
            with tenant_transaction(tid):
                self.assertFalse(MinistryAssignment.objects.filter(person_id=role_dup,valid_to__isnull=True).exists())
                self.assertEqual(MinistryAssignment.objects.filter(person_id=role_main,valid_to__isnull=True).count(),3)
                self.assertEqual(MinistryAssignment.objects.filter(pk=past).values().get(),old_history)
                self.assertEqual(MinistryAssignment.objects.filter(pk=existing).values().get(),existing_role)
                for role_id in (pastor,extra):
                    old_role=MinistryAssignment.objects.get(pk=role_id)
                    new_role=MinistryAssignment.objects.get(person_id=role_main,kind=old_role.kind,
                        title=old_role.title,valid_to__isnull=True)
                    self.assertEqual((old_role.valid_to,old_role.to_sequence),(new_role.valid_from,new_role.from_sequence))
                self.assertIsNotNone(MinistryAssignment.objects.get(pk=duplicate).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grants_before)
                self.assertEqual(PersonCapacity.objects.get(person_id=role_main,valid_to__isnull=True).kind,"external")
                self.assertFalse(PersonCapacity.objects.filter(person_id=role_dup,valid_to__isnull=True).exists())
                self.assertEqual(AuditEvent.objects.filter(action="leadership.merge").count(),3)
            # HN/DN source eligibility may be supplied by the ministry interval
            # transferred in the same atomic consolidation.
            from .models import UnitOfficeRole,UnitOfficeAssignment
            base_main=external("Base ministry merge fixture","")
            base_dup=external("Base ministry merge fixture","")
            base_conflict=external("Base ministry merge fixture","")
            serving=assign(base_dup,"assistant","Base service fixture")
            assign(base_conflict,"assistant","Conflict service fixture")
            with tenant_transaction(tid):
                base=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Ministry base merge fixture")
                head_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=base,kind="head",name="Người phụ trách",normalized_name="người phụ trách",actor=operator)
                treasurer_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=base,kind="treasurer",name="Thủ quỹ",normalized_name="thủ quỹ",actor=operator)
                base_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=base,role=head_role,kind="head",person_id=base_dup,valid_from=timezone.localdate(),actor=operator)
                base_conflict_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=base,role=treasurer_role,kind="treasurer",person_id=base_conflict,valid_from=timezone.localdate(),actor=operator)
                base_grants=list(AccessGrant.objects.order_by("pk").values())
                base_attendance=list(BaseAttendance.objects.order_by("pk").values())
            with self.assertRaisesMessage(ValidationError,"Xung đột cặp chức danh"):
                preview(op_raw,base_conflict,base_dup,role_data)
            with tenant_transaction(tid):
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=base_office.pk).valid_to)
                self.assertIsNone(MinistryAssignment.objects.get(pk=serving).valid_to)
            plan=preview(op_raw,base_main,base_dup,role_data)
            self.assertTrue(any("Ministry base merge fixture" in item for item in plan["summary"]))
            self.assertEqual(confirm(op_raw,base_main,base_dup,role_data,plan["token"]),base_main)
            with tenant_transaction(tid):
                closed=UnitOfficeAssignment.objects.get(pk=base_office.pk)
                current_office=UnitOfficeAssignment.objects.get(unit=base,person_id=base_main,kind="head",valid_to__isnull=True)
                self.assertEqual((closed.valid_to,closed.to_sequence),(current_office.valid_from,current_office.from_sequence))
                self.assertTrue(MinistryAssignment.objects.filter(person_id=base_main,kind="assistant",title="Base service fixture",valid_to__isnull=True).exists())
                self.assertFalse(MinistryAssignment.objects.filter(person_id=base_dup,valid_to__isnull=True).exists())
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=base_conflict_office.pk).valid_to)
                self.assertEqual(PersonCapacity.objects.get(person_id=base_main,valid_to__isnull=True).kind,"external")
                self.assertIsNone(Person.objects.get(pk=base_main).member_code)
                self.assertEqual(list(BaseAttendance.objects.order_by("pk").values()),base_attendance)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),base_grants)
            # Same-source BCS/BTS merge: transfer and retain history, reject
            # conflicting fixed offices before any source rows are closed.
            from .models import DeaconMembership,BtsAssignment
            bcs_main=intake("Deacon merge fixture","Fixture")
            bcs_dup=intake("Deacon merge fixture","Fixture")
            other_deacon=intake("Deacon merge fixture","Fixture")
            today=timezone.localdate()
            with tenant_transaction(tid):
                source=DeaconMembership.objects.create(tenant_id=tid,person_id=bcs_dup,valid_from=today,actor=operator)
                office=BtsAssignment.objects.create(tenant_id=tid,deacon=source,kind="secretary",valid_from=today,actor=operator)
                ended=BtsAssignment.objects.create(tenant_id=tid,deacon=source,kind="additional",title="Former fixture",
                    valid_from=today,valid_to=today,to_sequence=2,actor=operator)
                ended_snapshot=BtsAssignment.objects.filter(pk=ended.pk).values().get()
                grant_snapshot=list(AccessGrant.objects.order_by("pk").values())
            bcs_data={"reason":"Verified same deacon fixture","confirmed":"on"}
            old_proof=preview(op_raw,bcs_main,bcs_dup,bcs_data)
            revoke_grant(raw,role_grant,"BCS merge rights revoked fixture")
            with self.assertRaises(PermissionDenied):
                confirm(op_raw,bcs_main,bcs_dup,bcs_data,old_proof["token"])
            role_grant=create_grant(raw,member.pk,role_group)
            with tenant_transaction(tid):
                grant_snapshot=list(AccessGrant.objects.order_by("pk").values())
            proof=preview(op_raw,bcs_main,bcs_dup,bcs_data)
            self.assertTrue(any("BCS:" in row for row in proof["summary"]))
            self.assertTrue(any("BTS" in row for row in proof["summary"]))
            self.assertEqual(confirm(op_raw,bcs_main,bcs_dup,bcs_data,proof["token"]),bcs_main)
            with tenant_transaction(tid):
                canonical=DeaconMembership.objects.get(person_id=bcs_main,valid_to__isnull=True)
                new_office=BtsAssignment.objects.get(deacon=canonical,kind="secretary",valid_to__isnull=True)
                old_office=BtsAssignment.objects.get(pk=office.pk)
                self.assertEqual((old_office.valid_to,old_office.to_sequence),(new_office.valid_from,new_office.from_sequence))
                self.assertFalse(DeaconMembership.objects.filter(person_id=bcs_dup,valid_to__isnull=True).exists())
                self.assertEqual(BtsAssignment.objects.filter(pk=ended.pk).values().get(),ended_snapshot)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grant_snapshot)
                conflict=DeaconMembership.objects.create(tenant_id=tid,person_id=other_deacon,valid_from=today,actor=operator)
                treasurer=BtsAssignment.objects.create(tenant_id=tid,deacon=conflict,kind="treasurer",valid_from=today,actor=operator)
            with self.assertRaises(ValidationError):
                preview(op_raw,bcs_main,other_deacon,bcs_data)
            with tenant_transaction(tid):
                self.assertIsNone(BtsAssignment.objects.get(pk=treasurer.pk).valid_to)
                self.assertFalse(PersonMerge.objects.filter(duplicate_id=other_deacon).exists())
            from .church_leadership import preview as bcs_preview,confirm as bcs_confirm
            bcs_confirm(op_raw,"end_office",treasurer.pk,end_data,bcs_preview(op_raw,"end_office",treasurer.pk,end_data)["token"])
            with tenant_transaction(tid):
                # Identical active membership and additional role deduplicate;
                # neither closed source history nor canonical rows are rewritten.
                left_extra=BtsAssignment.objects.create(tenant_id=tid,deacon=canonical,kind="additional",
                    title="Shared fixture",valid_from=today,actor=operator)
                right_extra=BtsAssignment.objects.create(tenant_id=tid,deacon=conflict,kind="additional",
                    title="Shared fixture",valid_from=today,actor=operator)
                old_left=BtsAssignment.objects.filter(pk=left_extra.pk).values().get()
            proof=preview(op_raw,bcs_main,other_deacon,bcs_data)
            self.assertEqual(confirm(op_raw,bcs_main,other_deacon,bcs_data,proof["token"]),bcs_main)
            with tenant_transaction(tid):
                self.assertEqual(DeaconMembership.objects.filter(person_id=bcs_main,valid_to__isnull=True).count(),1)
                self.assertEqual(BtsAssignment.objects.filter(deacon=canonical,kind="additional",title="Shared fixture",valid_to__isnull=True).count(),1)
                self.assertEqual(BtsAssignment.objects.filter(pk=left_extra.pk).values().get(),old_left)
                self.assertIsNotNone(BtsAssignment.objects.get(pk=right_extra.pk).valid_to)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),grant_snapshot)
            # FR-BCS-02/03: a different term must be reconciled at the
            # source; pending warnings cannot be discarded by merging.
            from .models import LeadershipTerm,DeaconWarning
            from .church_leadership import preview_warning,confirm_warning
            from .people import preview_edit,confirm_edit
            term_dup=intake("Deacon merge fixture","Fixture")
            with tenant_transaction(tid):
                separate_term=LeadershipTerm.objects.create(tenant_id=tid,name="Separate merge term",
                    starts_on=today,actor=operator)
                term_source=DeaconMembership.objects.create(tenant_id=tid,person_id=term_dup,
                    term=separate_term,valid_from=today,actor=operator)
                old_term_source=DeaconMembership.objects.filter(pk=term_source.pk).values().get()
            with self.assertRaisesMessage(ValidationError,"Nhiệm kỳ Chấp sự xung đột"):
                preview(op_raw,bcs_main,term_dup,bcs_data)
            with tenant_transaction(tid):
                self.assertEqual(DeaconMembership.objects.filter(pk=term_source.pk).values().get(),old_term_source)
                self.assertFalse(PersonMerge.objects.filter(duplicate_id=term_dup).exists())
            renew={"effective_on":day,"elected":"on"}
            renewed=bcs_confirm(op_raw,"renew",term_source.pk,renew,bcs_preview(op_raw,"renew",term_source.pk,renew)["token"])[0]
            initial_proof=preview(op_raw,bcs_main,term_dup,bcs_data)
            state_group=create_business_group(raw,"BCS state review fixture","church",[
                ("person.edit_state","state"),("person.edit_state","state_reason")])
            state_grant=create_grant(raw,member.pk,state_group)
            def set_source_state(state,reason=""):
                values={"effective_on":day,"state":state,"reason":reason}
                confirm_edit(op_raw,term_dup,"state",values,preview_edit(op_raw,term_dup,"state",values)["token"])
            set_source_state("inactive","Fixture review")
            set_source_state("active")
            with tenant_transaction(tid):
                pending=DeaconWarning.objects.get(deacon_id=renewed,kind="inactive")
                self.assertIsNone(pending.resolved_at)
                self.assertIsNone(DeaconMembership.objects.get(pk=renewed).valid_to)
            with self.assertRaises(PermissionDenied):
                confirm(op_raw,bcs_main,term_dup,bcs_data,initial_proof["token"])
            review_group=create_business_group(raw,"BCS merge review fixture","church",[("leadership.review","")])
            review_grant=create_grant(raw,member.pk,review_group)
            with self.assertRaisesMessage(ValidationError,"Hồ sơ trùng còn cảnh báo BCS/BTS chưa xử lý"):
                preview(op_raw,bcs_main,term_dup,bcs_data)
            bcs_confirm(op_raw,"end_deacon",renewed,end_data,bcs_preview(op_raw,"end_deacon",renewed,end_data)["token"])
            # A genuine state transition back to active still cannot recreate
            # a closed term or an ended BTS role.
            set_source_state("inactive","Second fixture review")
            set_source_state("active")
            with tenant_transaction(tid):
                self.assertFalse(DeaconMembership.objects.filter(person_id=term_dup,valid_to__isnull=True).exists())
                self.assertIsNotNone(DeaconMembership.objects.get(pk=renewed).valid_to)
                self.assertFalse(PersonMerge.objects.filter(duplicate_id=term_dup).exists())
            decision={"resolution":"Fixture confirmed ended"}
            confirm_warning(op_raw,pending.pk,decision,preview_warning(op_raw,pending.pk,decision)["token"])
            with self.assertRaises(ValidationError):
                confirm(op_raw,bcs_main,term_dup,bcs_data,initial_proof["token"])
            ready=preview(op_raw,bcs_main,term_dup,bcs_data)
            self.assertEqual(confirm(op_raw,bcs_main,term_dup,bcs_data,ready["token"]),bcs_main)
            with tenant_transaction(tid):
                self.assertIsNotNone(DeaconWarning.objects.get(pk=pending.pk).resolved_at)
                self.assertEqual(DeaconMembership.objects.filter(person_id=bcs_main,valid_to__isnull=True).count(),1)
                self.assertFalse(DeaconMembership.objects.filter(person_id=term_dup,valid_to__isnull=True).exists())
            revoke_grant(raw,review_grant,"End BCS review fixture")
            revoke_grant(raw,state_grant,"End BCS state fixture")
            from .models import UnitOfficeRole,UnitOfficeAssignment,UnitOfficeWarning
            office_main=intake("Unit office merge fixture","Fixture")
            office_dup=intake("Unit office merge fixture","Fixture")
            office_conflict=intake("Unit office merge fixture","Fixture")
            with tenant_transaction(tid):
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="Merge office fixture")
                head_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,kind="head",name="Trưởng Ban",normalized_name="trưởng ban",actor=operator)
                fund_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,kind="treasurer",name="Thủ quỹ",normalized_name="thủ quỹ",actor=operator)
                source_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=unit,role=head_role,kind="head",person_id=office_dup,valid_from=today,actor=operator)
                from .models import Subgroup,SubgroupMembership
                merge_child=Subgroup.objects.create(tenant_id=tid,department=unit,name="Merge subgroup fixture",mode="manual")
                child_role=UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,subgroup=merge_child,kind="additional",
                    name="Người phụ trách",normalized_name="nguoi phu trach",actor=operator)
                child_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=unit,role=child_role,kind="additional",
                    person_id=office_dup,valid_from=today,actor=operator)
                subgroup_before=list(SubgroupMembership.objects.order_by("pk").values())
                conflict_office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=unit,role=fund_role,kind="treasurer",person_id=office_conflict,valid_from=today,actor=operator)
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Merge HN fixture")
                dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="Merge DN fixture")
                base_sources=[]
                for base in (hn,dn):
                    role=UnitOfficeRole.objects.create(tenant_id=tid,unit=base,kind="head",name="Người phụ trách",normalized_name="người phụ trách",actor=operator)
                    base_sources.append(UnitOfficeAssignment.objects.create(tenant_id=tid,unit=base,role=role,kind="head",person_id=office_dup,valid_from=today,actor=operator))
                from .models import BaseAttendance
                attendance_before=list(BaseAttendance.objects.order_by("pk").values())
                snapshot_grants=list(AccessGrant.objects.order_by("pk").values())
            with self.assertRaisesMessage(ValidationError,"Xung đột cặp chức danh"):
                preview(op_raw,office_conflict,office_dup,bcs_data)
            plan=preview(op_raw,office_main,office_dup,bcs_data)
            self.assertTrue(any("Merge office fixture" in row for row in plan["summary"]))
            self.assertTrue(any("Merge subgroup fixture" in row for row in plan["summary"]))
            for base in (hn,dn):
                self.assertTrue(any(base.name in row for row in plan["summary"]))
            self.assertEqual(confirm(op_raw,office_main,office_dup,bcs_data,plan["token"]),office_main)
            with tenant_transaction(tid):
                old=UnitOfficeAssignment.objects.get(pk=source_office.pk)
                new=UnitOfficeAssignment.objects.get(unit=unit,person_id=office_main,kind="head",valid_to__isnull=True)
                self.assertEqual((old.valid_to,old.to_sequence),(new.valid_from,new.from_sequence))
                self.assertFalse(UnitOfficeAssignment.objects.filter(person_id=office_dup,valid_to__isnull=True).exists())
                self.assertIsNone(UnitOfficeAssignment.objects.get(pk=conflict_office.pk).valid_to)
                closed_child=UnitOfficeAssignment.objects.get(pk=child_office.pk)
                new_child=UnitOfficeAssignment.objects.get(role=child_role,person_id=office_main,valid_to__isnull=True)
                self.assertEqual((closed_child.valid_to,closed_child.to_sequence),(new_child.valid_from,new_child.from_sequence))
                self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),subgroup_before)
                for base_source in base_sources:
                    closed=UnitOfficeAssignment.objects.get(pk=base_source.pk)
                    current_office=UnitOfficeAssignment.objects.get(unit_id=closed.unit_id,person_id=office_main,kind="head",valid_to__isnull=True)
                    self.assertEqual((closed.valid_to,closed.to_sequence),(current_office.valid_from,current_office.from_sequence))
                self.assertEqual(list(BaseAttendance.objects.order_by("pk").values()),attendance_before)
                self.assertEqual(list(AccessGrant.objects.order_by("pk").values()),snapshot_grants)
            revoke_grant(raw,role_grant,"End ministry merge test")
            photo_source=intake("Duplicate fixture","Source address")
            with TemporaryDirectory() as root,override_settings(ECHURCH_PRIVATE_ROOT=root):
                def file(color):
                    buf=io.BytesIO()
                    Image.new("RGB",(8,8),color).save(buf,format="PNG")
                    return SimpleUploadedFile("fixture.png",buf.getvalue(),content_type="image/png")
                first=put(op_raw,"person_photo",main,file("red"))
                second=put(op_raw,"person_photo",photo_source,file("blue"))
                img_data={"reason":"Verified image source","confirmed":"on","choose_photo":"duplicate"}
                token=preview(op_raw,main,photo_source,img_data)["token"]
                replacement=put(op_raw,"person_photo",photo_source,file("green"))
                with self.assertRaises(ValidationError):
                    confirm(op_raw,main,photo_source,img_data,token)
                token=preview(op_raw,main,photo_source,img_data)["token"]
                self.assertEqual(confirm(op_raw,main,photo_source,img_data,token),main)
                with tenant_transaction(tid):
                    self.assertEqual(PrivateFile.objects.get(storage_key=replacement).person_id,main)
                    self.assertIsNotNone(PrivateFile.objects.get(storage_key=first).retired_at)
                    self.assertIsNotNone(PrivateFile.objects.get(storage_key=second).retired_at)
                self.assertTrue((Path(root)/filename(first)).exists())
                self.assertTrue((Path(root)/filename(second)).exists())
                self.assertTrue(download(op_raw,replacement))
                with self.assertRaises(PermissionDenied):
                    download(op_raw,first)
            from .mistaken_records import meta as mistaken_meta,preview as mistaken_preview,confirm as mistaken_confirm
            from .people import duplicates
            from .models import AuditEvent,MemberState
            wrong=intake("Mistaken fixture","Mistaken address")
            data={"reason":"Verified erroneous intake","confirmed":"on"}
            with tenant_transaction(tid):
                wrong_code=Person.objects.get(pk=wrong).member_code
            with self.assertRaises(PermissionDenied):
                mistaken_preview(raw,wrong,data)
            self.assertContains(client.get(f"/people/{wrong}/mistaken/",secure=True),"Kiểm tra và xem trước")
            self.assertContains(client.post(f"/people/{wrong}/mistaken/",data,secure=True),"Xác nhận hủy hồ sơ nhập nhầm")
            with tenant_transaction(tid):
                self.assertTrue(PersonCapacity.objects.filter(person_id=wrong,valid_to__isnull=True).exists())
            token=mistaken_preview(op_raw,wrong,data)
            with self.assertRaises(ValidationError):
                mistaken_confirm(op_raw,wrong,{**data,"reason":"Changed reason"},token)
            revoke_grant(raw,grant,"Mistaken workflow revoke")
            with self.assertRaises(PermissionDenied):
                mistaken_confirm(op_raw,wrong,data,token)
            grant=create_grant(raw,member.pk,gid)
            token=mistaken_preview(op_raw,wrong,data)
            self.assertEqual(mistaken_confirm(op_raw,wrong,data,token),"official")
            with self.assertRaises(PermissionDenied):
                mistaken_confirm(op_raw,wrong,data,token)
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.get(pk=wrong).member_code,wrong_code)
                self.assertEqual(PersonVersion.objects.filter(person_id=wrong).count(),2)
                self.assertFalse(PersonCapacity.objects.filter(person_id=wrong,valid_to__isnull=True).exists())
                self.assertFalse(MemberState.objects.filter(person_id=wrong,valid_to__isnull=True).exists())
                self.assertTrue(AuditEvent.objects.filter(object_kind="person",object_id=str(wrong),action="person.delete_mistaken",reason=data["reason"]).exists())
                self.assertFalse(duplicates(tid,{"full_name":"Mistaken fixture","address":"Mistaken address","birth_date":None,"phone":""}))
            self.assertEqual(list_people(op_raw,wrong_code,"active",1)["page"].paginator.count,0)
            self.assertEqual(client.get(f"/people/{wrong}/",secure=True).status_code,403)
            self.assertContains(client.get(f"/people/{wrong}/history/",secure=True),"Đã hủy hồ sơ nhập nhầm")
            # A linked or previously changed profile cannot be removed.
            with self.assertRaises(ValidationError):
                mistaken_preview(op_raw,main,data)
            linked=intake("Linked mistaken fixture","Fixture")
            stale=mistaken_preview(op_raw,linked,data)
            with tenant_transaction(tid):
                BaseAttendance.objects.create(tenant_id=tid,person_id=linked,unit=hn,valid_from=timezone.localdate(),actor_id=operator.pk)
            with self.assertRaises(ValidationError):
                mistaken_confirm(op_raw,linked,data,stale)
            with tenant_transaction(tid):
                self.assertTrue(PersonCapacity.objects.filter(person_id=linked,valid_to__isnull=True).exists())
            wrong_external=external("Mistaken external fixture","")
            token=mistaken_preview(op_raw,wrong_external,data)
            self.assertEqual(mistaken_confirm(op_raw,wrong_external,data,token),"external")
            self.assertNotIn(wrong_external,[x["pk"] for x in external_list(op_raw,{})["page"].object_list])
            self.assertContains(client.get(f"/people/{wrong_external}/history/",secure=True),"Đã hủy hồ sơ nhập nhầm")

            # TC-TH-12b/c/g: distinguish all four signals and never merge
            # automatically, disclose candidates to an intake-only operator,
            # or look across church boundaries.
            from datetime import date
            from .people import preview_edit,confirm_edit,person_history,phone_key
            from accounts.security import normalize_identity
            signal_data={"full_name":"Signal source fixture","gender":"female","address":"Signal address fixture",
                         "birth_date":"2000-01-01","phone":"0900004321","state":"active","effective_on":day}
            source=confirm_intake(op_raw,signal_data,preview_intake(op_raw,signal_data)["token"])
            with tenant_transaction(other):
                foreign=Person.objects.create(tenant_id=other,full_name=signal_data["full_name"],
                    normalized_name=normalize_identity(signal_data["full_name"]),address=signal_data["address"],
                    normalized_address=normalize_identity(signal_data["address"]),phone=signal_data["phone"],
                    normalized_phone=phone_key(signal_data["phone"]),birth_date=date(2000,1,1))
                PersonCapacity.objects.create(tenant_id=other,person=foreign,kind="external",valid_from=timezone.localdate(),actor_id=stranger.pk)
            probe={k:signal_data[k] for k in ("full_name","address","phone")}
            probe["birth_date"]=date(2000,1,1)
            with tenant_transaction(tid):
                self.assertEqual(dict(duplicates(tid,probe)),{source:["name_birth","phone","name_address","name"]})
                self.assertEqual(dict(duplicates(tid,{**probe,"phone":"","address":"","birth_date":None})),{source:["name"]})
                self.assertEqual(dict(duplicates(tid,{**probe,"full_name":"Different signal name","phone":"0900 004 321"})),{source:["phone"]})
                self.assertEqual(dict(duplicates(tid,{**probe,"phone":"","birth_date":None})),{source:["name_address","name"]})
                self.assertEqual(dict(duplicates(tid,{**probe,"phone":"","address":""})),{source:["name_birth","name"]})
                self.assertEqual(duplicates(tid,{"full_name":"Unmatched fixture","phone":"","address":"","birth_date":None}),[])
                people_snapshot=list(Person.objects.order_by("pk").values())
                merge_snapshot=list(PersonMerge.objects.order_by("pk").values())
                code=Person.objects.get(pk=source).member_code
            distinct={**signal_data,"birth_date":"2001-01-01","address":"Different verified fixture","phone":""}
            proof=preview_intake(op_raw,distinct)
            self.assertTrue(proof["suspected"])
            with self.assertRaises(ValidationError):
                confirm_intake(op_raw,distinct,proof["token"])
            with tenant_transaction(tid):
                self.assertEqual(list(Person.objects.order_by("pk").values()),people_snapshot)
                self.assertEqual(list(PersonMerge.objects.order_by("pk").values()),merge_snapshot)
            separate=confirm_intake(op_raw,distinct,proof["token"],True)
            self.assertNotEqual(separate,source)
            with tenant_transaction(tid):
                self.assertNotEqual(Person.objects.get(pk=separate).member_code,code)
                self.assertEqual(list(PersonMerge.objects.order_by("pk").values()),merge_snapshot)
            self.assertEqual(candidates(op_raw,source,"Foreign-only nonexistent fixture")["candidates"],[])
            with self.assertRaises(PermissionDenied):
                preview(op_raw,source,foreign.pk,{"reason":"Cross tenant fixture","confirmed":"on"})
            # TC-TH-12f: an edited but otherwise unlinked record is not an
            # eligible mistaken intake; retain all recorded versions.
            edited=intake("Edited mistaken fixture","Before edit fixture")
            change={"effective_on":day,"address":"After edit fixture","phone":"","email":""}
            confirm_edit(op_raw,edited,"contact",change,preview_edit(op_raw,edited,"contact",change)["token"])
            with tenant_transaction(tid):
                saved=list(PersonVersion.objects.filter(person_id=edited).order_by("pk").values())
            with self.assertRaises(ValidationError):
                mistaken_preview(op_raw,edited,data)
            with self.assertRaises(ValidationError):
                mistaken_preview(op_raw,linked,data)
            with tenant_transaction(tid):
                self.assertEqual(list(PersonVersion.objects.filter(person_id=edited).order_by("pk").values()),saved)
                self.assertTrue(PersonCapacity.objects.filter(person_id=edited,valid_to__isnull=True).exists())
            revoke_grant(raw,grant,"Restrict duplicate fixture fields")
            limited=create_business_group(raw,"Intake only duplicate fixture","church",[
                ("person.create",""),("person.view","identity"),("person.view","state"),("audit.view","history")])
            limited_grant=create_grant(raw,member.pk,limited)
            warning=preview_intake(op_raw,signal_data)
            self.assertEqual(set(warning),{"token","suspected","branch_name"})
            self.assertTrue(warning["suspected"])
            self.assertNotIn(code,repr(warning))
            self.assertNotIn("Signal address fixture",repr(warning))
            self.assertNotIn("0900004321",repr(warning))
            with self.assertRaises(PermissionDenied):
                candidates(op_raw,source)
            with self.assertRaises(PermissionDenied):
                preview(op_raw,source,separate,{"reason":"Denied merge fixture","confirmed":"on"})
            with self.assertRaises(PermissionDenied):
                mistaken_preview(op_raw,source,data)
            self.assertNotContains(client.get(f"/people/{edited}/history/",secure=True),"After edit fixture")
            self.assertEqual(client.get(f"/people/{foreign.pk}/history/",secure=True).status_code,403)
            revoke_grant(raw,limited_grant,"Duplicate fixture complete")

    def test_retiring_age_department_cycle_preserves_history_and_exceptions(self):
        from datetime import date,timedelta
        from unittest.mock import patch
        from .models import (AgeCycle,AgeRule,AgeRuleVersion,OrganizationUnit,Person,
            PersonCapacity,MemberState,BnMembership,AgeCandidate,AgeMove,PersonVersion)
        from .departments import coverage,select_department,draft_for
        from .age_cycles import run_tenant_age_day
        from django.core.exceptions import ValidationError

        owner=self.pending("retire-age-cycle-owner")
        today=timezone.localdate()
        cutoff=today+timedelta(days=1)
        effective=cutoff+timedelta(days=1)
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Retirement cycle fixture","Fixture").request_id,owner.pk).tenant_id
            with tenant_transaction(tid):
                source=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Old band fixture")
                target=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Receiving band fixture")
                # TC-BN-10f: an already closed department may retain historical rules,
                # but is never a destination for the scheduled worker.
                closed=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",
                    name="Closed historical band fixture",active=False)
                retired_version=AgeRuleVersion.objects.create(tenant_id=tid,number=1,state="retired",
                    effective_on=today-timedelta(days=1))
                historical_rule=AgeRule.objects.create(tenant_id=tid,version=retired_version,department=closed,min_age=0)
                current=AgeRuleVersion.objects.create(tenant_id=tid,number=2,state="current",effective_on=today)
                AgeRule.objects.create(tenant_id=tid,version=current,department=source,min_age=0,max_age=40)
                AgeRule.objects.create(tenant_id=tid,version=current,department=target,min_age=41)
                draft=AgeRuleVersion.objects.create(tenant_id=tid,number=3,state="draft",
                    retiring_department_ids=[source.pk,closed.pk])
                AgeRule.objects.create(tenant_id=tid,version=draft,department=target,min_age=0)
                cycle=AgeCycle.objects.create(tenant_id=tid,notice_date=today,cutoff_date=cutoff,actor=owner)
                def member(code,birth,state):
                    person=Person.objects.create(tenant_id=tid,member_code=code,full_name=code,
                        normalized_name=code,gender="female",address="Fixture",birth_date=birth)
                    common={"tenant_id":tid,"person":person,"valid_from":today,"actor":owner}
                    PersonCapacity.objects.create(**common,kind="official")
                    MemberState.objects.create(**common,state=state,reason="Fixture inactive" if state=="inactive" else "")
                    BnMembership.objects.create(**common,department=source,kind="primary")
                    return person.pk
                ready=member("RET-READY",date(2000,1,1),"active")
                missing=member("RET-MISSING",None,"active")
                inactive=member("RET-INACTIVE",date(2000,1,1),"inactive")
                self.assertTrue(coverage(tid,draft))
                self.assertEqual(select_department(tid,20),source.pk)
                original=list(AgeRule.objects.filter(version=current).order_by("pk").values())
                original_members=list(BnMembership.objects.order_by("pk").values())
                original_funds=list(Fund.objects.order_by("pk").values())
            with patch("django.utils.timezone.localdate",return_value=today):
                self.assertEqual(run_tenant_age_day(tid)["status"],"preview")
            with tenant_transaction(tid):
                self.assertEqual(list(BnMembership.objects.order_by("pk").values()),original_members)
                self.assertEqual(AgeCandidate.objects.get(person_id=ready).target_department_id,target.pk)
                self.assertFalse(AgeCandidate.objects.filter(target_department=closed).exists())
                # Synthetic stale projection: the worker must recalculate rather than
                # trust a formerly suggested department that is now inactive.
                AgeCandidate.objects.filter(person_id=ready).update(target_department=closed)
            with patch("django.utils.timezone.localdate",return_value=effective):
                self.assertEqual(run_tenant_age_day(tid)["status"],"completed")
                with tenant_transaction(tid):
                    self.assertEqual(AgeRuleVersion.objects.get(pk=current.pk).state,"retired")
                    self.assertEqual(list(AgeRule.objects.filter(version=current).order_by("pk").values()),original)
                    self.assertEqual(AgeRuleVersion.objects.get(state="current").retiring_department_ids,[source.pk,closed.pk])
                    self.assertEqual(select_department(tid,20),target.pk)
                    self.assertEqual(BnMembership.objects.get(person_id=ready,valid_to__isnull=True).department_id,target.pk)
                    self.assertEqual(BnMembership.objects.get(person_id=ready,department=source).valid_to,effective)
                    self.assertEqual(AgeMove.objects.get(candidate__person_id=ready).result,"success")
                    self.assertEqual(AgeCandidate.objects.get(person_id=ready).target_department_id,target.pk)
                    self.assertFalse(AgeCandidate.objects.filter(target_department=closed).exists())
                    self.assertFalse(BnMembership.objects.filter(department=closed).exists())
                    self.assertFalse(OrganizationUnit.objects.get(pk=closed.pk).active)
                    self.assertTrue(AgeRule.objects.filter(pk=historical_rule.pk,version=retired_version,department=closed).exists())
                    self.assertEqual(AgeMove.objects.get(candidate__person_id=missing).result,"exception")
                    for pid in (missing,inactive):
                        self.assertEqual(BnMembership.objects.get(person_id=pid,valid_to__isnull=True).department_id,source.pk)
                        self.assertFalse(PersonVersion.objects.filter(person_id=pid,action="age.move").exists())
                    self.assertTrue(OrganizationUnit.objects.get(pk=source.pk).active)
                    self.assertEqual(list(Fund.objects.order_by("pk").values()),original_funds)
                    following=draft_for(tid)
                    self.assertEqual(following.retiring_department_ids,[source.pk,closed.pk])
                    self.assertTrue(coverage(tid,following))
                    self.assertFalse(AgeRule.objects.filter(version=following,department=source).exists())

    def test_daily_age_job_discovers_cutoff_people_and_retries_failures(self):
        from datetime import date,timedelta
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        from .models import (AgeCycle,AgeRule,AgeRuleVersion,OrganizationUnit,Person,
            PersonCapacity,MemberState,BnMembership,AgeCandidate,AgeMove,PersonVersion,
            CpMembership,BaseAttendance,Family,FamilyMember,FamilyRepresentative,DeaconMembership,BtsAssignment)
        from .age_cycles import run_tenant_age_day,execute_person,complete_cycle,next_year,begin_cycle

        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .statistics import age_cycle_statistics

        owner=self.pending("age-job-owner")
        other_owner=self.pending("age-job-other")
        today=timezone.localdate()
        cutoff=today+timedelta(days=1)
        effective=cutoff+timedelta(days=1)
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Age job fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Age job other","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            def person_at(code,day):
                person=Person.objects.create(tenant_id=tid,member_code=code,full_name=code,
                    normalized_name=code,gender="female",address="Fixture",birth_date=date(2000,1,1))
                common={"tenant_id":tid,"person":person,"valid_from":day,"actor":owner}
                PersonCapacity.objects.create(**common,kind="official")
                MemberState.objects.create(**common,state="active")
                return person.pk
            with tenant_transaction(tid):
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Job fixture")
                version=AgeRuleVersion.objects.create(tenant_id=tid,number=1,state="draft")
                AgeRule.objects.create(tenant_id=tid,version=version,department=unit,min_age=0)
                cycle=AgeCycle.objects.create(tenant_id=tid,notice_date=today,cutoff_date=cutoff,actor=owner,recurring=True)
                first=person_at("JOB-01",today)
                dead=person_at("JOB-04",today)
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP retention fixture")
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="Base retention fixture")
                common={"tenant_id":tid,"person_id":first,"valid_from":today,"actor":owner}
                CpMembership.objects.create(**common,branch=cp)
                BaseAttendance.objects.create(**common,unit=hn)
                family=Family.objects.create(tenant_id=tid,code="AGE-FAM",name="Age family fixture")
                member=FamilyMember.objects.create(**common,family=family,relationship="representative")
                FamilyRepresentative.objects.create(tenant_id=tid,family=family,member=member,valid_from=today,actor=owner)
                deacon=DeaconMembership.objects.create(tenant_id=tid,person_id=first,valid_from=today,actor=owner)
                BtsAssignment.objects.create(tenant_id=tid,deacon=deacon,kind="treasurer",valid_from=today,actor=owner)
                owner_member=TenantAccount.objects.get(account=owner)
                report_group=PermissionGroup.objects.create(tenant_id=tid,name="Age stats all",scope_types=["church"])
                unit_group=PermissionGroup.objects.create(tenant_id=tid,name="Age stats unit",scope_types=["unit"])
                for group in (report_group,unit_group):
                    for action,field in (("report.view",""),("org.view",""),("person.view","identity"),
                            ("person.view","state"),("audit.view","history")):
                        GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                report_grant=AccessGrant.objects.create(tenant_id=tid,member=owner_member,group=report_group,
                    issuer=owner,starts_at=now)
                preserved_models=(CpMembership,BaseAttendance,Family,FamilyMember,FamilyRepresentative,Fund,AccessGrant,
                    DeaconMembership,BtsAssignment)
                preserved={model: list(model.objects.order_by("pk").values()) for model in preserved_models}
            with patch("django.utils.timezone.localdate",return_value=today-timedelta(days=1)):
                self.assertEqual(run_tenant_age_day(tid),{"status":"idle"})
                self.assertIsNone(age_cycle_statistics(raw,cycle.pk)["projection"])
            with patch("django.utils.timezone.localdate",return_value=today):
                self.assertEqual(run_tenant_age_day(tid)["status"],"preview")
                self.assertEqual(run_tenant_age_day(other),{"status":"idle"})
                preview=age_cycle_statistics(raw,cycle.pk)
                self.assertEqual(preview["projection"]["primary_moves"],2)
                self.assertEqual(preview["projection"]["primary_in"],2)
                self.assertEqual(preview["projection"]["primary_out"],0)
                self.assertTrue(preview["projection"]["assumed"])
                self.assertIsNone(preview["actual"])
            with tenant_transaction(tid):
                self.assertEqual(set(AgeCandidate.objects.values_list("person_id",flat=True)),{first,dead})
                self.assertFalse(BnMembership.objects.exists())
                late=person_at("JOB-02",cutoff)
                # The deceased person was in the original preview; recheck must refuse transfer.
                MemberState.objects.filter(person_id=dead,valid_to__isnull=True).update(state="deceased")
            with patch("django.utils.timezone.localdate",return_value=cutoff):
                refreshed=age_cycle_statistics(raw,cycle.pk)
                self.assertEqual(refreshed["projection"]["affected_people"],2)
                self.assertIsNone(refreshed["actual"])
                with tenant_transaction(tid):
                    self.assertFalse(BnMembership.objects.exists())
                    after=person_at("JOB-03",effective)
            def fail_one(tenant_id,cycle_id,person_id):
                if person_id==late:
                    raise ValidationError("Private fixture detail")
                return execute_person(tenant_id,cycle_id,person_id)
            with patch("django.utils.timezone.localdate",return_value=effective):
                # TC-STAT-04g: a running cycle distinguishes projected pending rows
                # from unmaterialized cutoff members, actual success, errors and exceptions.
                with tenant_transaction(tid):
                    begin_cycle(tid,cycle.pk)
                running=age_cycle_statistics(raw,cycle.pk)
                self.assertIsNone(running["projection"])
                self.assertEqual(running["state"],"running")
                self.assertEqual(tuple(running["actual"][k] for k in ("success","error","exception","pending","unprojected_pending_people")),(0,0,0,2,1))
                with patch("tenancy.age_cycles.execute_person",side_effect=fail_one):
                    result=run_tenant_age_day(tid)
                self.assertEqual((result["processed"],result["errors"]),(2,1))
                self.assertEqual(result["status"],"running")
                self.assertFalse(complete_cycle(tid,cycle.pk))
                actual=age_cycle_statistics(raw,cycle.pk)
                self.assertIsNone(actual["projection"])
                self.assertEqual(actual["actual"]["success"],1)
                self.assertEqual(actual["actual"]["error"],1)
                self.assertEqual(actual["actual"]["exception"],1)
                self.assertEqual(actual["actual"]["primary_moves"],1)
                self.assertEqual(actual["actual"]["unprojected_pending_people"],0)
                self.assertEqual(actual["actual"]["pending"],0)
                with tenant_transaction(tid):
                    self.assertEqual(AgeCycle.objects.get(pk=cycle.pk).state,"running")
                    failure=AgeMove.objects.get(candidate__person_id=late)
                    self.assertEqual(failure.result,"error")
                    self.assertNotIn("Private fixture detail",failure.reason)
                    success=AgeMove.objects.get(candidate__person_id=first)
                    self.assertEqual(success.result,"success")
                    self.assertFalse(BnMembership.objects.filter(person_id__in=[late,after]).exists())
                result=run_tenant_age_day(tid)
                self.assertEqual((result["processed"],result["errors"]),(1,0))
                self.assertEqual(result["status"],"completed")
                self.assertTrue(complete_cycle(tid,cycle.pk))
                final=age_cycle_statistics(raw,cycle.pk)
                self.assertEqual(final["actual"]["success"],2)
                self.assertEqual(final["actual"]["error"],0)
                self.assertEqual(final["actual"]["exception"],1)
                self.assertEqual(final["actual"]["primary_moves"],2)
                self.assertEqual(final["actual"]["primary_group_moves"],0)
                self.assertEqual(final["actual"]["successful_people"],2)
                self.assertEqual(final["actual"]["pending"],0)
                self.assertIsNone(final["actual"]["unprojected_pending_people"])
                self.assertEqual(age_cycle_statistics(raw,cycle.pk),final)
                self.assertEqual(run_tenant_age_day(tid),{"status":"idle"})
                with self.assertRaises(ValidationError):
                    complete_cycle(other,cycle.pk)
            with tenant_transaction(tid):
                self.assertEqual(AgeMove.objects.get(pk=failure.pk).result,"success")
                self.assertEqual(AgeMove.objects.get(pk=success.pk).event_id,success.event_id)
                self.assertEqual(set(BnMembership.objects.values_list("person_id",flat=True)),{first,late})
                self.assertEqual(PersonVersion.objects.filter(action="age.move").count(),2)
                self.assertEqual(AgeMove.objects.get(candidate__person_id=dead).result,"exception")
                self.assertFalse(BnMembership.objects.filter(person_id=dead).exists())
                for model in preserved_models:
                    self.assertEqual(list(model.objects.order_by("pk").values()),preserved[model])
                self.assertFalse(AgeCandidate.objects.filter(person_id=after).exists())
                self.assertEqual(AgeCycle.objects.get(pk=cycle.pk).state,"completed")
                following=AgeCycle.objects.get(state="scheduled")
                self.assertEqual((following.notice_date,following.cutoff_date),(next_year(today),next_year(cutoff)))
                self.assertTrue(following.recurring)
                self.assertIsNone(following.rule_version_id)
                self.assertEqual(following.preview_digest,"")
                self.assertEqual(AgeCycle.objects.count(),2)
                from .models import AuditEvent
                self.assertEqual(AuditEvent.objects.filter(action="age.complete",object_id=str(cycle.pk)).count(),1)
                self.assertEqual(AuditEvent.objects.filter(action="age.schedule_next",object_id=str(following.pk)).count(),1)
            with tenant_transaction(tid):
                report_grant.revoked_at=timezone.now()
                report_grant.save(update_fields=["revoked_at"])
                scoped=AccessGrant.objects.create(tenant_id=tid,member=owner_member,group=unit_group,
                    issuer=owner,starts_at=timezone.now(),scope_type="unit",scope_unit=unit)
            with self.assertRaises(PermissionDenied):
                age_cycle_statistics(raw,cycle.pk)
            partial=age_cycle_statistics(raw,cycle.pk,unit_id=unit.pk)
            self.assertTrue(partial["partial_scope"])
            self.assertEqual(partial["actual"]["primary_in"],2)
            self.assertEqual(partial["actual"]["primary_out"],0)
            self.assertIsNone(partial["actual"]["unprojected_pending_people"])
            with self.assertRaises(PermissionDenied):
                age_cycle_statistics(raw,cycle.pk,unit_id=hn.pk)
            with tenant_transaction(tid):
                scoped.revoked_at=timezone.now()
                scoped.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                age_cycle_statistics(raw,cycle.pk,unit_id=unit.pk)
            self.assertEqual(next_year(date(2028,2,29)),date(2029,2,28))
            with tenant_transaction(other):
                self.assertFalse(AgeCandidate.objects.exists())
                self.assertFalse(AgeMove.objects.exists())

    def test_age_scheduler_runtime_dispatch_and_disabled_actor_guard(self):
        import json
        from datetime import timedelta
        from io import StringIO
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from accounts.models import AuthSession
        from accounts.security import new_token
        from .models import AgeCycle,AgeRule,AgeRuleVersion,OrganizationUnit,AuditEvent
        from .age_cycles import refresh_candidates,system_age_actor,run_registered_age_day

        owners=[self.pending("age-dispatch-"+name) for name in ("invalid","valid","suspended")]
        day=timezone.localdate()
        cutoff=day-timedelta(days=1)
        with self.assertRaises(PermissionDenied):
            run_registered_age_day()
        with self.runtime():
            ids=[activate_registration(begin_registration(owner.pk,"Age dispatch "+str(i),"Fixture").request_id,owner.pk).tenant_id
                for i,owner in enumerate(owners)]
            invalid,valid,suspended=ids
            cycles={}
            for tid,owner in zip(ids,owners):
                with tenant_transaction(tid):
                    unit=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Fixture")
                    version=AgeRuleVersion.objects.create(tenant_id=tid,state="draft",number=1)
                    AgeRule.objects.create(tenant_id=tid,version=version,department=unit,min_age=0)
                    cycle=AgeCycle.objects.create(tenant_id=tid,notice_date=cutoff,cutoff_date=cutoff,actor=owner)
                    cycles[tid]=cycle.pk
                    if tid!=invalid:
                        with patch("django.utils.timezone.localdate",return_value=cutoff):
                            refresh_candidates(tid,cycle.pk)
                    if tid==suspended:
                        Tenant.objects.filter(pk=tid).update(state=Tenant.State.SUSPENDED)
            with self.assertRaises(CommandError):
                call_command("age_cycle_daily",stdout=StringIO())
            output=StringIO()
            with self.assertRaises(CommandError):
                call_command("age_cycle_daily",execute=True,stdout=output)
            totals=json.loads(output.getvalue())
            self.assertEqual((totals["failed"],totals["completed"],totals["skipped"]),(1,1,1))
            with tenant_transaction(valid):
                cycle=AgeCycle.objects.get(pk=cycles[valid])
                self.assertEqual(cycle.state,"completed")
                self.assertEqual(AgeCycle.objects.count(),1)  # No recurrence requested.
                audit=AuditEvent.objects.get(action="age.complete")
                actor=User.objects.get(pk=system_age_actor())
                self.assertEqual(audit.actor_id,actor.pk)
                self.assertFalse(actor.can_use_account)
                _,digest=new_token()
                session=AuthSession.objects.create(account=actor,digest=digest,epoch=actor.session_epoch,
                    created_at=timezone.now(),last_seen=timezone.now())
                with self.assertRaises(PermissionDenied):
                    system_age_actor()
                session.delete()
                self.assertEqual(system_age_actor(),actor.pk)
            for tid in (invalid,suspended):
                with tenant_transaction(tid):
                    self.assertEqual(AgeCycle.objects.get(pk=cycles[tid]).state,"scheduled")
                    self.assertFalse(AuditEvent.objects.filter(action="age.complete").exists())
            self.assertEqual(Tenant.objects.count(),0)
            self.assertEqual(AgeCycle.objects.count(),0)

    def test_concurrent_age_workers_complete_once_and_preserve_proof(self):
        from datetime import date,timedelta
        from threading import Barrier
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        from .models import (AgeCycle,AgeRule,AgeRuleVersion,OrganizationUnit,Person,
            PersonCapacity,MemberState,BnMembership,AgeCandidate,AgeMove,PersonVersion,AuditEvent)
        from .age_cycles import (run_tenant_age_day,execute_person,refresh_candidates,
            persist_person_error,complete_cycle)

        owner=self.pending("age-concurrent-owner")
        day=timezone.localdate()
        cutoff=day+timedelta(days=1)
        effective=cutoff+timedelta(days=1)
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Concurrent age fixture","Fixture").request_id,owner.pk).tenant_id
            with tenant_transaction(tid):
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Race fixture")
                version=AgeRuleVersion.objects.create(tenant_id=tid,number=1,state="draft")
                AgeRule.objects.create(tenant_id=tid,version=version,department=unit,min_age=0)
                cycle=AgeCycle.objects.create(tenant_id=tid,notice_date=day,cutoff_date=cutoff,actor=owner,recurring=True)
                person=Person.objects.create(tenant_id=tid,member_code="AGE-RACE",full_name="Race person fixture",
                    normalized_name="race person fixture",gender="female",address="Fixture",birth_date=date(2000,1,1))
                common={"tenant_id":tid,"person":person,"valid_from":day,"actor":owner}
                PersonCapacity.objects.create(**common,kind="official")
                MemberState.objects.create(**common,state="active")
                refresh_candidates(tid,cycle.pk)
                cycle.refresh_from_db()
                proof=cycle.preview_digest
                AgeCycle.objects.filter(pk=cycle.pk).update(preview_digest="")
            with patch("django.utils.timezone.localdate",return_value=effective):
                with self.assertRaises(ValidationError):
                    run_tenant_age_day(tid)
                with tenant_transaction(tid):
                    self.assertEqual(AgeCycle.objects.get(pk=cycle.pk).state,"scheduled")
                    self.assertEqual(AgeRuleVersion.objects.get(pk=version.pk).state,"draft")
                    self.assertFalse(AgeMove.objects.exists())
                    self.assertFalse(BnMembership.objects.exists())
                    with self.assertRaises(ValidationError):
                        refresh_candidates(tid,cycle.pk)
                    # Restore only the original proof in the isolated test fixture.
                    # This is not a production recovery command or a backdated preview.
                    AgeCycle.objects.filter(pk=cycle.pk).update(preview_digest=proof)

        rendezvous=Barrier(2)
        def both_have_pending(tenant_id,cycle_id,person_id):
            rendezvous.wait(timeout=10)
            return execute_person(tenant_id,cycle_id,person_id)
        with patch("django.utils.timezone.localdate",return_value=effective),patch(
                "tenancy.age_cycles.execute_person",side_effect=both_have_pending):
            results=self._race_runtime(lambda:run_tenant_age_day(tid),lambda:run_tenant_age_day(tid))
        self.assertEqual([row["status"] for row in results],["completed","completed"])
        self.assertEqual(sum(row["errors"] for row in results),0)
        with self.runtime():
            with patch("django.utils.timezone.localdate",return_value=effective):
                self.assertFalse(persist_person_error(tid,cycle.pk,person.pk))
                self.assertTrue(complete_cycle(tid,cycle.pk))
                self.assertEqual(run_tenant_age_day(tid),{"status":"idle"})
            with tenant_transaction(tid):
                self.assertEqual(AgeCycle.objects.get(pk=cycle.pk).state,"completed")
                self.assertEqual(AgeCycle.objects.filter(state="scheduled").count(),1)
                self.assertEqual(AgeCycle.objects.count(),2)
                self.assertEqual(AgeCandidate.objects.filter(cycle=cycle,person=person).count(),1)
                self.assertEqual(AgeMove.objects.get(candidate__cycle=cycle).result,"success")
                self.assertEqual(BnMembership.objects.filter(person=person,kind="primary",valid_to__isnull=True).count(),1)
                self.assertEqual(PersonVersion.objects.filter(person=person,action="age.move").count(),1)
                self.assertEqual(AuditEvent.objects.filter(action="age.move",object_id=str(person.pk)).count(),1)
                self.assertEqual(AuditEvent.objects.filter(action="age.complete",object_id=str(cycle.pk)).count(),1)
                self.assertEqual(AuditEvent.objects.filter(action="age.schedule_next").count(),1)
            self.assertEqual(AgeCycle.objects.count(),0)

    def test_finance_fund_foundation_scope_and_history(self):
        from datetime import timedelta
        from finance.models import Fund, FundVersion, FinCategory
        owner, other_owner=[self.pending("finance-foundation-"+k) for k in ("owner","other")]
        day=timezone.localdate()
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Finance foundation fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Other finance fixture","Fixture").request_id,other_owner.pk).tenant_id
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
                FinCategory.objects.create(tenant_id=other,fund=foreign,kind="income",name="Foreign fixture")
                FundVersion.objects.create(tenant_id=other,fund=foreign,sequence=1,action="opening",actor=other_owner)
            with tenant_transaction(tid):
                self.assertEqual(set(Fund.objects.values_list("kind",flat=True)),{"self_support","construction"})
                self.assertTrue(all(f.state=="active" and f.start_date is None and f.opening_amount==0 for f in Fund.objects.all()))
                self.assertFalse(FinCategory.objects.exists())
                self.assertFalse(FundVersion.objects.exists())
                fixed=Fund.objects.get(kind="self_support")
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Giáng Sinh fixture",
                    start_date=day,expected_end=day+timedelta(days=10))
                another=Fund.objects.create(tenant_id=tid,kind="season",name=season.name,start_date=day+timedelta(days=365))
                self.assertNotEqual(season.pk,another.pk)
                first=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="income",name="Fixture income")
                FinCategory.objects.create(tenant_id=tid,fund=season,kind="expense",name="Fixture expense")
                history=FundVersion.objects.create(tenant_id=tid,fund=season,sequence=1,action="opening",
                    after={"opening_amount":0},actor=owner)
                self.assertEqual(FinCategory.objects.filter(fund=fixed).count(),1)
                self.assertEqual(Fund.objects.get(pk=fixed.pk).opening_amount,0)
            for kwargs in (
                {"kind":"season","name":"No management start"},
                {"kind":"season","name":"Invalid end","start_date":day,"expected_end":day-timedelta(days=1)},
                {"kind":"season","name":"Invalid closed","start_date":day,"state":"closed"},
            ):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    Fund.objects.create(tenant_id=tid,**kwargs)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                Fund.objects.filter(pk=fixed.pk).update(state="closed",start_date=day,close_date=day)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                Fund.objects.filter(pk=fixed.pk).update(opening_amount=-1)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinCategory.objects.create(tenant_id=tid,fund=foreign,kind="income",name="Cross tenant")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundVersion.objects.create(tenant_id=tid,fund=foreign,sequence=1,action="opening",actor=owner)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="transfer",name="Not normal income")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundVersion.objects.filter(pk=history.pk).update(reason="Denied rewrite")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundVersion.objects.filter(pk=history.pk).delete()
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundVersion.objects.create(tenant_id=tid,fund=season,sequence=1,action="opening",actor=owner)
            with tenant_transaction(tid):
                FinCategory.objects.filter(pk=first.pk).update(active=False)
                self.assertEqual(FundVersion.objects.get(pk=history.pk).reason,"")
                self.assertEqual(Fund.objects.get(pk=season.pk).state,"active")
                self.assertEqual(Fund.objects.get(pk=fixed.pk).opening_amount,0)
            self.assertFalse(FundVersion.objects.exists())
            self.assertFalse(FinCategory.objects.exists())
            with tenant_transaction(other):
                self.assertEqual(FinCategory.objects.get().name,"Foreign fixture")
                self.assertEqual(FundVersion.objects.count(),1)

    def test_finance_setup_services_exact_scope_preview_and_pastor(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FundVersion
        from finance.services import confirm, fund_detail, preview
        from .models import AccountPersonLink, AuditEvent, MinistryAssignment, OrganizationUnit, Person

        owner, other_owner = [self.pending("finance-service-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Finance service fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Finance foreign fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support").pk
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fixed=Fund.objects.get(kind="self_support").pk
                construction=Fund.objects.get(kind="construction").pk
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Finance unit")
                unit_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Finance unit").pk
            data={"start_date":timezone.localdate().isoformat(),"opening_amount":"123456","opening_note":"Fixture"}
            with self.assertRaises(PermissionDenied):
                preview(raw,fixed,"opening",data)
            with tenant_transaction(tid):
                group=PermissionGroup.objects.create(tenant_id=tid,name="Finance setup fixture",scope_types=["fund"])
                for action in ("finance.view","finance.opening_adjust","finance.category"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                for fund_id in (fixed,unit_fund):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund_id=fund_id)
            for denied in (foreign,construction):
                with self.assertRaises(PermissionDenied):
                    preview(raw,denied,"opening",data)
            with self.assertRaises(ValidationError):
                preview(raw,fixed,"opening",dict(data,opening_amount="-1"))
            proof=preview(raw,fixed,"opening",data)["token"]
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=fixed).opening_amount,0)
                self.assertFalse(FundVersion.objects.exists())
            with self.assertRaises(ValidationError):
                confirm(raw,fixed,"opening",dict(data,opening_amount="999"),proof)
            self.assertEqual(confirm(raw,fixed,"opening",data,proof),fixed)
            self.assertEqual(fund_detail(raw,fixed)["opening_amount"],123456)
            with self.assertRaises(ValidationError):
                confirm(raw,fixed,"opening",data,proof)
            category_data={"kind":"income","name":"Fixture income","position":"1"}
            token=preview(raw,fixed,"category_create",category_data)["token"]
            cid=confirm(raw,fixed,"category_create",category_data,token)
            with self.assertRaises(ValidationError):
                confirm(raw,fixed,"category_create",category_data,token)
            with self.assertRaises(PermissionDenied):
                preview(raw,unit_fund,"category_delete",{},category_id=cid)
            edited={"name":"Renamed fixture","position":"2","active":False}
            token=preview(raw,fixed,"category_update",edited,category_id=cid)["token"]
            confirm(raw,fixed,"category_update",edited,token,category_id=cid)
            self.assertFalse(fund_detail(raw,fixed)["categories"][0]["active"])
            token=preview(raw,fixed,"category_delete",{},category_id=cid)["token"]
            confirm(raw,fixed,"category_delete",{},token,category_id=cid)
            with tenant_transaction(tid):
                self.assertFalse(FinCategory.objects.exists())
                self.assertEqual(FundVersion.objects.get(fund_id=fixed).after["opening_amount"],123456)
                self.assertEqual(AuditEvent.objects.filter(action__startswith="finance.").count(),4)
                self.assertEqual(Fund.objects.get(pk=construction).opening_amount,0)
                pastor=Person.objects.create(tenant_id=tid,full_name="Pastor fixture",normalized_name="pastor fixture")
                MinistryAssignment.objects.create(tenant_id=tid,person=pastor,kind="pastor",
                    valid_from=timezone.localdate(),actor=owner)
                AccountPersonLink.objects.create(tenant_id=tid,member=member,person=pastor,actor=owner,reason="Fixture")
            with self.assertRaises(PermissionDenied):
                preview(raw,fixed,"opening",data)
            with self.assertRaises(PermissionDenied):
                preview(raw,fixed,"category_create",category_data)
            self.assertEqual(fund_detail(raw,fixed)["opening_amount"],123456)
            token=preview(raw,unit_fund,"opening",data)["token"]
            confirm(raw,unit_fund,"opening",data,token)
            with tenant_transaction(tid):
                unit.active=False
                unit.save(update_fields=["active"])
            with self.assertRaises(PermissionDenied):
                preview(raw,unit_fund,"category_create",category_data)
            self.assertEqual(fund_detail(raw,unit_fund)["opening_amount"],123456)

    def test_finance_season_creation_separate_church_permission(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FundVersion, FinCategory
        from finance.services import preview_season, confirm_season, fund_detail
        from .business_permissions import validated_tuples
        from .models import AccountPersonLink, MinistryAssignment, Person

        owner, other_owner = [self.pending("finance-season-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Season fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Season foreign fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            data={"name":"Giáng Sinh fixture","start_date":"2026-12-01","expected_end":"2026-12-25"}
            with self.assertRaises(PermissionDenied):
                preview_season(raw,tid,data)
            self.assertEqual(validated_tuples("church",[("finance.fund_create","")]),{("finance.fund_create","")})
            with self.assertRaises(PermissionDenied):
                validated_tuples("fund",[("finance.fund_create","")])
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Season fixture",scope_types=["church"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.fund_create",field_group="")
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
            with self.assertRaises(PermissionDenied):
                preview_season(raw,other,data)
            with self.assertRaises(ValidationError):
                preview_season(raw,tid,dict(data,expected_end="2026-11-30"))
            token=preview_season(raw,tid,data)["token"]
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.count(),2)
            with self.assertRaises(ValidationError):
                confirm_season(raw,tid,dict(data,name="Changed fixture"),token)
            first=confirm_season(raw,tid,data,token)
            with self.assertRaises(ValidationError):
                confirm_season(raw,tid,data,token)
            with self.assertRaises(PermissionDenied):
                fund_detail(raw,first)
            second_data=dict(data,start_date="2027-12-01",expected_end="2027-12-25")
            second=confirm_season(raw,tid,second_data,preview_season(raw,tid,second_data)["token"])
            self.assertNotEqual(first,second)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.filter(kind="season",opening_amount=0,state="active").count(),2)
                self.assertEqual(FundVersion.objects.filter(action="season_create").count(),2)
                self.assertFalse(FinCategory.objects.exists())
                pastor=Person.objects.create(tenant_id=tid,full_name="Pastor fixture",normalized_name="pastor fixture")
                MinistryAssignment.objects.create(tenant_id=tid,person=pastor,kind="pastor",valid_from=timezone.localdate(),actor=owner)
            with self.assertRaises(PermissionDenied):
                preview_season(raw,tid,data)
            with tenant_transaction(tid):
                AccountPersonLink.objects.create(tenant_id=tid,member=member,person=pastor,actor=owner,reason="Fixture")
            with self.assertRaises(PermissionDenied):
                preview_season(raw,tid,data)
            with tenant_transaction(other):
                self.assertEqual(Fund.objects.count(),2)

    def test_finance_ledger_foundation_and_setup_reference_guards(self):
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FinEntryRevision, FundPeriod
        from finance.services import preview, confirm

        owner, other_owner = [self.pending("finance-ledger-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Ledger fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Ledger foreign fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            day=timezone.localdate()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign_fund=Fund.objects.get(kind="self_support")
                foreign_cat=FinCategory.objects.create(tenant_id=other,fund=foreign_fund,kind="income",name="Foreign fixture")
                foreign_entry=FinEntry.objects.create(tenant_id=other,fund=foreign_fund,category=foreign_cat,
                    code="Foreign fixture",event_date=day,kind="income",amount=500,method="cash",content="Fixture",creator=other_owner)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fixed=Fund.objects.get(kind="self_support")
                construction=Fund.objects.get(kind="construction")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Ledger setup fixture",scope_types=["fund"])
                for action in ("finance.opening_adjust","finance.category"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                for fund in (fixed,construction):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
                category=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="income",name="Old fixture")
                replacement=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="income",name="Current fixture")
                unused=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="expense",name="Unused fixture")
                other_category=FinCategory.objects.create(tenant_id=tid,fund=construction,kind="income",name="Other fund fixture")
                self.assertFalse(FinEntry.objects.exists())
                self.assertFalse(FinEntryRevision.objects.exists())
                self.assertFalse(FundPeriod.objects.exists())
                entry=FinEntry.objects.create(tenant_id=tid,fund=fixed,category=category,
                    code="Receipt fixture",event_date=day,kind="income",amount=100,method="cash",content="Fixture",creator=owner)
                revision=FinEntryRevision.objects.create(tenant_id=tid,fund=fixed,entry=entry,category=category,
                    sequence=1,action="create",actor=owner)
                entry.category=replacement
                entry.version=2
                entry.save(update_fields=["category","version"])
                FinEntryRevision.objects.create(tenant_id=tid,fund=fixed,entry=entry,category=replacement,
                    sequence=2,action="edit",reason="Fixture reclassification",actor=owner)
                FundPeriod.objects.create(tenant_id=tid,fund=construction,month=day.replace(day=1),locked=True)
            opening={"start_date":day.isoformat(),"opening_amount":"10"}
            for fid in (fixed.pk,construction.pk):
                with self.assertRaises(ValidationError):
                    preview(raw,fid,"opening",opening)
            # TC-FIN-05c: deactivate a used category without changing current or historical entries.
            with tenant_transaction(tid):
                before=list(FinEntry.objects.order_by("pk").values())
                revisions=list(FinEntryRevision.objects.order_by("pk").values())
            category_edit={"name":replacement.name,"position":"0","active":False}
            token=preview(raw,fixed.pk,"category_update",category_edit,category_id=replacement.pk)["token"]
            confirm(raw,fixed.pk,"category_update",category_edit,token,category_id=replacement.pk)
            with tenant_transaction(tid):
                self.assertFalse(FinCategory.objects.get(pk=replacement.pk).active)
                self.assertEqual(list(FinEntry.objects.order_by("pk").values()),before)
                self.assertEqual(list(FinEntryRevision.objects.order_by("pk").values()),revisions)
            for cid in (category.pk,replacement.pk):
                with self.assertRaises(ValidationError):
                    preview(raw,fixed.pk,"category_delete",{},category_id=cid)
            token=preview(raw,fixed.pk,"category_delete",{},category_id=unused.pk)["token"]
            confirm(raw,fixed.pk,"category_delete",{},token,category_id=unused.pk)
            for bad_category in (other_category,foreign_cat):
                with self.assertRaises(DatabaseError),tenant_transaction(tid):
                    FinEntry.objects.create(tenant_id=tid,fund=fixed,category=bad_category,code="Invalid fixture",
                        event_date=day,kind="income",amount=10,method="cash",content="Fixture",creator=owner)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinEntry.objects.create(tenant_id=tid,fund=fixed,category=replacement,code="Zero fixture",
                    event_date=day,kind="income",amount=0,method="cash",content="Fixture",creator=owner)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinEntryRevision.objects.create(tenant_id=tid,fund=fixed,entry=foreign_entry,category=replacement,
                    sequence=1,action="create",actor=owner)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinEntryRevision.objects.filter(pk=revision.pk).update(reason="Rewrite")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinEntry.objects.filter(pk=entry.pk).update(code="Rewrite")
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FinEntry.objects.filter(pk=entry.pk).update(kind="expense")
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.count(),1)
                self.assertEqual(FinEntryRevision.objects.count(),2)
                self.assertEqual(FundPeriod.objects.count(),1)
                self.assertTrue(FinCategory.objects.filter(pk=category.pk).exists())
            self.assertFalse(FinEntry.objects.exists())
            with tenant_transaction(other):
                self.assertEqual(FinEntry.objects.get().pk,foreign_entry.pk)
                self.assertFalse(FinEntryRevision.objects.exists())

    def test_finance_entry_create_period_balance_and_idempotency(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FinEntryRevision, FundPeriod
        from finance.ledger import preview_entry, confirm_entry
        from .models import AccountPersonLink, AuditEvent, MinistryAssignment, OrganizationUnit, Person

        owner, stranger = [self.pending("finance-entry-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Entry fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Entry foreign fixture","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
                foreign_category=FinCategory.objects.create(tenant_id=other,fund=foreign,kind="income",name="Foreign")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fixed=Fund.objects.get(kind="self_support")
                fixed.start_date=date(2026,1,1)
                fixed.opening_amount=100
                fixed.save(update_fields=["start_date","opening_amount"])
                no_grant=Fund.objects.get(kind="construction")
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Season",start_date=date(2026,1,1),expected_end=date(2026,2,1))
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Unit fixture")
                unit_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Unit fixture",start_date=date(2026,1,1))
                income=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="income",name="Income")
                expense=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="expense",name="Expense")
                disabled=FinCategory.objects.create(tenant_id=tid,fund=fixed,kind="income",name="Disabled",active=False)
                season_expense=FinCategory.objects.create(tenant_id=tid,fund=season,kind="expense",name="Expense")
                unit_income=FinCategory.objects.create(tenant_id=tid,fund=unit_fund,kind="income",name="Income")
                unit_expense=FinCategory.objects.create(tenant_id=tid,fund=unit_fund,kind="expense",name="Expense")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Entry fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.create",field_group="")
                for fund in (fixed,season,unit_fund):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
            data={"request_id":str(uuid.uuid4()),"event_date":"2026-03-10","kind":"income",
                  "category_id":income.pk,"amount":50,"method":"cash","content":"Receipt fixture"}
            def post(fund, values):
                return confirm_entry(raw,fund.pk,values,preview_entry(raw,fund.pk,values)["token"])
            for fund in (foreign,no_grant):
                with self.assertRaises(PermissionDenied):
                    preview_entry(raw,fund.pk,data)
            for changes in ({"amount":0},{"amount":-1},{"category_id":expense.pk},
                            {"category_id":disabled.pk},{"category_id":foreign_category.pk},
                            {"category_id":season_expense.pk},{"event_date":"2025-12-31"}):
                with self.assertRaises(ValidationError):
                    preview_entry(raw,fixed.pk,dict(data,**changes))
            proof=preview_entry(raw,fixed.pk,data)
            self.assertFalse(proof["duplicate_warning"])
            with tenant_transaction(tid):
                self.assertFalse(FinEntry.objects.exists())
            with self.assertRaises(ValidationError):
                confirm_entry(raw,fixed.pk,dict(data,amount=99),proof["token"])
            first=confirm_entry(raw,fixed.pk,data,proof["token"])
            with tenant_transaction(tid):
                saved=FinEntry.objects.get(pk=first)
                self.assertEqual((saved.status,saved.kind,saved.amount,saved.method,saved.content,saved.category_id),
                    ("effective","income",50,"cash","Receipt fixture",income.pk))
                from finance.periods import month_snapshot
                self.assertEqual(month_snapshot(fixed,date(2026,3,1))["closing"],150)
            self.assertEqual(confirm_entry(raw,fixed.pk,data,proof["token"]),first)
            self.assertTrue(preview_entry(raw,fixed.pk,dict(data,request_id=str(uuid.uuid4())))["duplicate_warning"])
            changed=dict(data,amount=51)
            with self.assertRaises(ValidationError):
                post(fixed,changed)
            spend=dict(data,request_id=str(uuid.uuid4()),event_date="2026-04-10",
                kind="expense",category_id=expense.pk,amount=140,content="Payment fixture")
            post(fixed,spend)
            # Earlier expense looks affordable at that date but would make
            # the later daily balance negative.
            with self.assertRaises(ValidationError):
                preview_entry(raw,fixed.pk,dict(spend,request_id=str(uuid.uuid4()),event_date="2026-02-01",amount=20))
            # TC-FIN-04f/h: an independent unit cannot go negative; a seasonal fund can,
            # and passing its expected end does not close it automatically.
            with self.assertRaises(ValidationError):
                preview_entry(raw,unit_fund.pk,dict(spend,request_id=str(uuid.uuid4()),category_id=unit_expense.pk,amount=1))
            post(season,dict(spend,request_id=str(uuid.uuid4()),category_id=season_expense.pk,amount=500))
            with tenant_transaction(tid):
                self.assertEqual(month_snapshot(season,date(2026,4,1))["closing"],-500)
                self.assertEqual(Fund.objects.get(pk=season.pk).state,"active")
                self.assertFalse(FinEntry.objects.filter(fund=unit_fund).exists())
                self.assertFalse(FundPeriod.objects.exists())  # TC-FIN-07i: no implicit lock
            with tenant_transaction(tid):
                FundPeriod.objects.create(tenant_id=tid,fund=fixed,month=date(2026,5,1),locked=True)
            with self.assertRaises(ValidationError):
                preview_entry(raw,fixed.pk,dict(data,request_id=str(uuid.uuid4())))
            pending=dict(data,request_id=str(uuid.uuid4()),event_date="2026-06-01")
            token=preview_entry(raw,fixed.pk,pending)["token"]
            with tenant_transaction(tid):
                FundPeriod.objects.create(tenant_id=tid,fund=fixed,month=date(2026,6,1),locked=True)
            with self.assertRaises(ValidationError):
                confirm_entry(raw,fixed.pk,pending,token)
            with tenant_transaction(tid):
                pastor=Person.objects.create(tenant_id=tid,full_name="Pastor fixture",normalized_name="pastor fixture")
                MinistryAssignment.objects.create(tenant_id=tid,person=pastor,kind="pastor",valid_from=timezone.localdate(),actor=owner)
                AccountPersonLink.objects.create(tenant_id=tid,member=member,person=pastor,actor=owner,reason="Fixture")
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fixed.pk,pending)
            post(unit_fund,dict(data,request_id=str(uuid.uuid4()),category_id=unit_income.pk))
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.count(),4)
                self.assertEqual(FinEntryRevision.objects.filter(action="create").count(),4)
                self.assertEqual(AuditEvent.objects.filter(action="finance.entry_create").count(),4)
                self.assertEqual(FinEntry.objects.get(pk=first).event_date,date(2026,3,10))
                self.assertEqual(FinEntry.objects.get(pk=first).creator_id,owner.pk)
                self.assertEqual(Fund.objects.get(pk=fixed.pk).opening_amount,100)
                self.assertFalse(FinEntry.objects.filter(fund=no_grant).exists())
            # TC-FIN-02f: a valid preview cannot outlive its exact fund grant.
            revoked=dict(data,request_id=str(uuid.uuid4()),category_id=unit_income.pk,amount=9)
            token=preview_entry(raw,unit_fund.pk,revoked)["token"]
            with tenant_transaction(tid):
                AccessGrant.objects.filter(member=member,group=group,scope_fund=unit_fund).update(revoked_at=timezone.now())
            with self.assertRaises(PermissionDenied):
                confirm_entry(raw,unit_fund.pk,revoked,token)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.filter(fund=unit_fund).count(),1)
                self.assertEqual(month_snapshot(unit_fund,date(2026,3,1))["closing"],50)
                self.assertEqual(FinEntryRevision.objects.filter(action="create").count(),4)
            # TC-FIN-01b / NFR-ISO-01: a BN receipt does not change any
            # HT/CP ledger or the independent tenant's existing financial data.
            with tenant_transaction(other):
                self.assertFalse(FinEntry.objects.exists())
                foreign.start_date=date(2026,1,1)
                foreign.opening_amount=200
                foreign.save(update_fields=["start_date","opening_amount"])
                FinEntry.objects.create(tenant_id=other,fund=foreign,category=foreign_category,
                    code="Foreign independent fixture",event_date=date(2026,3,10),kind="income",
                    amount=30,method="cash",content="Fixture",creator=stranger)
                models=(Fund,FinCategory,FinEntry,FinEntryRevision,FundPeriod)
                foreign_before=[list(model.objects.order_by("pk").values()) for model in models]
                self.assertEqual(month_snapshot(foreign,date(2026,3,1))["closing"],230)
            with tenant_transaction(tid):
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="BN ledger fixture")
                bn_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=bn,name=bn.name,start_date=date(2026,1,1))
                bn_income=FinCategory.objects.create(tenant_id=tid,fund=bn_fund,kind="income",name="Income")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=bn_fund)
                other_ledgers=list(FinEntry.objects.exclude(fund=bn_fund).order_by("pk").values())
                other_revisions=list(FinEntryRevision.objects.exclude(fund=bn_fund).order_by("pk").values())
                other_funds=list(Fund.objects.exclude(pk=bn_fund.pk).order_by("pk").values())
                balances={fund.pk:month_snapshot(fund,date(2026,3,1))["closing"] for fund in (fixed,unit_fund)}
            post(bn_fund,dict(data,request_id=str(uuid.uuid4()),category_id=bn_income.pk,amount=70))
            with tenant_transaction(tid):
                self.assertEqual(month_snapshot(bn_fund,date(2026,3,1))["closing"],70)
                self.assertEqual(list(FinEntry.objects.exclude(fund=bn_fund).order_by("pk").values()),other_ledgers)
                self.assertEqual(list(FinEntryRevision.objects.exclude(fund=bn_fund).order_by("pk").values()),other_revisions)
                self.assertEqual(list(Fund.objects.exclude(pk=bn_fund.pk).order_by("pk").values()),other_funds)
                self.assertEqual({fund.pk:month_snapshot(fund,date(2026,3,1))["closing"] for fund in (fixed,unit_fund)},balances)
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,foreign.pk,dict(data,request_id=str(uuid.uuid4()),category_id=foreign_category.pk))
            with tenant_transaction(other):
                self.assertEqual([list(model.objects.order_by("pk").values()) for model in models],foreign_before)
                self.assertEqual(month_snapshot(foreign,date(2026,3,1))["closing"],230)

    def test_finance_entry_revision_and_period_reconciliation(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FinEntryRevision, FundPeriod
        from finance.ledger import preview_entry, confirm_entry, preview_change, confirm_change
        from finance.periods import preview_period, confirm_period
        from finance.reports import fund_report, finance_overview
        from .models import OrganizationUnit
        from .models import AuditEvent

        owner, stranger = [self.pending("finance-revision-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Revision fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Revision foreign","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fund=Fund.objects.get(kind="self_support")
                fund.start_date=date(2026,1,15)
                fund.opening_amount=100
                fund.save(update_fields=["start_date","opening_amount"])
                sibling=Fund.objects.get(kind="construction")
                income=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income")
                income2=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income 2")
                expense=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="expense",name="Expense")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Revision fixture",scope_types=["fund"])
                for action in ("finance.create","finance.edit","finance.cancel","finance.lock","finance.monitor"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            fid=fund.pk
            def post(kind,category,amount,day):
                data={"request_id":str(uuid.uuid4()),"event_date":day,"kind":kind,
                    "category_id":category.pk,"amount":amount,"method":"cash","content":"Fixture"}
                return confirm_entry(raw,fid,data,preview_entry(raw,fid,data)["token"])
            receipt=post("income",income,80,"2026-02-10")
            payment=post("expense",expense,150,"2026-03-10")
            # TC-FIN-01e: the virtual outside-CP grouping cannot acquire a fund or post receipts.
            with tenant_transaction(tid):
                before_outside=list(Fund.objects.order_by("pk").values())
                before_entries=list(FinEntry.objects.order_by("pk").values())
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                Fund.objects.create(tenant_id=tid,kind="unit",name="Ngoài Chi Phái",unit=None)
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,"outside",{"request_id":str(uuid.uuid4()),"event_date":"2026-03-10",
                    "kind":"income","category_id":income.pk,"amount":1,"method":"cash","content":"Denied fixture"})
            with tenant_transaction(tid):
                self.assertEqual(list(Fund.objects.order_by("pk").values()),before_outside)
                self.assertEqual(list(FinEntry.objects.order_by("pk").values()),before_entries)
            with tenant_transaction(tid):
                original=FinEntry.objects.get(pk=receipt)
            edit={"expected_version":1,"reason":"Correction","event_date":"2026-02-10",
                "category_id":income2.pk,"amount":80,"method":"bank","content":"Corrected"}
            cancel={"expected_version":1,"reason":"Duplicate"}
            for bad in (foreign.pk,sibling.pk):
                with self.assertRaises(PermissionDenied):
                    preview_change(raw,bad,receipt,"edit",edit)
                with self.assertRaises(PermissionDenied):
                    preview_period(raw,bad,"lock",{"month":"2026-03-01"})
            for changes in ({"reason":""},{"kind":"expense"},{"amount":20},{"category_id":expense.pk},
                            {"event_date":"2026-01-01"},{"event_date":"2026-04-10"}):
                with self.assertRaises(ValidationError):
                    preview_change(raw,fid,receipt,"edit",dict(edit,**changes))
            with self.assertRaises(ValidationError):
                preview_change(raw,fid,receipt,"cancel",cancel)
            feb={"month":"2026-02-01"}
            march={"month":"2026-03-01"}
            january=preview_period(raw,fid,"lock",{"month":"2026-01-01"})["after"]["snapshot"]
            self.assertEqual((january["carry_forward"],january["opening_in_period"],january["closing"]),(0,100,100))
            preview=preview_period(raw,fid,"lock",march)
            self.assertEqual(preview["after"]["snapshot"]["carry_forward"],180)
            self.assertEqual(preview["after"]["snapshot"]["closing"],30)
            period=confirm_period(raw,fid,"lock",march,preview["token"])
            locked=fund_report(raw,fid,date(2026,3,1),date(2026,3,31))
            self.assertEqual(locked["period"]["status"],"locked")
            self.assertEqual(locked["totals"]["closing"],30)
            # TC-STAT-07h: the statistical overview must use the same locked-period totals.
            locked_overview=finance_overview(raw,date(2026,3,1),date(2026,3,31))
            self.assertEqual(locked_overview["church"]["funds"],[locked])
            self.assertEqual(locked_overview["church"]["totals"]["closing"],30)
            with self.assertRaises(ValidationError):
                confirm_period(raw,fid,"lock",march,preview["token"])
            with self.assertRaises(ValidationError):
                preview_change(raw,fid,receipt,"edit",dict(edit,amount=90))
            with self.assertRaises(ValidationError):
                preview_change(raw,fid,payment,"cancel",cancel)
            self.assertEqual(fund_report(raw,fid,date(2026,3,1),date(2026,3,31)),locked)
            # Same-month reclassification without carry change is allowed.
            self.assertEqual(finance_overview(raw,date(2026,3,1),date(2026,3,31)),locked_overview)
            p=preview_change(raw,fid,receipt,"edit",edit)
            self.assertNotIn("note",p["before"])
            with self.assertRaises(ValidationError):
                confirm_change(raw,fid,receipt,"edit",dict(edit,content="Tampered"),p["token"])
            confirm_change(raw,fid,receipt,"edit",edit,p["token"])
            with self.assertRaises(ValidationError):
                confirm_change(raw,fid,receipt,"edit",edit,p["token"])
            self.assertEqual(fund_report(raw,fid,date(2026,3,1),date(2026,3,31)),locked)
            reopen=dict(march,reason="Reconcile again")
            self.assertEqual(finance_overview(raw,date(2026,3,1),date(2026,3,31)),locked_overview)
            with self.assertRaises(PermissionDenied):
                preview_period(raw,fid,"reopen",reopen)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.reopen",field_group="")
            with self.assertRaises(ValidationError):
                preview_period(raw,fid,"reopen",march)
            token=preview_period(raw,fid,"reopen",reopen)["token"]
            confirm_period(raw,fid,"reopen",reopen,token)
            token=preview_change(raw,fid,payment,"cancel",cancel)["token"]
            confirm_change(raw,fid,payment,"cancel",cancel,token)
            with self.assertRaises(ValidationError):
                confirm_change(raw,fid,payment,"cancel",cancel,token)
            preview=preview_period(raw,fid,"lock",march)
            self.assertEqual(preview["after"]["snapshot"]["closing"],180)
            self.assertEqual(preview["after"]["snapshot"]["expense"],0)
            confirm_period(raw,fid,"lock",march,preview["token"])
            with tenant_transaction(tid):
                updated=FinEntry.objects.get(pk=receipt)
                self.assertEqual((updated.code,updated.creator_id,updated.created_at,updated.kind),
                                 (original.code,original.creator_id,original.created_at,original.kind))
                self.assertEqual((updated.version,updated.category_id),(2,income2.pk))
                self.assertEqual(FinEntry.objects.get(pk=payment).status,"cancelled")
                self.assertEqual(FinEntry.objects.count(),2)
                self.assertEqual(FinEntryRevision.objects.count(),4)
                rev=FinEntryRevision.objects.get(entry_id=receipt,sequence=2)
                self.assertEqual(rev.before["category_id"],income.pk)
                self.assertEqual(rev.reason,"Correction")
                self.assertEqual(FundPeriod.objects.get(pk=period).version,3)
                self.assertTrue(FundPeriod.objects.get(pk=period).locked)
                # TC-SEC-01j: reconcile exact successful events; failed/replayed
                # confirmations must not create extra success audit records.
                entries = list(AuditEvent.objects.filter(action__startswith="finance.entry_").order_by("pk"))
                self.assertEqual([(e.action,e.object_id) for e in entries],[
                    ("finance.entry_create",str(receipt)),("finance.entry_create",str(payment)),
                    ("finance.entry_edit",str(receipt)),("finance.entry_cancel",str(payment))])
                for event in entries:
                    self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.result),
                                     (tid,owner.pk,"fin_entry","success"))
                    self.assertLessEqual(now,event.created_at)
                    self.assertLessEqual(event.created_at,timezone.now())
                    self.assertEqual(event.after["fund_id"],fid)
                    revision = FinEntryRevision.objects.get(entry_id=int(event.object_id),sequence=event.after["version"])
                    self.assertEqual(revision.actor_id,event.actor_id)
                    if event.action=="finance.entry_create":
                        self.assertEqual(event.before,{})
                        self.assertEqual(set(event.after),{"fund_id","version","request_digest"})
                        self.assertEqual(event.after["request_digest"],revision.after["request_digest"])
                        self.assertRegex(event.after["request_digest"],r"^[0-9a-f]{64}$")
                    else:
                        self.assertEqual(event.before,{"fund_id":fid,"version":1})
                        self.assertEqual(event.after,{"fund_id":fid,"version":2,
                            "status":"effective" if event.action=="finance.entry_edit" else "cancelled"})
                        self.assertEqual(event.reason,revision.reason)
                self.assertEqual([e.reason for e in entries],["","","Correction","Duplicate"])
                periods = list(AuditEvent.objects.filter(action__startswith="finance.period_").order_by("pk"))
                self.assertEqual([e.action for e in periods],["finance.period_lock","finance.period_reopen","finance.period_lock"])
                self.assertEqual([e.reason for e in periods],["","Reconcile again",""])
                for index,event in enumerate(periods):
                    self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.object_id,event.result),
                                     (tid,owner.pk,"fund_period",str(period),"success"))
                    self.assertLessEqual(now,event.created_at)
                    self.assertLessEqual(event.created_at,timezone.now())
                    self.assertEqual(event.before,{"month":"2026-03-01","fund_id":fid,"version":index,"locked":index==1})
                    self.assertEqual(set(event.after),{"month","fund_id","version","locked","snapshot"})
                    self.assertEqual((event.after["fund_id"],event.after["month"],event.after["version"],event.after["locked"]),
                                     (fid,"2026-03-01",index+1,index!=1))
                self.assertEqual(periods[0].after["snapshot"]["closing"],30)
                self.assertEqual(periods[2].after["snapshot"]["closing"],180)
                for event in entries+periods:
                    payload = str((event.before,event.after,event.reason))
                    for secret in (raw,digest,p["token"],token,preview["token"]):
                        self.assertNotIn(secret,payload)
            relocked=fund_report(raw,fid,date(2026,3,1),date(2026,3,31))
            self.assertEqual((relocked["period"]["status"],relocked["totals"]["closing"]),("locked",180))
            relocked_overview=finance_overview(raw,date(2026,3,1),date(2026,3,31))
            self.assertEqual(relocked_overview["church"]["funds"],[relocked])
            self.assertEqual(relocked_overview["church"]["totals"]["closing"],180)
            # Independent support is an ordinary expense and receipt, not an internal transfer.
            with tenant_transaction(tid):
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Support fixture")
                unit_fund=Fund.objects.create(tenant_id=tid,unit=unit,kind="unit",name=unit.name,start_date=date(2026,4,1))
                support_category=FinCategory.objects.create(tenant_id=tid,fund=unit_fund,kind="income",name="Support fixture")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now,
                    scope_type="fund",scope_fund=unit_fund)
            post("expense",expense,25,"2026-04-02")
            # TC-FIN-08j/11d: the paying side must not create a receiving-side entry.
            with tenant_transaction(tid):
                self.assertFalse(FinEntry.objects.filter(fund=unit_fund).exists())
            self.assertEqual(fund_report(raw,fid,date(2026,4,1),date(2026,4,30))["totals"]["expense"],25)
            support={"request_id":str(uuid.uuid4()),"event_date":"2026-04-02","kind":"income",
                "category_id":support_category.pk,"amount":25,"method":"cash","content":"Fixture support"}
            confirm_entry(raw,unit_fund.pk,support,preview_entry(raw,unit_fund.pk,support)["token"])
            overview=finance_overview(raw,date(2026,4,1),date(2026,4,30))
            church=overview["church"]["totals"]
            unit_row=next(row["totals"] for row in overview["units"] if row["fund_id"]==unit_fund.pk)
            self.assertEqual((church["expense"],church["transfer_out"],church["closing"]),(25,0,155))
            self.assertEqual((unit_row["income"],unit_row["transfer_in"],unit_row["closing"]),(25,0,25))
            with tenant_transaction(other):
                self.assertFalse(FinEntry.objects.exists())
                self.assertFalse(FundPeriod.objects.exists())
                self.assertFalse(AuditEvent.objects.filter(action__startswith="finance.entry_").exists())
                self.assertFalse(AuditEvent.objects.filter(action__startswith="finance.period_").exists())

    def test_finance_signed_opening_adjustment_and_carry_forward(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FundAdjustment, FundPeriod
        from finance.ledger import preview_entry, confirm_entry, preview_change
        from finance.adjustments import preview_adjustment, confirm_adjustment
        from finance.periods import month_snapshot
        from finance.services import preview

        owner, stranger = [self.pending("finance-adjust-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Adjustment fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Adjustment foreign","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fund=Fund.objects.get(kind="self_support")
                fund.start_date=date(2026,1,1)
                fund.opening_amount=100
                fund.save(update_fields=["start_date","opening_amount"])
                sibling=Fund.objects.get(kind="construction")
                income=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income")
                expense=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="expense",name="Expense")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Adjustment fixture",scope_types=["fund"])
                for action in ("finance.create","finance.edit","finance.cancel"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            data={"request_id":str(uuid.uuid4()),"event_date":"2026-02-01","amount":50,"reason":"Opening correction"}
            with self.assertRaises(PermissionDenied):
                preview_adjustment(raw,fund.pk,data)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.opening_adjust",field_group="")
            for bad in (foreign.pk,sibling.pk):
                with self.assertRaises(PermissionDenied):
                    preview_adjustment(raw,bad,data)
            with self.assertRaises(ValidationError):
                preview_adjustment(raw,fund.pk,data)
            def post(kind,category,amount,day):
                values={"request_id":str(uuid.uuid4()),"event_date":day,"kind":kind,
                    "category_id":category.pk,"amount":amount,"method":"cash","content":"Fixture"}
                return confirm_entry(raw,fund.pk,values,preview_entry(raw,fund.pk,values)["token"])
            receipt=post("income",income,20,"2026-01-10")
            post("expense",expense,110,"2026-03-10")
            for changes in ({"amount":0},{"reason":""},{"amount":-11},{"event_date":"2025-12-31"}):
                with self.assertRaises(ValidationError):
                    preview_adjustment(raw,fund.pk,dict(data,**changes))
            token=preview_adjustment(raw,fund.pk,data)["token"]
            with self.assertRaises(ValidationError):
                confirm_adjustment(raw,fund.pk,dict(data,amount=51),token)
            aid=confirm_adjustment(raw,fund.pk,data,token)
            self.assertEqual(confirm_adjustment(raw,fund.pk,data,token),aid)
            post("expense",expense,50,"2026-04-10")
            with self.assertRaises(ValidationError):
                preview_change(raw,fund.pk,receipt,"cancel",{"expected_version":1,"reason":"Mistake"})
            with tenant_transaction(tid):
                self.assertEqual(FundAdjustment.objects.count(),1)
                self.assertEqual(FinEntry.objects.count(),3)
                self.assertEqual(Fund.objects.get(pk=fund.pk).opening_amount,100)
                feb=month_snapshot(fund,date(2026,2,1))
                self.assertEqual((feb["carry_forward"],feb["income"],feb["adjustment"],feb["closing"]),(120,0,50,170))
                march=month_snapshot(fund,date(2026,3,1))
                self.assertEqual((march["carry_forward"],march["adjustment"],march["expense"],march["closing"]),(170,0,110,60))
                FundPeriod.objects.create(tenant_id=tid,fund=fund,month=date(2026,5,1),locked=True)
            with self.assertRaises(ValidationError):
                preview_adjustment(raw,fund.pk,dict(data,request_id=str(uuid.uuid4())))
            with self.assertRaises(ValidationError):
                preview(raw,fund.pk,"opening",{"start_date":"2026-01-01","opening_amount":150})
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundAdjustment.objects.filter(pk=aid).update(amount=999)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundAdjustment.objects.filter(pk=aid).delete()
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundAdjustment.objects.create(tenant_id=tid,fund=foreign,event_date=date(2026,1,1),
                    amount=5,reason="Fixture",actor=owner,request_id=uuid.uuid4(),request_digest="fixture")
            with tenant_transaction(other):
                self.assertFalse(FundAdjustment.objects.exists())

    def test_finance_private_projection_and_receipt_permission_gate(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from finance.models import FinCategory, FinEntry, FinEntryRevision
        from finance.privacy import entry_detail, entry_history, receipt_read_allowed
        from finance.reports import fund_report
        from finance.ledger import preview_entry, preview_change
        from tenancy.scope_policy import Scope, scoped_access

        owner, stranger = [self.pending("finance-privacy-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Privacy fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Privacy foreign","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fund=Fund.objects.get(kind="self_support")
                fund.start_date=date(2026,1,1)
                fund.save(update_fields=["start_date"])
                category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Receipt")
                entry=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,code="Fixture",
                    event_date=date(2026,1,1),kind="income",amount=10,method="cash",
                    content="Sensitive fixture",note="Sensitive note",creator=owner)
                FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=entry,category=category,
                    sequence=1,action="create",actor=owner,after={"amount":10,"content":"Sensitive fixture",
                    "note":"Sensitive note","request_digest":"internal fixture"})
                group=PermissionGroup.objects.create(tenant_id=tid,name="Privacy fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.monitor",field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            def grant(action,field=""):
                with tenant_transaction(tid):
                    return GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
            def receipt_allowed():
                scope=Scope("fund",fund.pk)
                with scoped_access(raw,scope,"finance.detail",business_guard=lambda fund:True) as (principal,_):
                    return receipt_read_allowed(principal,scope)
            with self.assertRaises(PermissionDenied):
                entry_detail(raw,fund.pk,entry.pk)
            # TC-FIN-02c/11g: monitor-only may read totals but neither detail nor mutations.
            self.assertEqual(fund_report(raw,fund.pk,date(2026,1,1),date(2026,1,31))["totals"]["income"],10)
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,{})
            with self.assertRaises(PermissionDenied):
                preview_change(raw,fund.pk,entry.pk,"cancel",{"expected_version":1,"reason":"Fixture"})
            with self.assertRaises(PermissionDenied):
                entry_history(raw,fund.pk,entry.pk)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.get(pk=entry.pk).status,"effective")
                self.assertEqual(FinEntryRevision.objects.count(),1)
            grant("finance.view")
            grant("finance.detail")
            with self.assertRaises(PermissionDenied):
                entry_detail(raw,foreign.pk,entry.pk)
            self.assertEqual(entry_detail(raw,fund.pk,entry.pk)["amount"],10)
            self.assertNotIn("content",entry_detail(raw,fund.pk,entry.pk))
            self.assertNotIn("note",entry_detail(raw,fund.pk,entry.pk))
            with self.assertRaises(PermissionDenied):
                entry_history(raw,fund.pk,entry.pk)
            grant("audit.view","history")
            self.assertNotIn("content",entry_history(raw,fund.pk,entry.pk)[0]["after"])
            grant("finance.detail","receipt")
            grant("file.download","receipt")
            self.assertFalse(receipt_allowed())
            donor=grant("finance.detail","donor")
            self.assertTrue(receipt_allowed())
            self.assertEqual(entry_detail(raw,fund.pk,entry.pk)["content"],"Sensitive fixture")
            self.assertNotIn("content",entry_history(raw,fund.pk,entry.pk)[0]["after"])
            grant("audit.view","donor")
            history=entry_history(raw,fund.pk,entry.pk)[0]["after"]
            self.assertEqual(history["content"],"Sensitive fixture")
            self.assertNotIn("request_digest",history)
            with tenant_transaction(tid):
                donor.delete()
            self.assertFalse(receipt_allowed())
            self.assertNotIn("content",entry_detail(raw,fund.pk,entry.pk))
            self.assertNotIn("content",entry_history(raw,fund.pk,entry.pk)[0]["after"])

    def test_finance_donor_capture_and_private_receipt_images(self):
        from datetime import date
        from io import BytesIO
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.exceptions import ValidationError
        from django.test import override_settings
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from finance.models import EntryReceipt, FinCategory, FinEntry, FundPeriod
        from finance.ledger import preview_entry, confirm_entry, preview_change, confirm_change
        from finance.privacy import entry_detail, entry_history
        from finance.receipts import preview_attach, confirm_attach, list_receipts, download_receipt
        from .models import Person

        owner, stranger=[self.pending("finance-receipt-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Receipt fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Receipt foreign","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
                foreign_person=Person.objects.create(tenant_id=other,full_name="Foreign fixture",normalized_name="foreign fixture")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                fund=Fund.objects.get(kind="self_support")
                fund.start_date=date(2026,1,1)
                fund.save(update_fields=["start_date"])
                cat=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Receipt fixture",scope_types=["fund"])
                for action in ("finance.create","finance.edit","finance.detail"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
                initial_people=Person.objects.count()
            def grant(action,field):
                with tenant_transaction(tid):
                    return GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
            data={"request_id":str(uuid.uuid4()),"event_date":"2026-02-10","kind":"income","category_id":cat.pk,
                "amount":100,"method":"cash","content":"Receipt fixture","donor_kind":"external","donor_name":"External fixture"}
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,data)
            grant("finance.create","donor")
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,dict(data,donor_kind="person",donor_name="",donor_person_id=foreign_person.pk))
            eid=confirm_entry(raw,fund.pk,data,preview_entry(raw,fund.pk,data)["token"])
            self.assertNotIn("donor_name",entry_detail(raw,fund.pk,eid))
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),initial_people)
                self.assertEqual(FinEntry.objects.get(pk=eid).donor_name,"External fixture")
            edit={"expected_version":1,"reason":"Correction","event_date":"2026-02-10","category_id":cat.pk,
                "amount":110,"method":"cash","content":"Corrected"}
            with self.assertRaises(PermissionDenied):
                preview_change(raw,fund.pk,eid,"edit",dict(edit,donor_kind="anonymous"))
            confirm_change(raw,fund.pk,eid,"edit",edit,preview_change(raw,fund.pk,eid,"edit",edit)["token"])
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.get(pk=eid).donor_name,"External fixture")
            grant("finance.edit","donor")
            edit=dict(edit,expected_version=2,donor_kind="anonymous")
            confirm_change(raw,fund.pk,eid,"edit",edit,preview_change(raw,fund.pk,eid,"edit",edit)["token"])
            donor_grant=grant("finance.detail","donor")
            self.assertEqual(entry_detail(raw,fund.pk,eid)["donor_kind"],"anonymous")
            self.assertEqual(entry_detail(raw,fund.pk,eid)["donor_name"],"")
            grant("audit.view","history")
            self.assertNotIn("donor_name",entry_history(raw,fund.pk,eid)[0]["after"])
            grant("audit.view","donor")
            self.assertEqual(entry_history(raw,fund.pk,eid)[0]["after"]["donor_name"],"External fixture")
            def image_upload():
                stream=BytesIO()
                Image.new("RGB",(4,4),"blue").save(stream,format="PNG")
                return SimpleUploadedFile("fixture.png",stream.getvalue(),content_type="image/png")
            attach={"expected_version":3,"reason":"Attach fixture"}
            with TemporaryDirectory() as root,override_settings(ECHURCH_PRIVATE_ROOT=root):
                with self.assertRaises(PermissionDenied):
                    preview_attach(raw,fund.pk,eid,attach,[image_upload()])
                grant("finance.edit","receipt")
                with self.assertRaises(ValidationError):
                    preview_attach(raw,fund.pk,eid,attach,[image_upload() for _ in range(6)])
                with self.assertRaises(ValidationError):
                    preview_attach(raw,fund.pk,eid,attach,[SimpleUploadedFile("fixture.pdf",b"%PDF-1.7",content_type="application/pdf")])
                token=preview_attach(raw,fund.pk,eid,attach,[image_upload(),image_upload()])["token"]
                self.assertEqual(list(Path(root).iterdir()),[])
                ids=confirm_attach(raw,fund.pk,eid,attach,[image_upload(),image_upload()],token)
                self.assertEqual(len(ids),2)
                with self.assertRaises(ValidationError):
                    confirm_attach(raw,fund.pk,eid,attach,[image_upload(),image_upload()],token)
                with self.assertRaises(PermissionDenied):
                    list_receipts(raw,fund.pk,eid)
                grant("finance.detail","receipt")
                grant("file.download","receipt")
                self.assertEqual(len(list_receipts(raw,fund.pk,eid)),2)
                self.assertTrue(download_receipt(raw,fund.pk,eid,ids[0])["content"].startswith(bytes([137])+b"PNG"))
                with self.assertRaises(PermissionDenied):
                    download_receipt(raw,foreign.pk,eid,ids[0])
                replacement={"expected_version":4,"reason":"Replace fixture","remove_ids":[ids[0]]}
                token=preview_attach(raw,fund.pk,eid,replacement,[image_upload()])["token"]
                new_ids=confirm_attach(raw,fund.pk,eid,replacement,[image_upload()],token)
                self.assertEqual({row["id"] for row in list_receipts(raw,fund.pk,eid)},{ids[1],new_ids[0]})
                with self.assertRaises(PermissionDenied):
                    download_receipt(raw,fund.pk,eid,ids[0])
                with self.assertRaises(PermissionDenied):
                    download_receipt(raw,fund.pk,eid,ids[0],history=True)
                grant("audit.view","receipt")
                self.assertTrue(download_receipt(raw,fund.pk,eid,ids[0],history=True)["content"].startswith(bytes([137])+b"PNG"))
                removal={"expected_version":5,"reason":"Remove fixture","remove_ids":[ids[1]]}
                token=preview_attach(raw,fund.pk,eid,removal,[])["token"]
                confirm_attach(raw,fund.pk,eid,removal,[],token)
                self.assertEqual(len(list_receipts(raw,fund.pk,eid)),1)
                initial=dict(data,request_id=str(uuid.uuid4()))
                with self.assertRaises(PermissionDenied):
                    preview_entry(raw,fund.pk,initial,uploads=[image_upload()])
                grant("finance.create","receipt")
                token=preview_entry(raw,fund.pk,initial,uploads=[image_upload()])["token"]
                with self.assertRaises(ValidationError):
                    confirm_entry(raw,fund.pk,initial,token,uploads=[])
                initial_id=confirm_entry(raw,fund.pk,initial,token,uploads=[image_upload()])
                self.assertEqual(confirm_entry(raw,fund.pk,initial,token,uploads=[image_upload()]),initial_id)
                self.assertEqual(len(list_receipts(raw,fund.pk,initial_id)),1)
                self.assertEqual(len(list_receipts(raw,fund.pk,eid,history=True)),3)
                with tenant_transaction(tid):
                    donor_grant.delete()
                    self.assertEqual(EntryReceipt.objects.count(),4)
                    self.assertEqual(EntryReceipt.objects.filter(retired_at__isnull=False).count(),2)
                    FundPeriod.objects.create(tenant_id=tid,fund=fund,month=date(2026,2,1),locked=True)
                with self.assertRaises(PermissionDenied):
                    download_receipt(raw,fund.pk,eid,ids[0])
                with self.assertRaises(ValidationError):
                    preview_attach(raw,fund.pk,eid,dict(attach,expected_version=6),[image_upload()])
            with tenant_transaction(other):
                self.assertFalse(EntryReceipt.objects.exists())

    def test_finance_internal_transfer_and_season_settlement(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinEntry, FundTransfer, FundPeriod, FundVersion
        from finance.transfers import preview_transfer, confirm_transfer, preview_settlement, confirm_settlement
        from finance.periods import month_snapshot
        from .models import AuditEvent

        owner,stranger=[self.pending("finance-transfer-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Transfer fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(stranger.pk,"Transfer foreign","Fixture").request_id,stranger.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            day=date(2026,1,10)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support")
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                source=Fund.objects.get(kind="self_support")
                target=Fund.objects.get(kind="construction")
                for fund,amount in ((source,300),(target,0)):
                    fund.start_date=day
                    fund.opening_amount=amount
                    fund.save(update_fields=["start_date","opening_amount"])
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Season",start_date=day,opening_amount=40)
                zero=Fund.objects.create(tenant_id=tid,kind="season",name="Zero",start_date=day)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Transfer fixture",scope_types=["fund"])
                for action in ("finance.transfer","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                def grant(fund):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
                for fund in (source,season):
                    grant(fund)
                settle_only = PermissionGroup.objects.create(tenant_id=tid, name="Zero settlement only", scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid, group=settle_only, action_code="finance.settle", field_group="")
                AccessGrant.objects.create(tenant_id=tid, member=member, group=settle_only, issuer=owner,
                    starts_at=now, scope_type="fund", scope_fund=zero)
            data={"request_id":str(uuid.uuid4()),"target_id":target.pk,"event_date":day.isoformat(),
                "amount":100,"reason":"Fixture transfer"}
            with self.assertRaises(PermissionDenied):
                preview_transfer(raw,source.pk,data)
            with self.assertRaises(PermissionDenied):
                preview_transfer(raw,source.pk,dict(data,target_id=foreign.pk))
            with tenant_transaction(tid):
                grant(target)
                self.assertFalse(FundTransfer.objects.exists())
            with self.assertRaises(ValidationError):
                preview_transfer(raw,source.pk,dict(data,amount=301))
            token=preview_transfer(raw,source.pk,data)["token"]
            with self.assertRaises(ValidationError):
                confirm_transfer(raw,source.pk,dict(data,amount=101),token)
            transfer=confirm_transfer(raw,source.pk,data,token)
            self.assertEqual(confirm_transfer(raw,source.pk,data,token),transfer)
            with tenant_transaction(tid):
                a=month_snapshot(source,day.replace(day=1))
                b=month_snapshot(target,day.replace(day=1))
                self.assertEqual((a["closing"],b["closing"],a["transfer_out"],b["transfer_in"]),(200,100,100,100))
                self.assertEqual(a["expense"]+b["income"],0)
                self.assertFalse(FinEntry.objects.exists())
                FundPeriod.objects.create(tenant_id=tid,fund=target,month=date(2026,2,1),locked=True)
            with self.assertRaises(ValidationError):
                preview_transfer(raw,source.pk,dict(data,request_id=str(uuid.uuid4())))
            settle={"request_id":str(uuid.uuid4()),"fixed_id":source.pk,"event_date":day.isoformat(),"reason":"Close season"}
            proof=preview_settlement(raw,season.pk,settle)
            self.assertEqual(proof["amount"],40)
            confirm_settlement(raw,season.pk,settle,proof["token"])
            with self.assertRaises(PermissionDenied):
                preview_transfer(raw,season.pk,data)
            z=dict(settle,request_id=str(uuid.uuid4()))
            z.pop("fixed_id")
            proof=preview_settlement(raw,zero.pk,z)
            self.assertEqual(proof["amount"],0)
            confirm_settlement(raw,zero.pk,z,proof["token"])
            with tenant_transaction(tid):
                self.assertEqual(FundTransfer.objects.count(),2)
                self.assertEqual(Fund.objects.get(pk=season.pk).state,"closed")
                self.assertEqual(Fund.objects.get(pk=zero.pk).state,"closed")
                self.assertEqual(FundVersion.objects.filter(action="settle").count(),2)
                moves=list(AuditEvent.objects.filter(action="finance.transfer"))
                self.assertEqual(len(moves),1)
                event=moves[0]
                self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.object_id,event.result,event.reason),
                    (tid,owner.pk,"fund_transfer",str(transfer),"success",data["reason"]))
                self.assertEqual(event.after,{"source_id":source.pk,"target_id":target.pk,
                    "amount":100,"event_date":day.isoformat(),"receipt_ids":[]})
                settlements=list(AuditEvent.objects.filter(action="finance.settle").order_by("pk"))
                self.assertEqual([e.object_id for e in settlements],[str(season.pk),str(zero.pk)])
                for event in settlements:
                    version=FundVersion.objects.get(fund_id=int(event.object_id),action="settle")
                    self.assertEqual((event.tenant_id,event.actor_id,event.object_kind,event.result,event.reason),
                        (tid,owner.pk,"fund","success",version.reason))
                    self.assertEqual(event.before,version.before)
                    self.assertEqual(event.after,version.after)
                    self.assertEqual((event.before["state"],event.after["state"]),("active","closed"))
                for event in moves+settlements:
                    self.assertGreaterEqual(event.created_at,now)
                    for secret in (raw,digest,token,proof["token"]):
                        self.assertNotIn(secret,repr((event.before,event.after,event.reason)))
                self.assertEqual(month_snapshot(season,day.replace(day=1))["closing"],0)
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],240)
                self.assertEqual(month_snapshot(target,day.replace(day=1))["closing"],100)
            with self.assertRaises(DatabaseError),tenant_transaction(tid):
                FundTransfer.objects.filter(pk=transfer).update(amount=1)
            with tenant_transaction(other):
                self.assertFalse(FundTransfer.objects.exists())

    def test_concurrent_finance_transfer_cannot_overspend_and_rolls_back(self):
        from datetime import date
        from unittest.mock import patch
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinEntry, FundTransfer
        from finance.transfers import preview_transfer, confirm_transfer
        from finance.periods import month_snapshot
        from .models import AuditEvent

        owner=self.pending("finance-concurrent-owner")
        day=date(2026,1,10)
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Concurrent transfer fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            sessions=[]
            for _ in range(2):
                raw,digest=new_token()
                AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                    created_at=now,last_seen=now,second_factor_at=now)
                sessions.append(raw)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                source=Fund.objects.get(kind="self_support")
                target=Fund.objects.get(kind="construction")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Concurrent transfer fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.transfer",field_group="")
                for fund,amount in ((source,100),(target,0)):
                    fund.start_date=day
                    fund.opening_amount=amount
                    fund.save(update_fields=["start_date","opening_amount"])
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
            payloads=[{"request_id":str(uuid.uuid4()),"target_id":target.pk,"event_date":day.isoformat(),
                "amount":80,"reason":"Concurrent fixture"} for _ in sessions]
            proofs=[preview_transfer(raw,source.pk,data)["token"] for raw,data in zip(sessions,payloads)]

        def submit(i):
            try:
                return (i,confirm_transfer(sessions[i],source.pk,payloads[i],proofs[i]))
            except ValidationError:
                return (i,None)
        results=self._race_runtime(lambda:submit(0),lambda:submit(1))
        winners=[(i,pk) for i,pk in results if pk is not None]
        self.assertEqual(len(winners),1,results)
        winner,transfer=winners[0]
        with self.runtime():
            self.assertEqual(confirm_transfer(sessions[winner],source.pk,payloads[winner],proofs[winner]),transfer)
            with tenant_transaction(tid):
                self.assertEqual(FundTransfer.objects.count(),1)
                self.assertFalse(FinEntry.objects.exists())
                self.assertEqual(AuditEvent.objects.filter(action="finance.transfer").count(),1)
                a=month_snapshot(source,day.replace(day=1))
                b=month_snapshot(target,day.replace(day=1))
                self.assertEqual((a["closing"],b["closing"],a["transfer_out"],b["transfer_in"]),(20,80,80,80))
            # An exception after writing the transfer must roll back the entire
            # operation, including the idempotency record and both balances.
            retry=dict(payloads[winner],request_id=str(uuid.uuid4()),amount=10)
            proof=preview_transfer(sessions[winner],source.pk,retry)["token"]
            with patch("finance.transfers.AuditEvent.objects.create",side_effect=RuntimeError("fixture rollback")):
                with self.assertRaises(RuntimeError):
                    confirm_transfer(sessions[winner],source.pk,retry,proof)
            with tenant_transaction(tid):
                self.assertEqual(FundTransfer.objects.count(),1)
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],20)
                self.assertEqual(month_snapshot(target,day.replace(day=1))["closing"],80)
            confirm_transfer(sessions[winner],source.pk,retry,proof)
            with tenant_transaction(tid):
                self.assertEqual(FundTransfer.objects.count(),2)
                self.assertEqual(AuditEvent.objects.filter(action="finance.transfer").count(),2)
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],10)
                self.assertEqual(month_snapshot(target,day.replace(day=1))["closing"],90)

    def test_finance_transfer_revision_reprocess_deficit_and_unit_readiness(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FundTransfer, FundPeriod, FundVersion
        from finance.transfers import (preview_transfer, confirm_transfer, preview_transfer_change,
            confirm_transfer_change, preview_settlement, confirm_settlement, preview_reprocess, confirm_reprocess)
        from finance.periods import month_snapshot, preview_period, confirm_period
        from finance.unit_settlement import preview_unit_settlement, confirm_unit_settlement, financial_closure_ready
        from finance.ledger import preview_entry, confirm_entry, preview_change
        from .models import OrganizationUnit

        owner=self.pending("finance-revise-owner")
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Revision transfer fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            day=date(2026,1,10)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                source=Fund.objects.get(kind="self_support")
                target=Fund.objects.get(kind="construction")
                for fund,amount in ((source,300),(target,0)):
                    fund.start_date=day
                    fund.opening_amount=amount
                    fund.save(update_fields=["start_date","opening_amount"])
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Deficit",start_date=day)
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Unit fixture")
                unit_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Unit fixture",start_date=day)
                expense=FinCategory.objects.create(tenant_id=tid,fund=season,kind="expense",name="Expense")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Revision transfer fixture",scope_types=["fund"])
                other_group=PermissionGroup.objects.create(tenant_id=tid,name="Other side fixture",scope_types=["fund"])
                for action in ("finance.transfer","finance.settle","finance.edit","finance.cancel","finance.create","finance.lock","finance.reopen"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                for action in ("finance.transfer","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=other_group,action_code=action,field_group="")
                for fund in (source,season,unit_fund):
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=other_group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=target)
            transfer_data={"request_id":str(uuid.uuid4()),"target_id":target.pk,"event_date":day.isoformat(),
                "amount":100,"reason":"Transfer fixture"}
            transfer=confirm_transfer(raw,source.pk,transfer_data,preview_transfer(raw,source.pk,transfer_data)["token"])
            edit={"expected_version":1,"event_date":day.isoformat(),"amount":70,"reason":"Correction"}
            with self.assertRaises(PermissionDenied):
                preview_transfer_change(raw,source.pk,transfer,"edit",edit)
            with tenant_transaction(tid):
                for action in ("finance.edit","finance.cancel","finance.lock"):
                    GroupPermission.objects.create(tenant_id=tid,group=other_group,action_code=action,field_group="")
            with self.assertRaises(ValidationError):
                preview_transfer_change(raw,source.pk,transfer,"edit",dict(edit,amount=301))
            token=preview_transfer_change(raw,source.pk,transfer,"edit",edit)["token"]
            with self.assertRaises(ValidationError):
                confirm_transfer_change(raw,source.pk,transfer,"edit",dict(edit,amount=71),token)
            confirm_transfer_change(raw,source.pk,transfer,"edit",edit,token)
            with self.assertRaises(ValidationError):
                confirm_transfer_change(raw,source.pk,transfer,"edit",edit,token)
            with tenant_transaction(tid):
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],230)
                self.assertEqual(month_snapshot(target,day.replace(day=1))["closing"],70)
                FundPeriod.objects.create(tenant_id=tid,fund=target,month=date(2026,2,1),locked=True)
            cancel={"expected_version":2,"reason":"Cancelled fixture"}
            with self.assertRaises(ValidationError):
                preview_transfer_change(raw,source.pk,transfer,"cancel",cancel)
            with tenant_transaction(tid):
                # Fixture resets artificial lock; production uses explicit reopen.
                FundPeriod.objects.filter(fund=target).update(locked=False)
            token=preview_transfer_change(raw,source.pk,transfer,"cancel",cancel)["token"]
            confirm_transfer_change(raw,source.pk,transfer,"cancel",cancel,token)
            with tenant_transaction(tid):
                self.assertEqual(FundTransfer.objects.get(pk=transfer).status,"cancelled")
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],300)
                self.assertEqual(month_snapshot(target,day.replace(day=1))["closing"],0)
            entry={"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),"kind":"expense",
                   "category_id":expense.pk,"amount":150,"method":"cash","content":"Fixture"}
            eid=confirm_entry(raw,season.pk,entry,preview_entry(raw,season.pk,entry)["token"])
            # TC-FIN-07c: payload cannot directly change the fund of an existing entry.
            edit_entry={"expected_version":1,"reason":"Fixture","event_date":day.isoformat(),
                "category_id":expense.pk,"amount":150,"method":"cash","content":"Fixture"}
            with self.assertRaises(ValidationError):
                preview_change(raw,season.pk,eid,"edit",dict(edit_entry,fund_id=source.pk))
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.get(pk=eid).fund_id,season.pk)
            settle={"request_id":str(uuid.uuid4()),"fixed_id":target.pk,"event_date":day.isoformat(),"reason":"Deficit"}
            with self.assertRaises(ValidationError):
                preview_settlement(raw,season.pk,settle)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=season.pk).state,"active")
                self.assertIsNone(Fund.objects.get(pk=season.pk).close_date)
                self.assertEqual(month_snapshot(season,day.replace(day=1))["closing"],-150)
                self.assertFalse(FundTransfer.objects.filter(target=season).exists())
            settle=dict(settle,fixed_id=source.pk)
            proof=preview_settlement(raw,season.pk,settle)
            self.assertEqual(proof["amount"],150)
            self.assertEqual(proof["source_id"],source.pk)
            confirm_settlement(raw,season.pk,settle,proof["token"])
            with tenant_transaction(tid):
                version=FundVersion.objects.filter(fund=season).latest("sequence")
                transfer_id=version.after["transfer_id"]
                self.assertEqual(month_snapshot(source,day.replace(day=1))["closing"],150)
                self.assertEqual(month_snapshot(season,day.replace(day=1))["closing"],0)
            with self.assertRaises(PermissionDenied):
                preview_transfer_change(raw,source.pk,transfer_id,"cancel",{"expected_version":1,"reason":"Correction"})
            reopen={"expected_sequence":version.sequence,"reason":"Reprocess fixture"}
            token=preview_reprocess(raw,season.pk,reopen)["token"]
            confirm_reprocess(raw,season.pk,reopen,token)
            cancel={"expected_version":1,"reason":"Correct settlement transfer"}
            confirm_transfer_change(raw,source.pk,transfer_id,"cancel",
                cancel,preview_transfer_change(raw,source.pk,transfer_id,"cancel",cancel)["token"])
            settle=dict(settle,request_id=str(uuid.uuid4()))
            confirm_settlement(raw,season.pk,settle,preview_settlement(raw,season.pk,settle)["token"])
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.get(pk=season.pk).state,"closed")
                self.assertEqual(month_snapshot(season,day.replace(day=1))["closing"],0)
                self.assertFalse(financial_closure_ready(unit_fund))
            # TC-FIN-06h: even an existing create/edit grant cannot write a closed season.
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,season.pk,dict(entry,request_id=str(uuid.uuid4())))
            with self.assertRaises(PermissionDenied):
                preview_change(raw,season.pk,eid,"edit",edit_entry)
            with tenant_transaction(tid):
                self.assertEqual(FinEntry.objects.filter(fund=season).count(),1)
                self.assertEqual(FinEntry.objects.get(pk=eid).version,1)
            unit_data={"close_date":day.isoformat(),"reason":"Unit closure fixture"}
            with self.assertRaises(ValidationError):
                preview_unit_settlement(raw,unit_fund.pk,unit_data)
            period_data={"month":"2026-01-01"}
            confirm_period(raw,unit_fund.pk,"lock",period_data,
                preview_period(raw,unit_fund.pk,"lock",period_data)["token"])
            token=preview_unit_settlement(raw,unit_fund.pk,unit_data)["token"]
            confirm_unit_settlement(raw,unit_fund.pk,unit_data,token)
            with tenant_transaction(tid):
                current=Fund.objects.get(pk=unit_fund.pk)
                self.assertTrue(financial_closure_ready(current))
                self.assertTrue(OrganizationUnit.objects.get(pk=unit.pk).active)
                self.assertFalse(FundTransfer.objects.filter(source=unit_fund).exists())
                self.assertFalse(FundTransfer.objects.filter(target=unit_fund).exists())

    def test_finance_unit_disable_and_closed_unit_reprocessing(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FundVersion
        from finance.ledger import preview_entry, confirm_entry, preview_change, confirm_change
        from finance.periods import preview_period, confirm_period
        from finance.unit_settlement import (preview_unit_settlement, confirm_unit_settlement,
            preview_unit_reprocess, confirm_unit_reprocess, preview_unit_resettle,
            confirm_unit_resettle, financial_closure_ready)
        from .models import OrganizationUnit, AuditEvent
        from .organization import preview_disable_unit, confirm_disable_unit, unit_detail, update_unit
        from finance.reports import fund_report

        owner=self.pending("unit-close-owner")
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Unit close fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            day=date(2026,1,10)
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Unit fixture")
                fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Unit fixture",start_date=day)
                income=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Income")
                expense=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="expense",name="Expense")
                group=PermissionGroup.objects.create(tenant_id=tid,name="Unit finance fixture",scope_types=["fund"])
                for action in ("finance.create","finance.edit","finance.cancel","finance.lock","finance.reopen","finance.settle"):
                    GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group="")
                def grant_finance():
                    return AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
                grant=grant_finance()
                church=PermissionGroup.objects.create(tenant_id=tid,name="Unit cessation fixture",scope_types=["church"])
                for action in ("org.view","org.update"):
                    GroupPermission.objects.create(tenant_id=tid,group=church,action_code=action,field_group="")
                AccessGrant.objects.create(tenant_id=tid,member=member,group=church,issuer=owner,
                    starts_at=now,scope_type="church")
            disable={"effective_on":timezone.localdate().isoformat(),"reason":"Closure fixture"}
            with self.assertRaises(PermissionDenied):
                preview_disable_unit(raw,unit.pk,disable)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=church,action_code="org.disable",field_group="")
            self.assertIsNone(preview_disable_unit(raw,unit.pk,disable)["token"])
            def post(kind,cat):
                data={"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),"kind":kind,
                      "category_id":cat.pk,"amount":100,"method":"cash","content":"Fixture"}
                return confirm_entry(raw,fund.pk,data,preview_entry(raw,fund.pk,data)["token"])
            receipt=post("income",income)
            # TC-FIN-09a: renaming a unit with actual ledger history keeps its fund and entries.
            with tenant_transaction(tid):
                ledger_before=list(FinEntry.objects.filter(fund=fund).values())
                fund_before=list(Fund.objects.filter(unit=unit).values())
            self.assertEqual(update_unit(raw,unit.pk,{"name":"Renamed unit fixture"}),unit.pk)
            with tenant_transaction(tid):
                self.assertEqual(list(Fund.objects.filter(unit=unit).values()),fund_before)
                self.assertEqual(list(FinEntry.objects.filter(fund=fund).values()),ledger_before)
            settlement={"close_date":day.isoformat(),"reason":"Settle fixture"}
            # TC-FIN-09g: a real subgroup has no separate fund or settlement target.
            from .models import Subgroup
            with tenant_transaction(tid):
                parent=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Settlement parent fixture")
                parent_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=parent,name=parent.name,start_date=day)
                child_id=max(Fund.objects.values_list("pk",flat=True))+100000
                child=Subgroup.objects.create(pk=child_id,tenant_id=tid,department=parent,name="Settlement subgroup fixture",mode="manual")
                before_settlement=list(Fund.objects.order_by("pk").values())
                before_versions=list(FundVersion.objects.order_by("pk").values())
            with self.assertRaises(PermissionDenied):
                preview_unit_settlement(raw,child.pk,settlement)
            with self.assertRaises(PermissionDenied):
                confirm_unit_settlement(raw,child.pk,settlement,"invalid")
            with tenant_transaction(tid):
                self.assertEqual(list(Fund.objects.order_by("pk").values()),before_settlement)
                self.assertEqual(list(FundVersion.objects.order_by("pk").values()),before_versions)
                self.assertEqual(Fund.objects.filter(unit=parent).count(),1)
            with self.assertRaises(ValidationError):
                preview_unit_settlement(raw,fund.pk,settlement)
            payment=post("expense",expense)
            with self.assertRaises(ValidationError):
                preview_unit_settlement(raw,fund.pk,settlement)
            self.assertIsNone(preview_disable_unit(raw,unit.pk,disable)["token"])
            period={"month":"2026-01-01","reason":"Reconcile fixture"}
            confirm_period(raw,fund.pk,"lock",period,preview_period(raw,fund.pk,"lock",period)["token"])
            confirm_unit_settlement(raw,fund.pk,settlement,preview_unit_settlement(raw,fund.pk,settlement)["token"])
            self.assertIsNone(preview_disable_unit(raw,unit.pk,disable)["token"])
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                history_group=PermissionGroup.objects.create(tenant_id=tid,name="Closed unit history fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=history_group,action_code="finance.view",field_group="")
                history_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=history_group,issuer=owner,
                    starts_at=now,scope_type="fund",scope_fund=fund)
            # TC-HT-05e: org.disable and historical read do not grant ledger mutations.
            with self.assertRaises(PermissionDenied):
                preview_change(raw,fund.pk,payment,"cancel",{"expected_version":1,"reason":"Fixture"})
            with self.assertRaises(PermissionDenied):
                preview_period(raw,fund.pk,"reopen",period)
            token=preview_disable_unit(raw,unit.pk,disable)["token"]
            self.assertIsNotNone(token)
            with self.assertRaises(ValidationError):
                confirm_disable_unit(raw,unit.pk,dict(disable,reason="Tampered"),token)
            confirm_disable_unit(raw,unit.pk,disable,token)
            self.assertFalse(unit_detail(raw,unit.pk)["active"])
            self.assertFalse(unit_detail(raw,unit.pk)["can_edit"])
            # TC-HT-05c: completed closure removes CP from new official allocations.
            from .people import preview_intake
            from .models import Person
            with tenant_transaction(tid):
                for action,field in (("person.create",""),("person.view","identity"),("cp.allocate","")):
                    GroupPermission.objects.create(tenant_id=tid,group=church,action_code=action,field_group=field)
                eligible=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Active allocation fixture")
                count_before=Person.objects.count()
            intake={"full_name":"Closed CP intake fixture","gender":"male","address":"Fixture","state":"active","effective_on":disable["effective_on"]}
            self.assertEqual(preview_intake(raw,dict(intake,branch=str(eligible.pk)))["branch_name"],eligible.name)
            with self.assertRaises(ValidationError):
                preview_intake(raw,dict(intake,branch=str(unit.pk)))
            with tenant_transaction(tid):
                self.assertEqual(Person.objects.count(),count_before)
            from finance.reports import settlement_report
            self.assertEqual(settlement_report(raw,fund.pk)["settlement"]["status"],"settled")
            with self.assertRaises(PermissionDenied):
                confirm_disable_unit(raw,unit.pk,disable,token)
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.get(pk=unit.pk).active)
                self.assertIsNone(AccessGrant.objects.get(pk=history_grant.pk).revoked_at)
                grant_finance()
                version=FundVersion.objects.filter(fund=fund).latest("sequence")
            with self.assertRaises(PermissionDenied):
                preview_entry(raw,fund.pk,{"request_id":str(uuid.uuid4()),"event_date":day.isoformat(),
                    "kind":"income","category_id":income.pk,"amount":1,"method":"cash","content":"Closed fixture"})
            change={"expected_version":1,"reason":"Correction fixture","event_date":day.isoformat(),
                    "category_id":expense.pk,"amount":100,"method":"bank","content":"Correction"}
            with self.assertRaises(PermissionDenied):
                preview_change(raw,fund.pk,payment,"edit",change,_unit_correction=True)
            reprocess={"expected_sequence":version.sequence,"reason":"Reprocess fixture"}
            confirm_unit_reprocess(raw,fund.pk,reprocess,preview_unit_reprocess(raw,fund.pk,reprocess)["token"])
            with self.assertRaises(PermissionDenied):
                preview_change(raw,fund.pk,payment,"edit",change)
            with self.assertRaises(ValidationError):
                preview_change(raw,fund.pk,payment,"edit",change,_unit_correction=True)
            token=preview_period(raw,fund.pk,"reopen",period,_unit_correction=True)["token"]
            confirm_period(raw,fund.pk,"reopen",period,token,_unit_correction=True)
            token=preview_change(raw,fund.pk,payment,"edit",change,_unit_correction=True)["token"]
            confirm_change(raw,fund.pk,payment,"edit",change,token,_unit_correction=True)
            with self.assertRaises(ValidationError):
                preview_unit_resettle(raw,fund.pk,settlement)
            token=preview_period(raw,fund.pk,"lock",period,_unit_correction=True)["token"]
            confirm_period(raw,fund.pk,"lock",period,token,_unit_correction=True)
            confirm_unit_resettle(raw,fund.pk,settlement,preview_unit_resettle(raw,fund.pk,settlement)["token"])
            with tenant_transaction(tid):
                self.assertFalse(OrganizationUnit.objects.get(pk=unit.pk).active)
                self.assertTrue(financial_closure_ready(Fund.objects.get(pk=fund.pk)))
                self.assertEqual(FinEntry.objects.get(pk=payment).method,"bank")
                self.assertEqual(AuditEvent.objects.filter(action="org.disable").count(),1)
            with self.assertRaises(PermissionDenied):
                preview_period(raw,fund.pk,"reopen",period,_unit_correction=True)
            self.assertEqual(settlement_report(raw,fund.pk)["settlement"]["status"],"settled")
            # TC-FIN-09f: a closed fund remains readable only while its exact history grant is valid.
            self.assertEqual(fund_report(raw,fund.pk,day,day)["totals"]["closing"],0)
            with tenant_transaction(tid):
                AccessGrant.objects.filter(pk=history_grant.pk).update(revoked_at=timezone.now())
            with self.assertRaises(PermissionDenied):
                settlement_report(raw,fund.pk)
            with self.assertRaises(PermissionDenied):
                fund_report(raw,fund.pk,day,day)

    def test_mvp_two_tenant_business_journey(self):
        from datetime import timedelta
        from io import BytesIO
        from zipfile import ZipFile
        from unittest.mock import patch
        from django.test import Client
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .organization import create_unit, profile
        from .departments import create_department, overview, confirm_initial, save_age_cycle
        from .people import preview_intake, confirm_intake
        from .age_cycles import run_tenant_age_day
        from .unit_offices import preview as office_preview, confirm as office_confirm
        from .statistics import population_summary, bn_overview, cp_overview, leadership_summary, age_cycle_statistics
        from .models import Person, BnMembership, CpMembership, UnitOfficeAssignment
        from finance.services import preview as setup_preview, confirm as setup_confirm
        from finance.ledger import preview_entry, confirm_entry
        from finance.reports import fund_report

        today=timezone.localdate()
        cutoff=today+timedelta(days=1)
        if (cutoff.month,cutoff.day)==(2,29):
            cutoff+=timedelta(days=1)
        effective=cutoff+timedelta(days=1)
        owners={label:self.pending("mvp-journey-"+label.lower()) for label in ("A","B")}
        with self.runtime():
            def setup(label,opening,amount):
                owner=owners[label]
                tid=activate_registration(begin_registration(owner.pk,"Journey "+label,"Fixture").request_id,owner.pk).tenant_id
                owner.refresh_from_db()
                now=timezone.now()
                raw,digest=new_token()
                TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
                AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                    created_at=now,last_seen=now,second_factor_at=now)
                client=Client()
                client.cookies["echurch_auth"]=raw
                self.assertEqual(client.get("/reports/",secure=True).status_code,403)
                with tenant_transaction(tid):
                    member=TenantAccount.objects.get(account=owner)
                    group=PermissionGroup.objects.create(tenant_id=tid,name="Journey church rights",scope_types=["church"])
                    for action,field in (("org.view",""),("org.create",""),("org.update",""),("age.configure",""),
                        ("person.create",""),("person.view","identity"),("person.view","state"),("person.search","identity"),
                        ("cp.allocate",""),("leadership.assign",""),("report.view",""),("report.export",""),
                        ("report.export","identity"),("report.export","state"),("audit.view","history")):
                        GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
                    grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,starts_at=now)
                    fund=Fund.objects.get(kind="self_support").pk
                    finance=PermissionGroup.objects.create(tenant_id=tid,name="Journey fund rights",scope_types=["fund"])
                    for action in ("finance.view","finance.opening_adjust","finance.category","finance.create","finance.monitor"):
                        GroupPermission.objects.create(tenant_id=tid,group=finance,action_code=action,field_group="")
                    AccessGrant.objects.create(tenant_id=tid,member=member,group=finance,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund_id=fund)
                profile(raw,{"name":"Journey "+label,"address":"Updated fixture"})
                cp=create_unit(raw,"cp",{"name":"Journey CP "+label})
                young=create_department(raw,{"name":"Journey young "+label,"mode":"age","min_age":0,"max_age":11})
                adult=create_department(raw,{"name":"Journey older "+label,"mode":"age","min_age":12})
                confirm_initial(raw,overview(raw)["snapshot"])
                data={"full_name":"Journey member "+label,"gender":"female","address":"Fixture",
                    "birth_date":cutoff.replace(year=cutoff.year-12).isoformat(),"state":"active",
                    "effective_on":today.isoformat(),"branch":str(cp)}
                pid=confirm_intake(raw,data,preview_intake(raw,data)["token"])
                with tenant_transaction(tid):
                    self.assertEqual(CpMembership.objects.get(person_id=pid,valid_to__isnull=True).branch_id,cp)
                    self.assertEqual(BnMembership.objects.get(person_id=pid,valid_to__isnull=True).department_id,young)
                role={"person_id":pid,"kind":"head","name":"","effective_on":today}
                office_confirm(raw,cp,"assign",None,role,office_preview(raw,cp,"assign",None,role)["token"])
                settings={"start_date":today.isoformat(),"opening_amount":str(opening),"opening_note":"Fixture"}
                setup_confirm(raw,fund,"opening",settings,setup_preview(raw,fund,"opening",settings)["token"])
                category={"kind":"income","name":"Journey income "+label,"position":"1"}
                cid=setup_confirm(raw,fund,"category_create",category,setup_preview(raw,fund,"category_create",category)["token"])
                receipt={"request_id":str(uuid.uuid4()),"event_date":today.isoformat(),"kind":"income",
                    "category_id":cid,"amount":amount,"method":"cash","content":"Fixture"}
                confirm_entry(raw,fund,receipt,preview_entry(raw,fund,receipt)["token"])
                self.assertEqual(fund_report(raw,fund,today,today)["totals"]["closing"],opening+amount)
                return tid,raw,client,pid,cp,young,adult,fund,grant
            a=setup("A",100,25)
            b=setup("B",500,75)
            tid,raw,client,pid,cp,young,adult,fund,grant=a
            other,other_raw,other_client,other_pid,other_cp,other_young,other_adult,other_fund,_=b
            cycle=save_age_cycle(raw,{"notice_date":today.isoformat(),"cutoff_date":cutoff.isoformat(),"recurring":False})
            self.assertEqual(run_tenant_age_day(tid)["status"],"preview")
            with patch("django.utils.timezone.localdate",return_value=cutoff):
                with tenant_transaction(tid):
                    self.assertEqual(BnMembership.objects.get(person_id=pid,valid_to__isnull=True).department_id,young)
            with patch("django.utils.timezone.localdate",return_value=effective):
                self.assertEqual(run_tenant_age_day(tid)["status"],"completed")
                self.assertEqual(run_tenant_age_day(other),{"status":"idle"})
                self.assertEqual(age_cycle_statistics(raw,cycle)["actual"]["primary_moves"],1)
                with tenant_transaction(tid):
                    self.assertEqual(BnMembership.objects.get(person_id=pid,valid_to__isnull=True).department_id,adult)
                    self.assertEqual(CpMembership.objects.get(person_id=pid,valid_to__isnull=True).branch_id,cp)
                    self.assertEqual(UnitOfficeAssignment.objects.get(unit_id=cp,valid_to__isnull=True).person_id,pid)
                    self.assertEqual(Person.objects.count(),1)
                with tenant_transaction(other):
                    self.assertEqual(BnMembership.objects.get(person_id=other_pid,valid_to__isnull=True).department_id,other_young)
                self.assertEqual(population_summary(raw)["total"],1)
                self.assertEqual(population_summary(other_raw)["total"],1)
                self.assertEqual({row["id"]:row["members"] for row in bn_overview(raw)["departments"]},{young:0,adult:1})
                self.assertEqual(next(row["active_count"] for row in cp_overview(raw)["branches"] if row["id"]==cp),1)
                self.assertEqual(next(row["assignments"] for row in leadership_summary(raw,unit_id=cp)["units"] if row["id"]==cp),1)
                self.assertEqual(fund_report(raw,fund,today,effective)["totals"]["closing"],125)
                self.assertEqual(fund_report(other_raw,other_fund,today,effective)["totals"]["closing"],575)
                for own,foreign,own_label,foreign_label in ((client,other_pid,"A","B"),(other_client,pid,"B","A")):
                    self.assertContains(own.get("/people/",secure=True),"Journey member "+own_label)
                    self.assertNotContains(own.get("/people/",secure=True),"Journey member "+foreign_label)
                    self.assertEqual(own.get(f"/people/{foreign}/",secure=True).status_code,403)
                    self.assertEqual(own.get("/reports/",secure=True).status_code,200)
                    exported=own.post("/people/export/",{},secure=True)
                    self.assertEqual(exported.status_code,200)
                    with ZipFile(BytesIO(exported.content)) as archive:
                        sheet=archive.read("xl/worksheets/sheet1.xml").decode()
                        self.assertIn("Journey member "+own_label,sheet)
                        self.assertNotIn("Journey member "+foreign_label,sheet)
                with self.assertRaises(PermissionDenied):
                    fund_report(raw,other_fund,today,effective)
                self.assertEqual(client.get("/reports/",{"scope":other_cp},secure=True).status_code,403)
                self.assertEqual(other_client.get("/reports/",{"scope":cp},secure=True).status_code,403)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
            self.assertEqual(client.post("/people/export/",{},secure=True).status_code,403)
            self.assertEqual(other_client.post("/people/export/",{},secure=True).status_code,200)

    def test_finance_period_reports_and_scoped_overview(self):
        from datetime import date
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from finance.models import FinCategory, FinEntry, FundAdjustment, FundTransfer, FundPeriod
        from finance.reports import fund_report, finance_overview, entry_report, fund_alerts, movement_report, settlement_report
        from unittest.mock import patch
        from finance.privacy import entry_detail
        from .models import OrganizationUnit, AuditEvent

        owner=self.pending("report-owner")
        outsider=self.pending("report-other")
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Report church fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(outsider.pk,"Other report fixture","Fixture").request_id,outsider.pk).tenant_id
            owner.refresh_from_db()
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            first=date(2026,1,10)
            start=date(2026,1,1)
            feb=date(2026,2,1)
            end=date(2026,3,31)
            with tenant_transaction(other):
                foreign=Fund.objects.get(kind="self_support").pk
            with tenant_transaction(tid):
                member=TenantAccount.objects.get(account=owner)
                main=Fund.objects.get(kind="self_support")
                build=Fund.objects.get(kind="construction")
                for fund,amount in ((main,100),(build,50)):
                    fund.start_date=first
                    fund.opening_amount=amount
                    fund.save(update_fields=["start_date","opening_amount"])
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="Report unit fixture")
                unit_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=unit,name="Unit report fixture",
                    start_date=first,opening_amount=30)
                season=Fund.objects.create(tenant_id=tid,kind="season",name="Closed report fixture",
                    start_date=first,state="closed",close_date=date(2026,1,20))
                def entry(fund,kind,day,amount,status="effective"):
                    cat=FinCategory.objects.create(tenant_id=tid,fund=fund,kind=kind,name=kind)
                    return FinEntry.objects.create(tenant_id=tid,fund=fund,category=cat,kind=kind,
                        code=str(uuid.uuid4()),event_date=day,amount=amount,status=status,
                        method="cash",content="Private donor fixture",creator=owner)
                row=entry(main,"income",first,40)
                entry(main,"expense",feb,20)
                entry(main,"income",feb,999,"cancelled")
                unit_entry=entry(unit_fund,"income",feb,5)
                entry(season,"income",first,15)
                FundAdjustment.objects.create(tenant_id=tid,fund=main,event_date=feb,amount=-5,
                    reason="Fixture",actor=owner,request_id=uuid.uuid4(),request_digest="x"*64)
                for source,target,amount in ((build,main,10),(season,build,15)):
                    FundTransfer.objects.create(tenant_id=tid,source=source,target=target,event_date=first,
                        amount=amount,reason="Fixture",actor=owner,request_id=uuid.uuid4(),request_digest="x"*64)
                group=PermissionGroup.objects.create(tenant_id=tid,name="Report monitor fixture",scope_types=["fund"])
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.monitor",field_group="")
                def grant(fund):
                    return AccessGrant.objects.create(tenant_id=tid,member=member,group=group,issuer=owner,
                        starts_at=now,scope_type="fund",scope_fund=fund)
                first_grant=grant(main)
                grant(unit_fund)
            report=fund_report(raw,main.pk,start,end)
            self.assertEqual(report["totals"],{"carry_forward":None,"opening_in_period":100,
                "income":40,"expense":20,"net_income":20,"adjustment":-5,
                "transfer_in":10,"transfer_out":0,"closing":125})
            self.assertNotIn("Private donor fixture",str(report))
            self.assertEqual(sum(c["amount"] for c in report["categories"]),60)
            self.assertTrue(all("closing" not in c and "balance" not in c for c in report["categories"]))
            with tenant_transaction(tid):
                self.assertNotEqual(FinEntry.objects.get(pk=row.pk).created_at.date(),row.event_date)
            self.assertEqual(fund_report(raw,main.pk,first,first)["totals"]["income"],40)
            with self.assertRaises(PermissionDenied):
                from finance.ledger import preview_entry
                preview_entry(raw,main.pk,{"request_id":str(uuid.uuid4()),"event_date":first.isoformat(),
                    "kind":"income","category_id":row.category_id,"amount":1,"method":"cash","content":"Monitor denied fixture"})
            self.assertIsNone(fund_report(raw,main.pk,start,date(2026,1,9))["totals"])
            feb_report=fund_report(raw,main.pk,feb,end)
            self.assertEqual(feb_report["totals"]["carry_forward"],150)
            self.assertEqual(feb_report["totals"]["opening_in_period"],0)
            self.assertEqual(feb_report["totals"]["closing"],125)
            # Count the ledger queries in isolation, under the same tenant
            # transaction. Four date guards, four source aggregates, category
            # projection and period lock query, regardless of carry-forward.
            from django.test.utils import CaptureQueriesContext
            from finance.reports import _fund_report
            with tenant_transaction(tid):
                current_fund=Fund.objects.get(pk=main.pk)
                for period_start, expected in ((start,report),(feb,feb_report)):
                    with CaptureQueriesContext(connection) as captured:
                        measured=_fund_report(current_fund,period_start,end)
                    self.assertEqual(measured,expected)
                    self.assertLessEqual(len(captured),10)
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            # TC-STAT-07a: use a mid-month date to distinguish today from month-end.
            midmonth=date(2026,2,15)
            with patch("finance.reports.timezone.localdate",return_value=midmonth):
                self.assertEqual(finance_overview(raw),finance_overview(raw,feb,midmonth))
            with patch("finance.reports.timezone.localdate",return_value=end):
                params={"group":"Tài chính","day":end.isoformat()}
                for period,expected_start in (("month","2026-03-01"),("quarter","2026-01-01"),("year","2026-01-01")):
                    response=client.get("/reports/",dict(params,finance_period=period),secure=True)
                    self.assertContains(response,"Kỳ "+expected_start+" đến 2026-03-31")
                    self.assertContains(response,"Trạng thái kỳ")
                    self.assertNotContains(response,"Closed report fixture")
                custom=client.get("/reports/",dict(params,finance_period="range",finance_start=feb.isoformat(),finance_end=end.isoformat()),secure=True)
                self.assertContains(custom,"Kỳ 2026-02-01 đến 2026-03-31")
                self.assertEqual(client.get("/reports/",dict(params,finance_period="range",finance_start=end.isoformat(),finance_end=feb.isoformat()),secure=True).status_code,400)
                self.assertEqual(client.get("/reports/",dict(params,finance_period="range",finance_start=feb.isoformat()),secure=True).status_code,400)
                self.assertEqual(client.get("/reports/",dict(params,group="Tín Hữu",finance_period="quarter"),secure=True).status_code,400)
                self.assertEqual(client.post("/reports/export/",dict(params,finance_period="quarter"),secure=True).status_code,403)

            with self.assertRaises(ValidationError):
                fund_report(raw,main.pk,end,start)
            with self.assertRaises(PermissionDenied):
                fund_report(raw,foreign,start,end)
            with self.assertRaises(PermissionDenied):
                fund_report(raw,build.pk,start,end)
            with self.assertRaises(PermissionDenied):
                entry_detail(raw,main.pk,row.pk)
            # Totals-only consumers must keep the exact ledger/period
            # projection while omitting only the unused category query.
            with tenant_transaction(tid):
                fixture_fund=Fund.objects.get(pk=main.pk)
                with CaptureQueriesContext(connection) as complete_queries:
                    complete=_fund_report(fixture_fund,start,end)
                with CaptureQueriesContext(connection) as totals_queries:
                    totals_only=_fund_report(fixture_fund,start,end,include_categories=False)
                self.assertTrue(complete["categories"])
                self.assertEqual(totals_only,dict(complete,categories=[]))
                self.assertEqual(len(complete_queries),len(totals_queries)+1)
            quarter=fund_report(raw,main.pk,period="quarter",year=2026,number=1,compare_months=True)
            self.assertEqual(quarter["totals"],report["totals"])
            self.assertEqual([m["totals"]["closing"] for m in quarter["monthly"]],[150,125,125])
            self.assertEqual(quarter["monthly"][0]["totals"]["opening_in_period"],100)
            self.assertEqual(quarter["monthly"][1]["totals"]["opening_in_period"],0)
            self.assertEqual(fund_report(raw,main.pk,period="month",year=2026,number=2)["end"],"2026-02-28")
            self.assertEqual(fund_report(raw,main.pk,period="year",year=2026)["end"],"2026-12-31")
            with self.assertRaises(ValidationError):
                fund_report(raw,main.pk,period="quarter",year=2026,number=5)
            with self.assertRaises(ValidationError):
                fund_report(raw,main.pk,start,end,period="month",year=2026,number=1)
            with self.assertRaises(PermissionDenied):
                entry_report(raw,main.pk,start,end)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="")
            filtered=entry_report(raw,main.pk,start,end,category_id=row.category_id,kind="income",method="cash")
            self.assertEqual(filtered["filtered_totals"],{"income":40,"expense":0,"net_income":40})
            self.assertEqual(filtered["count"],1)
            self.assertEqual(filtered["rows"][0]["id"],row.pk)
            self.assertNotIn("closing",filtered)
            self.assertNotIn("carry_forward",filtered)
            self.assertNotIn("content",filtered["rows"][0])
            self.assertNotIn("Private donor fixture",str(filtered))
            with self.assertRaises(PermissionDenied):
                entry_report(raw,main.pk,start,end,keyword="Private")
            with self.assertRaises(PermissionDenied):
                entry_report(raw,main.pk,start,end,category_id=unit_entry.category_id)
            with tenant_transaction(tid):
                donor=GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="donor")
            matched=entry_report(raw,main.pk,start,end,keyword="Private")
            self.assertEqual(matched["count"],2)
            self.assertEqual(matched["rows"][0]["content"],"Private donor fixture")
            with tenant_transaction(tid):
                donor.delete()
            with self.assertRaises(PermissionDenied):
                entry_report(raw,main.pk,start,end,keyword="Private")
            transfer=movement_report(raw,main.pk,start,end,movement="transfer")
            self.assertEqual(transfer["totals"],{"transfer_in":10,"transfer_out":0})
            self.assertEqual(transfer["rows"][0]["direction"],"in")
            self.assertNotIn("counterpart",transfer["rows"][0])
            self.assertNotIn("reason",transfer["rows"][0])
            adjustment=movement_report(raw,main.pk,start,end,movement="adjustment")
            self.assertEqual(adjustment["totals"],{"adjustment":-5})
            self.assertEqual(adjustment["rows"][0]["amount"],-5)
            with self.assertRaises(PermissionDenied):
                fund_alerts(raw,foreign)
            with self.assertRaises(PermissionDenied):
                movement_report(raw,build.pk,start,end,movement="transfer")
            from finance.exports import export_finance, export_overview, export_special_report
            from io import BytesIO
            from zipfile import ZipFile
            from xml.etree import ElementTree as ET
            with self.assertRaises(PermissionDenied):
                export_finance(raw,main.pk,start,end)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="report.export",field_group="")
            sheet_ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            def workbook_xml(data):
                with ZipFile(BytesIO(data)) as archive:
                    return [archive.read("xl/worksheets/sheet1.xml"),archive.read("xl/worksheets/sheet2.xml")]
            summary=workbook_xml(export_finance(raw,main.pk,start,end))
            self.assertIn("125",summary[0].decode())
            self.assertNotIn("Private donor fixture",str(summary))
            self.assertFalse(ET.fromstring(summary[0]).findall(".//s:f",sheet_ns))
            printable=export_finance(raw,main.pk,start,end,format="print").decode()
            self.assertIn("125",printable)
            self.assertIn("Tồn cuối kỳ",printable)
            self.assertNotIn("Private donor fixture",printable)
            # TC-FIN-10f: parse actual PDF bytes; match the same authorized fund, dates and totals.
            from pypdf import PdfReader
            from finance.exports import LABELS
            def pdf_text(data):
                self.assertTrue(data.startswith(b"%PDF-"))
                reader=PdfReader(BytesIO(data))
                self.assertGreater(len(reader.pages),0)
                return " ".join(" ".join(page.extract_text() or "" for page in reader.pages).split())
            pdf=pdf_text(export_finance(raw,main.pk,start,end,format="pdf"))
            self.assertIn("Quỹ: "+main.name,pdf)
            self.assertIn("Từ ngày: "+start.isoformat(),pdf)
            self.assertIn("Đến ngày: "+end.isoformat(),pdf)
            sheet=ET.fromstring(summary[0])
            xlsx_rows=[["".join(cell.itertext()) for cell in item.findall("s:c",sheet_ns)]
                       for item in sheet.findall(".//s:row",sheet_ns)]
            for key,value in report["totals"].items():
                display=str(value) if value is not None else "—"
                label=LABELS[key]
                self.assertIn(["Tổng hợp",label,display],xlsx_rows)
                self.assertIn(f"<td>{label}</td><td>{display}</td>",printable)
                self.assertIn(f"Chỉ tiêu: {label} | Số tiền (VNĐ): {display}",pdf)
            self.assertNotIn("Private donor fixture",pdf)
            self.assertNotIn("Unit report fixture",pdf)
            for denied_fund in (foreign,build.pk):
                for fmt in ("xlsx","pdf","print"):
                    with self.assertRaises(PermissionDenied):
                        export_finance(raw,denied_fund,start,end,format=fmt)
            detail=workbook_xml(export_finance(raw,main.pk,start,end,detail=True,category_id=row.category_id))
            self.assertIn(row.code,detail[0].decode())
            self.assertNotIn("Private donor fixture",str(detail))
            pdf_detail=pdf_text(export_finance(raw,main.pk,start,end,format="pdf",detail=True,category_id=row.category_id))
            self.assertIn(row.code,pdf_detail)
            self.assertIn("Số tiền (VNĐ): 40",pdf_detail)
            self.assertNotIn("Private donor fixture",pdf_detail)
            with tenant_transaction(tid):
                donor=GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.detail",field_group="donor")
            with self.assertRaises(PermissionDenied):
                export_finance(raw,main.pk,start,end,detail=True,keyword="Private")
            with tenant_transaction(tid):
                export_donor=GroupPermission.objects.create(tenant_id=tid,group=group,action_code="report.export",field_group="donor")
            private=workbook_xml(export_finance(raw,main.pk,start,end,detail=True,keyword="Private"))
            self.assertIn("Private donor fixture",private[0].decode())
            with tenant_transaction(tid):
                self.assertTrue(AuditEvent.objects.filter(action="report.export",object_kind="finance_report").exists())
                self.assertNotIn("Private",str(list(AuditEvent.objects.filter(object_kind="finance_report").values_list("after",flat=True))))
                donor.delete()
                export_donor.delete()
            with self.assertRaises(PermissionDenied):
                export_finance(raw,main.pk,start,end,detail=True,keyword="Private")
            with self.assertRaises(PermissionDenied):
                export_finance(raw,foreign,start,end)
            partial_export=export_overview(raw,start,end,format="print").decode()
            self.assertIn("Hội Thánh — phạm vi một phần",partial_export)
            self.assertIn("Unit report fixture",partial_export)
            self.assertNotIn("Closed report fixture",partial_export)
            self.assertNotIn(build.name,partial_export)
            monthly_export=export_special_report(raw,main.pk,start,end,report_type="monthly",format="print").decode()
            self.assertIn("Không cộng tồn cuối các tháng",monthly_export)
            self.assertIn("2026-03-01",monthly_export)
            transfer_export=export_special_report(raw,main.pk,start,end,report_type="transfer",format="print").decode()
            self.assertNotIn(build.name,transfer_export)
            adjustment_export=export_special_report(raw,main.pk,start,end,report_type="adjustment")
            self.assertIn("-5",workbook_xml(adjustment_export)[0].decode())
            with self.assertRaises(PermissionDenied):
                export_special_report(raw,foreign,start,end,report_type="monthly")
            partial=finance_overview(raw,start,end)
            self.assertFalse(partial["church"]["complete"])
            self.assertEqual(partial["church"]["totals"]["transfer_in"],10)
            self.assertEqual(partial["church"]["totals"]["closing"],125)
            self.assertEqual([r["fund_id"] for r in partial["units"]],[unit_fund.pk])
            self.assertEqual(partial["units"][0]["totals"]["closing"],35)
            # TC-STAT-07j: exact authorized workbook rows and balances, not substring matches.
            sheet=ET.fromstring(workbook_xml(export_overview(raw,start,end))[0])
            rows=[["".join(cell.itertext()) for cell in row.findall("s:c",sheet_ns)]
                  for row in sheet.findall(".//s:row",sheet_ns)]
            self.assertEqual(rows[0][-1],"Tồn cuối kỳ (VNĐ)")
            self.assertEqual([(row[1],row[-1]) for row in rows[1:]],
                [("Hội Thánh — phạm vi một phần",str(partial["church"]["totals"]["closing"])),
                 (main.name,str(partial["church"]["funds"][0]["totals"]["closing"])),
                 (unit_fund.name,str(partial["units"][0]["totals"]["closing"]))])
            with tenant_transaction(tid):
                grant(build)
                grant(season)
            full=finance_overview(raw,start,end)
            self.assertTrue(full["church"]["complete"])
            self.assertEqual(full["church"]["totals"]["transfer_in"],0)
            self.assertEqual(full["church"]["totals"]["transfer_out"],0)
            self.assertEqual(full["church"]["totals"]["closing"],180)
            complete_export=export_overview(raw,start,end,format="print").decode()
            self.assertIn("Tổng Hội Thánh",complete_export)
            self.assertIn("Closed report fixture",complete_export)
            self.assertIn("180",complete_export)
            self.assertNotIn("phạm vi một phần",complete_export)
            sheet=ET.fromstring(workbook_xml(export_overview(raw,start,end))[0])
            rows=[["".join(cell.itertext()) for cell in row.findall("s:c",sheet_ns)]
                  for row in sheet.findall(".//s:row",sheet_ns)]
            expected=[("Tổng Hội Thánh",str(full["church"]["totals"]["closing"]))]
            expected += [(item["fund_name"],str(item["totals"]["closing"]))
                         for item in full["church"]["funds"]+full["units"]]
            self.assertEqual([(row[1],row[-1]) for row in rows[1:]],expected)
            settled_export=export_special_report(raw,season.pk,report_type="settlement",format="print").decode()
            self.assertIn("Chưa đủ bằng chứng quyết toán",settled_export)
            with self.assertRaises(ValidationError):
                export_special_report(raw,season.pk,start,end,report_type="settlement")
            visible=movement_report(raw,main.pk,start,end,movement="transfer")
            self.assertEqual(visible["rows"][0]["counterpart"]["fund_id"],build.pk)
            self.assertEqual(settlement_report(raw,season.pk)["settlement"]["status"],"unverified")
            with self.assertRaises(ValidationError):
                settlement_report(raw,main.pk)
            self.assertEqual(fund_report(raw,season.pk,start,end)["totals"]["income"],15)
            program=fund_report(raw,season.pk,period="program")
            self.assertEqual((program["start"],program["end"]),("2026-01-10","2026-01-20"))
            self.assertEqual(program["totals"]["closing"],0)
            after_close=fund_report(raw,season.pk,date(2026,1,21),date(2026,1,31))
            self.assertEqual(after_close["period"]["status"],"not_applicable")
            self.assertEqual(after_close["totals"]["closing"],0)
            with tenant_transaction(tid):
                self.assertFalse(FundPeriod.objects.exists())
                deficit=Fund.objects.create(tenant_id=tid,kind="season",name="Deficit alert fixture",
                    start_date=first,expected_end=date(2026,2,1))
                entry(deficit,"expense",feb,10)
                grant(deficit)
                FinEntry.objects.create(tenant_id=tid,fund=unit_fund,category_id=unit_entry.category_id,
                    kind="income",code=str(uuid.uuid4()),event_date=feb,amount=5,
                    method="cash",content="Private duplicate fixture",creator=owner)
                FundPeriod.objects.create(tenant_id=tid,fund=unit_fund,month=feb,locked=False,version=2)
                counts=(FinEntry.objects.count(),FundTransfer.objects.count(),FundPeriod.objects.count(),
                    list(Fund.objects.order_by("pk").values_list("pk","state","close_date")))
            with patch("finance.reports.timezone.localdate",return_value=end):
                negative=fund_alerts(raw,deficit.pk)
                self.assertEqual({w["code"] for w in negative["warnings"]},
                    {"season_deficit","season_overdue","previous_month_unlocked"})
                self.assertEqual(next(w["balance"] for w in negative["warnings"] if w["code"]=="season_deficit"),-10)
                # Normal alerts need no balance/category aggregation. The
                # management-date validation remains mandatory.
                from finance.reports import _fund_report, _validate_management_dates
                with patch("finance.reports._fund_report", wraps=_fund_report) as summaries, patch(
                        "finance.reports._validate_management_dates", wraps=_validate_management_dates) as guards:
                    ordinary=fund_alerts(raw,unit_fund.pk)
                    fixed=fund_alerts(raw,main.pk)
                    summaries.assert_not_called()
                    self.assertEqual(guards.call_count,2)
                self.assertEqual({w["code"] for w in ordinary["warnings"]},
                    {"previous_month_unlocked","possible_duplicates","period_reopened"})
                self.assertEqual({w["code"] for w in fixed["warnings"]},{"previous_month_unlocked"})
                with patch("finance.reports._fund_report", wraps=_fund_report) as summaries:
                    closure=fund_alerts(raw,unit_fund.pk,closure_check=True)
                    summaries.assert_called_once()
                self.assertEqual(next(w["balance"] for w in closure["warnings"] if w["code"]=="unit_closure_balance"),40)
                self.assertNotIn("Private duplicate fixture",str(closure))
                with self.assertRaises(ValidationError):
                    fund_alerts(raw,main.pk,closure_check=True)
            with tenant_transaction(tid):
                self.assertEqual((FinEntry.objects.count(),FundTransfer.objects.count(),FundPeriod.objects.count(),
                    list(Fund.objects.order_by("pk").values_list("pk","state","close_date"))),counts)
                first_grant.revoked_at=timezone.now()
                first_grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                fund_report(raw,main.pk,start,end)
            for fmt in ("xlsx","pdf","print"):
                with self.assertRaises(PermissionDenied):
                    export_finance(raw,main.pk,start,end,format=fmt)
            with tenant_transaction(tid):
                from .models import Subgroup
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="Report department fixture")
                bn_fund=Fund.objects.create(tenant_id=tid,kind="unit",unit=bn,name=bn.name,start_date=first,opening_amount=70)
                for label in ("Child one","Child two"):
                    Subgroup.objects.create(tenant_id=tid,department=bn,mode="manual",name=label)
                grant(bn_fund)
                AccessGrant.objects.filter(scope_fund=deficit).update(revoked_at=timezone.now())
            overview=finance_overview(raw,start,end)
            bn_rows=[r for r in overview["units"] if r["fund_id"]==bn_fund.pk]
            self.assertEqual(len(bn_rows),1)
            self.assertEqual(bn_rows[0]["totals"]["closing"],70)
            self.assertIsInstance(overview["units"],list)
            self.assertEqual({r["fund_id"] for r in overview["units"]},{unit_fund.pk,bn_fund.pk})
            self.assertEqual({r["fund_id"]:r["totals"]["closing"] for r in overview["units"]},
                {unit_fund.pk:40,bn_fund.pk:70})
            self.assertNotIn("unit_totals",overview)
            with tenant_transaction(tid):
                self.assertEqual(Fund.objects.filter(unit_id=bn.pk).count(),1)
                self.assertEqual(Subgroup.objects.filter(department=bn).count(),2)
            # TC-CP-02d/USR-06b: retain only the CP fund grant, with create permission.
            with tenant_transaction(tid):
                AccessGrant.objects.filter(member=member,group=group).exclude(scope_fund=unit_fund).update(revoked_at=timezone.now())
                GroupPermission.objects.create(tenant_id=tid,group=group,action_code="finance.create",field_group="")
                church_before=list(FinEntry.objects.exclude(fund=unit_fund).order_by("pk").values())
            self.assertEqual(fund_report(raw,unit_fund.pk,start,end)["totals"]["closing"],40)
            for denied in (main.pk,build.pk,bn_fund.pk,foreign):
                with self.assertRaises(PermissionDenied):
                    fund_report(raw,denied,start,end)
                with self.assertRaises(PermissionDenied):
                    preview_entry(raw,denied,{"request_id":str(uuid.uuid4()),"event_date":feb.isoformat(),
                        "kind":"income","category_id":row.category_id,"amount":1,"method":"cash","content":"Denied fixture"})
            with tenant_transaction(tid):
                self.assertEqual(list(FinEntry.objects.exclude(fund=unit_fund).order_by("pk").values()),church_before)
            with patch("finance.reports.timezone.localdate",return_value=end):
                for denied_fund in (deficit.pk,foreign):
                    with self.assertRaises(PermissionDenied):
                        fund_alerts(raw,denied_fund)

    def test_population_as_of_intervals_and_scope(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.core.exceptions import ValidationError
        from .models import (Person, PersonCapacity, PersonVersion, MemberState,
            CpMembership, OrganizationUnit, BaseAttendance)
        from .statistics import population_summary

        owner, other_owner=[self.pending("stats-fixture-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Stats fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Other stats fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            today=timezone.localdate()
            first=today-timedelta(days=4)
            moved=today-timedelta(days=2)
            baptized=first+timedelta(days=1)
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=OrganizationUnit.objects.create(tenant_id=other,kind="cp",name="Foreign fixture")
            with tenant_transaction(tid):
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP one")
                cp2=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP two")
                hn=OrganizationUnit.objects.create(tenant_id=tid,kind="hn",name="HN fixture")
                dn=OrganizationUnit.objects.create(tenant_id=tid,kind="dn",name="DN fixture")
                def make(code,capacity,state,evidence=True):
                    person=Person.objects.create(tenant_id=tid,member_code=code if capacity=="official" else None,
                        full_name=code,normalized_name=code.lower(),gender="female",address="Fixture")
                    common={"tenant_id":tid,"person":person,"actor":owner,"valid_from":first}
                    PersonCapacity.objects.create(**common,kind=capacity)
                    if state:
                        MemberState.objects.create(**common,state=state,reason="Fixture" if state=="inactive" else "")
                    if evidence:
                        PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,
                            action="intake",effective_on=first,sequence=1)
                    return person
                mover=make("MOVER","official","active")
                make("OUTSIDE","official","inactive")
                make("UNKNOWN","official","active",False)
                make("DECEASED","official","deceased")
                make("EXTERNAL","external",None)
                make("MISSING-STATE","official",None)
                CpMembership.objects.create(tenant_id=tid,person=mover,branch=cp,actor=owner,
                    valid_from=first,valid_to=moved,to_sequence=1)
                CpMembership.objects.create(tenant_id=tid,person=mover,branch=cp2,actor=owner,valid_from=moved)
                for base in (hn,dn):
                    BaseAttendance.objects.create(tenant_id=tid,person=mover,unit=base,actor=owner,valid_from=first)
                member=TenantAccount.objects.get(account=owner)
                church=PermissionGroup.objects.create(tenant_id=tid,name="Statistics aggregate",scope_types=["church"])
                for action in ("report.view","org.view"):
                    GroupPermission.objects.create(tenant_id=tid,group=church,action_code=action,field_group="")
                scoped=PermissionGroup.objects.create(tenant_id=tid,name="Statistics CP",scope_types=["unit"])
                for action,field in (("report.view",""),("org.view",""),("audit.view","history")):
                    GroupPermission.objects.create(tenant_id=tid,group=scoped,action_code=action,field_group=field)
            with self.assertRaises(PermissionDenied):
                population_summary(raw,first)
            with tenant_transaction(tid):
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=church,issuer=owner,starts_at=now)
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            detail_url="/reports/population/"
            self.assertEqual(client.get(detail_url,secure=True).status_code,403)
            self.assertNotContains(client.get("/reports/",{"group":"Tín Hữu"},secure=True),detail_url)
            with tenant_transaction(tid):
                for action,field in (("report.detail",""),("report.detail","identity"),("report.detail","state"),("person.view","state")):
                    GroupPermission.objects.create(tenant_id=tid,group=church,action_code=action,field_group=field)
            self.assertEqual(client.get(detail_url,secure=True).status_code,403)
            from datetime import date
            from .statistics import demographic_summary
            from .models import NewBelieverPeriod
            hidden=demographic_summary(raw,first)
            self.assertIsNone(hidden["gender"])
            self.assertIsNone(hidden["ages"])
            self.assertIsNone(hidden["new_believers"])
            with self.assertRaises(PermissionDenied):
                demographic_summary(raw,first,prayer_start=first,prayer_end=first)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=church,action_code="person.view",field_group="identity")
                GroupPermission.objects.create(tenant_id=tid,group=church,action_code="person.view",field_group="spiritual")
                born=date(first.year-20,first.month,first.day)
                Person.objects.filter(pk=mover.pk).update(birth_date=date(first.year-19,first.month,first.day),
                    belief_date=first,baptism_date=baptized)
                PersonVersion.objects.create(tenant_id=tid,person=mover,actor=owner,
                    action="person.identity",effective_on=first,sequence=2,
                    after={"gender":"female","birth_date":born.isoformat()})
                PersonVersion.objects.create(tenant_id=tid,person=mover,actor=owner,
                    action="person.spiritual",effective_on=first,sequence=3,
                    after={"belief_date":first.isoformat(),"new_believer":True})
                PersonVersion.objects.create(tenant_id=tid,person=mover,actor=owner,
                    action="person.spiritual",effective_on=baptized,sequence=1,
                    after={"belief_date":first.isoformat(),"baptism_date":baptized.isoformat(),"new_believer":True})
                PersonVersion.objects.create(tenant_id=tid,person=mover,actor=owner,
                    action="person.spiritual",effective_on=moved,sequence=1,
                    after={"belief_date":first.isoformat(),"new_believer":False})
                NewBelieverPeriod.objects.create(tenant_id=tid,person=mover,actor=owner,
                    valid_from=first,valid_to=moved,to_sequence=1)
            current_detail=client.get(detail_url,{"state":"active"},secure=True)
            self.assertContains(current_detail,"MOVER")
            self.assertNotContains(current_detail,"EXTERNAL")
            self.assertNotContains(current_detail,"DECEASED")
            self.assertEqual(current_detail.context["detail"]["page"].paginator.count,2)
            self.assertContains(client.get("/reports/",{"group":"Tín Hữu"},secure=True),detail_url)
            self.assertEqual(client.get(detail_url,{"day":first.isoformat()},secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=church,action_code="audit.view",field_group="history")
            past_detail=client.get(detail_url,{"day":first.isoformat(),"scope":cp.pk},secure=True)
            self.assertContains(past_detail,"Không đủ dữ liệu")
            self.assertNotContains(past_detail,"MOVER")
            self.assertEqual(past_detail.context["detail"]["page"].paginator.count,1)
            self.assertEqual(client.get(detail_url,{"scope":foreign.pk},secure=True).status_code,403)
            old=demographic_summary(raw,first,prayer_start=first,prayer_end=first)
            self.assertEqual(old["gender"],{"male":0,"female":1,"missing":0,"unknown_history":1})
            self.assertEqual(old["ages"]["distribution"],{20:1})
            self.assertEqual(old["age_gender"]["18–29"]["Nữ"],1)
            self.assertEqual(sum(sum(row.values()) for row in old["age_gender"].values()),1)
            self.assertEqual(old["ages"]["unknown_history"],1)
            self.assertEqual(old["new_believers"]["count"],1)
            self.assertEqual(old["prayer"]["count"],1)
            # Baptism and recording date are independent of the classification interval and prayer date.
            at_baptism=demographic_summary(raw,baptized,prayer_start=baptized,prayer_end=baptized)
            self.assertEqual(at_baptism["new_believers"]["count"],1)
            self.assertEqual(at_baptism["prayer"]["count"],0)
            self.assertEqual(demographic_summary(raw,baptized,prayer_start=first,prayer_end=first)["prayer"]["count"],1)
            recorded_today=demographic_summary(raw,today,prayer_start=today,prayer_end=today)
            self.assertEqual(recorded_today["prayer"]["count"],0)
            self.assertEqual(demographic_summary(raw,today,prayer_start=first,prayer_end=first)["prayer"]["count"],1)
            later=demographic_summary(raw,moved,prayer_start=first,prayer_end=moved)
            self.assertEqual(later["new_believers"]["count"],0)
            self.assertEqual(later["prayer"]["count"],1)
            current=demographic_summary(raw)
            self.assertEqual(current["ages"]["distribution"],{19:1})
            self.assertEqual(current["ages"]["missing"],1)
            self.assertEqual(current["gender"]["female"],2)
            from .statistics import cp_overview
            filtered=demographic_summary(raw,first,gender="female",age_min=20,age_max=20,
                new_believer="yes",prayer_start=first,prayer_end=first)
            self.assertEqual(filtered["selected_total"],1)
            self.assertEqual(filtered["ages"]["distribution"],{20:1})
            self.assertEqual(filtered["new_believers"]["count"],1)
            self.assertEqual(filtered["prayer"]["count"],1)
            self.assertGreater(filtered["filter_unknown"],0)
            self.assertEqual(demographic_summary(raw,moved,new_believer="no")["selected_total"],1)
            with self.assertRaises(ValidationError):
                demographic_summary(raw,first,age_min=30,age_max=20)
            historical=cp_overview(raw,first)
            self.assertEqual(historical["church_active"],2)
            self.assertEqual(historical["outside_active"],0)
            self.assertEqual(historical["difference"],1)
            self.assertFalse(historical["complete"])
            self.assertIn("population_mismatch",historical["warnings"])
            self.assertEqual(next(row["active_count"] for row in historical["branches"] if row["id"]==cp.pk),1)
            current_cp=cp_overview(raw)
            self.assertEqual(current_cp["church_active"],2)
            self.assertEqual(current_cp["outside_active"],1)
            self.assertTrue(current_cp["reconciled"])
            self.assertFalse(current_cp["complete"])
            self.assertEqual(sum(row["active_count"] for row in current_cp["branches"]),1)
            # TC-STAT-01a/02a,c: source records stay unchanged across repeated reports.
            with tenant_transaction(tid):
                source_models=(Person,PersonCapacity,MemberState,CpMembership,BaseAttendance,PersonVersion)
                source_before=[list(model.objects.order_by("pk").values()) for model in source_models]
                self.assertEqual(BaseAttendance.objects.filter(person=mover,valid_to__isnull=True).count(),2)
                self.assertEqual(PersonCapacity.objects.filter(person=mover,kind="official",valid_to__isnull=True).count(),1)
            totals=population_summary(raw,first)
            self.assertEqual(totals["total"],5)
            self.assertEqual(totals["states"],{"active":2,"inactive":1,"deceased":1})
            self.assertEqual(totals["missing_state"],1)
            self.assertEqual(sum(totals["states"].values())+totals["missing_state"],totals["total"])
            self.assertEqual(population_summary(raw,first),totals)
            self.assertEqual(population_summary(raw)["total"],5)
            with tenant_transaction(tid):
                self.assertEqual([list(model.objects.order_by("pk").values()) for model in source_models],source_before)
            self.assertFalse(totals["complete"])
            self.assertEqual(population_summary(raw,first,branch=cp.pk)["total"],1)
            self.assertEqual(population_summary(raw,moved,branch=cp.pk)["total"],0)
            self.assertEqual(population_summary(raw,moved,branch=cp2.pk)["total"],1)
            self.assertEqual(population_summary(raw,moved-timedelta(days=1),branch=cp.pk)["total"],1)
            self.assertEqual(population_summary(raw,moved-timedelta(days=1),branch=cp2.pk)["total"],0)
            outside=population_summary(raw,first,branch="outside")
            self.assertEqual(outside["total"],3)
            self.assertEqual(outside["unknown_outside"],1)
            self.assertFalse(outside["complete"])
            self.assertEqual(population_summary(raw,branch="outside")["total"],4)
            with self.assertRaises(PermissionDenied):
                population_summary(raw,first,branch=foreign.pk)
            with self.assertRaises(ValidationError):
                population_summary(raw,today+timedelta(days=1))
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                AccessGrant.objects.create(tenant_id=tid,member=member,group=scoped,issuer=owner,
                    starts_at=timezone.now(),scope_type="unit",scope_unit=cp)
            self.assertEqual(population_summary(raw,first,branch=cp.pk)["total"],1)
            self.assertEqual(client.get(detail_url,{"scope":cp.pk},secure=True).status_code,403)
            self.assertEqual(client.get(detail_url,secure=True).status_code,403)
            scoped_summary=demographic_summary(raw,first,branch=cp.pk)
            self.assertTrue(scoped_summary["partial_scope"])
            self.assertIsNone(scoped_summary["gender"])
            self.assertIsNone(scoped_summary["new_believers"])
            for filters in ({"gender":"female"},{"age_min":20},{"new_believer":"yes"}):
                with self.assertRaises(PermissionDenied):
                    demographic_summary(raw,first,branch=cp.pk,**filters)
            partial=cp_overview(raw,first)
            self.assertTrue(partial["partial_scope"])
            self.assertEqual([row["id"] for row in partial["branches"]],[cp.pk])
            for key in ("church_active","outside_active","difference","reconciled","complete"):
                self.assertIsNone(partial[key])
            for branch in ("church","outside",cp2.pk,foreign.pk):
                with self.assertRaises(PermissionDenied):
                    population_summary(raw,first,branch=branch)
            # The CP no longer has an active assignment after the transfer. Its historical row survives closure.
            from .models import AuditEvent
            with tenant_transaction(tid):
                OrganizationUnit.objects.filter(pk=cp.pk).update(active=False)
                AuditEvent.objects.create(tenant_id=tid,actor=owner,action="org.disable",
                    object_kind="organization_unit",object_id=str(cp.pk),result="success",
                    after={"effective_on":moved.isoformat()})
                AccessGrant.objects.create(tenant_id=tid,member=member,group=church,issuer=owner,starts_at=timezone.now())
            self.assertEqual(next(row["active_count"] for row in cp_overview(raw,first)["branches"] if row["id"]==cp.pk),1)
            self.assertNotIn(cp.pk,{row["id"] for row in cp_overview(raw,moved)["branches"]})
            self.assertNotIn(cp.pk,{row["id"] for row in cp_overview(raw)["branches"]})
            with self.assertRaises(PermissionDenied):
                population_summary(raw,branch=cp.pk)


    def test_bn_statistics_membership_subgroups_and_scope(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import (Person, PersonCapacity, MemberState, OrganizationUnit,
            BnMembership, Subgroup, SubgroupMembership, UnitOfficeRole, UnitOfficeAssignment)
        from .statistics import bn_overview
        from django.test import Client

        owner, other_owner = [self.pending("bn-stats-" + k) for k in ("owner", "other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "BN stats fixture", "Fixture").request_id, owner.pk).tenant_id
            other = activate_registration(begin_registration(other_owner.pk, "Other BN fixture", "Fixture").request_id, other_owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            day = timezone.localdate() - timedelta(days=3)
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(other):
                foreign = OrganizationUnit.objects.create(tenant_id=other, kind="bn",
                    department_mode="age", name="Foreign fixture")
            with tenant_transaction(tid):
                bn = OrganizationUnit.objects.create(tenant_id=tid, kind="bn",
                    department_mode="age", name="Age fixture")
                women = OrganizationUnit.objects.create(tenant_id=tid, kind="bn",
                    department_mode="manual", women_supplement=True, name="Women fixture")
                group = Subgroup.objects.create(tenant_id=tid, department=bn, name="Group fixture", mode="manual")
                empty = Subgroup.objects.create(tenant_id=tid, department=bn, name="Empty fixture", mode="manual")
                people = []
                for code in ("A", "B", "C", "D"):
                    person = Person.objects.create(tenant_id=tid, member_code="BN-"+code,
                        full_name="Fixture "+code, normalized_name="fixture "+code, gender="female", address="Fixture")
                    common = dict(tenant_id=tid, person=person, valid_from=day, actor=owner)
                    PersonCapacity.objects.create(**common, kind="official")
                    MemberState.objects.create(**common, state="inactive" if code=="D" else "active",
                        reason="Fixture" if code=="D" else "")
                    people.append(person)
                for person in (people[0], people[1], people[3]):
                    BnMembership.objects.create(tenant_id=tid, person=person, department=bn,
                        kind="primary", valid_from=day, actor=owner)
                BnMembership.objects.create(tenant_id=tid, person=people[0], department=women,
                    kind="supplement", valid_from=day, actor=owner)
                SubgroupMembership.objects.create(tenant_id=tid, person=people[0], department=bn,
                    subgroup=group, valid_from=day, actor=owner)
                # An official member of the church may serve a department without belonging to it.
                role=UnitOfficeRole.objects.create(tenant_id=tid,unit=bn,kind="head",name="Head fixture",
                    normalized_name="head fixture",actor=owner)
                UnitOfficeAssignment.objects.create(tenant_id=tid,unit=bn,role=role,person=people[2],
                    kind="head",valid_from=day,actor=owner)
                member = TenantAccount.objects.get(account=owner)
                all_group = PermissionGroup.objects.create(tenant_id=tid, name="BN report all", scope_types=["church"])
                unit_group = PermissionGroup.objects.create(tenant_id=tid, name="BN report scoped", scope_types=["unit"])
                for g in (all_group, unit_group):
                    for action in ("report.view", "org.view"):
                        GroupPermission.objects.create(tenant_id=tid, group=g, action_code=action, field_group="")
            client=Client()
            client.cookies['echurch_auth']=raw
            self.assertEqual(client.get('/reports/',secure=True).status_code,403)
            self.assertNotContains(client.get('/',secure=True),'Tổng quan và báo cáo')
            with self.assertRaises(PermissionDenied):
                bn_overview(raw)
            with tenant_transaction(tid):
                grant = AccessGrant.objects.create(tenant_id=tid, member=member, group=all_group,
                    issuer=owner, starts_at=now)
            report=client.get("/reports/",secure=True)
            self.assertContains(report,"Tổng quan và báo cáo")
            self.assertContains(report,"Ban Ngành và Ban con")
            self.assertContains(report,"Women fixture")
            self.assertNotContains(report,"Foreign fixture")
            self.assertNotContains(report,"Fixture A")
            self.assertNotContains(report,"Số người đã khai báo")
            self.assertContains(client.get("/",secure=True),"Tổng quan và báo cáo")
            self.assertEqual(client.get("/reports/",{"scope":foreign.pk},secure=True).status_code,403)
            self.assertEqual(client.get("/reports/",{"day":"not-a-date"},secure=True).status_code,400)
            summary = bn_overview(raw)
            self.assertEqual(summary["church_total"], 3)
            self.assertEqual(summary["primary_total"], 2)
            self.assertEqual(summary["supplement_total"], 1)
            self.assertEqual(summary["unclassified"], 1)
            self.assertTrue(summary["complete"])
            rows = {row["id"]: row for row in summary["departments"]}
            self.assertNotIn(foreign.pk, rows)
            self.assertEqual(rows[bn.pk]["members"], 2)
            self.assertEqual(rows[bn.pk]["unassigned"], 1)
            self.assertEqual(rows[bn.pk]["unknown_group"], 0)
            self.assertEqual({g["id"]: g["members"] for g in rows[bn.pk]["groups"]}, {group.pk:1, empty.pk:0})
            self.assertEqual(rows[women.pk]["members"], 1)
            self.assertEqual(rows[women.pk]["supplement"], 1)
            with self.assertRaises(PermissionDenied):
                bn_overview(raw, gender="female")
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid, group=all_group, action_code="person.view", field_group="identity")
                Person.objects.filter(pk=people[1].pk).update(gender="male")
            from .statistics import leadership_summary
            leader_row=next(row for row in leadership_summary(raw,unit_id=bn.pk)["units"] if row["id"]==bn.pk)
            self.assertEqual(leader_row["assignments"],1)
            filtered = bn_overview(raw, gender="female")
            self.assertEqual(filtered["church_total"], 2)
            self.assertEqual(filtered["primary_total"], 1)
            self.assertEqual(filtered["supplement_total"], 1)
            with self.assertRaises(PermissionDenied):
                bn_overview(raw, new_believer="yes")
            inactive = bn_overview(raw, state="inactive")
            self.assertEqual(inactive["church_total"], 1)
            self.assertEqual(inactive["primary_total"], 1)
            old = bn_overview(raw, day)
            old_bn = next(row for row in old["departments"] if row["id"] == bn.pk)
            self.assertEqual(old_bn["members"], 2)
            self.assertEqual(old_bn["unknown_group"], 1)
            self.assertIsNone(next(g["members"] for g in old_bn["groups"] if g["id"] == empty.pk))
            self.assertIsNone(old["unclassified"])
            self.assertFalse(old["complete"])
            with tenant_transaction(tid):
                grant.revoked_at = timezone.now()
                grant.save(update_fields=["revoked_at"])
                scoped = AccessGrant.objects.create(tenant_id=tid, member=member, group=unit_group,
                    issuer=owner, starts_at=timezone.now(), scope_type="unit", scope_unit=bn)
            report=client.get("/reports/",secure=True)
            self.assertContains(report,"Age fixture")
            self.assertNotContains(report,"Women fixture")
            self.assertNotContains(report,"Tín Hữu HT đang sinh hoạt")
            self.assertContains(report,"Phạm vi một phần")
            exact=client.get("/reports/",{"scope":bn.pk},secure=True)
            self.assertContains(exact,"Age fixture")
            self.assertNotContains(exact,"Women fixture")
            self.assertEqual(client.get("/reports/",{"scope":women.pk},secure=True).status_code,403)
            partial = bn_overview(raw)
            self.assertTrue(partial["partial_scope"])
            self.assertEqual([row["id"] for row in partial["departments"]], [bn.pk])
            for key in ("church_total", "primary_total", "supplement_total", "unclassified", "complete"):
                self.assertIsNone(partial[key])
            with self.assertRaises(PermissionDenied):
                bn_overview(raw, gender="female")
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid, group=unit_group, action_code="person.view", field_group="identity")
            filtered = bn_overview(raw, gender="female")
            self.assertIsNone(filtered["church_total"])
            for gender in ("male","female"):
                limited=bn_overview(raw,gender=gender)
                self.assertEqual([row["id"] for row in limited["departments"]],[bn.pk])
                for key in ("church_total","primary_total","supplement_total","unclassified","complete"):
                    self.assertIsNone(limited[key])
            params={"scope":str(bn.pk),"group":"Ban Ngành và Ban con","gender":"female"}
            filtered_web=client.get("/reports/",params,secure=True)
            self.assertContains(filtered_web,"Age fixture")
            self.assertNotContains(filtered_web,"Women fixture")
            self.assertNotContains(filtered_web,"Xuất Excel nhóm đang xem")
            self.assertEqual(client.post("/reports/export/",params,secure=True).status_code,403)
            self.assertEqual(client.get("/reports/export/",params,secure=True).status_code,405)
            self.assertEqual(client.get("/reports/",dict(params,age_min=25,age_max=10),secure=True).status_code,400)
            self.assertEqual(client.get("/reports/",dict(params,new_believer="yes"),secure=True).status_code,403)
            with tenant_transaction(tid):
                for field in ("","identity","state"):
                    GroupPermission.objects.create(tenant_id=tid,group=unit_group,action_code="report.export",field_group=field)
            filtered_web=client.get("/reports/",params,secure=True)
            self.assertContains(filtered_web,"Xuất Excel nhóm đang xem")
            from io import BytesIO
            from zipfile import ZipFile
            result=client.post("/reports/export/",params,secure=True)
            self.assertEqual(result.status_code,200)
            self.assertIn("no-store",result["Cache-Control"])
            with ZipFile(BytesIO(result.content)) as book:
                sheet=book.read("xl/worksheets/sheet1.xml").decode()
                meta=book.read("xl/worksheets/sheet2.xml").decode()
                self.assertIn("Age fixture",sheet)
                self.assertNotIn("Women fixture",sheet)
                self.assertNotIn("Fixture A",sheet)
                self.assertIn("female",meta)
                self.assertIn("Thời điểm xuất",meta)
                self.assertIn("Ngày thống kê",meta)
            with tenant_transaction(tid):
                from .models import AuditEvent
                event=AuditEvent.objects.filter(action="report.export",object_kind="statistics_report").latest("pk")
                self.assertEqual(event.actor_id,owner.pk)
                self.assertEqual(event.after["scope"],str(bn.pk))
                self.assertEqual(event.after["filters"]["gender"],"female")
            self.assertEqual(client.post("/reports/export/",dict(params,scope=str(women.pk)),secure=True).status_code,403)
            self.assertEqual(client.post("/reports/export/",dict(params,format="pdf"),secure=True).status_code,403)
            from django.test import Client
            csrf_client=Client(enforce_csrf_checks=True)
            csrf_client.cookies["echurch_auth"]=raw
            self.assertEqual(csrf_client.post("/reports/export/",params,secure=True).status_code,403)
            with tenant_transaction(tid):
                scoped.expires_at=timezone.now()
                scoped.save(update_fields=["expires_at"])
            self.assertEqual(client.post("/reports/export/",params,secure=True).status_code,403)
            with tenant_transaction(tid):
                scoped.expires_at=None
                scoped.save(update_fields=["expires_at"])
            self.assertEqual(filtered["departments"][0]["members"],1)
            self.assertIsNone(filtered["church_total"])
            with self.assertRaises(PermissionDenied):
                bn_overview(raw, day)
            with tenant_transaction(tid):
                scoped.revoked_at = timezone.now()
                scoped.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                bn_overview(raw)
            self.assertEqual(client.get("/reports/",secure=True).status_code,403)
            self.assertEqual(client.post("/reports/export/",params,secure=True).status_code,403)


    def test_base_statistics_as_of_capacity_and_scope(self):
        from datetime import date, timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import (Person, PersonCapacity, MemberState, PersonVersion,
            BaseAttendance, OrganizationUnit, AuditEvent)
        from .statistics import base_overview, population_summary
        from django.test import Client

        owner, other_owner = [self.pending("base-stats-" + k) for k in ("owner", "other")]
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk, "Base stats fixture", "Fixture").request_id, owner.pk).tenant_id
            other = activate_registration(begin_registration(other_owner.pk, "Other stats fixture", "Fixture").request_id, other_owner.pk).tenant_id
            owner.refresh_from_db()
            now = timezone.now()
            today = timezone.localdate()
            first = today - timedelta(days=4)
            changed = today - timedelta(days=2)
            raw, digest = new_token()
            TotpDevice.objects.create(account=owner, encrypted_secret="fixture", confirmed_at=now)
            AuthSession.objects.create(account=owner, digest=digest, epoch=owner.session_epoch,
                created_at=now, last_seen=now, second_factor_at=now)
            with tenant_transaction(other):
                foreign = OrganizationUnit.objects.create(tenant_id=other, kind="hn", name="Foreign base fixture")
            with tenant_transaction(tid):
                hn = OrganizationUnit.objects.create(tenant_id=tid, kind="hn", name="HN fixture")
                dn = OrganizationUnit.objects.create(tenant_id=tid, kind="dn", name="DN fixture")
                closed = OrganizationUnit.objects.create(tenant_id=tid, kind="hn", name="Closed fixture", active=False)
                def person(code, kind, state=None, gender="female"):
                    obj = Person.objects.create(tenant_id=tid, member_code=code if kind=="official" else None,
                        full_name=code, normalized_name=code.lower(), gender=gender, birth_date=date(2000,1,1), address="Fixture")
                    common = dict(tenant_id=tid, person=obj, actor=owner, valid_from=first)
                    PersonCapacity.objects.create(**common, kind=kind)
                    if state:
                        MemberState.objects.create(**common, state=state, reason="Fixture" if state=="inactive" else "")
                    PersonVersion.objects.create(tenant_id=tid, person=obj, actor=owner,
                        action="intake", effective_on=first, sequence=1,
                        after={"gender": gender, "birth_date": "2000-01-01"})
                    return obj
                shared = person("SHARED","official","inactive")
                outside = person("OUTSIDE","external")
                converted = person("CONVERTED","external")
                deceased = person("DECEASED","official","deceased")
                for obj, unit in ((shared,hn),(shared,dn),(outside,hn),(converted,dn),(deceased,hn)):
                    BaseAttendance.objects.create(tenant_id=tid, person=obj, unit=unit,
                        valid_from=first, actor=owner)
                BaseAttendance.objects.filter(person=shared,unit=hn).update(valid_to=changed,to_sequence=1)
                BaseAttendance.objects.create(tenant_id=tid, person=outside, unit=closed,
                    valid_from=first, valid_to=changed, to_sequence=1, actor=owner)
                PersonCapacity.objects.filter(person=converted).update(valid_to=changed,to_sequence=1)
                PersonCapacity.objects.create(tenant_id=tid,person=converted,kind="official",
                    valid_from=changed,actor=owner)
                MemberState.objects.create(tenant_id=tid,person=converted,state="active",
                    valid_from=changed,actor=owner)
                Person.objects.filter(pk=converted.pk).update(member_code="CONVERTED")
                AuditEvent.objects.create(tenant_id=tid,actor=owner,action="org.disable",
                    object_kind="organization_unit",object_id=str(closed.pk),result="success",
                    after={"effective_on":changed.isoformat()})
                member=TenantAccount.objects.get(account=owner)
                report=PermissionGroup.objects.create(tenant_id=tid,name="Base reports",scope_types=["church"])
                scoped=PermissionGroup.objects.create(tenant_id=tid,name="Base scope",scope_types=["unit"])
                for group in (report,scoped):
                    for action,field in (("report.view",""),("org.view",""),("audit.view","history")):
                        GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
            with self.assertRaises(PermissionDenied):
                base_overview(raw)
            with tenant_transaction(tid):
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=report,issuer=owner,starts_at=now)
            client=Client()
            client.cookies["echurch_auth"]=raw
            url="/reports/base/"
            params={"unit_id":dn.pk,"day":today.isoformat()}
            self.assertEqual(client.get(url,params,secure=True).status_code,403)
            self.assertNotContains(client.get("/reports/",{"group":"Hội Nhánh và Điểm Nhóm"},secure=True),url)
            result=base_overview(raw)
            rows={row["id"]:row for row in result["units"]}
            self.assertEqual(set(rows),{hn.pk,dn.pk})
            self.assertEqual((rows[hn.pk]["official"],rows[hn.pk]["external"]),(0,1))
            self.assertEqual((rows[dn.pk]["official"],rows[dn.pk]["external"]),(2,0))
            self.assertEqual(result["visible_unique"],3)
            self.assertEqual(result["visible_relations"],3)
            self.assertIsNone(rows[hn.pk]["gender"])
            with self.assertRaises(PermissionDenied):
                base_overview(raw,gender="female")
            self.assertEqual(population_summary(raw)["total"],3)
            self.assertEqual(base_overview(raw,state="inactive",unit_id=hn.pk)["visible_official"],1)
            old=base_overview(raw,first)
            self.assertEqual(old["visible_unique"],3)
            self.assertEqual(old["visible_relations"],5)
            self.assertEqual(old["visible_official"],1)
            self.assertEqual(old["visible_external"],2)
            # TC-STAT-05c/d: inactive in HT is independent from attendance at either base.
            past_rows={row["id"]:row for row in old["units"]}
            self.assertEqual(past_rows[hn.pk]["official"],1)
            self.assertEqual(past_rows[dn.pk]["official"],1)
            self.assertEqual(rows[hn.pk]["official"],0)
            self.assertEqual(rows[dn.pk]["official"],2)
            self.assertEqual(base_overview(raw,first,state="inactive",unit_id=hn.pk)["visible_official"],0)
            self.assertEqual(base_overview(raw,changed,state="inactive",unit_id=hn.pk)["visible_official"],1)
            self.assertEqual(base_overview(raw,changed,unit_id=dn.pk)["visible_official"],2)
            self.assertNotIn(closed.pk,{row["id"] for row in base_overview(raw,changed)["units"]})
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=report,action_code="person.view",field_group="identity")
            filtered=base_overview(raw,first,gender="female",age_min=1)
            self.assertEqual(filtered["visible_unique"],3)
            self.assertEqual(filtered["visible_relations"],5)
            self.assertEqual(base_overview(raw,capacity="external")["visible_unique"],1)
            with tenant_transaction(tid):
                for g in (report,scoped):
                    for action,field in (("report.detail",""),("report.detail","identity"),("report.detail","state"),("person.view","state")):
                        GroupPermission.objects.create(tenant_id=tid,group=g,action_code=action,field_group=field)
                GroupPermission.objects.create(tenant_id=tid,group=scoped,action_code="person.view",field_group="identity")
            detail=client.get(url,params,secure=True)
            self.assertContains(detail,"SHARED")
            self.assertContains(detail,"CONVERTED")
            self.assertNotContains(detail,"DECEASED")
            self.assertEqual(detail.context["detail"]["page"].paginator.count,2)
            detail=client.get(url,dict(params,unit_id=hn.pk,capacity="external"),secure=True)
            self.assertContains(detail,"OUTSIDE")
            self.assertNotContains(detail,"SHARED")
            self.assertEqual(detail.context["detail"]["page"].paginator.count,1)
            self.assertEqual(detail.context["detail"]["page"].object_list[0]["code"],"—")
            detail=client.get(url,dict(params,day=first.isoformat(),capacity="external"),secure=True)
            self.assertEqual(detail.status_code,200)
            self.assertEqual(detail.context["detail"]["page"].paginator.count,1)
            self.assertEqual(detail.context["detail"]["page"].object_list[0]["code"],"—")
            self.assertNotContains(detail,"CONVERTED")
            detail=client.get(url,dict(params,unit_id=hn.pk,state="inactive"),secure=True)
            self.assertContains(detail,"SHARED")
            self.assertEqual(detail.context["detail"]["page"].paginator.count,1)
            report_page=client.get("/reports/",{"group":"Hội Nhánh và Điểm Nhóm","capacity":"external"},secure=True)
            self.assertContains(report_page,url)
            self.assertEqual(client.get("/reports/",{"group":"Tín Hữu","capacity":"external"},secure=True).status_code,400)
            for unit in (foreign.pk,closed.pk):
                self.assertEqual(client.get(url,dict(params,unit_id=unit),secure=True).status_code,403)
                with self.assertRaises(PermissionDenied):
                    base_overview(raw,unit_id=unit)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                unit_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=scoped,
                    issuer=owner,starts_at=timezone.now(),scope_type="unit",scope_unit=hn)
            self.assertEqual(client.get(url,params,secure=True).status_code,403)
            self.assertContains(client.get(url,dict(params,unit_id=hn.pk),secure=True),"OUTSIDE")
            partial=base_overview(raw,first)
            self.assertTrue(partial["partial_scope"])
            self.assertEqual([row["id"] for row in partial["units"]],[hn.pk])
            self.assertEqual(partial["visible_unique"],2)
            with self.assertRaises(PermissionDenied):
                base_overview(raw,unit_id=dn.pk)
            with tenant_transaction(tid):
                unit_grant.revoked_at=timezone.now()
                unit_grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                base_overview(raw)
            self.assertEqual(client.get(url,dict(params,unit_id=hn.pk),secure=True).status_code,403)


    def test_age_statistics_cutoff_birthday_and_distinct_group_moves(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import (Person, PersonCapacity, MemberState, BnMembership, SubgroupMembership,
            OrganizationUnit, Subgroup, AgeRule, AgeRuleVersion, AgeCycle)
        from .statistics import age_cycle_statistics
        from .age_cycles import run_tenant_age_day
        from finance.models import FinCategory, FinEntry, FinEntryRevision

        owner = self.pending("age-stats-cutoff-owner")
        with self.runtime():
            tid = activate_registration(begin_registration(owner.pk,"Age cutoff fixture","Fixture").request_id,owner.pk).tenant_id
            owner.refresh_from_db()
            today=timezone.localdate()
            cutoff=today+timedelta(days=1)
            # Avoid leap-day replacement ambiguity in this boundary fixture.
            while (cutoff.month,cutoff.day)==(2,29) or ((cutoff+timedelta(days=1)).month,(cutoff+timedelta(days=1)).day)==(2,29):
                cutoff+=timedelta(days=1)
            effective=cutoff+timedelta(days=1)
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(tid):
                source=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Younger fixture")
                target=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="age",name="Older fixture")
                women=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",
                    women_supplement=True,name="Supplement fixture")
                def child(parent,name):
                    return Subgroup.objects.create(tenant_id=tid,department=parent,mode="age",name=name)
                low,high=child(source,"Low fixture"),child(source,"High fixture")
                wlow,whigh=child(women,"Extra low fixture"),child(women,"Extra high fixture")
                version=AgeRuleVersion.objects.create(tenant_id=tid,number=1,state="draft")
                for unit,group,lo,hi in ((source,None,0,11),(target,None,12,None),
                    (source,low,0,9),(source,high,10,11),(women,wlow,0,9),(women,whigh,10,None)):
                    AgeRule.objects.create(tenant_id=tid,version=version,department=unit,
                        subgroup=group,min_age=lo,max_age=hi)
                cycle=AgeCycle.objects.create(tenant_id=tid,notice_date=today,cutoff_date=cutoff,actor=owner)
                def person(code,birthday,years,group):
                    obj=Person.objects.create(tenant_id=tid,member_code=code,full_name=code,
                        normalized_name=code.lower(),gender="female",address="Fixture",
                        birth_date=birthday.replace(year=birthday.year-years))
                    common=dict(tenant_id=tid,person=obj,valid_from=today,actor=owner)
                    PersonCapacity.objects.create(**common,kind="official")
                    MemberState.objects.create(**common,state="active")
                    BnMembership.objects.create(**common,department=source,kind="primary")
                    SubgroupMembership.objects.create(**common,department=source,subgroup=group)
                    return obj
                mover=person("BOUND-MOVE",cutoff,12,high)
                group_mover=person("BOUND-GROUP",cutoff,10,low)
                stays=person("BOUND-STAY",effective,12,high)
                common=dict(tenant_id=tid,person=group_mover,valid_from=today,actor=owner)
                BnMembership.objects.create(**common,department=women,kind="supplement")
                SubgroupMembership.objects.create(**common,department=women,subgroup=wlow)
                member=TenantAccount.objects.get(account=owner)
                report=PermissionGroup.objects.create(tenant_id=tid,name="Cutoff report",scope_types=["church"])
                for action,field in (("report.view",""),("org.view",""),("person.view","identity"),
                        ("person.view","state"),("audit.view","history")):
                    GroupPermission.objects.create(tenant_id=tid,group=report,action_code=action,field_group=field)
                AccessGrant.objects.create(tenant_id=tid,member=member,group=report,issuer=owner,starts_at=now)
                # Both actual department funds carry independent balances and effective receipts.
                for unit,opening,amount in ((source,1000,300),(target,5000,700)):
                    fund=Fund.objects.create(tenant_id=tid,unit=unit,kind="unit",name=unit.name,
                        start_date=today,opening_amount=opening)
                    category=FinCategory.objects.create(tenant_id=tid,fund=fund,kind="income",name="Age finance fixture")
                    entry=FinEntry.objects.create(tenant_id=tid,fund=fund,category=category,kind="income",
                        code="AGE-RECEIPT",event_date=today,amount=amount,method="cash",content="Fixture",creator=owner)
                    FinEntryRevision.objects.create(tenant_id=tid,fund=fund,entry=entry,category=category,
                        sequence=1,action="create",actor=owner)
                finance_models=(Fund,FinCategory,FinEntry,FinEntryRevision)
                finance_before={model:list(model.objects.order_by("pk").values()) for model in finance_models}
                before=list(BnMembership.objects.order_by("pk").values())
                before_groups=list(SubgroupMembership.objects.order_by("pk").values())
            with patch("django.utils.timezone.localdate",return_value=cutoff):
                self.assertEqual(run_tenant_age_day(tid)["status"],"preview")
                data=age_cycle_statistics(raw,cycle.pk)["projection"]
                self.assertEqual((data["primary_moves"],data["primary_group_moves"],
                    data["supplement_group_moves"],data["affected_people"]),(1,1,1,2))
                with tenant_transaction(tid):
                    self.assertEqual(list(BnMembership.objects.order_by("pk").values()),before)
                    self.assertEqual(list(SubgroupMembership.objects.order_by("pk").values()),before_groups)
                    for model in finance_models:
                        self.assertEqual(list(model.objects.order_by("pk").values()),finance_before[model])
            with patch("django.utils.timezone.localdate",return_value=effective):
                self.assertEqual(run_tenant_age_day(tid)["status"],"completed")
                actual=age_cycle_statistics(raw,cycle.pk)["actual"]
                self.assertEqual((actual["primary_moves"],actual["primary_group_moves"],
                    actual["supplement_group_moves"],actual["success"],actual["successful_people"]),(1,1,1,3,2))
                self.assertEqual(actual["invalid_history"],0)
                source_stats=age_cycle_statistics(raw,cycle.pk,unit_id=source.pk)["actual"]
                self.assertEqual((source_stats["primary_out"],source_stats["primary_in"]),(1,0))
                target_stats=age_cycle_statistics(raw,cycle.pk,unit_id=target.pk)["actual"]
                self.assertEqual((target_stats["primary_out"],target_stats["primary_in"]),(0,1))
                with tenant_transaction(tid):
                    self.assertEqual(BnMembership.objects.get(person=mover,valid_to__isnull=True).department_id,target.pk)
                    self.assertEqual(BnMembership.objects.get(person=stays,valid_to__isnull=True).department_id,source.pk)
                    self.assertEqual(SubgroupMembership.objects.get(person=group_mover,department=source,
                        valid_to__isnull=True).subgroup_id,high.pk)
                    self.assertEqual(SubgroupMembership.objects.get(person=group_mover,department=women,
                        valid_to__isnull=True).subgroup_id,whigh.pk)
                    for model in finance_models:
                        self.assertEqual(list(model.objects.order_by("pk").values()),finance_before[model])


    def test_membership_report_drilldown_scope_filters_and_history(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from django.test import Client
        from .models import (Person, PersonCapacity, MemberState, PersonVersion,
            OrganizationUnit, CpMembership, BnMembership, Subgroup, SubgroupMembership)

        owner, other_owner = [self.pending("membership-stats-"+k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Membership stats fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Foreign membership fixture","Fixture").request_id,other_owner.pk).tenant_id
            owner.refresh_from_db()
            today=timezone.localdate()
            day=today-timedelta(days=2)
            now=timezone.now()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=OrganizationUnit.objects.create(tenant_id=other,kind="bn",name="Foreign BN",department_mode="manual")
            with tenant_transaction(tid):
                cp=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP fixture")
                bn=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="BN fixture",department_mode="age")
                women=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",name="Women fixture",
                    department_mode="manual",women_supplement=True)
                child=Subgroup.objects.create(tenant_id=tid,department=bn,name="Child fixture",mode="manual")
                other_child=Subgroup.objects.create(tenant_id=tid,department=women,name="Other child",mode="manual")
                people=[]
                for code,gender,state in (("M1","female","active"),("M2","male","active"),("M3","female","inactive")):
                    person=Person.objects.create(tenant_id=tid,member_code=code,full_name="Detail "+code,
                        normalized_name="detail "+code,gender=gender,address="Fixture")
                    common=dict(tenant_id=tid,person=person,actor=owner,valid_from=day)
                    PersonCapacity.objects.create(**common,kind="official")
                    MemberState.objects.create(**common,state=state,reason="Fixture" if state=="inactive" else "")
                    BnMembership.objects.create(**common,department=bn,kind="primary")
                    PersonVersion.objects.create(tenant_id=tid,person=person,actor=owner,action="intake",
                        effective_on=day,sequence=1,after={"full_name":"Old "+code,"member_code":code,"gender":gender})
                    people.append(person)
                CpMembership.objects.create(tenant_id=tid,person=people[0],branch=cp,actor=owner,valid_from=day)
                BnMembership.objects.create(tenant_id=tid,person=people[0],department=women,
                    kind="supplement",actor=owner,valid_from=day)
                SubgroupMembership.objects.create(tenant_id=tid,person=people[0],department=bn,
                    subgroup=child,actor=owner,valid_from=day)
                member=TenantAccount.objects.get(account=owner)
                church=PermissionGroup.objects.create(tenant_id=tid,name="Membership reports",scope_types=["church"])
                scoped=PermissionGroup.objects.create(tenant_id=tid,name="Membership BN",scope_types=["unit"])
                for g in (church,scoped):
                    for action in ("report.view","org.view"):
                        GroupPermission.objects.create(tenant_id=tid,group=g,action_code=action,field_group="")
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=church,issuer=owner,starts_at=now)
            client=Client()
            client.cookies["echurch_auth"]=raw
            url="/reports/membership/"
            params={"kind":"bn","scope":str(bn.pk),"day":today.isoformat()}
            self.assertEqual(client.get(url,params,secure=True).status_code,403)
            self.assertNotContains(client.get("/reports/",{"group":"Ban Ngành và Ban con"},secure=True),url)
            with tenant_transaction(tid):
                for g in (church,scoped):
                    for action,field in (("report.detail",""),("report.detail","identity"),("report.detail","state"),
                        ("person.view","identity"),("person.view","state")):
                        GroupPermission.objects.create(tenant_id=tid,group=g,action_code=action,field_group=field)
            def check(query,count,contains=None,hidden=None):
                response=client.get(url,query,secure=True)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.context["detail"]["page"].paginator.count,count)
                if contains:
                    self.assertContains(response,contains)
                if hidden:
                    self.assertNotContains(response,hidden)
            check(params,2,"Detail M1","Detail M3")
            check(dict(params,gender="female"),1,"Detail M1","Detail M2")
            check(dict(params,metric="subgroup",subgroup=child.pk),1,"Detail M1","Detail M2")
            check(dict(params,metric="unassigned"),1,"Detail M2","Detail M1")
            check(dict(params,scope=women.pk,metric="supplement"),1,"Detail M1","Detail M2")
            check(dict(params,state="inactive"),1,"Detail M3","Detail M1")
            # TC-STAT-03e: complete church scope reconciles CP and Outside CP with source total.
            from .statistics import cp_overview, population_summary
            full=cp_overview(raw)
            self.assertFalse(full["partial_scope"])
            self.assertTrue(full["complete"])
            self.assertTrue(full["reconciled"])
            self.assertEqual(full["difference"],0)
            self.assertEqual(full["church_active"],population_summary(raw)["states"]["active"])
            self.assertEqual(full["church_active"],2)
            self.assertEqual(full["outside_active"],1)
            self.assertEqual(sum(row["active_count"] for row in full["branches"]),1)
            cp_params=dict(params,kind="cp",scope=cp.pk)
            check(cp_params,1,"Detail M1","Detail M2")
            check(dict(cp_params,scope="outside"),1,"Detail M2","Detail M1")
            outside_params={"scope":"outside","group":"Tín Hữu","day":today.isoformat()}
            outside_web=client.get("/reports/",outside_params,secure=True)
            self.assertContains(outside_web,"Ngoài Chi Phái")
            check_browser_settings(self,{"U10":outside_web},{"U10":"Ngoài Chi Phái"})
            rows={row["label"]:row["value"] for row in outside_web.context["dashboard"]["sections"][0]["rows"]}
            self.assertEqual(rows["Đang sinh hoạt"],1)
            self.assertEqual(rows["Ngưng sinh hoạt"],1)
            member_stats=client.get("/people/statistics/",secure=True)
            self.assertContains(member_stats,"Thống kê tín hữu")
            self.assertContains(member_stats,"Quy mô và sự phát triển")
            self.assertContains(member_stats,"Gia cảnh")
            self.assertContains(member_stats,"Quý")
            self.assertContains(member_stats,"Tháng")
            self.assertEqual(client.get("/people/statistics/?year=9999",secure=True).status_code,400)
            outside_detail=client.get("/reports/population/",{"scope":"outside","day":today.isoformat(),"state":"active"},secure=True)
            self.assertContains(outside_detail,"Detail M2")
            self.assertNotContains(outside_detail,"Detail M1")
            outside_all=client.get("/reports/",dict(outside_params,group="all"),secure=True)
            self.assertEqual({section["title"] for section in outside_all.context["dashboard"]["sections"]},{"Tín Hữu","Nhân khẩu và mới tin Chúa"})
            for group in ("Tài chính","Nhân sự điều hành","Ban Ngành và Ban con"):
                self.assertEqual(client.get("/reports/",dict(outside_params,group=group),secure=True).status_code,400)
            self.assertEqual(client.post("/reports/export/",outside_params,secure=True).status_code,403)

            self.assertContains(client.get("/reports/",{"group":"Chi Phái"},secure=True),url)
            self.assertEqual(client.get(url,dict(params,subgroup=other_child.pk,metric="subgroup"),secure=True).status_code,403)
            self.assertEqual(client.get(url,dict(params,scope=foreign.pk),secure=True).status_code,403)
            self.assertEqual(client.get(url,dict(params,new_believer="yes"),secure=True).status_code,403)
            self.assertEqual(client.get(url,dict(params,day=day.isoformat()),secure=True).status_code,403)
            with tenant_transaction(tid):
                GroupPermission.objects.create(tenant_id=tid,group=church,action_code="audit.view",field_group="history")
            check(dict(params,day=day.isoformat()),2,"Old M1","Detail M1")
            self.assertEqual(client.get(url,dict(params,day=day.isoformat(),metric="unassigned"),secure=True).status_code,403)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                limited=AccessGrant.objects.create(tenant_id=tid,member=member,group=scoped,issuer=owner,
                    starts_at=timezone.now(),scope_type="unit",scope_unit=bn)
            check(params,2,"Detail M1","Detail M3")
            self.assertEqual(client.get("/reports/",outside_params,secure=True).status_code,403)
            self.assertEqual(client.get("/reports/population/",{"scope":"outside","day":today.isoformat(),"state":"active"},secure=True).status_code,403)
            for denied in (dict(params,scope=women.pk),dict(params,scope=foreign.pk),cp_params,
                           dict(cp_params,scope="outside"),dict(params,day=day.isoformat())):
                self.assertEqual(client.get(url,denied,secure=True).status_code,403)
            with tenant_transaction(tid):
                limited.revoked_at=timezone.now()
                limited.save(update_fields=["revoked_at"])
            self.assertEqual(client.get(url,params,secure=True).status_code,403)

    def test_leadership_statistics_distinct_assignments_and_scope(self):
        from datetime import timedelta
        from accounts.models import AuthSession, TotpDevice
        from accounts.security import new_token
        from .models import (Person, PersonCapacity, MemberState, PersonVersion,
            OrganizationUnit, MinistryAssignment, DeaconMembership, BtsAssignment,
            UnitOfficeRole, UnitOfficeAssignment, UnitOfficeWarning)
        from .statistics import leadership_summary, population_summary

        owner, other_owner = [self.pending("lead-stats-" + k) for k in ("owner","other")]
        with self.runtime():
            tid=activate_registration(begin_registration(owner.pk,"Leadership stats fixture","Fixture").request_id,owner.pk).tenant_id
            other=activate_registration(begin_registration(other_owner.pk,"Foreign leadership fixture","Fixture").request_id,other_owner.pk).tenant_id
            today=timezone.localdate()
            day=today-timedelta(days=2)
            now=timezone.now()
            owner.refresh_from_db()
            raw,digest=new_token()
            TotpDevice.objects.create(account=owner,encrypted_secret="fixture",confirmed_at=now)
            AuthSession.objects.create(account=owner,digest=digest,epoch=owner.session_epoch,
                created_at=now,last_seen=now,second_factor_at=now)
            with tenant_transaction(other):
                foreign=OrganizationUnit.objects.create(tenant_id=other,kind="cp",name="Foreign fixture")
            with tenant_transaction(tid):
                unit=OrganizationUnit.objects.create(tenant_id=tid,kind="cp",name="CP fixture")
                second=OrganizationUnit.objects.create(tenant_id=tid,kind="bn",department_mode="manual",name="BN fixture")
                people=[]
                for n,kind in enumerate(("official","official","external")):
                    person=Person.objects.create(tenant_id=tid,full_name=f"Fixture {n}",normalized_name=f"fixture {n}",
                        gender="female",address="Fixture",member_code=f"L-{n}" if kind=="official" else None)
                    PersonCapacity.objects.create(tenant_id=tid,person=person,kind=kind,valid_from=day,actor=owner)
                    if kind=="official":
                        MemberState.objects.create(tenant_id=tid,person=person,state="active",valid_from=day,actor=owner)
                    people.append(person)
                first,alone,external=people
                old=DeaconMembership.objects.create(tenant_id=tid,person=first,valid_from=day,valid_to=today,to_sequence=1,actor=owner)
                BtsAssignment.objects.create(tenant_id=tid,deacon=old,kind="secretary",valid_from=day,valid_to=today,to_sequence=1,actor=owner)
                active=DeaconMembership.objects.create(tenant_id=tid,person=first,valid_from=today,actor=owner)
                DeaconMembership.objects.create(tenant_id=tid,person=alone,valid_from=day,actor=owner)
                BtsAssignment.objects.create(tenant_id=tid,deacon=active,kind="secretary",valid_from=today,actor=owner)
                MinistryAssignment.objects.create(tenant_id=tid,person=external,kind="assistant",
                    service_form="full_time",valid_from=day,actor=owner)
                head=UnitOfficeRole.objects.create(tenant_id=tid,unit=unit,kind="head",name="Head fixture",
                    normalized_name="head fixture",actor=owner)
                office=UnitOfficeAssignment.objects.create(tenant_id=tid,unit=unit,role=head,person=first,
                    kind="head",valid_from=day,actor=owner)
                event=PersonVersion.objects.create(tenant_id=tid,person=first,actor=owner,
                    action="person.edit_state",effective_on=today,sequence=1)
                UnitOfficeWarning.objects.create(tenant_id=tid,assignment=office,cause_event=event,kind="inactive")
                member=TenantAccount.objects.get(account=owner)
                report=PermissionGroup.objects.create(tenant_id=tid,name="Leadership stats all",scope_types=["church"])
                scoped=PermissionGroup.objects.create(tenant_id=tid,name="Leadership stats unit",scope_types=["unit"])
                for group in (report,scoped):
                    for action,field in (("org.view",""),("report.view",""),("person.view","identity"),("audit.view","history")):
                        GroupPermission.objects.create(tenant_id=tid,group=group,action_code=action,field_group=field)
            with self.assertRaises(PermissionDenied):
                leadership_summary(raw)
            with tenant_transaction(tid):
                grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=report,issuer=owner,starts_at=now)
            from django.test import Client
            client=Client()
            client.cookies["echurch_auth"]=raw
            url="/reports/leadership/"
            params={"kind":"bcs","day":today.isoformat()}
            self.assertEqual(client.get(url,params,secure=True).status_code,403)
            self.assertNotContains(client.get("/reports/",{"group":"Nhân sự điều hành"},secure=True),url)
            data=leadership_summary(raw)
            self.assertEqual(data["church"]["bcs_people"],2)
            self.assertEqual(data["church"]["bts_people"],1)
            self.assertEqual(data["visible_people"],3)
            self.assertEqual(data["visible_assignments"],3)
            self.assertEqual(data["visible_multi_assignment_people"],1)
            self.assertEqual(population_summary(raw)["total"],2)
            self.assertEqual(leadership_summary(raw,day)["church"]["bts_assignments"],1)
            self.assertEqual(leadership_summary(raw,service_form="full_time")["visible_people"],1)
            cp=next(row for row in data["units"] if row["id"]==unit.pk)
            self.assertEqual(cp["vacant_roles"],[])
            # No configured additional office may appear as a vacant title.
            self.assertEqual(data["church"]["vacant_roles"],["pastor","treasurer"])
            self.assertIsNone(cp["warnings"])
            report_params={"group":"Nhân sự điều hành","day":today.isoformat()}
            self.assertEqual(client.get("/reports/",dict(report_params,leadership_warning="pending"),secure=True).status_code,403)
            with tenant_transaction(tid):
                for action,field in (("leadership.review",""),("person.view","state")):
                    GroupPermission.objects.create(tenant_id=tid,group=report,action_code=action,field_group=field)
            cp=next(row for row in leadership_summary(raw)["units"] if row["id"]==unit.pk)
            self.assertEqual(cp["warnings"],{"cases":1,"people":1})
            self.assertEqual(cp["assignments"],1)
            pending_response=client.get("/reports/",dict(report_params,leadership_warning="pending"),secure=True)
            self.assertContains(pending_response,"CP fixture — Cảnh báo chưa xử lý")
            pending_rows={r["label"]:r["value"] for r in pending_response.context["dashboard"]["sections"][0]["rows"]}
            self.assertEqual(pending_rows["CP fixture — Cảnh báo chưa xử lý"],1)
            self.assertEqual(pending_rows["CP fixture — Chức vụ"],1)
            resolved_response=client.get("/reports/",dict(report_params,leadership_warning="resolved"),secure=True)
            self.assertContains(resolved_response,"CP fixture — Cảnh báo đã xử lý")
            self.assertEqual({r["label"]:r["value"] for r in resolved_response.context["dashboard"]["sections"][0]["rows"]}["CP fixture — Cảnh báo đã xử lý"],0)
            self.assertEqual(client.get("/reports/",dict(report_params,leadership_warning="pending",leadership_role="head"),secure=True).status_code,400)
            with tenant_transaction(tid):
                for g in (report,scoped):
                    for action,field in (("report.detail",""),("report.detail","identity")):
                        GroupPermission.objects.create(tenant_id=tid,group=g,action_code=action,field_group=field)
            detail=client.get(url,params,secure=True)
            self.assertContains(detail,"Fixture 0")
            self.assertContains(detail,"Fixture 1")
            self.assertNotContains(detail,"Fixture 2")
            self.assertEqual(detail.context["detail"]["page"].paginator.count,2)
            detail=client.get(url,dict(params,kind="ministry"),secure=True)
            self.assertContains(detail,"Fixture 2")
            self.assertEqual(detail.context["detail"]["page"].paginator.count,1)
            filtered=client.get("/reports/",dict(report_params,leadership_form="full_time"),secure=True)
            self.assertContains(filtered,"leadership_form=full_time")
            self.assertEqual({r["label"]:r["value"] for r in filtered.context["dashboard"]["sections"][0]["rows"]}["Người duy nhất"],1)
            self.assertEqual(client.get(url,dict(params,kind="ministry",leadership_form="full_time"),secure=True).context["detail"]["page"].paginator.count,1)
            self.assertEqual(client.get(url,dict(params,kind="ministry",leadership_form="unknown"),secure=True).context["detail"]["page"].paginator.count,0)
            self.assertEqual(client.get(url,dict(params,kind="bcs",leadership_form="full_time"),secure=True).status_code,403)
            self.assertEqual(client.get(url,dict(params,kind="bts",leadership_role="secretary"),secure=True).context["detail"]["page"].paginator.count,1)
            self.assertEqual(client.get(url,dict(params,kind="unit",unit_id=unit.pk,leadership_role="head"),secure=True).context["detail"]["page"].paginator.count,1)
            detail=client.get(url,dict(params,kind="bts",day=day.isoformat()),secure=True)
            self.assertEqual(detail.status_code,200)
            self.assertEqual(detail.context["detail"]["page"].paginator.count,1)
            self.assertNotContains(detail,"Fixture 0")  # no name snapshot on the historical day
            self.assertContains(client.get("/reports/",{"group":"Nhân sự điều hành"},secure=True),url)
            period=client.get("/reports/",dict(report_params,leadership_start=day.isoformat()),secure=True)
            self.assertContains(period,"Kỳ "+day.isoformat()+" đến "+today.isoformat())
            rows={r["label"]:r["value"] for r in period.context["dashboard"]["sections"][0]["rows"]}
            self.assertEqual(rows["Đầu kỳ "+day.isoformat()+" — Lượt chức vụ"],3)
            self.assertEqual(rows["Cuối kỳ "+today.isoformat()+" — Lượt chức vụ"],3)
            self.assertEqual(rows["Đầu kỳ "+day.isoformat()+" — CP fixture — Cảnh báo chưa xử lý"],0)
            self.assertEqual(rows["Cuối kỳ "+today.isoformat()+" — CP fixture — Cảnh báo chưa xử lý"],1)
            self.assertContains(period,"Đầu kỳ "+day.isoformat()+" — Ban Trị Sự")
            self.assertEqual(client.get("/reports/",dict(report_params,leadership_start=today.isoformat()),secure=True).status_code,400)
            self.assertEqual(client.get("/reports/",dict(report_params,group="Tài chính",leadership_start=day.isoformat()),secure=True).status_code,400)
            self.assertEqual(client.post("/reports/export/",dict(report_params,leadership_start=day.isoformat()),secure=True).status_code,403)

            self.assertEqual(client.get(url,dict(params,kind="unit",unit_id=foreign.pk),secure=True).status_code,403)
            with tenant_transaction(tid):
                grant.revoked_at=timezone.now()
                grant.save(update_fields=["revoked_at"])
                unit_grant=AccessGrant.objects.create(tenant_id=tid,member=member,group=scoped,
                    issuer=owner,starts_at=timezone.now(),scope_type="unit",scope_unit=unit)
            partial=leadership_summary(raw)
            self.assertTrue(partial["partial_scope"])
            self.assertIsNone(partial["church"])
            self.assertEqual(partial["visible_people"],1)
            self.assertEqual(client.get("/reports/",dict(report_params,leadership_warning="pending"),secure=True).status_code,403)
            self.assertEqual(client.get(url,params,secure=True).status_code,403)
            self.assertContains(client.get(url,dict(params,kind="unit",unit_id=unit.pk),secure=True),"Fixture 0")
            self.assertEqual(client.get(url,dict(params,kind="unit",unit_id=second.pk),secure=True).status_code,403)
            for denied in (second.pk,foreign.pk):
                with self.assertRaises(PermissionDenied):
                    leadership_summary(raw,unit_id=denied)
            with tenant_transaction(tid):
                unit_grant.revoked_at=timezone.now()
                unit_grant.save(update_fields=["revoked_at"])
            with self.assertRaises(PermissionDenied):
                leadership_summary(raw)
            self.assertEqual(client.get(url,dict(params,kind="unit",unit_id=unit.pk),secure=True).status_code,403)
