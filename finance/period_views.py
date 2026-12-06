"""Monthly reconciliation UI. Period services remain the authority for writes."""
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
from .periods import PeriodForm, period_action, preview_period, confirm_period
from .views import write_allowed
from .reports import can_report


def period_allowed(principal, fund, operation):
    return bool(fund.start_date and write_allowed(principal,fund,period_action(operation)))


def period_choices(principal):
    result=[]
    for fund in Fund.objects.filter(tenant_id=principal.tenant_id,
                                    start_date__isnull=False).select_related("unit").order_by("pk"):
        actions=[operation for operation in ("lock","reopen") if period_allowed(principal,fund,operation)]
        if actions:
            result.append({"id":fund.pk,"name":fund.name,
                           "unit":fund.unit.name if fund.unit_id else "Hội Thánh",
                           "lock":"lock" in actions,"reopen":"reopen" in actions})
    return result


@never_cache
@require_http_methods(["GET"])
def period_funds(request):
    with account_access(raw_session(request)) as principal:
        rows=period_choices(principal)
        if not rows:
            raise PermissionDenied()
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,"funds":rows}
    return render(request,"finance/period_funds.html",context)


SNAPSHOT_LABELS=(
    ("carry_forward","Tháng trước mang sang"),
    ("opening_in_period","Số dư khởi tạo trong kỳ"),
    ("income","Tổng thu"),
    ("expense","Tổng chi"),
    ("adjustment","Điều chỉnh số dư"),
    ("transfer_in","Chuyển vào"),
    ("transfer_out","Chuyển ra"),
    ("closing","Tồn cuối tháng"),
)


class MonthChangeForm(PeriodForm):
    month=forms.DateField(label="Tháng đối chiếu",input_formats=["%Y-%m"],widget=forms.DateInput(
        format="%Y-%m",attrs={"type":"month"}))
    reason=forms.CharField(label="Lý do",max_length=10000,required=False,widget=forms.Textarea(attrs={"rows":3}))

    def __init__(self,*args,operation,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["reason"].required=operation=="reopen"


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","data","context","form")
def period_change(request,fund_id,operation):
    action=period_action(operation)
    raw=raw_session(request)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,Scope("fund",fund_id),action,
                                        business_guard=lambda f:period_allowed(principal,f,operation))
        context={"church":Tenant.objects.get(pk=principal.tenant_id).name,
                 "fund_id":fund.pk,"fund_name":fund.name,"unit_name":fund.unit.name if fund.unit_id else "Hội Thánh",
                 "title":"Khóa sổ tháng" if operation=="lock" else "Mở lại kỳ tài chính",
                 "operation":operation,"can_report":can_report(principal,fund)}
    if request.method=="POST" and (request.FILES or
            set(request.POST)-{"csrfmiddlewaretoken","month","reason","preview"} or
            any(len(request.POST.getlist(k))!=1 for k in request.POST)):
        raise PermissionDenied()
    form=MonthChangeForm(request.POST if request.method=="POST" else None,
                         initial={"month":timezone.localdate().replace(day=1)},operation=operation)
    if request.method=="POST" and form.is_valid():
        data={"month":form.cleaned_data["month"].replace(day=1).isoformat(),"reason":form.cleaned_data["reason"]}
        try:
            if request.POST.get("preview"):
                confirm_period(raw,fund_id,operation,data,request.POST["preview"])
                return redirect("finance_period_funds")
            result=preview_period(raw,fund_id,operation,data)
            context["preview"]=result
            snapshot=result["after"]["snapshot"]
            context["amounts"]=[{"label":label,"value":snapshot[key]} for key,label in SNAPSHOT_LABELS]
            context["entry_count"]=snapshot["entry_count"]
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/period_change.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)
