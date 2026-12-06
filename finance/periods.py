"""Month reconciliation and lock/reopen, serialized with ordinary entries.

Snapshots in append-only AuditEvent are reconciliation evidence, not ledger
source. No automatic lock and no implicit permission to reopen other periods.
"""
from calendar import monthrange

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max, Sum

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, scoped_access

from .ledger import digest, locked_fund
from .models import FinEntry, FundAdjustment, FundPeriod, FundTransfer
from .services import fund_state, writable

SALT="finance-period-change"


class PeriodForm(forms.Form):
    month=forms.DateField()
    reason=forms.CharField(max_length=10000,required=False)


def month_snapshot(fund,month):
    if not fund.start_date or month<fund.start_date.replace(day=1):
        raise ValidationError("Kỳ trước ngày quản lý quỹ.")
    end=month.replace(day=monthrange(month.year,month.month)[1])
    rows=FinEntry.objects.filter(tenant_id=fund.tenant_id,fund=fund,status="effective")
    if rows.filter(event_date__lt=fund.start_date).exists():
        raise ValidationError("Cần đối chiếu giao dịch trước ngày quản lý.")
    def total(query,kind):
        return query.filter(kind=kind).aggregate(total=Sum("amount"))["total"] or 0
    prior=rows.filter(event_date__lt=month)
    current=rows.filter(event_date__gte=month,event_date__lte=end)
    adjustments=FundAdjustment.objects.filter(tenant_id=fund.tenant_id,fund=fund)
    if adjustments.filter(event_date__lt=fund.start_date).exists():
        raise ValidationError("Cần đối chiếu điều chỉnh trước ngày quản lý.")
    prior_adjust=adjustments.filter(event_date__lt=month).aggregate(total=Sum("amount"))["total"] or 0
    current_adjust=adjustments.filter(event_date__gte=month,event_date__lte=end).aggregate(total=Sum("amount"))["total"] or 0
    outgoing=FundTransfer.objects.filter(tenant_id=fund.tenant_id,status="effective",source=fund)
    incoming=FundTransfer.objects.filter(tenant_id=fund.tenant_id,status="effective",target=fund)
    if outgoing.filter(event_date__lt=fund.start_date).exists() or incoming.filter(event_date__lt=fund.start_date).exists():
        raise ValidationError("Chuyển quỹ trước ngày quản lý.")
    def transfer_total(rows):
        return rows.aggregate(total=Sum("amount"))["total"] or 0
    prior_transfer=transfer_total(incoming.filter(event_date__lt=month))-transfer_total(outgoing.filter(event_date__lt=month))
    transfer_in=transfer_total(incoming.filter(event_date__range=(month,end)))
    transfer_out=transfer_total(outgoing.filter(event_date__range=(month,end)))
    carry=prior_transfer+prior_adjust+(fund.opening_amount if fund.start_date<month else 0)+total(prior,"income")-total(prior,"expense")
    opening=fund.opening_amount if month<=fund.start_date<=end else 0
    income=total(current,"income")
    expense=total(current,"expense")
    return {"month":month.isoformat(),"carry_forward":carry,"opening_in_period":opening,
            "income":income,"expense":expense,"adjustment":current_adjust,"transfer_in":transfer_in,"transfer_out":transfer_out,"closing":carry+opening+income-expense+current_adjust+transfer_in-transfer_out,
            "entry_count":current.count()}


def period_action(operation):
    if operation not in ("lock","reopen"):
        raise PermissionDenied()
    return "finance."+operation


def prepare_period(principal,fund,operation,data):
    cleaned=clean_fields(PeriodForm(data),data)
    month,reason=cleaned["month"],cleaned["reason"]
    if month.day!=1:
        raise ValidationError("Chọn ngày đầu tháng.")
    period=FundPeriod.objects.select_for_update().filter(tenant_id=principal.tenant_id,
        fund=fund,month=month).first()
    if operation=="reopen" and (not period or not period.locked or not reason):
        raise ValidationError("Chỉ mở lại kỳ đã khóa và phải có lý do.")
    if operation=="lock" and period and period.locked:
        raise ValidationError("Kỳ đã khóa.")
    version=period.version if period else 0
    if version>=2**31-1:
        raise ValidationError("Phiên bản kỳ vượt giới hạn.")
    snapshot=month_snapshot(fund,month)
    before={"month":month.isoformat(),"locked":bool(period and period.locked),"version":version}
    after=dict(before,locked=operation=="lock",version=version+1,snapshot=snapshot)
    marker=AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
           "fund_digest":digest(fund_state(fund)),"operation":operation,"before":before,
           "after":after,"reason_digest":digest(reason),"audit_marker":marker}
    return period,month,reason,before,after,proof


def preview_period(raw,fund_id,operation,data,*,_unit_correction=False):
    from .unit_settlement import correction_pending,require_correction
    guard=correction_pending if _unit_correction else writable
    with scoped_access(raw,Scope("fund",fund_id),period_action(operation),
                       business_guard=guard) as (principal,fund):
        fund=locked_fund(principal,fund)
        if _unit_correction:
            require_correction(principal,fund)
            if clean_fields(PeriodForm(data),data)["month"]>fund.close_date.replace(day=1):
                raise ValidationError("Kỳ sau ngày quyết toán.")
        _,_,_,before,after,proof=prepare_period(principal,fund,operation,data)
        return {"before":before,"after":after,"token":signing.dumps(proof,salt=SALT)}


def confirm_period(raw,fund_id,operation,data,token,*,_unit_correction=False):
    from .unit_settlement import correction_pending,require_correction
    guard=correction_pending if _unit_correction else writable
    with scoped_access(raw,Scope("fund",fund_id),period_action(operation),
                       business_guard=guard) as (principal,fund):
        fund=locked_fund(principal,fund)
        if _unit_correction:
            require_correction(principal,fund)
            if clean_fields(PeriodForm(data),data)["month"]>fund.close_date.replace(day=1):
                raise ValidationError("Kỳ sau ngày quyết toán.")
        period,month,reason,before,after,proof=prepare_period(principal,fund,operation,data)
        check_token(token,SALT,proof)
        if period is None:
            period=FundPeriod.objects.create(tenant_id=principal.tenant_id,fund=fund,
                month=month,locked=after["locked"],version=after["version"])
        else:
            period.locked,period.version=after["locked"],after["version"]
            period.save(update_fields=["locked","version"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="finance.period_"+operation,object_kind="fund_period",object_id=str(period.pk),
            result="success",reason=reason,before=dict(before,fund_id=fund.pk),
            after=dict(after,fund_id=fund.pk))
        return period.pk
