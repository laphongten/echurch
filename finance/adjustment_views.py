"""Explicit opening balance correction UI; no ordinary income/expense mutation."""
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
from .adjustments import AdjustmentForm, preview_adjustment, confirm_adjustment
from .models import Fund
from .reports import can_report
from .views import write_allowed


def adjustment_allowed(principal,fund):
    return bool(fund.start_date and write_allowed(principal,fund,"finance.opening_adjust"))


def adjustment_choices(principal):
    return [{"id":fund.pk,"name":fund.name,"unit":fund.unit.name if fund.unit_id else "Hội Thánh"}
            for fund in Fund.objects.filter(tenant_id=principal.tenant_id,start_date__isnull=False)
                                    .select_related("unit").order_by("pk")
            if adjustment_allowed(principal,fund)]


@never_cache
@require_http_methods(["GET"])
def adjustment_funds(request):
    with account_access(raw_session(request)) as principal:
        rows=adjustment_choices(principal)
        if not rows:
            raise PermissionDenied()
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"funds":rows}
    return render(request,"finance/adjustment_funds.html",context)


class AdjustmentInputForm(AdjustmentForm):
    request_id=forms.UUIDField(widget=forms.HiddenInput)
    event_date=forms.DateField(label="Ngày phát sinh",widget=forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}))
    reason=forms.CharField(label="Lý do điều chỉnh",max_length=10000,widget=forms.Textarea(attrs={"rows":3}))

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["amount"].label="Số tiền điều chỉnh có dấu (VNĐ)"

    def clean_amount(self):
        amount=self.cleaned_data["amount"]
        if not amount:
            raise ValidationError("Điều chỉnh phải khác 0.")
        return amount


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","form","context")
def adjustment_change(request,fund_id):
    raw=raw_session(request)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance.opening_adjust",
                                        business_guard=lambda f:adjustment_allowed(principal,f))
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"fund_id":fund.pk,
                 "fund_name":fund.name,"unit_name":fund.unit.name if fund.unit_id else "Hội Thánh",
                 "can_report":can_report(principal,fund)}
    if request.method=="POST" and (request.FILES or set(request.POST)-
            {"csrfmiddlewaretoken","request_id","event_date","amount","reason","preview"}
            or any(len(request.POST.getlist(k))!=1 for k in request.POST)):
        raise PermissionDenied()
    form=AdjustmentInputForm(request.POST if request.method=="POST" else None,
                             initial={"request_id":uuid.uuid4(),"event_date":timezone.localdate()})
    if request.method=="POST" and form.is_valid():
        data={key:request.POST[key] for key in form.fields}
        try:
            if request.POST.get("preview"):
                confirm_adjustment(raw,fund_id,data,request.POST["preview"])
                return redirect("finance_adjustment_saved",fund_id=fund_id)
            context["preview"]=preview_adjustment(raw,fund_id,data)
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/adjustment_change.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)


@never_cache
@require_http_methods(["GET"])
def adjustment_saved(request,fund_id):
    with account_access(raw_session(request)) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),"finance.opening_adjust",
                                        business_guard=lambda f:adjustment_allowed(principal,f))
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"fund_id":fund.pk,
                 "fund_name":fund.name,"can_report":can_report(principal,fund)}
    return render(request,"finance/adjustment_saved.html",context)
