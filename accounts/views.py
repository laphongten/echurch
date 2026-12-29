"""Initial development UI. Only account administration overview is exposed."""
import smtplib
from datetime import datetime
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.shortcuts import redirect, render
from django.http import HttpResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables

from tenancy.access import account_access, session_state, tenant_access
from tenancy.context import require_runtime_role
from tenancy.models import AccessGrant, Invitation, PermissionGroup, Registration, Tenant, TenantAccount, OrganizationUnit
from finance.models import Fund
from tenancy.scope_policy import Scope, scoped_access, permission_tuple_exists
from tenancy.registration import ADMIN_ACTIONS
from tenancy.grants import create_business_group, scope_of_grant, preview_grant_change, confirm_grant_change, preview_handover, confirm_handover
from tenancy.invitations import accept_invitation, issue_invitation, revoke_invitation, transfer_invitation, preview_invitation, confirm_invitation, preview_invite_revocation, confirm_invite_revocation
from tenancy.grants import (create_grant, revoke_grant, create_group, preview_group,
                            confirm_group, actor_actions, group_state, editable_group, edit_grant_expiry, allowed_group)
from tenancy.registration import verify_and_activate
from tenancy.review import review_registration
from tenancy.evidence import evidence_summary, upload_evidence, download_evidence, set_disposition
from tenancy.recovery import process_recovery, issue_recovery_enrollment, accept_recovery_enrollment
from tenancy.account_lifecycle import disable_account, reactivate_account, preview_account_lifecycle, confirm_account_lifecycle
from .platform import platform_access, platform_state

from .forms import (FactorForm, LoginForm, RegistrationForm, TokenForm, ResetRequestForm,
                    NewPasswordForm, ProfileForm, ChangePasswordForm, ExistingGrantForm, RevokeGrantForm, InviteForm, AcceptInviteForm, GroupForm, RegistrationReviewForm, EditGrantForm, AccountReactivateForm, BusinessGroupForm, BusinessGroupEditForm, RecoveryReviewForm, AccessAuditFilterForm, RecoveryEnrollmentForm, EvidenceUploadForm, EvidenceDispositionForm, HandoverForm)
from .models import AuthChallenge, AuthSession, SecurityEvent, TotpDevice, User
from .challenges import issue, reset_password
from .limits import request_limit
from .security import normalize_email
from .registration import register_account
from .sessions import login_password, logout, session_account_id
from .totp import begin_enrollment, confirm_enrollment, verify_second_factor

COOKIE = "echurch_auth"
GENERIC = "Nếu yêu cầu hợp lệ, Hội Thánh sẽ được xác minh theo hướng dẫn gửi đến email."


def auth_cookie(response, token):
    response.set_cookie(COOKIE, token, max_age=86400, secure=settings.SESSION_COOKIE_SECURE,
                        httponly=True, samesite="Lax", path="/")
    return response


def raw_session(request):
    return request.COOKIES.get(COOKIE)


def record_completed_login(raw, *, platform):
    # Use live session/tenant authorization, including required factor,
    # rather than recording password-only success as a completed login.
    if platform:
        with platform_access(raw) as (account, _, _, _):
            User.objects.filter(pk=account.pk).update(last_login=timezone.now())
    else:
        with account_access(raw) as principal:
            User.objects.filter(pk=principal.account_id).update(last_login=timezone.now())


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("password")
@sensitive_variables("raw", "url")
def register(request):
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        try:
            raw = register_account(**form.cleaned_data)
        except ValidationError as exc:
            form.add_error("password", exc)
        else:
            if raw:
                # Token is in the URL fragment, never sent in the GET request.
                url = request.build_absolute_uri(reverse("verify")) + "#" + raw
                try:
                    send_mail("Xác minh đăng ký ECHURCH.SPACE",
                              "Chỉ xác minh nếu chính bạn đã đăng ký. Mở liên kết và xác nhận: " + url,
                              settings.DEFAULT_FROM_EMAIL, [form.cleaned_data["email"]])
                except (OSError, smtplib.SMTPException):
                    SecurityEvent.objects.create(action="registration.mail", result="failed")
            return render(request, "accounts/message.html", {"title": "Đăng ký", "message": GENERIC})
    return render(request, "accounts/register.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("token")
def verify(request):
    form = TokenForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            result = verify_and_activate(form.cleaned_data["token"])
        except (ValidationError, PermissionDenied):
            SecurityEvent.objects.create(action="auth.verify", result="denied")
            form.add_error("token", "Yêu cầu không hợp lệ hoặc đã hết hạn.")
        else:
            message = ("Hội Thánh đã được kích hoạt. Đăng nhập để vào trang quản lý."
                       if result.state == Registration.State.ACTIVATED else
                       "Yêu cầu đang chờ xác minh. Chưa có quyền truy cập Hội Thánh.")
            return render(request, "accounts/message.html", {"title": "Xác minh", "message": message})
    return render(request, "accounts/verify.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("password")
@sensitive_variables("raw")
def login(request, platform=False):
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        # REMOTE_ADDR is the server peer. No trust in client-forwarded headers.
        raw = login_password(form.cleaned_data["email"], form.cleaned_data["password"],
                             request.META.get("REMOTE_ADDR"))
        state = None
        if raw:
            try:
                state = platform_state(raw) if platform else session_state(raw)
                if state == "ready":
                    record_completed_login(raw, platform=platform)
            except PermissionDenied:
                state = None
                logout(raw)
        if state:
            SecurityEvent.objects.create(account_id=session_account_id(raw), action="auth.password", result="success")
            target = ("platform_home" if state == "ready" else "platform_factor") if platform else ("home" if state == "ready" else "factor")
            return auth_cookie(redirect(target), raw)
        SecurityEvent.objects.create(action="auth.password", result="denied")
        form.add_error(None, "Không thể đăng nhập. Kiểm tra thông tin hoặc thử lại sau.")
    return render(request, "accounts/login.html", {"form": form, "platform": platform})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("code")
@sensitive_variables("raw", "secret", "code", "result")
def factor(request, platform=False):
    landing = "platform_home" if platform else "home"
    login_page = "platform_login" if platform else "login"
    raw = raw_session(request)
    if not raw:
        return redirect(login_page)
    try:
        state = platform_state(raw) if platform else session_state(raw)
    except PermissionDenied:
        return redirect(login_page)
    if state == "ready":
        return redirect(landing)
    form = FactorForm(request.POST or None)
    secret = None
    if request.method == "POST":
        if state == "setup" and request.POST.get("action") == "start":
            secret = begin_enrollment(raw)
            form = FactorForm()
        elif form.is_valid():
            code = form.cleaned_data["code"]
            result = confirm_enrollment(raw, code) if state == "setup" else verify_second_factor(raw, code)
            if result:
                try:
                    record_completed_login(result.session_token, platform=platform)
                except PermissionDenied:
                    logout(result.session_token)
                    return redirect(login_page)
                SecurityEvent.objects.create(account_id=session_account_id(result.session_token), action="auth.factor", result="success")
                if result.recovery_codes:
                    response = render(request, "accounts/recovery.html", {"codes": result.recovery_codes, "platform": platform})
                else:
                    response = redirect(landing)
                return auth_cookie(response, result.session_token)
            SecurityEvent.objects.create(action="auth.factor", result="denied")
            form.add_error("code", "Mã không hợp lệ hoặc đã hết hạn.")
    return render(request, "accounts/factor.html", {"state": state, "form": form, "secret": secret})


@never_cache
@require_POST
def sign_out(request):
    require_runtime_role()
    logout(raw_session(request))
    response = redirect("login")
    response.delete_cookie(COOKIE, path="/", samesite="Lax")
    return response


@never_cache
@require_http_methods(["GET"])
def home(request):
    raw = raw_session(request)
    if not raw:
        return redirect("login")
    with account_access(raw) as principal:
        name = Tenant.objects.get(pk=principal.tenant_id).name
        account = User.objects.get(pk=principal.account_id).display_name
        can_audit = permission_tuple_exists(principal, Scope("church", principal.tenant_id), "audit.view", "access")
        can_org = permission_tuple_exists(principal, Scope("church", principal.tenant_id), "org.view")
        from tenancy.organization import visible_units
        can_units = can_org or visible_units(principal).exists()
        from tenancy.people import can_list_people, history_branch_options
        can_people = can_list_people(principal)
        from tenancy.ministry import can_view as can_view_ministry
        can_ministry = can_view_ministry(principal)
        from tenancy.church_leadership import can_view as can_view_leadership
        can_leadership = can_view_leadership(principal)
        cp_history_units = history_branch_options(principal)
        from tenancy.departments import can_view_age_results
        can_age_history = can_view_age_results(principal)
        from tenancy.chi_phai import scoped_branch_options
        cp_move_units = scoped_branch_options(principal)
        from finance.views import settings_rows, season_allowed
        can_finance_settings = bool(settings_rows(principal)) or season_allowed(principal)
        from finance.report_views import can_open_reports
        can_finance_reports = can_open_reports(principal)
        from tenancy.statistics import dashboard_choices
        can_reports = bool(dashboard_choices(principal))
        from finance.entry_views import can_open_entries
        can_finance_entries = can_open_entries(principal)
        from finance.period_views import period_choices
        can_finance_periods = bool(period_choices(principal))
        from finance.adjustment_views import adjustment_choices
        can_finance_adjustments = bool(adjustment_choices(principal))
        from finance.transfer_views import transfer_choices
        can_finance_transfers = bool(transfer_choices(principal))
    try:
        with tenant_access(raw, "access.view"):
            can_manage = True
    except PermissionDenied:
        can_manage = False
    return render(request, "accounts/home.html", {"church": name, "account": account, "can_manage": can_manage, "can_audit": can_audit, "can_org": can_org, "can_units": can_units, "can_people": can_people, "can_ministry": can_ministry, "can_leadership": can_leadership, "cp_move_units": cp_move_units, "cp_history_units": cp_history_units, "can_age_history": can_age_history, "can_finance_settings": can_finance_settings, "can_finance_reports": can_finance_reports, "can_finance_entries": can_finance_entries, "can_finance_periods": can_finance_periods, "can_finance_adjustments": can_finance_adjustments, "can_finance_transfers": can_finance_transfers, "can_reports": can_reports})


@never_cache
@require_http_methods(["GET"])
def access_overview(request):
    with tenant_access(raw_session(request), "access.view") as principal:
        name = Tenant.objects.get(pk=principal.tenant_id).name
        actions = actor_actions(principal, timezone.now())
        group_page = Paginator(PermissionGroup.objects.filter(active=True).order_by("name", "pk"), 50).get_page(request.GET.get("group_page"))
        groups = list(group_page.object_list)
        group_page.object_list = groups
        member_page = Paginator(TenantAccount.objects.filter(active=True).select_related("account").order_by("pk"), 50).get_page(request.GET.get("member_page"))
        members = list(member_page.object_list)
        member_page.object_list = members
        from tenancy.account_person_link import can_manage_links
        can_link = can_manage_links(principal)
        now = timezone.now()
        grant_status = request.GET.get("grant_status", "all")
        if grant_status not in ("all", "effective", "expired", "scheduled"):
            grant_status = "all"
        scope_kind = request.GET.get("scope", "")
        if scope_kind not in ("church", "unit", "fund"):
            scope_kind = ""
        grant_query = AccessGrant.objects.select_related("member__account", "group", "scope_unit", "scope_fund")
        if scope_kind:
            grant_query = grant_query.filter(scope_type=scope_kind)
        # Revoked source history remains behind independent audit permission.
        grant_query = grant_query.filter(revoked_at__isnull=True)
        if grant_status == "effective":
            grant_query = grant_query.filter(starts_at__lte=now, group__active=True,
                member__active=True, member__account__is_active=True,
                member__account__account_state=User.State.ACTIVE,
                member__account__active_tenant_id=principal.tenant_id,
                member__account__verified_at__isnull=False,
                member__account__verified_email=F("member__account__email_normalized")
            ).exclude(member__account__verified_email="").filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        elif grant_status == "expired":
            grant_query = grant_query.filter(expires_at__lte=now)
        elif grant_status == "scheduled":
            grant_query = grant_query.filter(starts_at__gt=now)
        grant_page = Paginator(grant_query.order_by("-starts_at", "-pk"), 50).get_page(request.GET.get("grant_page"))
        grants = list(grant_page.object_list)
        grant_page.object_list = grants
        for grant in grants:
            if grant.expires_at and grant.expires_at <= now:
                grant.display_status = "Hết hạn"
            elif grant.starts_at > now:
                grant.display_status = "Chưa đến hạn"
            elif (grant.group.active and grant.member.active and grant.member.account.can_use_account
                  and grant.member.account.active_tenant_id == principal.tenant_id):
                grant.display_status = "Nguồn đang hiệu lực"
            else:
                grant.display_status = "Không hiệu lực"
        invite_page = Paginator(Invitation.objects.filter(revoked_at__isnull=True, consumed_at__isnull=True,
            expires_at__gt=now).select_related("group", "scope_unit", "scope_fund").order_by("-created_at", "-pk"), 50).get_page(request.GET.get("invite_page"))
        invites = list(invite_page.object_list)
        invite_page.object_list = invites
    return render(request, "accounts/access.html", {"church": name, "groups": groups, "grants": grants,
        "members": members, "member_page": member_page, "group_page": group_page, "invite_page": invite_page,
        "can_link": can_link,
        "grant_page": grant_page, "grant_status": grant_status, "scope_kind": scope_kind,
        "current_account_id": principal.account_id, "can_edit": principal.admin and {"access.edit", "access.grant"}.issubset(actions),
        "invites": invites, "can_invite": principal.admin and {"access.invite", "access.grant"}.issubset(actions),
        "can_group": principal.admin and "access.group" in actions,
        "can_business_group": principal.admin and set(ADMIN_ACTIONS).issubset(actions),
        "can_grant": principal.admin and "access.grant" in actions,
        "can_revoke": principal.admin and "access.revoke" in actions,
        "can_transfer": principal.admin and {"access.transfer", "access.grant", "access.revoke"}.issubset(actions)})

RESET_MESSAGE = "Nếu email đủ điều kiện, hướng dẫn đặt lại mật khẩu sẽ được gửi đến email đó."


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_variables("raw", "url")
def request_reset(request):
    form = ResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        try:
            email = normalize_email(form.cleaned_data["email"])
        except ValidationError:
            form.add_error("email", "Email không hợp lệ.")
            return render(request, "accounts/reset_request.html", {"form": form})
        source = request.META.get("REMOTE_ADDR")
        if not source:
            raise PermissionDenied()

        def operation():
            account = User.objects.filter(email_normalized=email).first()
            if account and account.can_use_account:
                try:
                    return issue(account.pk, AuthChallenge.Purpose.RESET)
                except ValidationError:
                    pass
            return None

        raw = request_limit("reset", email, source, operation)
        if raw:
            url = request.build_absolute_uri(reverse("reset_confirm")) + "#" + raw
            try:
                send_mail("Đặt lại mật khẩu ECHURCH.SPACE",
                          "Nếu chính bạn yêu cầu, mở liên kết và đặt lại mật khẩu: " + url,
                          settings.DEFAULT_FROM_EMAIL, [email])
            except (OSError, smtplib.SMTPException):
                SecurityEvent.objects.create(action="auth.reset_mail", result="failed")
        return render(request, "accounts/message.html", {"title": "Quên mật khẩu", "message": RESET_MESSAGE})
    return render(request, "accounts/reset_request.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("token", "password", "confirm_password")
def reset_confirm(request):
    form = NewPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        try:
            reset_password(form.cleaned_data["token"], form.cleaned_data["password"])
        except ValidationError:
            SecurityEvent.objects.create(action="auth.reset", result="denied")
            form.add_error(None, "Yêu cầu không hợp lệ, đã hết hạn hoặc mật khẩu không đáp ứng chính sách.")
        else:
            response = render(request, "accounts/message.html", {
                "title": "Đặt lại mật khẩu", "message": "Đã đổi mật khẩu. Vui lòng đăng nhập lại."})
            response.delete_cookie(COOKIE, path="/", samesite="Lax")
            return response
    return render(request, "accounts/reset_confirm.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
def profile(request):
    with account_access(raw_session(request)) as principal:
        account = User.objects.get(pk=principal.account_id)
        form = ProfileForm(request.POST or None, initial={"display_name": account.display_name, "phone": account.phone})
        if request.method == "POST" and form.is_valid():
            account.display_name = form.cleaned_data["display_name"]
            account.phone = form.cleaned_data["phone"]
            account.save(update_fields=["display_name", "phone"])
            SecurityEvent.objects.create(account=account, action="auth.profile", result="success")
            return redirect("profile")
        name = Tenant.objects.get(pk=principal.tenant_id).name
        email = account.email
        enrolled = TotpDevice.objects.filter(account=account, confirmed_at__isnull=False).exists()
        from tenancy.private_files import image_meta
        avatar = image_meta(principal,"avatar")
    return render(request, "accounts/profile.html", {"form": form, "church": name, "email": email, "enrolled": enrolled, "verified": account.email_is_verified, "last_login": account.last_login, "avatar": avatar})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("current_password", "password", "confirm_password")
def change_password(request):
    form = ChangePasswordForm(request.POST or None)
    with account_access(raw_session(request)) as principal:
        account = User.objects.get(pk=principal.account_id)
        if request.method == "POST" and form.is_valid():
            if not account.check_password(form.cleaned_data["current_password"]):
                SecurityEvent.objects.create(account=account, action="auth.password_change", result="denied")
                form.add_error("current_password", "Mật khẩu hiện tại không đúng.")
            else:
                try:
                    validate_password(form.cleaned_data["password"], account)
                except ValidationError as exc:
                    form.add_error("password", exc)
                else:
                    now = timezone.now()
                    account.set_password(form.cleaned_data["password"])
                    account.session_epoch += 1
                    account.save(update_fields=["password", "session_epoch"])
                    AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=now)
                    AuthChallenge.objects.filter(account=account, consumed_at__isnull=True,
                                                 revoked_at__isnull=True).update(revoked_at=now)
                    SecurityEvent.objects.create(account=account, action="auth.password_change", result="success")
                    response = redirect("login")
                    response.delete_cookie(COOKIE, path="/", samesite="Lax")
                    return response
    return render(request, "accounts/change_password.html", {"form": form})


@never_cache
@require_POST
def sign_out_all(request):
    # Require fully authenticated context before revoking every device.
    with account_access(raw_session(request)) as principal:
        account = User.objects.get(pk=principal.account_id)
        account.session_epoch += 1
        account.save(update_fields=["session_epoch"])
        AuthSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=timezone.now())
        SecurityEvent.objects.create(account=account, action="auth.logout_all", result="success")
    response = redirect("login")
    response.delete_cookie(COOKIE, path="/", samesite="Lax")
    return response

@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def grant_existing(request):
    raw = raw_session(request)
    with tenant_access(raw, "access.grant") as principal:
        if not principal.admin:
            raise PermissionDenied()
        members = [(str(m.pk), m.account.display_name or m.account.email)
                   for m in TenantAccount.objects.filter(active=True).exclude(account_id=principal.account_id)
                   .select_related("account") if m.account.can_use_account]
        groups = [(str(g.pk), g.name) for g in PermissionGroup.objects.filter(active=True)]
        scopes = [("", "Hội Thánh")] + [("unit:" + str(u.pk), u.name) for u in OrganizationUnit.objects.filter(active=True)] + [("fund:" + str(f.pk), f.name) for f in Fund.objects.all()]
    form = ExistingGrantForm(request.POST or None, members=members, groups=groups, scopes=scopes)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_grant_change(raw, "grant", request.POST["preview"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            data = dict(form.cleaned_data)
            chosen = data.pop("scope")
            if chosen:
                kind, ident = chosen.split(":", 1)
                data["scope"] = Scope(kind, int(ident))
            token, impact = preview_grant_change(raw, "grant", **data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/grant.html", {"preview": token, "impact": impact})
    return render(request, "accounts/grant.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def grant_revoke(request, grant_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.revoke") as principal:
        if not principal.admin:
            raise PermissionDenied()
        grant = AccessGrant.objects.filter(pk=grant_id, revoked_at__isnull=True).select_related("group", "member__account").first()
        if not grant:
            raise PermissionDenied()
        allowed_group(principal, grant.group, timezone.now(), scope=scope_of_grant(grant), allow_inactive_scope=True)
        label = grant.group.name + " — " + (grant.member.account.display_name or grant.member.account.email)
    form = RevokeGrantForm(request.POST or None)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_grant_change(raw, "revoke", request.POST["preview"], grant_id=grant_id)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_grant_change(raw, "revoke", grant_id=grant_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/revoke.html", {"preview": token, "impact": impact})
    return render(request, "accounts/revoke.html", {"form": form, "grant_label": label, "preview_required": True})

@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "url", "token")
def invite_user(request):
    with tenant_access(raw_session(request), "access.invite") as principal:
        if not principal.admin:
            raise PermissionDenied()
        church_name = Tenant.objects.get(pk=principal.tenant_id).name
        groups = [(str(g.pk), g.name) for g in PermissionGroup.objects.filter(active=True)]
        scopes = [("", "Hội Thánh")] + [("unit:" + str(u.pk), u.name) for u in OrganizationUnit.objects.filter(active=True)] + [("fund:" + str(f.pk), f.name) for f in Fund.objects.all()]
    form = InviteForm(request.POST or None, groups=groups, scopes=scopes)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            raw, email = confirm_invitation(raw_session(request), request.POST["preview"], request.META.get("REMOTE_ADDR"))
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            if raw:
                url = request.build_absolute_uri(reverse("accept_invite")) + "#" + raw
                try:
                    send_mail("Lời mời ECHURCH.SPACE",
                              "Hội Thánh mời: " + church_name + "\nChỉ xác nhận nếu bạn biết Hội Thánh này. Mở liên kết: " + url,
                              settings.DEFAULT_FROM_EMAIL, [email])
                except (OSError, smtplib.SMTPException):
                    SecurityEvent.objects.create(action="access.invite_mail", result="failed")
            return render(request, "accounts/message.html", {"title": "Mời người dùng",
                "message": "Yêu cầu đã được tiếp nhận. Nếu đủ điều kiện, lời mời sẽ được gửi qua email."})
    elif request.method == "POST" and form.is_valid():
        try:
            data = dict(form.cleaned_data)
            chosen = data.pop("scope")
            if chosen:
                kind, ident = chosen.split(":", 1)
                data["scope"] = Scope(kind, int(ident))
            token, impact = preview_invitation(raw_session(request), source=request.META.get("REMOTE_ADDR"), **data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/invite.html", {"preview": token, "impact": impact})
    return render(request, "accounts/invite.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("token", "password", "confirm_password", "preview")
@sensitive_variables("data", "token")
def accept_invite(request):
    form = AcceptInviteForm(request.POST or None)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            transfer_invitation(request.POST.get("token"), raw_session(request), confirmed=True,
                                preview_token=request.POST["preview"])
        except (ValidationError, PermissionDenied):
            form.add_error(None, "Không thể xác nhận chuyển Hội Thánh. Vui lòng mở lại lời mời và xem trước.")
        else:
            response = render(request, "accounts/message.html", {"title": "Chuyển Hội Thánh",
                "message": "Đã chấp nhận lời mời. Đăng nhập lại để sử dụng quyền được cấp."})
            response.delete_cookie(COOKIE, path="/", samesite="Lax")
            return response
    elif request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            if data["confirm_transfer"]:
                token, impact = transfer_invitation(data["token"], raw_session(request), confirmed=False, preview=True)
                return render(request, "accounts/accept_invite.html", {"preview": token, "invite_token": data["token"], "impact": impact})
            else:
                accept_invitation(data["token"], name=data["name"], password=data["password"],
                                  session_token=raw_session(request))
        except (ValidationError, PermissionDenied):
            form.add_error(None, "Lời mời không hợp lệ, hết hạn hoặc tài khoản chưa đủ điều kiện.")
        else:
            response = render(request, "accounts/message.html", {"title": "Chấp nhận lời mời",
                "message": "Đã chấp nhận lời mời. Đăng nhập để sử dụng quyền được cấp."})
            if data["confirm_transfer"]:
                response.delete_cookie(COOKIE, path="/", samesite="Lax")
            return response
    return render(request, "accounts/accept_invite.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("token", "raw")
def invite_revoke(request, invite_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.revoke") as principal:
        if not principal.admin:
            raise PermissionDenied()
        invite = Invitation.objects.filter(pk=invite_id, consumed_at__isnull=True,
            revoked_at__isnull=True).select_related("group").first()
        if not invite:
            raise PermissionDenied()
        allowed_group(principal, invite.group, timezone.now(), scope=scope_of_grant(invite), allow_inactive_scope=True)
        label = invite.email
    form = RevokeGrantForm(request.POST or None)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_invite_revocation(raw, invite_id, request.POST["preview"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_invite_revocation(raw, invite_id, form.cleaned_data["reason"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/revoke.html", {"preview": token, "invite_impact": impact, "is_invite": True})
    return render(request, "accounts/revoke.html", {"form": form, "grant_label": label,
        "preview_required": True, "is_invite": True})


@never_cache
@require_http_methods(["GET", "POST"])
def group_create(request):
    raw = raw_session(request)
    with tenant_access(raw, "access.group") as principal:
        if not principal.admin:
            raise PermissionDenied()
        actions = actor_actions(principal, timezone.now())
    form = GroupForm(request.POST or None, allowed=actions, creating=True)
    if request.method == "POST" and form.is_valid():
        try:
            create_group(raw, form.cleaned_data["name"], form.cleaned_data["actions"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    return render(request, "accounts/group.html", {"form": form, "creating": True})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("token")
def group_edit(request, group_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.group") as principal:
        if not principal.admin:
            raise PermissionDenied()
        group = editable_group(principal, group_id, timezone.now())
        state = group_state(group)
        actions = actor_actions(principal, timezone.now())
        business = all(p[0] not in ADMIN_ACTIONS for p in state["permissions"])
        scope_kind = group.scope_types[0]
    def make_form(data=None):
        if business:
            return BusinessGroupEditForm(data, scope_kind=scope_kind, initial={"name": state["name"], "permissions": [p[0] + ":" + p[1] for p in state["permissions"]]})
        return GroupForm(data, allowed=actions, initial={"name": state["name"], "actions": [p[0] for p in state["permissions"]]})
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_group(raw, group_id, request.POST["preview"])
        except ValidationError as exc:
            form = make_form({"name": state["name"], "actions": [p[0] for p in state["permissions"]], "permissions": [p[0] + ":" + p[1] for p in state["permissions"]]})
            form.is_valid()
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    else:
        form = make_form(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                data = dict(form.cleaned_data)
                if business:
                    data["pairs"] = [tuple(p.split(":", 1)) for p in data.pop("permissions")]
                    data["actions"] = []
                token, impacted = preview_group(raw, group_id, **data)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                return render(request, "accounts/group.html", {
                    "preview": token, "impacted": impacted, "proposed": data,
                })
    return render(request, "accounts/group.html", {"form": form})

@never_cache
@require_http_methods(["GET"])
def platform_home(request):
    with platform_access(raw_session(request)) as (_, _, actions, _):
        can_review = "platform.registration.review" in actions
        can_recover = bool({"recovery.review", "tenant.suspend"} & actions)
        # Only the existing registration-review authority sees global
        # registration/account metadata totals. No tenant table, business
        # record, individual identity or financial query is used here.
        registration_counts = {}
        account_counts = {}
        if can_review:
            registration_counts = dict(Registration.objects.values("state").annotate(total=Count("pk")).values_list("state", "total"))
            account_counts = dict(User.objects.filter(active_tenant_id__isnull=False).values("account_state")
                .annotate(total=Count("pk")).values_list("account_state", "total"))
    return render(request, "accounts/platform_home.html", {"can_review": can_review, "can_recover": can_recover,
        "registration_counts": registration_counts, "account_counts": account_counts})


@never_cache
@require_http_methods(["GET"])
def platform_registrations(request):
    with platform_access(raw_session(request), "platform.registration.review"):
        state = request.GET.get("state", "review")
        if state not in ("review", "activated"):
            state = "review"
        cases = Registration.objects.filter(Q(state=Registration.State.REVIEW) | Q(registrationreview__isnull=False)).distinct()
        cases = cases.filter(state=state)
        search = request.GET.get("q", "").strip()[:200]
        if search:
            cases = cases.filter(Q(name__icontains=search) | Q(address__icontains=search))
        page = Paginator(cases.order_by("created_at", "pk"), 50).get_page(request.GET.get("page"))
        rows = list(page.object_list)
        page.object_list = rows
    return render(request, "accounts/platform_registrations.html", {"cases": rows, "page": page, "state": state, "search": search})


@never_cache
@require_http_methods(["GET", "POST"])
def platform_registration_detail(request, request_id):
    raw = raw_session(request)
    with platform_access(raw, "platform.registration.review") as (reviewer, _, _, _):
        case = Registration.objects.filter(request_id=request_id).filter(
            Q(state=Registration.State.REVIEW) | Q(registrationreview__isnull=False)
        ).select_related("account").distinct().first()
        if not case or case.account_id == reviewer.pk:
            raise PermissionDenied()
        history = list(case.registrationreview_set.select_related("registrationevidence").order_by("-created_at"))
    pending = case.state == Registration.State.REVIEW
    if request.method == "POST" and not pending:
        raise PermissionDenied()
    form = RegistrationReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            review_registration(raw, request_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("platform_registrations")
    return render(request, "accounts/platform_registration.html", {"case": case, "history": history, "form": form, "pending": pending})

@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("code")
@sensitive_variables("raw", "secret", "code", "result")
def optional_factor(request):
    raw = raw_session(request)
    with account_access(raw) as principal:
        if TotpDevice.objects.filter(account_id=principal.account_id, confirmed_at__isnull=False).exists():
            return redirect("profile")
    form = FactorForm(request.POST or None)
    secret = None
    if request.method == "POST":
        if request.POST.get("action") == "start":
            secret = begin_enrollment(raw)
            form = FactorForm()
        elif form.is_valid():
            result = confirm_enrollment(raw, form.cleaned_data["code"])
            if result:
                SecurityEvent.objects.create(account_id=session_account_id(result.session_token), action="auth.factor_enroll", result="success")
                return auth_cookie(render(request, "accounts/recovery.html", {"codes": result.recovery_codes}),
                                   result.session_token)
            SecurityEvent.objects.create(action="auth.factor_enroll", result="denied")
            form.add_error("code", "Mã không hợp lệ hoặc đã hết hạn. Đăng nhập lại nếu cần.")
    return render(request, "accounts/factor.html", {"state": "setup", "form": form, "secret": secret})

@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def grant_edit(request, grant_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.edit") as principal:
        if not principal.admin:
            raise PermissionDenied()
        grant = AccessGrant.objects.filter(pk=grant_id, revoked_at__isnull=True).select_related("group", "member__account").first()
        if not grant or grant.member.account_id == principal.account_id:
            raise PermissionDenied()
        allowed_group(principal, grant.group, timezone.now(), scope=scope_of_grant(grant))
        label = grant.group.name + " — " + (grant.member.account.display_name or grant.member.account.email)
        initial = {"expires_at": grant.expires_at}
    form = EditGrantForm(request.POST or None, initial=initial)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_grant_change(raw, "edit", request.POST["preview"], grant_id=grant_id)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_grant_change(raw, "edit", grant_id=grant_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/account_mutation.html", {"heading": "Sửa hạn quyền", "preview": token, "impact": impact})
    return render(request, "accounts/account_mutation.html", {"form": form, "heading": "Sửa hạn quyền", "target": label,
        "notice": "Chỉ thay đổi hạn dùng của nguồn quyền này. Không thay đổi quyền độc lập khác."})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def member_disable(request, member_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.revoke") as principal:
        member = TenantAccount.objects.filter(pk=member_id, active=True).select_related("account").first()
        if not principal.admin or not member or member.account_id == principal.account_id:
            raise PermissionDenied()
        label = member.account.display_name or member.account.email
    form = RevokeGrantForm(request.POST or None)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_account_lifecycle(raw, "disable", member_id, request.POST["preview"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_account_lifecycle(raw, "disable", member_id=member_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/account_mutation.html", {"heading": "Vô hiệu hóa tài khoản",
                "preview": token, "lifecycle_impact": impact})
    return render(request, "accounts/account_mutation.html", {"form": form, "preview_required": True, "heading": "Vô hiệu hóa tài khoản", "target": label,
        "notice": "Chấm dứt các phiên và nguồn quyền cũ, giữ lịch sử. Kích hoạt lại phải cấp quyền mới sau rà soát."})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def member_reactivate(request, member_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.edit") as principal:
        member = TenantAccount.objects.filter(pk=member_id, active=True).select_related("account").first()
        if not principal.admin or not member or member.account_id == principal.account_id:
            raise PermissionDenied()
        label = member.account.display_name or member.account.email
        groups = []
        for group in PermissionGroup.objects.filter(active=True):
            try:
                allowed_group(principal, group, timezone.now())
            except PermissionDenied:
                continue
            groups.append((str(group.pk), group.name))
    form = AccountReactivateForm(request.POST or None, groups=groups)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_account_lifecycle(raw, "reactivate", member_id, request.POST["preview"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_account_lifecycle(raw, "reactivate", member_id=member_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/account_mutation.html", {"heading": "Kích hoạt lại tài khoản",
                "preview": token, "lifecycle_impact": impact})
    return render(request, "accounts/account_mutation.html", {"form": form, "preview_required": True, "heading": "Kích hoạt lại tài khoản", "target": label,
        "notice": "Chọn nhóm quyền cấp mới. Không phục hồi quyền cũ đã hết hạn hoặc bị thu hồi."})

@never_cache
@require_http_methods(["GET", "POST"])
def business_group_create(request):
    raw = raw_session(request)
    with tenant_access(raw, "access.group") as principal:
        if not principal.admin or not set(ADMIN_ACTIONS).issubset(actor_actions(principal, timezone.now())):
            raise PermissionDenied()
    form = BusinessGroupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_business_group(raw, form.cleaned_data["name"], form.cleaned_data["scope_kind"],
                                  [tuple(value.split(":", 1)) for value in form.cleaned_data["permissions"]])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("access_overview")
    return render(request, "accounts/account_mutation.html", {"form": form, "heading": "Tạo nhóm quyền nghiệp vụ",
        "notice": "Chọn đúng phạm vi và trường. Nhóm này không cấp quyền quản trị tài khoản."})


def _access_audit_fields(kind, payload):
    """Explicit access-history projection; never render arbitrary JSON."""
    if not isinstance(payload, dict):
        return []
    fields = []
    if kind == "access_grant":
        for key, label in (("member_id", "Mã thành viên"), ("group_id", "Mã nhóm quyền"),
                           ("scope_unit_id", "Mã đơn vị"), ("scope_fund_id", "Mã quỹ"),
                           ("successor_grant_id", "Mã nguồn quyền người nhận"),
                           ("successor_member_id", "Mã người nhận chuyển giao")):
            value = payload.get(key)
            if type(value) is int and value > 0:
                fields.append((label, value))
        if payload.get("scope_type") in ("church", "unit", "fund"):
            fields.append(("Loại phạm vi", payload["scope_type"]))
        for key, label in (("starts_at", "Bắt đầu"), ("expires_at", "Hết hạn"), ("revoked_at", "Thu hồi")):
            if key not in payload:
                continue
            value = payload[key]
            if value is None:
                fields.append((label, "Không"))
            elif isinstance(value, str):
                try:
                    parsed = datetime.fromisoformat(value)
                except ValueError:
                    continue
                if timezone.is_aware(parsed):
                    fields.append((label, timezone.localtime(parsed).strftime("%d/%m/%Y %H:%M")))
        if type(payload.get("effective")) is bool:
            fields.append(("Hiệu lực", "Có" if payload["effective"] else "Không"))
    elif kind == "permission_group":
        from tenancy.business_permissions import CATALOG
        name = payload.get("name")
        if isinstance(name, str) and len(name) <= 200:
            fields.append(("Tên nhóm", name))
        for key, label in (("active", "Hoạt động"), ("admin", "Nhóm quản trị")):
            if type(payload.get(key)) is bool:
                fields.append((label, "Có" if payload[key] else "Không"))
        scopes = payload.get("scope_types")
        if isinstance(scopes, list) and all(scope in ("church", "unit", "fund") for scope in scopes):
            fields.append(("Loại phạm vi", ", ".join(scopes)))
        pairs = payload.get("permissions")
        if isinstance(pairs, list):
            safe = []
            for pair in pairs:
                if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(x, str) for x in pair):
                    continue
                action, field = pair
                if (action in ADMIN_ACTIONS and field == "") or (action in CATALOG and field in CATALOG[action][1]):
                    safe.append(action + (" — " + field if field else ""))
            if safe:
                fields.append(("Thao tác / trường", ", ".join(safe)))
    elif kind == "tenant_account":
        if payload.get("state") in User.State.values:
            fields.append(("Trạng thái", payload["state"]))
        if type(payload.get("active")) is bool:
            fields.append(("Hoạt động", "Có" if payload["active"] else "Không"))
    return fields


@never_cache
@require_http_methods(["GET"])
def access_audit(request):
    with account_access(raw_session(request)) as principal:
        tenant_id = principal.tenant_id
    form = AccessAuditFilterForm(request.GET)
    filter_query = ""
    with scoped_access(raw_session(request), Scope("church", tenant_id), "audit.view", "access",
                       business_guard=lambda _: True):
        from tenancy.models import AuditEvent
        # Filter only the independently authorized access-history dataset.
        # No joins to person, finance, hidden fields or another tenant.
        query = AuditEvent.objects.filter(tenant_id=tenant_id, action__startswith="access.")
        if form.is_valid():
            filters = form.cleaned_data
            for key in ("action", "actor_id", "object_kind", "object_id", "result"):
                if filters.get(key):
                    query = query.filter(**{key: filters[key]})
            if filters.get("date_from"):
                query = query.filter(created_at__date__gte=filters["date_from"])
            if filters.get("date_to"):
                query = query.filter(created_at__date__lte=filters["date_to"])
            filter_query = urlencode({key: value for key, value in filters.items() if value not in (None, "")})
        else:
            query = query.none()
        page = Paginator(query.order_by("-created_at", "-pk"), 50).get_page(request.GET.get("page"))
        events = [{
            "created_at": event.created_at, "action": event.action,
            "actor_id": event.actor_id, "object_kind": event.object_kind,
            "object_id": event.object_id, "result": event.result, "reason": event.reason,
            "before": _access_audit_fields(event.object_kind, event.before),
            "after": _access_audit_fields(event.object_kind, event.after),
        } for event in page.object_list]
        # Do not leave a lazy model/queryset containing unprojected snapshots
        # in the template context after exiting the tenant transaction.
        page.object_list = events
    return render(request, "accounts/access_audit.html", {"events": events, "page": page, "form": form, "filter_query": filter_query})

@never_cache
@require_http_methods(["GET"])
def platform_recovery_list(request):
    with platform_access(raw_session(request)) as (_, _, actions, _):
        if not {"recovery.review", "tenant.suspend"} & actions:
            raise PermissionDenied()
        cases = Registration.objects.filter(state=Registration.State.ACTIVATED)
        search = request.GET.get("q", "").strip()[:200]
        if search:
            cases = cases.filter(Q(name__icontains=search) | Q(address__icontains=search))
        page = Paginator(cases.order_by("name", "pk"), 50).get_page(request.GET.get("page"))
        rows = list(page.object_list)
        page.object_list = rows
    return render(request, "accounts/platform_recovery_list.html", {"cases": rows, "page": page, "search": search})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables("raw", "token", "url", "data")
def platform_recovery_detail(request, request_id):
    raw = raw_session(request)
    with platform_access(raw) as (_, _, actions, _):
        if not {"recovery.review", "tenant.suspend"} & actions:
            raise PermissionDenied()
        reg = Registration.objects.filter(request_id=request_id, state=Registration.State.ACTIVATED).first()
        if not reg:
            raise PermissionDenied()
        history = list(reg.recoverycase_set.select_related("recoveryevidence").order_by("-created_at")[:50])
    form = RecoveryReviewForm(request.POST or None)
    form.fields["operation"].choices = [choice for choice in form.fields["operation"].choices
        if (choice[0] == "block" and "tenant.suspend" in actions) or (choice[0] in ("restore", "onboard") and "recovery.review" in actions)]
    if request.method == "POST" and form.is_valid():
        try:
            data = dict(form.cleaned_data)
            operation = data.pop("operation")
            if operation == "onboard":
                token = issue_recovery_enrollment(raw, request_id, source=request.META.get("REMOTE_ADDR"), **data)
                if token:
                    url = request.build_absolute_uri(reverse("recovery_enrollment")) + "#" + token
                    try:
                        send_mail("Lời mời khôi phục quản trị ECHURCH.SPACE",
                            "Hội Thánh: " + reg.name + "\nChỉ xác nhận nếu bạn biết Hội Thánh này. "
                            "Tạo tài khoản, xác minh 2FA, sau đó chờ duyệt cấp quyền: " + url,
                            settings.DEFAULT_FROM_EMAIL, [data["email"]])
                    except (OSError, smtplib.SMTPException):
                        SecurityEvent.objects.create(action="access.recovery_invite_mail", result="failed")
                return render(request, "accounts/message.html", {
                    "title": "Mời người nhận mới",
                    "message": "Yêu cầu đã được tiếp nhận. Nếu đủ điều kiện, lời mời sẽ được gửi qua email. Chưa cấp quyền quản trị.",
                })
            process_recovery(raw, request_id, operation=operation, **data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("platform_recovery_detail", request_id=request_id)
    return render(request, "accounts/platform_recovery_detail.html", {"case": reg, "form": form, "history": history, "can_evidence": "recovery.review" in actions})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("token", "password", "confirm_password")
@sensitive_variables("data")
def recovery_enrollment(request):
    form = RecoveryEnrollmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            accept_recovery_enrollment(data["token"], name=data["name"], password=data["password"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/message.html", {
                "title": "Đã xác minh tài khoản mới",
                "message": "Đăng nhập bằng tài khoản mới, vào hồ sơ cá nhân để thiết lập xác thực hai bước (2FA), sau đó liên hệ người đã mời để được duyệt cấp quyền quản trị. Tài khoản chưa có quyền quản trị hoặc nghiệp vụ.",
            })
    return render(request, "accounts/recovery_enrollment.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables("raw")
def platform_evidence(request, kind, request_id, evidence_id):
    raw = raw_session(request)
    summary = evidence_summary(raw, kind, request_id, evidence_id)
    uploading = request.method == "POST" and request.POST.get("action") == "upload"
    upload_form = EvidenceUploadForm(request.POST, request.FILES) if uploading else EvidenceUploadForm()
    disposition = EvidenceDispositionForm(request.POST) if request.method == "POST" and not uploading else EvidenceDispositionForm()
    if request.method == "POST":
        form = upload_form if uploading else disposition
        if form.is_valid():
            try:
                if uploading:
                    upload_evidence(raw, kind, request_id, evidence_id, upload_form.cleaned_data["attachment"])
                else:
                    set_disposition(raw, kind, request_id, evidence_id, **disposition.cleaned_data)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                return redirect("platform_evidence", kind=kind, request_id=request_id, evidence_id=evidence_id)
    return render(request, "accounts/platform_evidence.html", {"evidence": summary,
        "upload_form": upload_form, "disposition": disposition})


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("content")
def platform_evidence_download(request, kind, request_id, evidence_id):
    content = download_evidence(raw_session(request), kind, request_id, evidence_id)
    response = HttpResponse(content, content_type="image/png")
    response["Content-Disposition"] = 'attachment; filename="evidence.png"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("preview")
@sensitive_variables("raw", "token")
def grant_handover(request, grant_id):
    raw = raw_session(request)
    with tenant_access(raw, "access.transfer") as principal:
        now = timezone.now()
        if not principal.admin or not {"access.grant", "access.revoke"}.issubset(actor_actions(principal, now)):
            raise PermissionDenied()
        grant = AccessGrant.objects.filter(pk=grant_id, revoked_at__isnull=True,
            starts_at__lte=now, group__active=True).select_related("group", "member__account").first()
        if not grant or (grant.expires_at and grant.expires_at <= now):
            raise PermissionDenied()
        allowed_group(principal, grant.group, now, scope=scope_of_grant(grant))
        if grant.scope_type == "fund":
            raise PermissionDenied()
        members = [(str(m.pk), m.account.display_name or m.account.email)
            for m in TenantAccount.objects.filter(active=True).exclude(pk=grant.member_id)
                .exclude(account_id=principal.account_id).select_related("account") if m.account.can_use_account]
        label = grant.member.account.display_name or grant.member.account.email
        group_name = grant.group.name
    form = HandoverForm(request.POST or None, members=members)
    if request.method == "POST" and request.POST.get("preview"):
        try:
            confirm_handover(raw, grant_id, request.POST["preview"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("home")
    elif request.method == "POST" and form.is_valid():
        try:
            token, impact = preview_handover(raw, grant_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return render(request, "accounts/handover.html", {"preview": token, "impact": impact})
    return render(request, "accounts/handover.html", {"form": form, "label": label, "group": group_name})


@never_cache
def permission_denied(request, exception):
    # Never render exception text or the requested object identifier.
    # A fresh navigation resolves live rights; do not reuse old page data.
    return render(request, "accounts/permission_denied.html", status=403)


@never_cache
@require_http_methods(["GET", "POST"])
def church_profile(request):
    from tenancy.organization import ChurchProfileForm, profile, visible_units
    from tenancy.church_leadership import can_view as can_view_leadership
    from finance.views import settings_rows, season_allowed
    from tenancy.grants import actor_actions
    raw = raw_session(request)
    with account_access(raw) as principal:
        church = Scope("church", principal.tenant_id)
        org = permission_tuple_exists(principal,church,"org.view")
        units = list(visible_units(principal).filter(active=True).order_by("kind","name","pk"))
        other_units = [u for u in units if u.kind!="bn"]
        departments = [u for u in units if u.kind=="bn"]
        age = org and permission_tuple_exists(principal,church,"age.configure")
        create_bn = org and permission_tuple_exists(principal,church,"org.create")
        finance = bool(settings_rows(principal)) or season_allowed(principal)
        access = "access.view" in actor_actions(principal,timezone.now())
        leadership = can_view_leadership(principal)
        tabs = [(key,label) for key,label,allowed in (
            ("church","Hội Thánh",org or bool(other_units)),
            ("departments","Ban Ngành",bool(departments) or age or create_bn),
            ("finance","Tài Chính",finance),
            ("access","Phân quyền",access)) if allowed]
        if not tabs:
            raise PermissionDenied()
        if any(key!="tab" or len(request.GET.getlist(key))!=1 for key in request.GET):
            raise PermissionDenied()
        tab = request.GET.get("tab",tabs[0][0])
        if tab not in dict(tabs):
            raise PermissionDenied()
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,
            "tabs":tabs,"tab":tab}
        if tab=="church":
            context.update(can_org=org,units=other_units,can_units=bool(other_units) or org)
        if tab=="departments":
            context.update(departments=departments,can_age=age,can_create_bn=create_bn,
                can_leadership=leadership)
    if request.method=="POST" and (tab!="church" or not org):
        raise PermissionDenied()
    if tab=="church" and org:
        detail=profile(raw)
        form=ChurchProfileForm(request.POST or None,initial=detail["fields"])
        if request.method=="POST":
            if not detail["can_edit"]:
                raise PermissionDenied()
            if set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken"}:
                form.add_error(None,"Có trường ngoài phạm vi cập nhật.")
            elif form.is_valid():
                profile(raw,form.cleaned_data)
                return redirect("church_profile")
        context.update(detail=detail,form=form)
    return render(request,"organization/profile.html",context)


@never_cache
@require_http_methods(["GET"])
def organization_units(request):
    from tenancy.organization import unit_list
    kind = request.GET.get("kind", "")
    if kind not in ("cp", "bn", "hn", "dn", "bases"):
        kind = ""
    page, can_create = unit_list(raw_session(request), request.GET.get("page"), kind)
    return render(request, "organization/units.html", {"page": page, "can_create": can_create, "kind": kind})


@never_cache
@require_http_methods(["GET", "POST"])
def organization_unit_create(request, kind):
    from tenancy.organization import authorized, CREATABLE, UnitForm, create_unit
    if kind not in CREATABLE:
        raise PermissionDenied()
    raw = raw_session(request)
    with authorized(raw, ["org.create"]):
        pass
    form = UnitForm(request.POST or None, kind=kind)
    if request.method == "POST":
        if set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"}:
            form.add_error(None, "Có trường ngoài phạm vi cập nhật.")
        elif form.is_valid():
            ident = create_unit(raw, kind, form.cleaned_data)
            return redirect("organization_units")
    return render(request, "organization/unit_form.html", {"form": form, "kind": kind, "creating": True})


@never_cache
@require_http_methods(["GET", "POST"])
def organization_unit_detail(request, unit_id):
    from tenancy.organization import UnitForm, unit_detail, update_unit
    raw = raw_session(request)
    detail = unit_detail(raw, unit_id)
    form = UnitForm(request.POST or None, kind=detail["kind"], initial=detail["fields"])
    if request.method == "POST":
        if not detail["can_edit"]:
            raise PermissionDenied()
        if set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"}:
            form.add_error(None, "Có trường ngoài phạm vi cập nhật.")
        elif form.is_valid():
            update_unit(raw, unit_id, form.cleaned_data)
            return redirect("organization_unit_detail", unit_id=unit_id)
    return render(request, "organization/unit_form.html", {"form": form, "detail": detail})


@never_cache
@require_http_methods(["GET", "POST"])
def department_create(request):
    from tenancy.departments import DepartmentCreateForm, create_department
    from tenancy.organization import authorized
    raw = raw_session(request)
    with authorized(raw, ["org.create"]):
        pass
    form = DepartmentCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            ident = create_department(raw, {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"})
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("department_detail", department_id=ident)
    return render(request, "organization/department_form.html", {"form": form, "heading": "Thành lập Ban Ngành"})


@never_cache
@require_http_methods(["GET"])
def department_detail_view(request, department_id):
    from tenancy.departments import department_detail
    return render(request, "organization/department.html", {"detail": department_detail(raw_session(request), department_id, request.GET.get("notice_page"), result_cycle=request.GET.get("result_cycle"), result_page=request.GET.get("result_page"))})


@never_cache
@require_http_methods(["GET", "POST"])
def subgroup_create(request, department_id):
    from tenancy.departments import DepartmentForm, create_subgroup, department_detail
    raw = raw_session(request)
    detail = department_detail(raw, department_id)
    if not detail["can_manage"]:
        raise PermissionDenied()
    form = DepartmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            create_subgroup(raw, department_id, {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"})
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("department_detail", department_id=department_id)
    return render(request, "organization/department_form.html", {"form": form, "heading": "Thêm Ban con"})


@never_cache
@require_http_methods(["GET", "POST"])
def department_age(request, department_id, subgroup_id=None):
    from tenancy.departments import AgeForm, configure_age, department_detail
    raw = raw_session(request)
    detail = department_detail(raw, department_id)
    if not detail["can_configure"]:
        raise PermissionDenied()
    target = detail
    if subgroup_id is not None:
        target = next((g for g in detail["groups"] if g["id"] == subgroup_id), None)
    if not target or target["mode"] != "age":
        raise PermissionDenied()
    form = AgeForm(request.POST or None, initial=target["draft"] or target["current"])
    if request.method == "POST" and form.is_valid():
        try:
            configure_age(raw, department_id, {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"}, subgroup_id)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("department_detail", department_id=department_id)
    return render(request, "organization/department_form.html", {"form": form, "heading": "Cấu hình tuổi dự kiến"})


@never_cache
@require_http_methods(["GET"])
def church_age_history(request):
    from tenancy.departments import church_age_history as read_history
    data=read_history(raw_session(request),cycle_id=request.GET.get("result_cycle"),
        page=request.GET.get("result_page"),notice_page=request.GET.get("page"))
    return render(request,"organization/age_history.html",data)


@never_cache
@require_http_methods(["GET", "POST"])
def age_overview(request):
    from tenancy.departments import overview, confirm_initial, save_age_cycle, AgeCycleForm, save_primary_age_table
    raw = raw_session(request)
    error = ""
    schedule_post=request.method=="POST" and request.POST.get("operation")=="schedule"
    table_post=request.method=="POST" and request.POST.get("operation")=="primary_table"
    data=overview(raw,request.GET.get("cutoff"),request.GET.get("page"),result_cycle=request.GET.get("result_cycle"),result_page=request.GET.get("result_page"))
    form=AgeCycleForm(request.POST if schedule_post else None,initial=data["cycle"])
    if request.method == "POST":
        try:
            if schedule_post:
                save_age_cycle(raw,{k:v for k,v in request.POST.items() if k not in ("csrfmiddlewaretoken","operation")})
            elif table_post:
                if any(len(request.POST.getlist(key))!=1 for key in request.POST):
                    raise ValidationError("Dữ liệu bảng bị lặp.")
                save_primary_age_table(raw,{k:v for k,v in request.POST.items() if k not in ("csrfmiddlewaretoken","operation")})
            elif request.POST.get("operation"):
                raise ValidationError("Thao tác không hợp lệ.")
            else:
                confirm_initial(raw, request.POST.get("snapshot", ""))
        except ValidationError as exc:
            error = exc.messages[0]
            if table_post:
                data["table_proof"]=request.POST.get("table_proof","")
                for row in data["primary_rows"]:
                    for field,key in (("min_age","min"),("max_age","max")):
                        row[field]=request.POST.get(f"{key}_{row['id']}",row[field])
        else:
            return redirect("age_overview")
    return render(request, "organization/age_overview.html", {"data":data, "cycle_form":form, "error": error})


@never_cache
@require_http_methods(["GET", "POST"])
def subgroup_rename(request, department_id, subgroup_id):
    from tenancy.departments import SubgroupNameForm, department_detail, rename_subgroup
    raw = raw_session(request)
    detail = department_detail(raw, department_id)
    group = next((g for g in detail["groups"] if g["id"] == subgroup_id), None)
    if not detail["can_manage"] or not group:
        raise PermissionDenied()
    form = SubgroupNameForm(request.POST or None, initial={"name": group["name"]})
    if request.method == "POST" and form.is_valid():
        try:
            rename_subgroup(raw, department_id, subgroup_id, {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"})
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("department_detail", department_id=department_id)
    return render(request, "organization/department_form.html", {"form": form, "heading": "Đổi tên Ban con"})


@never_cache
@require_http_methods(["GET"])
def people_list(request):
    from tenancy.people import list_people
    try:
        listing = list_people(raw_session(request), request.GET.get("q",""), directory_selection(request.GET, "state", "active"),
                              request.GET.get("page"), directory_selection(request.GET, "branch"), **people_filters(request))
    except ValidationError as exc:
        return render(request, "people/list.html", {"filter_error":exc.messages[0]}, status=400)
    return render(request, "people/list.html", listing)


def directory_selection(data, key, default=""):
    # Repeated checkbox values and canonical comma-separated links are equivalent.
    return ",".join(data.getlist(key)) if key in data else default


def people_filters(request):
    return {key: directory_selection(request.GET, key) for key in ("gender", "age_min", "age_max", "department", "new_believer", "circumstance", "marital", "structure", "faith", "family", "occupation", "relation", "contact", "roles", "missing", "quick")}


@never_cache
@require_POST
@sensitive_post_parameters()
def people_export(request):
    from tenancy.people import list_people
    filters = {key: directory_selection(request.POST, key) for key in ("gender", "age_min", "age_max", "department", "new_believer", "circumstance", "marital", "structure", "faith", "family", "occupation", "relation", "contact", "roles", "missing", "quick")}
    try:
        data = list_people(raw_session(request), request.POST.get("q",""), directory_selection(request.POST, "state", "active"),
                           None, directory_selection(request.POST, "branch"), _export=True, **filters)
    except ValidationError as exc:
        return render(request, "people/list.html", {"filter_error":exc.messages[0]}, status=400)
    response = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="tin-huu.xlsx"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@never_cache
@require_http_methods(["GET"])
def person_detail_view(request, person_id):
    from tenancy.people import person_detail
    return render(request,"people/detail.html",person_detail(raw_session(request),person_id))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def person_create(request):
    from tenancy.people import PersonForm, IntakeForm, preview_intake, confirm_intake, allowed, intake_branches, intake_families
    from tenancy.organization import authorized
    raw = raw_session(request)
    with authorized(raw,["person.create"]) as (principal,_):
        if not allowed(principal,"person.view","identity"):
            raise PermissionDenied()
        branches = intake_branches(principal)
        family_choices = intake_families(principal)
        from tenancy.member_catalogs import load
        catalog_config = load(principal)
    data = {k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview","different_person"}}
    if data.get("branch") and branches is None:
        raise PermissionDenied()
    form = (IntakeForm(data if request.method=="POST" else None, branches=branches, family_choices=family_choices, catalog_config=catalog_config)
            if family_choices is not None else PersonForm(data if request.method=="POST" else None, branches=branches, catalog_config=catalog_config))
    preview = None
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                person_id = confirm_intake(raw,data,request.POST["preview"],request.POST.get("different_person")=="yes")
                return redirect("person_detail",person_id=person_id)
            preview = preview_intake(raw,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    return render(request,"people/create.html",{"form":form,"preview":preview})


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def person_edit(request,person_id,group):
    from tenancy.people import PersonEditForm, edit_form_initial, preview_edit, confirm_edit, EDIT_LABELS
    raw=raw_session(request)
    initial=edit_form_initial(raw,person_id,group)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview","different_person"}}
    from tenancy.organization import authorized
    from tenancy.member_catalogs import load
    with authorized(raw, []) as (principal,_):
        catalog_config=load(principal)
    form=PersonEditForm(data if request.method=="POST" else None,group=group,initial=initial,catalog_config=catalog_config)
    preview=None
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                confirm_edit(raw,person_id,group,data,request.POST["preview"],request.POST.get("different_person")=="yes")
                return redirect("person_detail",person_id=person_id)
            preview=preview_edit(raw,person_id,group,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    return render(request,"people/edit.html",{"form":form,"preview":preview,"heading":EDIT_LABELS[group],"person_id":person_id})


@never_cache
@require_http_methods(["GET"])
def person_history_view(request,person_id):
    from tenancy.people import person_history
    page=person_history(raw_session(request),person_id,request.GET.get("page"))
    return render(request,"people/history.html",{"page":page,"person_id":person_id})


@never_cache
@require_http_methods(["GET"])
def cp_history_list_view(request, branch_id):
    from tenancy.people import cp_history_list
    return render(request, "people/cp_history_list.html",
                  cp_history_list(raw_session(request), branch_id, request.GET.get("page")))


@never_cache
@require_http_methods(["GET", "POST"])
def person_chi_phai(request, person_id):
    from tenancy.chi_phai import BranchMoveForm, confirm_move, move_form_data, preview_move
    raw = raw_session(request)
    meta = move_form_data(raw, person_id)
    data = {k: v for k, v in request.POST.items() if k not in {"csrfmiddlewaretoken", "preview", "confirm", "preview_again"}}
    form = BranchMoveForm(data if request.method == "POST" else None,
                          branches=meta["branches"], initial=meta["initial"])
    preview = None
    if request.method == "POST" and form.is_valid():
        try:
            if request.POST.get("preview") and "preview_again" not in request.POST:
                confirm_move(raw, person_id, data, request.POST["preview"], request.POST.get("confirm") == "yes")
                return redirect("person_detail", person_id=person_id)
            preview = preview_move(raw, person_id, data)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, "people/chi_phai.html",
                  {"meta": meta, "form": form, "preview": preview, "person_id": person_id})


@never_cache
@require_http_methods(["GET", "POST"])
def people_chi_phai_bulk(request):
    from tenancy.chi_phai import BranchMoveForm, confirm_bulk, preview_bulk
    from tenancy.people import list_people

    raw = raw_session(request)
    try:
        listing = list_people(raw, request.GET.get("q", ""), directory_selection(request.GET, "state", "active"),
                              request.GET.get("page"), directory_selection(request.GET, "branch"), **people_filters(request))
    except ValidationError as exc:
        return render(request, "people/list.html", {"filter_error":exc.messages[0]}, status=400)
    if not listing["can_bulk_cp"]:
        raise PermissionDenied()
    # Only active Chi Phái may be offered as a destination; the service
    # resolves current options again in the confirmation transaction.
    branches = listing["active_branches"]
    data = {k: v for k, v in request.POST.items()
            if k not in {"csrfmiddlewaretoken", "preview", "confirm", "member", "preview_again"}}
    form = BranchMoveForm(data if request.method == "POST" else None, branches=branches)
    selected = request.POST.getlist("member")
    preview = result = None
    if request.method == "POST" and form.is_valid():
        try:
            if request.POST.get("preview") and "preview_again" not in request.POST:
                result = confirm_bulk(raw, selected, data, request.POST["preview"], request.POST.get("confirm") == "yes")
            else:
                preview = preview_bulk(raw, selected, data)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(request, "people/chi_phai_bulk.html", {
        **listing, "form": form, "selected": selected, "preview": preview, "result": result,
    })


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
def scoped_cp_move(request, branch_id):
    from tenancy.chi_phai import scoped_meta, pick_members, preview_scoped, confirm_scoped
    raw = raw_session(request)
    meta = scoped_meta(raw, branch_id)
    matches, preview, result, error = [], None, None, None
    selected = request.POST.getlist("member")
    direction = request.POST.get("direction", "in")
    effective = request.POST.get("effective_on", timezone.localdate().isoformat())
    data = {"direction": direction, "effective_on": effective}
    if request.method == "POST":
        try:
            if request.POST.get("stage") == "pick":
                matches = pick_members(raw, branch_id, request.POST.get("q", ""))
            elif request.POST.get("stage") == "confirm":
                result = confirm_scoped(raw, branch_id, selected, data, request.POST.get("preview", ""),
                                        request.POST.get("confirm") == "yes")
            elif request.POST.get("stage") == "preview":
                preview = preview_scoped(raw, branch_id, selected, data)
            else:
                raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            error = exc.messages[0]
    return render(request, "people/chi_phai_scoped.html", {**meta, "matches": matches, "preview": preview,
        "result": result, "error": error, "selected": selected, "direction": direction, "effective": effective})


@never_cache
@require_http_methods(["GET"])
def people_import_template(request):
    from tenancy.member_import import import_template
    data = import_template(raw_session(request))
    response = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = 'attachment; filename="mau-nhap-tin-huu.xlsx"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def people_import(request):
    from tenancy.member_import import import_access, preview_import, confirm_import, read_upload
    raw = raw_session(request)
    import_access(raw)
    context = {}
    if request.method == "POST":
        try:
            data = read_upload(request.FILES.get("file"))
            if request.POST.get("preview"):
                context["result"] = confirm_import(raw, data, request.POST["preview"],
                    request.POST.getlist("selected"), request.POST.getlist("verified"))
            else:
                context["preview"] = preview_import(raw, data)
        except ValidationError as exc:
            context["error"] = exc.messages[0]
            return render(request, "people/import.html", context, status=400)
    return render(request, "people/import.html", context)


@never_cache
@require_http_methods(["GET"])
def department_members_view(request, department_id):
    from tenancy.department_members import members
    try:
        context = members(raw_session(request), department_id, request.GET)
    except ValidationError as exc:
        return render(request, "organization/members.html", {"error":exc.messages[0],"department_id":department_id}, status=400)
    return render(request, "organization/members.html", context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def department_group_move(request, department_id, person_id):
    from tenancy.department_members import move_form, preview_group, confirm_group
    raw = raw_session(request)
    try:
        context = move_form(raw, department_id, person_id)
    except ValidationError as exc:
        return render(request,"organization/members.html",{"error":exc.messages[0],"department_id":department_id},status=400)
    if request.method == "POST":
        data = {"group":request.POST.get("group",""), "effective_on":request.POST.get("effective_on","")}
        context["data"] = data
        try:
            if request.POST.get("preview"):
                confirm_group(raw,department_id,person_id,data,request.POST["preview"])
                return redirect("department_members",department_id=department_id)
            context["preview"] = preview_group(raw,department_id,person_id,data)
        except ValidationError as exc:
            context["error"] = exc.messages[0]
            return render(request,"organization/member_group.html",context,status=400)
    return render(request,"organization/member_group.html",context)


@never_cache
@require_POST
def department_designate_women(request, department_id):
    from tenancy.departments import designate_women
    if request.POST.get("confirm")!="yes":
        raise PermissionDenied()
    try:
        designate_women(raw_session(request),department_id)
    except ValidationError as exc:
        return render(request,"organization/women_members.html",{"error":exc.messages[0],"department_id":department_id},status=400)
    return redirect("department_detail",department_id=department_id)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def department_women_members(request,department_id):
    from tenancy.women_members import supplement_meta, pick_women, preview_supplement, confirm_supplement
    raw=raw_session(request)
    context=supplement_meta(raw,department_id)
    if request.method=="POST":
        try:
            stage=request.POST.get("stage")
            if stage=="pick":
                context["matches"]=pick_women(raw,department_id,request.POST.get("q",""))
                context["searched"]=True
            else:
                selection=request.POST.get("selection","")
                data={"operation":request.POST.get("operation",""),"effective_on":request.POST.get("effective_on","")}
                if stage=="preview":
                    context["preview"]=preview_supplement(raw,department_id,selection,data)
                    context.update(selection=selection,data=data)
                elif stage=="confirm":
                    confirm_supplement(raw,department_id,selection,data,request.POST.get("preview",""))
                    return redirect("department_members",department_id=department_id)
                else:
                    raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["error"]=exc.messages[0]
            return render(request,"organization/women_members.html",context,status=400)
    return render(request,"organization/women_members.html",context)


@never_cache
@require_POST
@sensitive_post_parameters()
def department_members_export(request,department_id):
    from tenancy.department_members import members
    try:
        data=members(raw_session(request),department_id,request.POST,export=True)
    except ValidationError as exc:
        return render(request,"organization/members.html",{"error":exc.messages[0],"department_id":department_id},status=400)
    response=HttpResponse(data,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]='attachment; filename="ban-vien.xlsx"'
    response["X-Content-Type-Options"]="nosniff"
    return response


@never_cache
@require_http_methods(["GET"])
def department_history_list(request,department_id):
    from tenancy.department_members import membership_history
    return render(request,"organization/member_history_list.html",
                  membership_history(raw_session(request),department_id,request.GET.get("page")))


@never_cache
@require_http_methods(["GET"])
def department_member_history(request,department_id,person_id):
    from tenancy.department_members import member_history
    return render(request,"organization/member_history.html",
                  member_history(raw_session(request),department_id,person_id,request.GET.get("page")))


@never_cache
@require_http_methods(["GET"])
def base_members_view(request,unit_id):
    from tenancy.base_attendance import list_attendance
    try:
        context=list_attendance(raw_session(request),unit_id,request.GET)
    except ValidationError as exc:
        return render(request,"organization/base_members.html",{"error":exc.messages[0],"unit_id":unit_id},status=400)
    return render(request,"organization/base_members.html",context)


@never_cache
@require_http_methods(["POST"])
@sensitive_post_parameters()
def base_members_export(request,unit_id):
    from tenancy.base_attendance import list_attendance
    try:
        data=list_attendance(raw_session(request),unit_id,request.POST,export=True)
    except ValidationError as exc:
        return render(request,"organization/base_members.html",{"error":exc.messages[0],"unit_id":unit_id},status=400)
    response=HttpResponse(data,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]='attachment; filename="nguoi-sinh-hoat.xlsx"'
    response["X-Content-Type-Options"]="nosniff"
    return response


@never_cache
@require_http_methods(["GET"])
def base_external_detail(request,unit_id,person_id):
    from tenancy.base_attendance import external_detail
    return render(request,"organization/base_external_detail.html",external_detail(raw_session(request),unit_id,person_id))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def base_attendance_view(request,unit_id):
    from tenancy.base_attendance import move_meta, pick_person, preview_move, confirm_move
    raw=raw_session(request)
    context=move_meta(raw,unit_id)
    if request.method=="POST":
        try:
            stage=request.POST.get("stage")
            if stage=="pick":
                context["matches"]=pick_person(raw,unit_id,request.POST.get("q",""))
                context["searched"]=True
            else:
                selection=request.POST.get("selection","")
                data={key:request.POST.get(key,"") for key in ("operation","effective_on","note")}
                if stage=="preview":
                    context["preview"]=preview_move(raw,unit_id,selection,data)
                    context.update(selection=selection,data=data)
                elif stage=="confirm":
                    confirm_move(raw,unit_id,selection,data,request.POST.get("preview",""))
                    return redirect("base_members",unit_id=unit_id)
                else:
                    raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["error"]=exc.messages[0]
            return render(request,"organization/base_attendance.html",context,status=400)
    return render(request,"organization/base_attendance.html",context)


@never_cache
@require_http_methods(["GET"])
def base_history_view(request,unit_id,person_id):
    from tenancy.base_attendance import attendance_history
    return render(request,"organization/base_history.html",
                  attendance_history(raw_session(request),unit_id,person_id,request.GET.get("page")))


@never_cache
@require_http_methods(["GET"])
def external_people_view(request):
    from tenancy.external_people import external_list
    return render(request,"people/external_list.html",external_list(raw_session(request),request.GET))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def external_person_form(request,unit_id=None,person_id=None):
    from tenancy.external_people import ExternalForm, form_meta, preview_external, confirm_external
    raw=raw_session(request)
    context=form_meta(raw,unit_id,person_id)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview","different_person"}}
    form=ExternalForm(data if request.method=="POST" else None,initial=context["initial"],fields=context["editable"])
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                pk=confirm_external(raw,unit_id,person_id,data,request.POST["preview"],request.POST.get("different_person")=="yes")
                return redirect("base_members",unit_id=unit_id) if unit_id else redirect("external_people")
            context["preview"]=preview_external(raw,unit_id,person_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/external_form.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def external_promote_view(request,person_id):
    from tenancy.external_people import promotion_meta, preview_promotion, confirm_promotion
    from tenancy.people import PersonForm
    raw=raw_session(request)
    context=promotion_meta(raw,person_id)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview","different_person"}}
    form=PersonForm(data if request.method=="POST" else None,initial=context["initial"],branches=context["branches"])
    if context["returning"]:
        for key in ("marital","belief_date","baptism_date","baptism_place","new_believer"):
            form.fields.pop(key)
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                confirm_promotion(raw,person_id,data,request.POST["preview"],request.POST.get("different_person")=="yes")
                return redirect("person_detail",person_id=person_id)
            context["preview"]=preview_promotion(raw,person_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/promote.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def person_demote_view(request,person_id):
    from tenancy.external_people import DemotionForm,demotion_meta,preview_demotion,confirm_demotion
    raw=raw_session(request)
    try:
        context=demotion_meta(raw,person_id)
    except ValidationError as exc:
        return render(request,"people/demote.html",{"person_id":person_id,"error":exc.messages[0]},status=400)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}}
    form=DemotionForm(data if request.method=="POST" else None)
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                confirm_demotion(raw,person_id,data,request.POST["preview"])
                return redirect("people_list")
            context["preview"]=preview_demotion(raw,person_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/demote.html",context)


@never_cache
@require_http_methods(["GET"])
def families_view(request):
    from tenancy.families import family_list
    try:
        context=family_list(raw_session(request),request.GET.get("page"),request.GET)
    except ValidationError as exc:
        return HttpResponse(exc.messages[0],status=400)
    return render(request,"people/families.html",context)


@never_cache
@require_http_methods(["GET"])
def family_detail_view(request,family_id):
    from tenancy.families import detail
    try:
        family=detail(raw_session(request),family_id,request.GET.get("page"),request.GET)
    except ValidationError as exc:
        return HttpResponse(exc.messages[0],status=400)
    return render(request,"people/family_detail.html",{"family":family})


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def family_edit_view(request,family_id=None,person_id=None):
    from tenancy.families import FamilyForm,meta,preview,confirm,pick_members
    raw=raw_session(request)
    context=meta(raw,family_id,person_id)
    context["pick_query"]=request.GET.get("pick","")[:200]
    context["picks"]=pick_members(raw,family_id,context["pick_query"])
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}}
    form=FamilyForm(data if request.method=="POST" else None,initial=context["initial"])
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                pk=confirm(raw,family_id,data,request.POST["preview"])
                return redirect("family_detail",family_id=pk)
            context["preview"]=preview(raw,family_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/family_edit.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def family_transfer_view(request,family_id):
    from tenancy.families import TransferForm,transfer_meta,preview_transfer,confirm_transfer
    raw=raw_session(request)
    context=transfer_meta(raw,family_id)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}}
    form=TransferForm(data if request.method=="POST" else None,members=context["members"])
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                pk=confirm_transfer(raw,family_id,data,request.POST["preview"])
                return redirect("family_detail",family_id=pk)
            context["preview"]=preview_transfer(raw,family_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/family_transfer.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def family_split_view(request,family_id):
    from tenancy.families import FamilyForm,split_meta,preview_split,confirm_split
    raw=raw_session(request)
    context=split_meta(raw,family_id)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}}
    form=FamilyForm(data if request.method=="POST" else None,initial=context["initial"])
    if request.method=="POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                pk=confirm_split(raw,family_id,data,request.POST["preview"])
                return redirect("family_detail",family_id=pk)
            context["preview"]=preview_split(raw,family_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/family_split.html",context)


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("content")
def private_image_download(request,key):
    from tenancy.private_files import download
    content=download(raw_session(request),key)
    response=HttpResponse(content,content_type="image/png")
    response["Content-Disposition"]='inline; filename="image.png"'
    response["X-Content-Type-Options"]="nosniff"
    response["Cache-Control"]="private, no-store"
    response["Content-Security-Policy"]="default-src 'none'; sandbox"
    return response


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def private_image_edit(request,kind,person_id=None):
    from tenancy.private_files import meta,put,remove
    raw=raw_session(request)
    context=meta(raw,kind,person_id)
    if request.method=="POST":
        try:
            action=request.POST.get("action")
            if action=="upload" and set(request.FILES)=={"image"} and len(request.FILES.getlist("image"))==1:
                put(raw,kind,person_id,request.FILES["image"])
            elif action=="remove" and not request.FILES:
                remove(raw,kind,person_id)
            else:
                raise ValidationError("Thao tác hoặc tệp không hợp lệ.")
            if person_id is not None:
                return redirect("person_detail",person_id=person_id)
            return redirect(context["return_route"])
        except ValidationError as exc:
            context["error"]=exc.messages[0]
            return render(request,"people/private_image.html",context,status=400)
    return render(request,"people/private_image.html",context)


@never_cache
@require_http_methods(["GET"])
def person_merge_candidates(request,person_id):
    from tenancy.person_merge import candidates
    return render(request,"people/merge_candidates.html",candidates(raw_session(request),person_id,request.GET.get("q","")))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def person_merge_confirm(request,person_id,duplicate_id):
    from tenancy.person_merge import meta,preview,confirm
    raw=raw_session(request)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}} if request.method=="POST" else None
    context=meta(raw,person_id,duplicate_id,data)
    if request.method=="POST":
        form=context["form"]
        if form.is_valid():
            try:
                if request.POST.get("preview"):
                    pk=confirm(raw,person_id,duplicate_id,data,request.POST["preview"])
                    return redirect("external_people") if context["main_external"] else redirect("person_detail",person_id=pk)
                context["preview"]=preview(raw,person_id,duplicate_id,data)
            except ValidationError as exc:
                form.add_error(None,exc)
    return render(request,"people/merge_confirm.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def person_mistaken_view(request,person_id):
    from tenancy.mistaken_records import meta,MistakenForm,preview,confirm
    raw=raw_session(request)
    context=meta(raw,person_id)
    data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","preview"}}
    form=MistakenForm(data if request.method=="POST" else None)
    if request.method=="POST" and not context.get("error") and form.is_valid():
        try:
            if request.POST.get("preview"):
                kind=confirm(raw,person_id,data,request.POST["preview"])
                return redirect("external_people" if kind=="external" else "people_list")
            context["preview"]=preview(raw,person_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/mistaken.html",context)


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
def ministry_view(request):
    from tenancy.ministry import roster, pick_source, preview, confirm, preview_warning, confirm_warning
    raw = raw_session(request)
    context = roster(raw, history=request.GET.get("history") == "1", page=request.GET.get("page"), warning_page=request.GET.get("warning_page"))
    if request.method == "POST":
        if context["history"]:
            raise PermissionDenied()
        stage = request.POST.get("stage")
        try:
            if stage == "pick":
                context["matches"] = pick_source(raw, request.POST.get("q", ""))
                context["searched"] = True
            elif stage in ("warning_preview","warning_confirm"):
                key=request.POST.get("warning_id","")
                if not key.isascii() or not key.isdecimal() or len(key)>18:
                    raise ValidationError("Mã cảnh báo không hợp lệ.")
                data={k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","stage","warning_id","preview"}}
                if stage=="warning_confirm":
                    confirm_warning(raw,int(key),data,request.POST.get("preview",""))
                    return redirect("ministry")
                context["warning_preview"]=preview_warning(raw,int(key),data)
                context["warning_id"]=key
            elif stage in ("preview", "confirm"):
                operation = request.POST.get("operation")
                old = request.POST.get("assignment_id", "")
                if old and (not old.isascii() or not old.isdecimal() or len(old) > 18):
                    raise ValidationError("Mã chức vụ không hợp lệ.")
                assignment_id = int(old) if old else None
                data = {k: v for k, v in request.POST.items() if k not in {
                    "csrfmiddlewaretoken", "stage", "operation", "assignment_id", "preview"}}
                if stage == "confirm":
                    confirm(raw, operation, assignment_id, data, request.POST.get("preview", ""))
                    return redirect("ministry")
                context["preview"] = preview(raw, operation, assignment_id, data)
                context.update(operation=operation, assignment_id=old, confirmation_fields=data.items())
            else:
                raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["error"] = exc.messages[0]
            return render(request, "organization/ministry.html", context, status=400)
    return render(request, "organization/ministry.html", context)


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
def account_person_link_view(request, member_id):
    from tenancy.account_person_link import link_context, preview, confirm
    raw = raw_session(request)
    context = link_context(raw, member_id)
    if request.method == "POST":
        try:
            stage = request.POST.get("stage")
            if stage == "pick":
                context = link_context(raw, member_id, request.POST.get("q",""))
            elif stage in ("preview","confirm"):
                data = {k:v for k,v in request.POST.items() if k not in {"csrfmiddlewaretoken","stage","preview"}}
                data["member_id"] = member_id
                if stage == "confirm":
                    confirm(raw,data,request.POST.get("preview",""))
                    return redirect("account_person_link",member_id=member_id)
                context["preview"] = preview(raw,data)
                context["confirmation_fields"] = [(k,v) for k,v in data.items() if k!="member_id"]
            else:
                raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["error"] = exc.messages[0]
            return render(request,"accounts/person_link.html",context,status=400)
    return render(request,"accounts/person_link.html",context)

@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def leadership_view(request):
    import json
    from tenancy import church_leadership as service
    raw=raw_session(request)
    context=service.leadership_roster(raw,history=request.GET.get("history")=="1",
        page=request.GET.get("page"),office_page=request.GET.get("office_page"),
        term_page=request.GET.get("term_page"),warning_page=request.GET.get("warning_page"))
    if request.method=="POST":
        if context["history"]:
            raise PermissionDenied()
        stage=request.POST.get("stage")
        try:
            if stage=="pick":
                context["source_q"]=request.POST.get("q","")[:12550]
                context["matches"]=service.pick_deacons(raw,request.POST.get("q",""))
                context["searched"]=True
            elif stage in ("preview","confirm"):
                operation=request.POST.get("operation","")
                old=request.POST.get("target_id","")
                if old and (not old.isascii() or not old.isdecimal() or len(old)>18 or int(old)<1):
                    raise ValidationError("Mã chức vụ không hợp lệ.")
                target=int(old) if old else None
                data={k:v for k,v in request.POST.items() if k not in
                    {"csrfmiddlewaretoken","stage","operation","target_id","preview","new_role","batch_role","office_role","renew_member","renew_role","source_q"}}
                if stage=="preview":
                    if operation=="elect":
                        data["people"]=" ".join(request.POST.getlist("people"))
                    if operation=="batch_office":
                        rows=[]
                        for value in request.POST.getlist("batch_role"):
                            parts=value.split("|",2)
                            if len(parts)!=3:
                                raise ValidationError("Dòng chức danh không hợp lệ.")
                            rows.append(dict(deacon_id=parts[0],kind=parts[1],title=parts[2]))
                        data["rows"]=json.dumps(rows,ensure_ascii=False)
                    if operation=="batch_renew":
                        rows={}
                        for value in request.POST.getlist("renew_member"):
                            if not value.isascii() or not value.isdecimal() or len(value)>18 or int(value)<1 or int(value) in rows:
                                raise ValidationError("Danh sách Chấp sự không hợp lệ.")
                            rows[int(value)]={"deacon_id":int(value),"offices":[]}
                        for value in request.POST.getlist("renew_role"):
                            parts=value.split("|",2)
                            if len(parts)!=3 or not parts[0].isascii() or not parts[0].isdecimal() or len(parts[0])>18 or int(parts[0]) not in rows:
                                raise ValidationError("Chọn gia hạn Chấp sự trước khi chọn chức danh mới.")
                            rows[int(parts[0])]["offices"].append(dict(kind=parts[1],title=parts[2]))
                        data["rows"]=json.dumps(list(rows.values()),ensure_ascii=False)
                    if operation=="change_office":
                        parts=request.POST.get("office_role","").split("|",1)
                        if len(parts)!=2:
                            raise ValidationError("Chọn chức danh mới.")
                        data.update(kind=parts[0],title=parts[1])
                    if operation=="renew":
                        roles=[]
                        for value in request.POST.getlist("new_role"):
                            if value.startswith("additional:"):
                                roles.append({"kind":"additional","title":value[len("additional:"):]})
                            else:
                                roles.append({"kind":value})
                        data["offices"]=json.dumps(roles,ensure_ascii=False)
                    if operation=="warning":
                        if target is None:
                            raise ValidationError("Chọn cảnh báo.")
                        result=service.preview_warning(raw,target,data)
                    elif operation=="batch_office":
                        if target is not None:
                            raise ValidationError("Không chọn chức vụ cũ khi ghi hàng loạt.")
                        result=service.preview_office_batch(raw,data)
                    elif operation=="batch_renew":
                        if target is not None:
                            raise ValidationError("Không chọn chức vụ cũ riêng khi gia hạn hàng loạt.")
                        result=service.preview_renewal_batch(raw,data)
                    else:
                        result=service.preview(raw,operation,target,data)
                    context.update(preview=result,operation=operation,target_id=old,
                        source_q=request.POST.get("source_q","")[:12550] if operation=="elect" else "",
                        confirmation_fields=list(data.items()))
                else:
                    if operation=="warning":
                        if target is None:
                            raise ValidationError("Chọn cảnh báo.")
                        service.confirm_warning(raw,target,data,request.POST.get("preview",""))
                    elif operation=="batch_office":
                        if target is not None:
                            raise ValidationError("Không chọn chức vụ cũ khi ghi hàng loạt.")
                        service.confirm_office_batch(raw,data,request.POST.get("preview",""))
                    elif operation=="batch_renew":
                        if target is not None:
                            raise ValidationError("Không chọn chức vụ cũ riêng khi gia hạn hàng loạt.")
                        service.confirm_renewal_batch(raw,data,request.POST.get("preview",""))
                    else:
                        service.confirm(raw,operation,target,data,request.POST.get("preview",""))
                    return redirect("leadership")
            else:
                raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["errors"]=exc.messages
            # Reflect only submitted editable values, never a previous proof or
            # an unverified source name. The service must validate a new preview.
            op=request.POST.get("operation","")
            retry={"operation":op,"target":request.POST.get("target_id","")[:18],
                "deacon_id":request.POST.get("deacon_id","")[:18]}
            for field in ("term_id","effective_on","elected","kind","title","office_role",
                          "name","starts_on","expected_end","notice_on","note","resolution"):
                retry[field]=request.POST.get(field,"")[:2000]
            for field in ("people","batch_role","renew_member","renew_role","new_role"):
                retry[field]=[value[:300] for value in request.POST.getlist(field)[:100]]
            if stage=="confirm":
                # Confirmation carries normalized JSON rather than checkboxes.
                # Recover only known fields with bounded, typed structures.
                try:
                    if op in ("batch_office","batch_renew"):
                        rows=json.loads(request.POST.get("rows",""))
                        if isinstance(rows,list) and len(rows)<=100:
                            for row in rows:
                                if not isinstance(row,dict):
                                    continue
                                pk=str(row.get("deacon_id",""))[:18]
                                if op=="batch_renew":
                                    retry["renew_member"].append(pk)
                                    roles=row.get("offices",[])
                                else:
                                    roles=[row]
                                if isinstance(roles,list):
                                    for role in roles[:100]:
                                        if isinstance(role,dict):
                                            key=pk+"|"+str(role.get("kind",""))[:20]+"|"+str(role.get("title",""))[:250]
                                            retry["renew_role" if op=="batch_renew" else "batch_role"].append(key)
                    if op=="renew":
                        roles=json.loads(request.POST.get("offices",""))
                        if isinstance(roles,list):
                            retry["new_role"]=[("additional:"+str(role.get("title",""))[:250])
                                if role.get("kind")=="additional" else str(role.get("kind",""))[:20]
                                for role in roles[:100] if isinstance(role,dict)]
                    if op=="change_office":
                        retry["office_role"]=retry["kind"]+"|"+retry["title"]
                    if op=="elect":
                        retry["people"]=request.POST.get("people","")[:5000].split()[:100]
                except (ValueError,TypeError):
                    pass
            context["retry"]=retry
            if stage=="pick":
                context["source_q"]=request.POST.get("q","")[:12550]
            elif op=="elect" and context["can_choose"]:
                context["source_q"]=request.POST.get("source_q","")[:12550]
                if context["source_q"]:
                    try:
                        context["matches"]=service.pick_deacons(raw,context["source_q"])
                        context["searched"]=True
                    except ValidationError:
                        pass
            return render(request,"organization/leadership.html",context,status=400)
    return render(request,"organization/leadership.html",context)



@never_cache
@require_http_methods(["GET","POST"])
def unit_leadership_view(request,unit_id):
    from tenancy import unit_offices as service
    raw=raw_session(request)
    history=request.GET.get("history")=="1"
    context=service.roster(raw,unit_id,history=history,page=request.GET.get("page"))
    if context["can_review"]:
        context["warnings"]=service.warning_rows(raw,unit_id,history=history,page=request.GET.get("warning_page"))
    if request.method=="POST":
        if history:
            raise PermissionDenied()
        stage=request.POST.get("stage")
        op=request.POST.get("operation","")
        target_text=request.POST.get("target_id","")
        q=request.POST.get("source_q","")[:12550]
        context["source_q"]=q
        try:
            if stage=="pick":
                context["source_q"]=request.POST.get("q","")[:12550]
                context["matches"]=service.pick_sources(raw,unit_id,request.POST.get("q",""))
                context["searched"]=True
            elif stage in ("preview","confirm"):
                if target_text and (not target_text.isascii() or not target_text.isdecimal() or
                        len(target_text)>19 or not 0<int(target_text)<2**63):
                    raise ValidationError("Mã chức vụ không hợp lệ.")
                target=int(target_text) if target_text else None
                data={k:value for k,value in request.POST.items() if k not in
                    {"csrfmiddlewaretoken","stage","operation","target_id","preview","source_q","role_choice"}}
                if stage=="preview" and op in ("assign","change","replace"):
                    parts=request.POST.get("role_choice","").split("|",1)
                    if len(parts)!=2:
                        raise ValidationError("Chọn chức danh.")
                    data.update(kind=parts[0],name=parts[1])
                if op=="warning" and target is None:
                    raise ValidationError("Chọn cảnh báo.")
                if stage=="preview":
                    result=(service.preview_warning(raw,unit_id,target,data) if op=="warning" else
                        service.preview(raw,unit_id,op,target,data))
                    context.update(preview=result,operation=op,target_id=target_text,confirmation_fields=list(data.items()))
                    if q and context["can_choose"]:
                        try:
                            context["matches"]=service.pick_sources(raw,unit_id,q)
                            context["searched"]=True
                        except ValidationError:
                            pass
                else:
                    if op=="warning":
                        service.confirm_warning(raw,unit_id,target,data,request.POST.get("preview",""))
                    else:
                        service.confirm(raw,unit_id,op,target,data,request.POST.get("preview",""))
                    return redirect("unit_leadership",unit_id=unit_id)
            else:
                raise ValidationError("Thao tác không hợp lệ.")
        except ValidationError as exc:
            context["errors"]=exc.messages
            retry={k:request.POST.get(k,"")[:500] for k in
                ("person_id","kind","name","effective_on","resolution","role_choice")}
            retry.update(operation=op,target=target_text[:19])
            if stage=="confirm" and op in ("assign","change","replace"):
                retry["role_choice"]=retry["kind"]+"|"+retry["name"]
            context["retry"]=retry
            if q and context["can_choose"]:
                try:
                    context["matches"]=service.pick_sources(raw,unit_id,q)
                    context["searched"]=True
                except ValidationError:
                    pass
            return render(request,"organization/unit_leadership.html",context,status=400)
    return render(request,"organization/unit_leadership.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def organization_disable(request,unit_id,subgroup_id=None):
    from tenancy.organization import (authorized,can,closure_blockers,DisableUnitForm,
        preview_disable_unit,confirm_disable_unit,preview_disable_subgroup,confirm_disable_subgroup)
    from tenancy.models import Subgroup
    from django.utils import timezone
    raw=raw_session(request)
    with authorized(raw,["org.view","org.update","org.disable"],unit_id=unit_id) as (principal,unit):
        if not all(can(principal,a) for a in ("org.view","org.update","org.disable")):
            raise PermissionDenied()
        group=None
        if subgroup_id is not None:
            group=Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,pk=subgroup_id,active=True).first()
            if not group:
                raise PermissionDenied()
        blockers=closure_blockers(principal,unit,group)
        name=group.name if group else unit.name
        kind=unit.kind
    form=DisableUnitForm(request.POST if request.method=="POST" else None,initial={"effective_on":timezone.localdate()})
    preview=None
    if request.method=="POST":
        if set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}:
            raise PermissionDenied()
        if form.is_valid():
            data={key:request.POST[key] for key in form.fields}
            args=(raw,unit_id,subgroup_id,data) if subgroup_id is not None else (raw,unit_id,data)
            try:
                if request.POST.get("preview"):
                    (confirm_disable_subgroup if subgroup_id is not None else confirm_disable_unit)(*args,request.POST["preview"])
                    if subgroup_id is not None:
                        return redirect("department_detail",department_id=unit_id)
                    return redirect("organization_unit_detail",unit_id=unit_id)
                preview=(preview_disable_subgroup if subgroup_id is not None else preview_disable_unit)(*args)
                blockers=preview["blockers"]
            except ValidationError as exc:
                form.add_error(None,exc)
    return render(request,"organization/disable.html",{"form":form,"name":name,"is_subgroup":subgroup_id is not None,
        "blockers":blockers,"preview":preview,"unit_id":unit_id,"kind":kind},
        status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def department_age_retire(request,department_id,subgroup_id=None):
    from tenancy.departments import (department_detail,RetireAgeRuleForm,
        preview_retire_age_rule,confirm_retire_age_rule)
    raw=raw_session(request)
    detail=department_detail(raw,department_id)
    if not detail["can_retire_rule"]:
        raise PermissionDenied()
    target=detail if subgroup_id is None else next((g for g in detail["groups"] if g["id"]==subgroup_id),None)
    if not target or target["mode"]!="age":
        raise PermissionDenied()
    form=RetireAgeRuleForm(request.POST if request.method=="POST" else None)
    preview=None
    if request.method=="POST":
        if set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}:
            raise PermissionDenied()
        if form.is_valid():
            try:
                if request.POST.get("preview"):
                    confirm_retire_age_rule(raw,department_id,subgroup_id,form.cleaned_data,request.POST["preview"])
                    return redirect("department_detail",department_id=department_id)
                preview=preview_retire_age_rule(raw,department_id,subgroup_id,form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None,exc)
    return render(request,"organization/age_retire.html",{"form":form,"preview":preview,
        "name":target["name"],"is_subgroup":subgroup_id is not None,"department_id":department_id},
        status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET"])
def base_closed_history_list(request,unit_id):
    from tenancy.base_attendance import closed_attendance_list
    return render(request,"organization/base_closed_history.html",
                  closed_attendance_list(raw_session(request),unit_id,request.GET.get("page")))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def organization_delete_unused(request,unit_id):
    from tenancy.organization import (authorized,can,DeleteUnusedUnitForm,
        preview_delete_unused_unit,confirm_delete_unused_unit)
    raw=raw_session(request)
    with authorized(raw,["org.view","org.delete"],unit_id=unit_id) as (principal,unit):
        if unit.kind not in ("cp","bn") or not all(can(principal,a) for a in ("org.view","org.delete")):
            raise PermissionDenied()
        name=unit.name
    form=DeleteUnusedUnitForm(request.POST if request.method=="POST" else None)
    preview=None
    if request.method=="POST":
        if set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}:
            raise PermissionDenied()
        if form.is_valid():
            try:
                if request.POST.get("preview"):
                    confirm_delete_unused_unit(raw,unit_id,form.cleaned_data,request.POST["preview"])
                    return redirect("organization_units")
                preview=preview_delete_unused_unit(raw,unit_id,form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None,exc)
    return render(request,"organization/delete_unused.html",{"form":form,"preview":preview,"name":name,"unit_id":unit_id},
        status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET"])
def reports_membership_detail_view(request):
    from django import forms
    from urllib.parse import urlencode
    from tenancy.statistics import membership_detail
    class DetailFilter(forms.Form):
        kind=forms.ChoiceField(choices=[("cp","CP"),("bn","BN")])
        scope=forms.CharField(max_length=19)
        day=forms.DateField()
        state=forms.ChoiceField(required=False,choices=[(v,v) for v in ("active","inactive","deceased","all")])
        metric=forms.ChoiceField(required=False,choices=[(v,v) for v in ("members","primary","supplement","unassigned","subgroup")])
        subgroup=forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
        gender=forms.ChoiceField(required=False,choices=[("",""),("male","Nam"),("female","Nữ")])
        age_min=forms.IntegerField(required=False,min_value=0,max_value=9999)
        age_max=forms.IntegerField(required=False,min_value=0,max_value=9999)
        new_believer=forms.ChoiceField(required=False,choices=[("",""),("yes","Có"),("no","Không")])
        page=forms.IntegerField(required=False,min_value=1)
    if any(key not in DetailFilter.base_fields or len(request.GET.getlist(key))!=1 for key in request.GET):
        raise PermissionDenied()
    form=DetailFilter(request.GET)
    if not form.is_valid():
        return HttpResponse("Bộ lọc chi tiết không hợp lệ.",status=400)
    with account_access(raw_session(request)) as principal:
        values=dict(form.cleaned_data)
        values["selection"]=values.pop("scope")
        values["state"]=values["state"] or "active"
        values["metric"]=values["metric"] or "members"
        try:
            detail=membership_detail(principal,**values)
        except ValidationError:
            return HttpResponse("Bộ lọc hoặc dữ liệu chi tiết không hợp lệ.",status=400)
    detail["query"]=urlencode([(k,v) for k,v in request.GET.items() if k!="page"])
    back={"group":"Chi Phái" if detail["kind"]=="cp" else "Ban Ngành và Ban con",
        "scope":"all" if detail["kind"]=="cp" else detail["selection"],
        "day":detail["as_of"],"state":detail["state"],**detail["filters"]}
    detail["back_query"]=urlencode({k:v for k,v in back.items() if v is not None and v!=""})
    return render(request,"accounts/report_membership_detail.html",{"detail":detail})


@never_cache
@require_http_methods(["GET"])
def reports_family_detail_view(request):
    from django import forms
    from urllib.parse import urlencode
    from tenancy.families import family_report_detail
    class DetailFilter(forms.Form):
        scope=forms.CharField(max_length=20)
        day=forms.DateField()
        state=forms.ChoiceField(required=False,choices=[(v,v) for v in ("active","inactive","deceased","all","base")])
        gender=forms.ChoiceField(required=False,choices=[("",""),("male","Nam"),("female","Nữ")])
        age_min=forms.IntegerField(required=False,min_value=0,max_value=9999)
        age_max=forms.IntegerField(required=False,min_value=0,max_value=9999)
        new_believer=forms.ChoiceField(required=False,choices=[("",""),("yes","Có"),("no","Không")])
        metric=forms.ChoiceField(required=False,choices=[(v,v) for v in ("","yes","no","unknown","missing","declared")])
        page=forms.IntegerField(required=False,min_value=1)
    if any(key not in DetailFilter.base_fields or len(request.GET.getlist(key))!=1 for key in request.GET):
        raise PermissionDenied()
    form=DetailFilter(request.GET)
    if not form.is_valid():
        return HttpResponse("Bộ lọc chi tiết không hợp lệ.",status=400)
    values=dict(form.cleaned_data)
    scope=values["scope"]
    if scope not in ("church","outside"):
        if not scope.isascii() or not scope.isdigit() or not 0<int(scope)<=9223372036854775807:
            raise PermissionDenied()
        values["scope"]=int(scope)
    with account_access(raw_session(request)) as principal:
        try:
            detail=family_report_detail(principal,**values)
        except ValidationError:
            return HttpResponse("Bộ lọc hoặc dữ liệu chi tiết không hợp lệ.",status=400)
    detail["query"]=urlencode([(k,v) for k,v in request.GET.items() if k!="page"])
    back={"scope":detail["scope"] if type(detail["scope"]) is int or detail["scope"]=="outside" else "all","group":"Gia đình",
          "day":detail["as_of"],"state":"active" if detail["state"]=="base" else detail["state"],**detail["filters"]}
    detail["back_query"]=urlencode({k:v for k,v in back.items() if v is not None and v!=""})
    return render(request,"accounts/report_family_detail.html",{"detail":detail})


def _reports_form(data, choices):
    from django import forms
    class ReportFilter(forms.Form):
        scope = forms.ChoiceField(label="Phạm vi", choices=choices)
        day = forms.DateField(label="Ngày thống kê",widget=forms.DateInput(attrs={"type":"date"}))
        group = forms.ChoiceField(label="Nhóm báo cáo",required=False,choices=[
            ("all","Tổng quan"),*[(v,v) for v in ("Tín Hữu","Nhân khẩu và mới tin Chúa","Chi Phái",
                "Ban Ngành và Ban con","Tiễn–Đón","Hội Nhánh và Điểm Nhóm","Nhân sự điều hành","Gia đình","Tài chính")]])
        state = forms.ChoiceField(label="Trạng thái",required=False,choices=[
            ("active","Đang sinh hoạt"),("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("all","Mọi trạng thái")])
        gender = forms.ChoiceField(label="Giới tính",required=False,choices=[("","Tất cả"),("male","Nam"),("female","Nữ")])
        age_min = forms.IntegerField(label="Tuổi từ",required=False,min_value=0,max_value=9999)
        age_max = forms.IntegerField(label="Tuổi đến",required=False,min_value=0,max_value=9999)
        new_believer = forms.ChoiceField(label="Mới tin Chúa",required=False,choices=[("","Tất cả"),("yes","Có"),("no","Không")])
        capacity = forms.ChoiceField(label="Tư cách tại cơ sở",required=False,choices=[("","Tất cả"),("official","Chính thức"),("external","Bên ngoài")])
        finance_period = forms.ChoiceField(label="Kỳ tài chính",required=False,choices=[("","Mặc định tháng đến ngày thống kê"),("month","Tháng đến ngày thống kê"),("quarter","Quý đến ngày thống kê"),("year","Năm đến ngày thống kê"),("range","Khoảng tùy chỉnh")])
        finance_start = forms.DateField(label="Tài chính từ ngày (tùy chỉnh)",required=False,widget=forms.DateInput(attrs={"type":"date"}))
        finance_end = forms.DateField(label="Tài chính đến ngày (tùy chỉnh)",required=False,widget=forms.DateInput(attrs={"type":"date"}))
        leadership_role = forms.ChoiceField(label="Chức vụ điều hành",required=False,choices=[("","Tất cả"),("pastor","Quản nhiệm"),("assistant","Phụ tá"),("staff","Nhân sự"),("secretary","Thư ký"),("treasurer","Thủ quỹ"),("head","Trưởng / Người phụ trách"),("additional","Chức danh bổ sung")])
        leadership_form = forms.ChoiceField(label="Hình thức phục vụ Mục vụ",required=False,choices=[("","Tất cả"),("unknown","Chưa khai báo"),("full_time","Toàn thời gian"),("part_time","Bán thời gian"),("volunteer","Tình nguyện")])
        leadership_warning = forms.ChoiceField(label="Tình trạng cảnh báo điều hành",required=False,choices=[("","Mặc định chưa xử lý"),("pending","Chưa xử lý"),("resolved","Đã xử lý")])
        leadership_start = forms.DateField(label="Điều hành từ ngày (so sánh đầu kỳ)",required=False,widget=forms.DateInput(attrs={"type":"date"}))
        prayer_start = forms.DateField(label="Cầu nguyện từ ngày",required=False,widget=forms.DateInput(attrs={"type":"date"}))
        prayer_end = forms.DateField(label="Cầu nguyện đến ngày",required=False,widget=forms.DateInput(attrs={"type":"date"}))
    if any(key not in ReportFilter.base_fields and key!="csrfmiddlewaretoken" or len(data.getlist(key))!=1 for key in data):
        raise PermissionDenied()
    values=data.copy()
    values.setdefault("scope","all")
    values.setdefault("day",timezone.localdate().isoformat())
    values.setdefault("group","all")
    values.setdefault("state","active")
    if values["scope"] not in dict(choices):
        raise PermissionDenied()
    return ReportFilter(values)


def _dashboard_from_form(principal, form):
    from tenancy.statistics import report_dashboard
    data=dict(form.cleaned_data)
    day=data.pop("day")
    selection=data.pop("scope")
    data["group"]=data["group"] or "all"
    data["state"]=data["state"] or "active"
    return report_dashboard(principal,day,selection=selection,**data)


@never_cache
@require_http_methods(["GET"])
def reports_view(request):
    from tenancy.statistics import dashboard_choices, dashboard_export_allowed
    with account_access(raw_session(request)) as principal:
        choices=dashboard_choices(principal)
        if not choices:
            raise PermissionDenied()
        form=_reports_form(request.GET,choices)
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"form":form}
        if not form.is_valid():
            return render(request,"accounts/reports.html",context,status=400)
        try:
            dashboard=_dashboard_from_form(principal,form)
            context.update(dashboard=dashboard,can_export=dashboard_export_allowed(principal,dashboard))
            context["export_fields"]=[(key,form[key].value()) for key in form.fields]
        except ValidationError as exc:
            form.add_error(None,exc)
            return render(request,"accounts/reports.html",context,status=400)
    return render(request,"accounts/reports.html",context)


@never_cache
@require_POST
@sensitive_post_parameters()
def reports_export_view(request):
    from tenancy.statistics import dashboard_choices, export_dashboard
    with account_access(raw_session(request)) as principal:
        choices=dashboard_choices(principal)
        if not choices:
            raise PermissionDenied()
        form=_reports_form(request.POST,choices)
        if not form.is_valid():
            return HttpResponse("Bộ lọc không hợp lệ.",status=400)
        try:
            dashboard=_dashboard_from_form(principal,form)
            payload=export_dashboard(principal,dashboard)
        except ValidationError:
            return HttpResponse("Bộ lọc hoặc dữ liệu báo cáo không hợp lệ.",status=400)
    response=HttpResponse(payload,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"]='attachment; filename="bao-cao-tong-hop.xlsx"'
    response["X-Content-Type-Options"]="nosniff"
    response["Referrer-Policy"]="no-referrer"
    return response


@never_cache
@require_http_methods(["GET"])
def reports_leadership_detail_view(request):
    from django import forms
    from urllib.parse import urlencode
    from tenancy.statistics import leadership_detail
    class DetailFilter(forms.Form):
        day = forms.DateField()
        kind = forms.ChoiceField(choices=[(v,v) for v in ("ministry","bcs","bts","unit")])
        unit_id = forms.IntegerField(required=False,min_value=1,max_value=9223372036854775807)
        leadership_role = forms.ChoiceField(label="Chức vụ điều hành",required=False,choices=[("","Tất cả"),("pastor","Quản nhiệm"),("assistant","Phụ tá"),("staff","Nhân sự"),("secretary","Thư ký"),("treasurer","Thủ quỹ"),("head","Trưởng / Người phụ trách"),("additional","Chức danh bổ sung")])
        leadership_form = forms.ChoiceField(label="Hình thức phục vụ Mục vụ",required=False,choices=[("","Tất cả"),("unknown","Chưa khai báo"),("full_time","Toàn thời gian"),("part_time","Bán thời gian"),("volunteer","Tình nguyện")])
        page = forms.IntegerField(required=False,min_value=1)
    if any(key not in DetailFilter.base_fields or len(request.GET.getlist(key))!=1 for key in request.GET):
        raise PermissionDenied()
    form=DetailFilter(request.GET)
    if not form.is_valid():
        return HttpResponse("Bộ lọc chi tiết không hợp lệ.",status=400)
    with account_access(raw_session(request)) as principal:
        try:
            detail=leadership_detail(principal,**form.cleaned_data)
        except ValidationError:
            return HttpResponse("Bộ lọc hoặc dữ liệu chi tiết không hợp lệ.",status=400)
    detail["query"]=urlencode([(k,v) for k,v in request.GET.items() if k!="page"])
    detail["back_query"]=urlencode({"scope":detail["unit_id"] or "all","group":"Nhân sự điều hành","day":detail["as_of"],"leadership_role":detail["leadership_role"],"leadership_form":detail["leadership_form"]})
    return render(request,"accounts/report_leadership_detail.html",{"detail":detail})


@never_cache
@require_http_methods(["GET"])
def reports_population_detail_view(request):
    from django import forms
    from tenancy.statistics import population_detail
    if any(key not in ("scope","day","state","page") or len(request.GET.getlist(key))!=1 for key in request.GET):
        raise PermissionDenied()
    with account_access(raw_session(request)) as principal:
        try:
            day=forms.DateField().clean(request.GET.get("day",timezone.localdate().isoformat()))
            detail=population_detail(principal,day,selection=request.GET.get("scope","all"),
                state=request.GET.get("state","all"),page=request.GET.get("page"))
        except ValidationError:
            return HttpResponse("Bộ lọc chi tiết không hợp lệ.",status=400)
    return render(request,"accounts/report_population_detail.html",{"detail":detail})


@never_cache
@require_http_methods(["GET"])
def reports_base_detail_view(request):
    from django import forms
    from urllib.parse import urlencode
    from tenancy.statistics import base_detail
    class BaseDetailFilter(forms.Form):
        unit_id=forms.IntegerField(min_value=1,max_value=9223372036854775807)
        day=forms.DateField()
        state=forms.ChoiceField(required=False,choices=[("active","Đang sinh hoạt"),("inactive","Ngưng sinh hoạt")])
        capacity=forms.ChoiceField(required=False,choices=[("","Tất cả"),("official","Chính thức"),("external","Bên ngoài")])
        gender=forms.ChoiceField(required=False,choices=[("","Tất cả"),("male","Nam"),("female","Nữ")])
        age_min=forms.IntegerField(required=False,min_value=0,max_value=9999)
        age_max=forms.IntegerField(required=False,min_value=0,max_value=9999)
        page=forms.IntegerField(required=False,min_value=1)
    if any(key not in BaseDetailFilter.base_fields or len(request.GET.getlist(key))!=1 for key in request.GET):
        raise PermissionDenied()
    form=BaseDetailFilter(request.GET)
    if not form.is_valid():
        return HttpResponse("Bộ lọc chi tiết không hợp lệ.",status=400)
    with account_access(raw_session(request)) as principal:
        values=dict(form.cleaned_data)
        values["state"]=values["state"] or "active"
        try:
            detail=base_detail(principal,**values)
        except ValidationError:
            return HttpResponse("Bộ lọc hoặc dữ liệu chi tiết không hợp lệ.",status=400)
    detail["query"]=urlencode([(k,v) for k,v in request.GET.items() if k!="page"])
    back={"group":"Hội Nhánh và Điểm Nhóm","scope":detail["unit_id"],"day":detail["as_of"],
          **{k:detail[k] for k in ("state","capacity","gender","age_min","age_max")}}
    detail["back_query"]=urlencode({k:v for k,v in back.items() if v not in ("",None)})
    return render(request,"accounts/report_base_detail.html",{"detail":detail})
