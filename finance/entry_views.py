"""Ordinary entry UI; existing ledger services remain authoritative."""
import uuid

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists, require_scoped_permission
from .models import Fund, FinCategory, FundPeriod
from .ledger import (EntryForm, EditForm, ChangeForm, DONOR_FIELDS, entry_state,
                     preview_entry, confirm_entry, preview_change, confirm_change, change_action)
from .privacy import scoped_entry, donor_read, project_entry
from .services import writable
from .views import write_allowed


def create_allowed(principal, fund):
    return bool(fund.start_date and write_allowed(principal, fund, "finance.create"))


def can_open_entries(principal):
    return any(create_allowed(principal, fund) for fund in Fund.objects.filter(
        tenant_id=principal.tenant_id, start_date__isnull=False))


def entry_actions(principal, fund, row):
    scope = Scope("fund", fund.pk)
    unlocked = row["status"] == "effective" and not FundPeriod.objects.filter(
        tenant_id=principal.tenant_id, fund=fund, locked=True,
        month=row["event_date"][:7] + "-01").exists()
    return {"edit": unlocked and donor_read(principal, scope) and write_allowed(principal, fund, "finance.edit"),
            "cancel": unlocked and permission_tuple_exists(principal, scope, "finance.detail")
                      and write_allowed(principal, fund, "finance.cancel")}


def base_context(principal, fund):
    return {"church": Tenant.objects.get(pk=principal.tenant_id).name,
            "fund_id": fund.pk, "fund_name": fund.name,
            "unit_name": fund.unit.name if fund.unit_id else "Hội Thánh"}


@never_cache
@require_http_methods(["GET"])
def entry_funds(request):
    with account_access(raw_session(request)) as principal:
        rows = [{"id": fund.pk, "name": fund.name, "unit": fund.unit.name if fund.unit_id else "Hội Thánh"}
                for fund in Fund.objects.filter(tenant_id=principal.tenant_id,
                    start_date__isnull=False).select_related("unit").order_by("pk")
                if create_allowed(principal, fund)]
        if not rows:
            raise PermissionDenied()
        church = Tenant.objects.get(pk=principal.tenant_id).name
    return render(request, "finance/entry_funds.html", {"church": church, "funds": rows})


LABELS = {"event_date":"Ngày phát sinh", "category_id":"Danh mục", "amount":"Số tiền (VNĐ)",
          "method":"Hình thức", "content":"Nội dung", "note":"Ghi chú",
          "donor_kind":"Người dâng/nhận", "donor_person_id":"Mã hồ sơ Tín Hữu",
          "donor_name":"Tên người ngoài", "reason":"Lý do", "status":"Trạng thái", "version":"Phiên bản"}


def configure_form(form, categories, *, donor, edit=False):
    for key, field in form.fields.items():
        field.label = LABELS.get(key, field.label)
    for key in ("request_id", "kind", "expected_version"):
        if key in form.fields:
            form.fields[key].widget = forms.HiddenInput()
    if "event_date" in form.fields:
        form.fields["event_date"].widget = forms.DateInput(attrs={"type":"date"}, format="%Y-%m-%d")
        form.fields["event_date"].required = True
        form.fields["category_id"] = forms.TypedChoiceField(label=LABELS["category_id"],
            choices=[(row.pk, row.name + ("" if row.active else " (đã ngừng)")) for row in categories], coerce=int)
        form.fields["content"].widget = forms.Textarea(attrs={"rows":3})
        form.fields["note"].widget = forms.Textarea(attrs={"rows":2})
    if "reason" in form.fields:
        form.fields["reason"].widget = forms.Textarea(attrs={"rows":3})
    if not donor:
        for key in DONOR_FIELDS:
            form.fields.pop(key, None)
    elif edit:
        form.fields["replace_donor"] = forms.BooleanField(label="Thay đổi người dâng/nhận", required=False)
    return form


def post_data(request, form):
    if request.method != "POST":
        return None
    if request.FILES or any(key not in set(form.fields) | {"csrfmiddlewaretoken","preview"} or
                            len(request.POST.getlist(key)) != 1 for key in request.POST):
        raise PermissionDenied()
    return {key: request.POST[key] for key in form.fields if key in request.POST}


def render_form(request, context, form):
    context["form"] = form
    return render(request, "finance/entry_form.html", context,
                  status=400 if request.method == "POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context")
def entry_create_view(request, fund_id, kind):
    if kind not in ("income","expense"):
        raise PermissionDenied()
    raw = raw_session(request)
    scope = Scope("fund", fund_id)
    with account_access(raw) as principal:
        fund = require_scoped_permission(principal, scope, "finance.create",
                                         business_guard=lambda f: bool(f.start_date and writable(f)))
        donor = permission_tuple_exists(principal, scope, "finance.create", "donor")
        cats = list(FinCategory.objects.filter(tenant_id=principal.tenant_id,fund=fund,
                    kind=kind,active=True).order_by("position","pk"))
        context = dict(base_context(principal, fund), title="Ghi khoản thu" if kind=="income" else "Ghi khoản chi",
                       operation="create", can_report=any(permission_tuple_exists(principal,scope,a)
                                                          for a in ("finance.view","finance.monitor")))
    initial = {"request_id":uuid.uuid4(),"kind":kind,"event_date":timezone.localdate(),"method":"cash"}
    form = configure_form(EntryForm(request.POST if request.method=="POST" else None,initial=initial),cats,donor=donor)
    data = post_data(request,form)
    if data is not None and form.is_valid():
        if form.cleaned_data["kind"] != kind:
            raise PermissionDenied()
        try:
            if request.POST.get("preview"):
                confirm_entry(raw,fund_id,data,request.POST["preview"])
                return redirect("finance_entry_saved", fund_id=fund_id)
            context["preview"] = preview_entry(raw,fund_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    return render_form(request,context,form)


@never_cache
@require_http_methods(["GET"])
def entry_saved_view(request, fund_id):
    with account_access(raw_session(request)) as principal:
        fund = require_scoped_permission(principal,Scope("fund",fund_id),"finance.create",
                                         business_guard=lambda f: True)
        context = base_context(principal,fund)
        context["can_report"] = any(permission_tuple_exists(principal,Scope("fund",fund_id),a)
                                     for a in ("finance.view","finance.monitor"))
    return render(request,"finance/entry_saved.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context","initial")
def entry_change_view(request,fund_id,entry_id,operation):
    action = change_action(operation)
    raw = raw_session(request)
    scope = Scope("fund",fund_id)
    edit = operation=="edit"
    with account_access(raw) as principal:
        fund = require_scoped_permission(principal,scope,action,business_guard=writable)
        if not permission_tuple_exists(principal,scope,"finance.detail") or (edit and not donor_read(principal,scope)):
            raise PermissionDenied()
        entry = scoped_entry(principal,fund,entry_id)
        if entry.status!="effective":
            raise PermissionDenied()
        row = project_entry(entry_state(entry),allow_donor=donor_read(principal,scope))
        donor = edit and permission_tuple_exists(principal,scope,action,"donor")
        cats = list(FinCategory.objects.filter(tenant_id=principal.tenant_id,fund=fund,kind=entry.kind)
                    .filter(Q(active=True)|Q(pk=entry.category_id)).order_by("position","pk")) if edit else []
        context = dict(base_context(principal,fund),title="Sửa giao dịch" if edit else "Hủy giao dịch",
                       operation=operation,entry=row,
                       can_report=any(permission_tuple_exists(principal,scope,a)
                                      for a in ("finance.view","finance.monitor")))
        initial = {"expected_version":entry.version}
        if edit:
            initial.update({key:row[key] for key in ("event_date","category_id","amount","method","content","note")})
    form = configure_form((EditForm if edit else ChangeForm)(
        request.POST if request.method=="POST" else None,initial=initial),cats,donor=donor,edit=edit)
    data = post_data(request,form)
    if data is not None and form.is_valid():
        replace = form.cleaned_data.get("replace_donor",False)
        data.pop("replace_donor",None)
        if not replace:
            for key in DONOR_FIELDS:
                data.pop(key,None)
        try:
            if request.POST.get("preview"):
                confirm_change(raw,fund_id,entry_id,operation,data,request.POST["preview"])
                return redirect("finance_entry_detail",fund_id=fund_id,entry_id=entry_id)
            result = preview_change(raw,fund_id,entry_id,operation,data)
            context["preview"] = result
            context["changes"] = [{"label":LABELS[key],"before":result["before"][key],
                                    "after":result["after"][key]} for key in
                                    ("event_date","category_id","amount","method","status","version")]
        except ValidationError as exc:
            form.add_error(None,exc)
    return render_form(request,context,form)


@never_cache
@require_http_methods(["GET"])
def entry_detail_view(request,fund_id,entry_id):
    scope = Scope("fund",fund_id)
    with account_access(raw_session(request)) as principal:
        fund = require_scoped_permission(principal,scope,"finance.detail",business_guard=lambda f: True)
        entry = scoped_entry(principal,fund,entry_id)
        row = project_entry(entry_state(entry),allow_donor=donor_read(principal,scope))
        category = FinCategory.objects.get(tenant_id=principal.tenant_id,fund=fund,pk=entry.category_id)
        context = dict(base_context(principal,fund),entry=row,category_name=category.name,
                       show_donor=donor_read(principal,scope),actions=entry_actions(principal,fund,row),
                       can_report=any(permission_tuple_exists(principal,scope,a)
                                      for a in ("finance.view","finance.monitor")))
    return render(request,"finance/entry_detail.html",context)
