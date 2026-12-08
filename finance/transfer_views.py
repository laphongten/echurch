"""Internal transfers and seasonal settlement: exact grants on both funds."""
import uuid

from django.conf import settings
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, require_scoped_permission, permission_tuple_exists, require_finance_identity
from .models import Fund, FundTransfer, FundVersion
from .transfers import (FIXED, TransferForm, SettleForm, preview_transfer, confirm_transfer,
                        preview_settlement, confirm_settlement, TransferChangeForm, TransferEditForm,
                        preview_transfer_change, confirm_transfer_change, ReprocessForm,
                        preview_reprocess, confirm_reprocess)
from .reports import can_report
from . import unit_settlement as units
from .views import write_allowed


def transfer_allowed(principal,fund):
    return bool(fund.start_date and fund.kind!=Fund.Kind.UNIT and write_allowed(principal,fund,"finance.transfer"))


def settlement_allowed(principal,fund):
    return bool(fund.start_date and fund.kind==Fund.Kind.SEASON and write_allowed(principal,fund,"finance.settle"))


def counterpart_choices(principal,fund,operation):
    rows=[]
    for other in Fund.objects.filter(tenant_id=principal.tenant_id,start_date__isnull=False).exclude(pk=fund.pk).order_by("pk"):
        if not transfer_allowed(principal,fund) or not transfer_allowed(principal,other):
            continue
        if not ({fund.kind,other.kind}&FIXED):
            continue
        if operation=="settle" and (other.kind not in FIXED or not write_allowed(principal,other,"finance.settle")):
            continue
        rows.append((other.pk,other.name))
    return rows


def transfer_choices(principal):
    rows=[]
    for fund in Fund.objects.filter(tenant_id=principal.tenant_id,start_date__isnull=False).order_by("pk"):
        transfer=transfer_allowed(principal,fund) and bool(counterpart_choices(principal,fund,"transfer"))
        settle=settlement_allowed(principal,fund)
        reprocess=reprocess_allowed(principal,fund)
        unit_operation = unit_settlement_operation(principal, fund)
        if transfer or settle or reprocess or unit_operation:
            rows.append({"id":fund.pk,"name":fund.name,"transfer":transfer,"settle":settle,"reprocess":reprocess,
                         "unit_operation":unit_operation})
    return rows


@never_cache
@require_http_methods(["GET"])
def transfer_funds(request):
    with account_access(raw_session(request)) as principal:
        rows=transfer_choices(principal)
        if not rows:
            raise PermissionDenied()
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"funds":rows}
    return render(request,"finance/transfer_funds.html",context)


def input_form(operation,choices,posted=None,initial=None):
    form=(TransferForm if operation=="transfer" else SettleForm)(posted,initial=initial)
    form.fields["request_id"].widget=forms.HiddenInput()
    form.fields["event_date"].label="Ngày phát sinh" if operation=="transfer" else "Ngày quyết toán"
    form.fields["event_date"].widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})
    form.fields["reason"].label="Nội dung / lý do"
    form.fields["reason"].widget=forms.Textarea(attrs={"rows":3})
    if operation=="transfer":
        form.fields["target_id"]=forms.TypedChoiceField(label="Quỹ nhận",choices=choices,coerce=int)
        form.fields["amount"].label="Số tiền chuyển (VNĐ)"
    else:
        form.fields["fixed_id"]=forms.TypedChoiceField(label="Quỹ cố định nhận dư hoặc bù thiếu",
            choices=[("","Không chuyển — tồn bằng 0")]+choices,coerce=int,empty_value=None,required=False)
    return form


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context")
def transfer_change(request,fund_id,operation):
    if operation not in ("transfer","settle"):
        raise PermissionDenied()
    raw=raw_session(request)
    guard=transfer_allowed if operation=="transfer" else settlement_allowed
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance."+operation,
                                        business_guard=lambda f:guard(principal,f))
        choices=counterpart_choices(principal,fund,operation)
        from .transfer_receipts import initial_allowed
        can_upload=settings.ECHURCH_FINANCE_RECEIPT_UPLOAD and initial_allowed(principal,fund) and any(
            initial_allowed(principal,other) for other in Fund.objects.filter(
                tenant_id=principal.tenant_id,pk__in=[fid for fid,_ in choices]))
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"fund_id":fund.pk,
                 "fund_name":fund.name,"operation":operation,"can_report":can_report(principal,fund),"can_upload":can_upload,
                 "title":"Chuyển quỹ nội bộ" if operation=="transfer" else "Quyết toán quỹ phát sinh"}
    form=input_form(operation,choices,request.POST if request.method=="POST" else None,
                    initial={"request_id":uuid.uuid4(),"event_date":timezone.localdate()})
    if request.method=="POST" and (set(request.FILES)-({"receipts"} if can_upload else set()) or set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}
             or any(len(request.POST.getlist(k))!=1 for k in request.POST)):
        raise PermissionDenied()
    if request.method=="POST" and form.is_valid():
        data={k:request.POST.get(k,"") for k in form.fields}
        preview_fn,confirm_fn=(preview_transfer,confirm_transfer) if operation=="transfer" else (preview_settlement,confirm_settlement)
        try:
            if request.POST.get("preview"):
                confirm_fn(raw,fund_id,data,request.POST["preview"],uploads=request.FILES.getlist("receipts"))
                return redirect("finance_transfer_funds") if operation=="transfer" else redirect("finance_settlement_saved",fund_id=fund_id)
            preview=preview_fn(raw,fund_id,data,uploads=request.FILES.getlist("receipts"))
            names=dict(choices)
            names[fund_id]=context["fund_name"]
            context["preview"]=preview
            if operation=="transfer":
                context["source_name"]=context["fund_name"]
                context["target_name"]=names[form.cleaned_data["target_id"]]
            elif preview["amount"]:
                context["source_name"]=names.get(preview["source_id"],"")
                context["target_name"]=names.get(preview["target_id"],"")
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/transfer_change.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET"])
def settlement_saved(request,fund_id):
    with account_access(raw_session(request)) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance.settle",
            business_guard=lambda f:f.kind==Fund.Kind.SEASON and f.state==Fund.State.CLOSED)
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"fund_id":fund.pk,
                 "fund_name":fund.name,"can_report":can_report(principal,fund)}
    return render(request,"finance/settlement_saved.html",context)


def transfer_mutation_allowed(principal,row,operation):
    if row.status!="effective" or operation not in ("edit","cancel"):
        return False
    return all(write_allowed(principal,f,"finance."+operation) for f in (row.source,row.target))


def transfer_actions(principal,fund,rows):
    # Only attach links to rows whose counterpart was already disclosed by the report.
    visible={item["id"]:item for item in rows if item.get("counterpart")}
    for row in FundTransfer.objects.filter(tenant_id=principal.tenant_id,pk__in=visible).select_related("source","target"):
        if fund.pk not in (row.source_id,row.target_id):
            continue
        item=visible[row.pk]
        for operation in ("edit","cancel"):
            item["can_"+operation]=transfer_mutation_allowed(principal,row,operation)
        from .transfer_receipts import can_read
        from .transfer_receipt_views import can_attach
        item["can_read_receipts"]=can_read(principal,row)
        item["can_attach_receipts"]=settings.ECHURCH_FINANCE_RECEIPT_UPLOAD and can_attach(principal,row)
        if any(item[key] for key in ("can_edit","can_cancel","can_read_receipts","can_attach_receipts")):
            item["source_id"]=row.source_id


def reprocess_allowed(principal,fund):
    if fund.kind!=Fund.Kind.SEASON or fund.state!=Fund.State.CLOSED or not fund.close_date:
        return False
    try:
        require_finance_identity(principal,fund,"finance.settle")
        if not permission_tuple_exists(principal,Scope("fund",fund.pk),"finance.settle"):
            return False
        latest=FundVersion.objects.filter(tenant_id=principal.tenant_id,fund=fund).order_by("-sequence").first()
        if not latest or latest.action!="settle":
            return False
        transfer_id=latest.after.get("transfer_id")
        if transfer_id:
            row=FundTransfer.objects.filter(tenant_id=principal.tenant_id,pk=transfer_id,status="effective").select_related("source","target").first()
            if not row or fund.pk not in (row.source_id,row.target_id):
                return False
            other=row.target if row.source_id==fund.pk else row.source
            if not permission_tuple_exists(principal,Scope("fund",fund.pk),"finance.transfer"):
                return False
            if not all(write_allowed(principal,other,action) for action in ("finance.transfer","finance.settle")):
                return False
        return True
    except PermissionDenied:
        return False


def valid_mutation_post(request,form):
    if request.method=="POST" and (request.FILES or set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}
                                  or any(len(request.POST.getlist(k))!=1 for k in request.POST)):
        raise PermissionDenied()


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context")
def transfer_correct(request,fund_id,transfer_id,operation):
    if operation not in ("edit","cancel"):
        raise PermissionDenied()
    raw=raw_session(request)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance."+operation,
                                        business_guard=lambda f:write_allowed(principal,f,"finance."+operation))
        row=FundTransfer.objects.filter(tenant_id=principal.tenant_id,source=fund,pk=transfer_id).select_related("source","target").first()
        if not row or not transfer_mutation_allowed(principal,row,operation):
            raise PermissionDenied()
        initial={"expected_version":row.version}
        if operation=="edit":
            initial.update(event_date=row.event_date,amount=row.amount)
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,
                 "fund_id":fund.pk,"fund_name":fund.name,"target_name":row.target.name,
                 "transfer_id":row.pk,"old_amount":row.amount,"old_date":row.event_date,
                 "operation":operation,"title":"Sửa chuyển quỹ" if operation=="edit" else "Hủy chuyển quỹ",
                 "can_report":can_report(principal,fund)}
    form=(TransferEditForm if operation=="edit" else TransferChangeForm)(
        request.POST if request.method=="POST" else None,initial=initial)
    form.fields["expected_version"].widget=forms.HiddenInput()
    form.fields["reason"].label="Lý do bắt buộc"
    form.fields["reason"].widget=forms.Textarea(attrs={"rows":3})
    if operation=="edit":
        form.fields["event_date"].label="Ngày phát sinh"
        form.fields["event_date"].widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})
        form.fields["amount"].label="Số tiền (VNĐ)"
    valid_mutation_post(request,form)
    if request.method=="POST" and form.is_valid():
        data={k:request.POST[k] for k in form.fields}
        try:
            if request.POST.get("preview"):
                confirm_transfer_change(raw,fund_id,transfer_id,operation,data,request.POST["preview"])
                return redirect("finance_fund_report",fund_id=fund_id) if context["can_report"] else redirect("home")
            context["preview"]=preview_transfer_change(raw,fund_id,transfer_id,operation,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/transfer_correct.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context")
def season_reprocess(request,fund_id):
    raw=raw_session(request)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance.settle",
                                        business_guard=lambda f:reprocess_allowed(principal,f))
        latest=FundVersion.objects.filter(tenant_id=principal.tenant_id,fund=fund).order_by("-sequence").first()
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,
                 "fund_id":fund.pk,"fund_name":fund.name,"close_date":fund.close_date,
                 "can_report":can_report(principal,fund)}
        initial={"expected_sequence":latest.sequence}
    form=ReprocessForm(request.POST if request.method=="POST" else None,initial=initial)
    form.fields["expected_sequence"].widget=forms.HiddenInput()
    form.fields["reason"].label="Lý do xử lý lại"
    form.fields["reason"].widget=forms.Textarea(attrs={"rows":3})
    valid_mutation_post(request,form)
    if request.method=="POST" and form.is_valid():
        data={k:request.POST[k] for k in form.fields}
        try:
            if request.POST.get("preview"):
                confirm_reprocess(raw,fund_id,data,request.POST["preview"])
                return redirect("finance_transfer_change",fund_id=fund_id,operation="settle")
            context["preview"]=preview_reprocess(raw,fund_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/season_reprocess.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)


def unit_settlement_operation(principal, fund):
    if fund.kind != Fund.Kind.UNIT or not fund.start_date:
        return ""
    if not permission_tuple_exists(principal, Scope("fund", fund.pk), "finance.settle"):
        return ""
    if write_allowed(principal, fund, "finance.settle"):
        return "settle"
    if units.correction_pending(fund):
        return "resettle"
    if units.closed_unit(fund) and units.financial_closure_ready(fund):
        return "reprocess"
    return ""


@never_cache
@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
@sensitive_variables("raw", "data", "form", "context")
def unit_settlement_change(request, fund_id, operation):
    actions = {
        "settle": ("Quyết toán quỹ đơn vị", units.preview_unit_settlement, units.confirm_unit_settlement),
        "reprocess": ("Xử lý lại quyết toán quỹ đơn vị", units.preview_unit_reprocess, units.confirm_unit_reprocess),
        "resettle": ("Quyết toán lại quỹ đơn vị", units.preview_unit_resettle, units.confirm_unit_resettle),
    }
    if operation not in actions:
        raise PermissionDenied()
    title, preview_fn, confirm_fn = actions[operation]
    raw = raw_session(request)
    with account_access(raw) as principal:
        fund = require_scoped_permission(principal, Scope("fund", fund_id), "finance.settle",
            business_guard=lambda f: unit_settlement_operation(principal, f) == operation)
        initial = {"close_date": fund.close_date or timezone.localdate()}
        if operation == "reprocess":
            initial = {"expected_sequence": units.latest_version(fund).sequence}
        context = {"church": Tenant.objects.get(pk=principal.tenant_id).name, "fund_id": fund.pk,
                   "fund_name": fund.name, "operation": operation, "title": title,
                   "can_report": can_report(principal, fund)}
    form = (units.UnitReprocessForm if operation == "reprocess" else units.UnitSettlementForm)(
        request.POST if request.method == "POST" else None, initial=initial)
    form.fields["reason"].label = "Lý do bắt buộc"
    form.fields["reason"].widget = forms.Textarea(attrs={"rows": 3})
    if operation == "reprocess":
        form.fields["expected_sequence"].widget = forms.HiddenInput()
    else:
        form.fields["close_date"].label = "Ngày quyết toán"
        form.fields["close_date"].widget = forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"})
        if operation == "resettle":
            form.fields["close_date"].widget.attrs["readonly"] = True
    valid_mutation_post(request, form)
    if request.method == "POST" and form.is_valid():
        data = {k: request.POST[k] for k in form.fields}
        try:
            if request.POST.get("preview"):
                confirm_fn(raw, fund_id, data, request.POST["preview"])
                return redirect("finance_transfer_funds")
            context["preview"] = preview_fn(raw, fund_id, data)
        except ValidationError as exc:
            form.add_error(None, exc)
    context["form"] = form
    return render(request, "finance/unit_settlement.html", context,
                  status=400 if request.method == "POST" and form.errors else 200)
