"""U08 read-only reporting screens and POST-only private export delivery."""
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods, require_POST

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists

from .models import Fund, FinCategory
from .privacy import donor_read
from .reports import (_authorized_report_fund, _finance_dashboard, _fund_report,
                      _entry_report, _monthly_comparison, _movement_report,
                      _settlement_report, can_report, dates, selected_dates, _fund_alerts)
from .exports import (export_finance, export_overview, export_special_report,
                      LABELS, LOCK_LABELS, DATA_LABELS, SETTLEMENT_LABELS)


class PeriodForm(forms.Form):
    period = forms.ChoiceField(label="Chọn kỳ", choices=[("range","Khoảng ngày"),("month","Tháng"),("quarter","Quý"),("year","Năm")], required=False)
    year = forms.IntegerField(label="Năm", min_value=1, max_value=9999, required=False)
    number = forms.IntegerField(label="Số tháng (1–12) / quý (1–4)", min_value=1, max_value=12, required=False)
    start = forms.DateField(label="Từ ngày (khoảng ngày)", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    end = forms.DateField(label="Đến ngày (khoảng ngày)", required=False, widget=forms.DateInput(attrs={"type":"date"}))

    def __init__(self,*args,fund=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.fund=fund
        if fund and fund.kind==Fund.Kind.SEASON and fund.start_date:
            self.fields["period"].choices=list(self.fields["period"].choices)+[("program","Toàn chương trình")]

    def clean(self):
        data=super().clean()
        if self.errors:
            return data
        period=data.get("period") or "range"
        start,end=data.get("start"),data.get("end")
        year,number=data.get("year"),data.get("number")
        # Explicit calendar selection ignores the default date widgets; never
        # use their values for the report or its export.
        if period!="range":
            start=end=None
        data["start"],data["end"]=selected_dates(self.fund,period,year,number,start,end)
        return data


class ReportForm(PeriodForm):
    mode = forms.ChoiceField(label="Báo cáo", choices=[])
    category_id = forms.TypedChoiceField(label="Danh mục", choices=[], coerce=int,
                                        empty_value=None, required=False)
    kind = forms.ChoiceField(label="Thu/chi", choices=[("","Tất cả"),("income","Thu"),("expense","Chi")], required=False)
    method = forms.ChoiceField(label="Hình thức", choices=[("","Tất cả"),("cash","Tiền mặt"),("bank","Chuyển khoản")], required=False)
    keyword = forms.CharField(label="Tìm nội dung", max_length=250, required=False)

    def __init__(self, *args, modes, categories, donor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["mode"].choices = modes
        self.fields["category_id"].choices = [("","Tất cả")] + [(row.pk,row.name) for row in categories]
        if not donor:
            self.fields.pop("keyword")

    def clean(self):
        data = super().clean()
        if data.get("mode") != "entries" and any(data.get(k) for k in ("category_id","kind","method","keyword")):
            raise ValidationError("Bộ lọc giao dịch chỉ dùng cho sổ thu–chi.")
        return data


def initial_period():
    start, end = dates()
    return {"period":"range","start": start.isoformat(), "end": end.isoformat(), "mode":"summary"}


def validate_post(request, allowed):
    if request.method == "POST":
        if any(key not in allowed or len(request.POST.getlist(key)) != 1 for key in request.POST):
            raise PermissionDenied()


def report_options(principal, fund):
    scope = Scope("fund", fund.pk)
    detail = permission_tuple_exists(principal, scope, "finance.detail")
    modes = [("summary","Tổng hợp"),("monthly","So sánh tháng")]
    if detail:
        modes += [("entries","Sổ thu–chi"),("transfer","Sổ chuyển quỹ"),("adjustment","Sổ điều chỉnh")]
    if fund.kind in (Fund.Kind.UNIT,Fund.Kind.SEASON) and fund.start_date:
        modes.append(("settlement","Quyết toán (toàn kỳ quản lý)"))
    categories = list(FinCategory.objects.filter(tenant_id=principal.tenant_id,fund=fund)
                      .order_by("kind","position","pk")) if detail else []
    return {"modes":modes,"categories":categories,"donor":donor_read(principal,scope)}


def amounts(values):
    return [{"label":LABELS[key],"value":value} for key,value in (values or {}).items()]


def decorate(row):
    row["lock_label"] = LOCK_LABELS[row["period"]["status"]]
    row["data_label"] = DATA_LABELS[row["data_status"]]
    row["amounts"] = amounts(row.get("totals"))
    return row


def context_base(principal):
    return {"church":Tenant.objects.get(pk=principal.tenant_id).name}


def can_open_reports(principal):
    return any(can_report(principal,fund) for fund in Fund.objects.filter(tenant_id=principal.tenant_id))


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def overview_view(request):
    validate_post(request, set(PeriodForm.base_fields)|{"csrfmiddlewaretoken"})
    with account_access(raw_session(request)) as principal:
        if not can_open_reports(principal):
            raise PermissionDenied()
        form = PeriodForm(request.POST if request.method=="POST" else None, initial=initial_period())
        context = context_base(principal)
        context["form"] = form
        if request.method == "POST" and not form.is_valid():
            return render(request,"finance/overview.html",context,status=400)
        start,end = (form.cleaned_data["start"],form.cleaned_data["end"]) if form.is_bound else dates()
        report = _finance_dashboard(principal,start,end)
        for row in report["church"]["funds"] + report["units"]:
            decorate(row)
        context.update(report=report, church_amounts=amounts(report["church"]["totals"]),
                       start=start.isoformat(),end=end.isoformat(),
                       can_export=any(permission_tuple_exists(principal,Scope("fund",row["fund_id"]),"report.export")
                           for row in report["church"]["funds"]+report["units"]))
    return render(request,"finance/overview.html",context)


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","form","context")
def fund_view(request,fund_id):
    raw = raw_session(request)
    with account_access(raw) as principal:
        fund = _authorized_report_fund(principal,fund_id)
        options = report_options(principal,fund)
        form = ReportForm(request.POST if request.method=="POST" else None,initial=initial_period(),fund=fund,**options)
        allowed = set(form.fields) | {"csrfmiddlewaretoken","page","closure_check"}
        validate_post(request,allowed)
        context = dict(context_base(principal),fund_name=fund.name,fund_id=fund.pk,
                       unit_name=fund.unit.name if fund.unit_id else "Hội Thánh",form=form)
        if request.method=="POST" and not form.is_valid():
            return render(request,"finance/fund_report.html",context,status=400)
        data = form.cleaned_data if form.is_bound else {}
        start,end = dates(data.get("start"),data.get("end"))
        mode = data.get("mode","summary")
        try:
            page = forms.IntegerField(min_value=1,max_value=20000).clean(request.POST.get("page","1"))
            if mode=="settlement":
                report = _settlement_report(principal,fund)
                report["settlement_label"] = SETTLEMENT_LABELS[report["settlement"]["status"]]
            elif mode=="entries":
                report = _entry_report(principal,fund,start,end,page=page,**entry_filters(data))
                report["amounts"] = amounts(report["filtered_totals"])
            elif mode in ("transfer","adjustment"):
                report = _movement_report(principal,fund,start,end,movement=mode,page=page)
            else:
                report = _fund_report(fund,start,end)
                if mode=="monthly":
                    report["monthly"] = [decorate(row) for row in _monthly_comparison(fund,start,end)]
            decorate(report)
            if mode=="entries":
                report["amounts"] = amounts(report["filtered_totals"])
        except ValidationError as exc:
            form.add_error(None,exc)
            return render(request,"finance/fund_report.html",context,status=400)
        scope=Scope("fund",fund.pk)
        can_export=permission_tuple_exists(principal,scope,"report.export")
        if data.get("keyword"):
            can_export=can_export and permission_tuple_exists(principal,scope,"report.export","donor")
        from .entry_views import create_allowed
        context["can_create_entry"] = create_allowed(principal, fund)
        from .period_views import period_allowed
        context["can_lock_period"] = period_allowed(principal,fund,"lock")
        context["can_reopen_period"] = period_allowed(principal,fund,"reopen")
        from .adjustment_views import adjustment_allowed
        context["can_adjust_balance"] = adjustment_allowed(principal,fund)
        from .transfer_views import transfer_allowed, settlement_allowed, counterpart_choices
        context["can_transfer"] = transfer_allowed(principal,fund) and bool(counterpart_choices(principal,fund,"transfer"))
        context["can_settle"] = settlement_allowed(principal,fund)
        from .transfer_views import reprocess_allowed, transfer_actions
        context["can_reprocess_season"] = reprocess_allowed(principal,fund)
        if mode=="transfer":
            transfer_actions(principal,fund,report["rows"])
        closure_check=request.POST.get("closure_check","0")
        if closure_check not in ("0","1") or (closure_check=="1" and fund.kind!=Fund.Kind.UNIT):
            raise PermissionDenied()
        context["alerts"]=_fund_alerts(principal,fund,closure_check=closure_check=="1")
        context["closure_checked"]=closure_check=="1"
        context["is_unit"]=fund.kind==Fund.Kind.UNIT
        context.update(report=report,mode=mode,can_export=can_export,show_donor=options["donor"],
                       previous=page-1 if page>1 else None,
                       next_page=page+1 if page<report.get("pages",1) else None)
    return render(request,"finance/fund_report.html",context)


def entry_filters(data):
    return {key:data.get(key) or None for key in ("category_id","kind","method","keyword")}


def response_for(payload,format):
    if format=="xlsx":
        response=HttpResponse(payload,content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"]='attachment; filename="bao-cao-tai-chinh.xlsx"'
    elif format=="pdf":
        response=HttpResponse(payload,content_type="application/pdf")
        response["Content-Disposition"]='attachment; filename="bao-cao-tai-chinh.pdf"'
    else:
        response=HttpResponse(payload,content_type="text/html; charset=utf-8")
        response["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    response["X-Content-Type-Options"]="nosniff"
    response["Referrer-Policy"]="no-referrer"
    return response


@never_cache
@require_POST
@sensitive_post_parameters()
def overview_export_view(request):
    validate_post(request,set(PeriodForm.base_fields)|{"csrfmiddlewaretoken","format"})
    form=PeriodForm(request.POST)
    format=request.POST.get("format")
    if not form.is_valid() or format not in ("xlsx","pdf","print"):
        return HttpResponse("Yêu cầu xuất không hợp lệ.",status=400)
    try:
        data=export_overview(raw_session(request),form.cleaned_data["start"],form.cleaned_data["end"],format=format)
    except ValidationError:
        return HttpResponse("Không thể xuất báo cáo theo kỳ đã chọn.",status=400)
    return response_for(data,format)


@never_cache
@require_POST
@sensitive_post_parameters()
@sensitive_variables("raw","data","payload")
def fund_export_view(request,fund_id):
    raw=raw_session(request)
    with account_access(raw) as principal:
        fund=_authorized_report_fund(principal,fund_id)
        if not permission_tuple_exists(principal,Scope("fund",fund.pk),"report.export"):
            raise PermissionDenied()
        options=report_options(principal,fund)
    form=ReportForm(request.POST,fund=fund,**options)
    validate_post(request,set(form.fields)|{"csrfmiddlewaretoken","format"})
    format=request.POST.get("format")
    if not form.is_valid() or format not in ("xlsx","pdf","print"):
        return HttpResponse("Yêu cầu xuất không hợp lệ.",status=400)
    data=form.cleaned_data
    mode=data["mode"]
    start,end=data["start"],data["end"]
    try:
        if mode in ("summary","entries"):
            payload=export_finance(raw,fund_id,start,end,format=format,detail=mode=="entries",**entry_filters(data))
        elif mode=="settlement":
            payload=export_special_report(raw,fund_id,report_type=mode,format=format)
        else:
            payload=export_special_report(raw,fund_id,start,end,report_type=mode,format=format)
    except ValidationError:
        return HttpResponse("Không thể xuất báo cáo theo bộ lọc đã chọn.",status=400)
    return response_for(payload,format)
