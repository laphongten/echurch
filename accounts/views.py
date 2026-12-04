"""Initial development UI. Only account administration overview is exposed."""
import smtplib

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables

from tenancy.access import account_access, session_state, tenant_access
from tenancy.context import require_runtime_role
from tenancy.models import PermissionGroup, Registration, Tenant
from tenancy.registration import verify_and_activate

from .forms import (FactorForm, LoginForm, RegistrationForm, TokenForm, ResetRequestForm,
                    NewPasswordForm, ProfileForm, ChangePasswordForm)
from .models import AuthChallenge, AuthSession, SecurityEvent, User
from .challenges import issue, reset_password
from .limits import request_limit
from .security import normalize_email
from .registration import register_account
from .sessions import login_password, logout, logout_all
from .totp import begin_enrollment, confirm_enrollment, verify_second_factor

COOKIE = "echurch_auth"
GENERIC = "Nếu yêu cầu hợp lệ, Hội Thánh sẽ được xác minh theo hướng dẫn gửi đến email."


def auth_cookie(response, token):
    response.set_cookie(COOKIE, token, max_age=86400, secure=settings.SESSION_COOKIE_SECURE,
                        httponly=True, samesite="Lax", path="/")
    return response


def raw_session(request):
    return request.COOKIES.get(COOKIE)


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
            form.add_error("token", "Yêu cầu không hợp lệ hoặc đã hết hạn.")
        else:
            message = ("Hội Thánh đã được kích hoạt. Đăng nhập để thiết lập xác thực hai bước."
                       if result.state == Registration.State.ACTIVATED else
                       "Yêu cầu đang chờ xác minh. Chưa có quyền truy cập Hội Thánh.")
            return render(request, "accounts/message.html", {"title": "Xác minh", "message": message})
    return render(request, "accounts/verify.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("password")
@sensitive_variables("raw")
def login(request):
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        # REMOTE_ADDR is the server peer. No trust in client-forwarded headers.
        raw = login_password(form.cleaned_data["email"], form.cleaned_data["password"],
                             request.META.get("REMOTE_ADDR"))
        state = None
        if raw:
            try:
                state = session_state(raw)
            except PermissionDenied:
                logout(raw)
        if state:
            SecurityEvent.objects.create(action="auth.password", result="success")
            return auth_cookie(redirect("home" if state == "ready" else "factor"), raw)
        SecurityEvent.objects.create(action="auth.password", result="denied")
        form.add_error(None, "Không thể đăng nhập. Kiểm tra thông tin hoặc thử lại sau.")
    return render(request, "accounts/login.html", {"form": form})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("code")
@sensitive_variables("raw", "secret", "code", "result")
def factor(request):
    raw = raw_session(request)
    if not raw:
        return redirect("login")
    try:
        state = session_state(raw)
    except PermissionDenied:
        return redirect("login")
    if state == "ready":
        return redirect("home")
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
                SecurityEvent.objects.create(action="auth.factor", result="success")
                if result.recovery_codes:
                    response = render(request, "accounts/recovery.html", {"codes": result.recovery_codes})
                else:
                    response = redirect("home")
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
    try:
        with tenant_access(raw, "access.view"):
            can_manage = True
    except PermissionDenied:
        can_manage = False
    return render(request, "accounts/home.html", {"church": name, "account": account, "can_manage": can_manage})


@never_cache
@require_http_methods(["GET"])
def access_overview(request):
    with tenant_access(raw_session(request), "access.view") as principal:
        name = Tenant.objects.get(pk=principal.tenant_id).name
        groups = list(PermissionGroup.objects.filter(active=True).values_list("name", flat=True))
    return render(request, "accounts/access.html", {"church": name, "groups": groups})

RESET_MESSAGE = "Nếu email đủ điều kiện, hướng dẫn đặt lại mật khẩu sẽ được gửi đến email đó."


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_variables("raw", "url")
def request_reset(request):
    form = ResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_runtime_role()
        email = normalize_email(form.cleaned_data["email"])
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
    return render(request, "accounts/profile.html", {"form": form, "church": name, "email": email})


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters("current_password", "password", "confirm_password")
def change_password(request):
    form = ChangePasswordForm(request.POST or None)
    with account_access(raw_session(request)) as principal:
        account = User.objects.get(pk=principal.account_id)
        if request.method == "POST" and form.is_valid():
            if not account.check_password(form.cleaned_data["current_password"]):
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
