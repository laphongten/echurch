"""Internal transfers and seasonal settlement: exact grants on both funds."""
import uuid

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
from tenancy.scope_policy import Scope, require_scoped_permission
from .models import Fund
from .transfers import (FIXED, TransferForm, SettleForm, preview_transfer, confirm_transfer,
                        preview_settlement, confirm_settlement)
from .reports import can_report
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
        if transfer or settle:
            rows.append({"id":fund.pk,"name":fund.name,"transfer":transfer,"settle":settle})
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
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"fund_id":fund.pk,
                 "fund_name":fund.name,"operation":operation,"can_report":can_report(principal,fund),
                 "title":"Chuyển quỹ nội bộ" if operation=="transfer" else "Quyết toán quỹ phát sinh"}
    form=input_form(operation,choices,request.POST if request.method=="POST" else None,
                    initial={"request_id":uuid.uuid4(),"event_date":timezone.localdate()})
    if request.method=="POST" and (request.FILES or set(request.POST)-set(form.fields)-{"csrfmiddlewaretoken","preview"}
             or any(len(request.POST.getlist(k))!=1 for k in request.POST)):
        raise PermissionDenied()
    if request.method=="POST" and form.is_valid():
        data={k:request.POST.get(k,"") for k in form.fields}
        preview_fn,confirm_fn=(preview_transfer,confirm_transfer) if operation=="transfer" else (preview_settlement,confirm_settlement)
        try:
            if request.POST.get("preview"):
                confirm_fn(raw,fund_id,data,request.POST["preview"])
                return redirect("finance_transfer_funds") if operation=="transfer" else redirect("finance_settlement_saved",fund_id=fund_id)
            preview=preview_fn(raw,fund_id,data)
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
