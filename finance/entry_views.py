"""Ordinary entry UI; existing ledger services remain authoritative."""
import uuid

from django.conf import settings
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.shortcuts import render, redirect
from accounts.security import normalize_identity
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
                     preview_entry, confirm_entry, preview_change, confirm_change, change_action, donor_people)
from .privacy import scoped_entry, donor_read, project_entry, entry_history, receipt_read_allowed
from .services import writable
from .views import write_allowed
from .unit_settlement import correction_pending


def create_allowed(principal, fund):
    return bool(fund.start_date and write_allowed(principal, fund, "finance.create"))


def can_open_entries(principal):
    return any(create_allowed(principal, fund) for fund in Fund.objects.filter(
        tenant_id=principal.tenant_id, start_date__isnull=False))


def correction_allowed(principal, fund, action):
    scope = Scope("fund", fund.pk)
    return (correction_pending(fund) and permission_tuple_exists(principal, scope, "finance.settle")
            and permission_tuple_exists(principal, scope, action))


def entry_actions(principal, fund, row):
    scope = Scope("fund", fund.pk)
    unlocked = row["status"] == "effective" and not FundPeriod.objects.filter(
        tenant_id=principal.tenant_id, fund=fund, locked=True,
        month=row["event_date"][:7] + "-01").exists()
    correction = correction_pending(fund)
    allowed = correction_allowed if correction else write_allowed
    return {"edit": unlocked and donor_read(principal, scope) and allowed(principal, fund, "finance.edit"),
            "cancel": unlocked and permission_tuple_exists(principal, scope, "finance.detail")
                      and allowed(principal, fund, "finance.cancel"), "correction": correction}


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


def donor_picker(request, principal, fund, context, donor):
    """POST-only search, no ledger mutation, no unauthorized person metadata."""
    if request.method != "POST":
        return None
    fields = {"donor_query","find_donor","pick_donor"}
    if not fields.intersection(request.POST):
        return request.POST
    if not donor or any(len(request.POST.getlist(k)) != 1 for k in request.POST):
        raise PermissionDenied()
    data = request.POST.copy()
    search = data.pop("donor_query", [""])[0].strip()
    find = data.pop("find_donor", [])
    pick = data.pop("pick_donor", [])
    if find and pick:
        raise PermissionDenied()
    if find or pick:
        if request.FILES:
            context["receipt_reselect"] = True
        data.pop("preview",None)
        context["picker_only"] = True
        people = donor_people(principal,fund,search=True)
        if pick:
            try:
                person_id = forms.IntegerField(min_value=1,max_value=2**63-1).clean(pick[0])
            except ValidationError as exc:
                raise PermissionDenied() from exc
            person = people.filter(pk=person_id).first()
            if person is None:
                raise PermissionDenied()
            data["donor_kind"] = "person"
            data["donor_person_id"] = str(person.pk)
            data["donor_name"] = ""
            if context["operation"] == "edit":
                data["replace_donor"] = "on"
            context["selected_donor"] = {"name":person.full_name,"code":person.member_code}
        elif 2 <= len(search) <= 100 and normalize_identity(search):
            context["donor_query"] = search
            context["donor_results"] = list(people.filter(
                Q(normalized_name__contains=normalize_identity(search)) | Q(member_code__icontains=search)
            ).order_by("normalized_name","pk").values("pk","full_name","member_code")[:30])
            context["donor_searched"] = True
        else:
            context["donor_error"] = "Nhập từ 2 đến 100 ký tự để tìm Tín Hữu."
    elif data.get("donor_kind") == "person" and data.get("donor_person_id"):
        try:
            person_id = forms.IntegerField(min_value=1,max_value=2**63-1).clean(data["donor_person_id"])
        except ValidationError:
            return data
        person = donor_people(principal,fund,search=True).filter(pk=person_id).first()
        if person:
            context["selected_donor"] = {"name":person.full_name,"code":person.member_code}
    return data


def post_data(request, form, posted, *, receipts=False):
    if request.method != "POST":
        return None
    if set(request.FILES)-({"receipts"} if receipts else set()) or any(key not in set(form.fields) | {"csrfmiddlewaretoken","preview"} or
                            len(posted.getlist(key)) != 1 for key in posted):
        raise PermissionDenied()
    return {key: posted[key] for key in form.fields if key in posted}


def render_form(request, context, form):
    context["form"] = form
    return render(request, "finance/entry_form.html", context,
                  status=400 if request.method == "POST" and not context.get("picker_only") and form.errors else 200)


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
        context["can_upload_receipts"]=settings.ECHURCH_FINANCE_RECEIPT_UPLOAD and permission_tuple_exists(principal,scope,"finance.create","receipt")
        posted = donor_picker(request,principal,fund,context,donor)
    initial = {"request_id":uuid.uuid4(),"kind":kind,"event_date":timezone.localdate(),"method":"cash"}
    form = configure_form(EntryForm(posted,initial=initial),cats,donor=donor)
    data = post_data(request,form,posted,receipts=context["can_upload_receipts"])
    if context.get("picker_only"):
        return render_form(request,context,configure_form(EntryForm(initial=data),cats,donor=donor))
    if data is not None and form.is_valid():
        if form.cleaned_data["kind"] != kind:
            raise PermissionDenied()
        try:
            if posted.get("preview"):
                confirm_entry(raw,fund_id,data,posted["preview"],uploads=request.FILES.getlist("receipts"))
                return redirect("finance_entry_saved", fund_id=fund_id)
            context["preview"] = preview_entry(raw,fund_id,data,uploads=request.FILES.getlist("receipts"))
            context["receipt_count"] = len(request.FILES.getlist("receipts"))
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
def entry_change_view(request,fund_id,entry_id,operation,unit_correction=False):
    action = change_action(operation)
    raw = raw_session(request)
    scope = Scope("fund",fund_id)
    edit = operation=="edit"
    with account_access(raw) as principal:
        fund = require_scoped_permission(principal,scope,action,business_guard=(
            lambda f: correction_allowed(principal, f, action)) if unit_correction else writable)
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
                       operation=operation,entry=row,unit_correction=unit_correction,
                       can_report=any(permission_tuple_exists(principal,scope,a)
                                      for a in ("finance.view","finance.monitor")))
        initial = {"expected_version":entry.version}
        if edit:
            initial.update({key:row[key] for key in ("event_date","category_id","amount","method","content","note")})
        posted = donor_picker(request,principal,fund,context,donor)
    form = configure_form((EditForm if edit else ChangeForm)(
        posted,initial=initial),cats,donor=donor,edit=edit)
    data = post_data(request,form,posted)
    if context.get("picker_only"):
        return render_form(request,context,configure_form(EditForm(initial=data),cats,donor=donor,edit=True))
    if data is not None and form.is_valid():
        replace = form.cleaned_data.get("replace_donor",False)
        data.pop("replace_donor",None)
        if not replace:
            for key in DONOR_FIELDS:
                data.pop(key,None)
        try:
            if request.POST.get("preview"):
                confirm_change(raw,fund_id,entry_id,operation,data,posted["preview"],_unit_correction=unit_correction)
                return redirect("finance_entry_detail",fund_id=fund_id,entry_id=entry_id)
            result = preview_change(raw,fund_id,entry_id,operation,data,_unit_correction=unit_correction)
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
                       can_history=permission_tuple_exists(principal,scope,"audit.view","history"),
                       can_read_receipts=receipt_read_allowed(principal,scope),
                       can_change_receipts=settings.ECHURCH_FINANCE_RECEIPT_UPLOAD and row["status"]=="effective" and write_allowed(principal,fund,"finance.edit")
                           and permission_tuple_exists(principal,scope,"finance.edit","receipt"),
                       can_report=any(permission_tuple_exists(principal,scope,a)
                                      for a in ("finance.view","finance.monitor")))
    return render(request,"finance/entry_detail.html",context)


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("raw","context","revisions")
def entry_history_view(request,fund_id,entry_id):
    raw=raw_session(request)
    scope=Scope("fund",fund_id)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,scope,"finance.detail",business_guard=lambda f:True)
        if not permission_tuple_exists(principal,scope,"audit.view","history"):
            raise PermissionDenied()
        row=scoped_entry(principal,fund,entry_id)
        context=dict(base_context(principal,fund),entry_id=row.pk,entry_code=row.code)
    revisions=entry_history(raw,fund_id,entry_id)
    from django.core.paginator import Paginator
    context["page"]=Paginator(revisions,50).get_page(request.GET.get("page"))
    return render(request,"finance/entry_history.html",context)
