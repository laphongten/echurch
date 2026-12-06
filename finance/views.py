"""DEV-04 settings UI: exact grants and existing preview/confirm services."""
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists, require_finance_identity, require_scoped_permission
from .models import Fund, FinCategory
from .services import (OpeningForm, CategoryForm, NewCategoryForm, SeasonForm,
                       preview, confirm, preview_season, confirm_season, writable,
                       fund_state, category_state, action_for)


def write_allowed(principal, fund, action):
    try:
        require_finance_identity(principal, fund, action)
    except PermissionDenied:
        return False
    return writable(fund) and permission_tuple_exists(principal, Scope("fund", fund.pk), action)


def season_allowed(principal):
    try:
        require_scoped_permission(principal, Scope("church", principal.tenant_id),
                                  "finance.fund_create", business_guard=lambda tenant: True)
        return True
    except PermissionDenied:
        return False


def settings_rows(principal):
    rows = []
    for fund in Fund.objects.filter(tenant_id=principal.tenant_id).select_related("unit").order_by("kind", "pk"):
        scope = Scope("fund", fund.pk)
        view = permission_tuple_exists(principal, scope, "finance.view")
        opening = write_allowed(principal, fund, "finance.opening_adjust")
        category = write_allowed(principal, fund, "finance.category")
        if not (view or opening or category):
            continue
        row = {"id": fund.pk, "name": fund.name, "kind": fund.get_kind_display(),
               "unit": fund.unit.name if fund.unit_id else "Hội Thánh",
               "state": fund.get_state_display(), "opening": opening, "category": category}
        if view or opening:
            row.update(start_date=fund.start_date, opening_amount=fund.opening_amount, show_opening=True)
        if view or category:
            row["categories"] = [category_state(item) for item in FinCategory.objects.filter(
                tenant_id=principal.tenant_id, fund=fund).order_by("kind", "position", "pk")]
        rows.append(row)
    return rows


@never_cache
@require_http_methods(["GET"])
def finance_settings(request):
    with account_access(raw_session(request)) as principal:
        rows = settings_rows(principal)
        create = season_allowed(principal)
        if not rows and not create:
            raise PermissionDenied()
        church = Tenant.objects.get(pk=principal.tenant_id).name
    return render(request, "finance/settings.html", {"church": church, "funds": rows, "can_create": create})


PREVIEW_LABELS = {"name": "Tên", "kind": "Loại", "start_date": "Ngày bắt đầu",
                  "expected_end": "Ngày kết thúc dự kiến", "opening_amount": "Số dư khởi tạo (VNĐ)",
                  "opening_note": "Ghi chú", "position": "Thứ tự", "active": "Đang sử dụng"}


def preview_rows(result, operation):
    keys = {"opening": ("start_date", "opening_amount", "opening_note"),
            "category_create": ("name", "kind", "position", "active"),
            "category_update": ("name", "position", "active"),
            "category_delete": ("name", "kind", "position", "active"),
            "season_create": ("name", "start_date", "expected_end", "opening_amount")}[operation]
    return [{"label": PREVIEW_LABELS[key], "before": result.get("before", {}).get(key),
             "after": result.get("after", {}).get(key)} for key in keys]


OPERATIONS = {"opening": (OpeningForm, "Khai báo số dư khởi tạo"),
              "category_create": (NewCategoryForm, "Thêm danh mục"),
              "category_update": (CategoryForm, "Sửa danh mục"),
              "category_delete": (forms.Form, "Xóa danh mục")}


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables("raw", "data", "result")
def finance_setup_change(request, fund_id, operation, category_id=None):
    if operation not in OPERATIONS:
        raise PermissionDenied()
    if (operation in ("category_update", "category_delete")) != (category_id is not None):
        raise PermissionDenied()
    raw = raw_session(request)
    form_class, title = OPERATIONS[operation]
    with account_access(raw) as principal:
        fund = Fund.objects.filter(tenant_id=principal.tenant_id, pk=fund_id).first()
        if fund is None or not write_allowed(principal, fund, action_for(operation)):
            raise PermissionDenied()
        initial = {}
        if operation == "opening":
            state = fund_state(fund)
            initial = {key: state[key] for key in ("start_date", "opening_amount", "opening_note")}
        elif category_id is not None:
            row = FinCategory.objects.filter(tenant_id=principal.tenant_id, fund=fund, pk=category_id).first()
            if row is None:
                raise PermissionDenied()
            initial = category_state(row)
        context = {"church": Tenant.objects.get(pk=principal.tenant_id).name, "fund_name": fund.name,
                   "title": title, "operation": operation}
    data = {key: value for key, value in request.POST.items() if key not in ("csrfmiddlewaretoken", "preview")}
    if request.method == "POST" and any(len(request.POST.getlist(key)) != 1 for key in request.POST):
        raise PermissionDenied()
    form = form_class(data if request.method == "POST" else None, initial=initial)
    context["form"] = form
    if request.method == "POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                confirm(raw, fund_id, operation, data, request.POST["preview"], category_id=category_id)
                return redirect("finance_settings")
            result = preview(raw, fund_id, operation, data, category_id=category_id)
            context["preview"] = result
            context["changes"] = preview_rows(result, operation)
        except ValidationError as exc:
            form.add_error(None, exc)
            return render(request, "finance/setup_change.html", context, status=400)
    return render(request, "finance/setup_change.html", context,
                  status=400 if request.method == "POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables("raw", "data", "result")
def finance_season_create(request):
    raw = raw_session(request)
    with account_access(raw) as principal:
        if not season_allowed(principal):
            raise PermissionDenied()
        tenant_id = principal.tenant_id
        church = Tenant.objects.get(pk=tenant_id).name
    if request.method == "POST" and any(len(request.POST.getlist(key)) != 1 for key in request.POST):
        raise PermissionDenied()
    data = {key: value for key, value in request.POST.items() if key not in ("csrfmiddlewaretoken", "preview")}
    form = SeasonForm(data if request.method == "POST" else None)
    context = {"church": church, "title": "Tạo quỹ phát sinh", "form": form}
    if request.method == "POST" and form.is_valid():
        try:
            if request.POST.get("preview"):
                confirm_season(raw, tenant_id, data, request.POST["preview"])
                return redirect("finance_settings")
            result = preview_season(raw, tenant_id, data)
            context["preview"] = result
            context["changes"] = preview_rows(result, "season_create")
        except ValidationError as exc:
            form.add_error(None, exc)
            return render(request, "finance/setup_change.html", context, status=400)
    return render(request, "finance/setup_change.html", context,
                  status=400 if request.method == "POST" and form.errors else 200)
