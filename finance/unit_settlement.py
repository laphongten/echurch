"""D-069 financial settlement of independent unit funds, not unit deactivation."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max, Q
from django.utils import timezone

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, require_scoped_permission, scoped_access

from .ledger import digest, locked_fund
from .models import FinEntry, Fund, FundAdjustment, FundPeriod, FundTransfer, FundVersion
from .periods import month_snapshot
from .services import fund_state, writable
from .transfers import balance_at

SALT="finance-unit-settlement"


class UnitSettlementForm(forms.Form):
    close_date=forms.DateField()
    reason=forms.CharField(max_length=10000)


def reconciliation(fund,day):
    if fund.kind!=Fund.Kind.UNIT or not fund.start_date or day<fund.start_date or day>timezone.localdate():
        raise ValidationError("Quỹ đơn vị hoặc ngày quyết toán không hợp lệ.")
    entries=FinEntry.objects.filter(tenant_id=fund.tenant_id,fund=fund,status="effective")
    adjustments=FundAdjustment.objects.filter(tenant_id=fund.tenant_id,fund=fund)
    if (entries.filter(Q(event_date__lt=fund.start_date)|Q(event_date__gt=day)).exists()
        or adjustments.filter(Q(event_date__lt=fund.start_date)|Q(event_date__gt=day)).exists()
        or FundTransfer.objects.filter(Q(source=fund)|Q(target=fund),tenant_id=fund.tenant_id).exists()):
        raise ValidationError("Cần đối chiếu biến động ngoài phạm vi quyết toán.")
    if balance_at(fund,day)!=0:
        raise ValidationError("Tồn quỹ phải bằng 0 trước quyết toán.")
    first,last=fund.start_date.replace(day=1),day.replace(day=1)
    expected=(last.year-first.year)*12+last.month-first.month+1
    periods=list(FundPeriod.objects.filter(tenant_id=fund.tenant_id,fund=fund,
        month__range=(first,last),locked=True).order_by("month"))
    if len(periods)!=expected:
        raise ValidationError("Cần đối chiếu và khóa tất cả kỳ quản lý đến ngày quyết toán.")
    evidence=[]
    for period in periods:
        row=AuditEvent.objects.filter(tenant_id=fund.tenant_id,action="finance.period_lock",
            object_kind="fund_period",object_id=str(period.pk),result="success").order_by("-pk").first()
        snapshot=month_snapshot(fund,period.month)
        if not row or row.after.get("fund_id")!=fund.pk or row.after.get("version")!=period.version or row.after.get("locked") is not True:
            raise ValidationError("Thiếu bằng chứng khóa sổ hợp lệ.")
        previous=dict(row.after.get("snapshot",{}))
        # Older lock snapshots preceded separate adjustment/transfer columns.
        for key in ("adjustment","transfer_in","transfer_out"):
            previous.setdefault(key,0)
        if previous!=snapshot:
            raise ValidationError("Số liệu khóa sổ không khớp; cần đối chiếu và khóa lại.")
        evidence.append([period.pk,period.version,row.pk])
    return evidence


def prepare(p,fund,data):
    cleaned=clean_fields(UnitSettlementForm(data),data)
    evidence=reconciliation(fund,cleaned["close_date"])
    before=fund_state(fund)
    after=dict(before,state=Fund.State.CLOSED,close_date=cleaned["close_date"].isoformat())
    proof={"tenant":p.tenant_id,"actor":p.account_id,"fund":fund.pk,
        "before_digest":digest(before),"after_digest":digest(after),
        "reason_digest":digest(cleaned["reason"]),"evidence_digest":digest(evidence),
        "audit_marker":AuditEvent.objects.filter(tenant_id=p.tenant_id).aggregate(last=Max("pk"))["last"]}
    return cleaned,before,after,evidence,proof


def preview_unit_settlement(raw,fund_id,data):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=writable) as (p,fund):
        fund=locked_fund(p,fund)
        _,_,_,evidence,proof=prepare(p,fund,data)
        return {"closing":0,"locked_months":len(evidence),"token":signing.dumps(proof,salt=SALT)}


def confirm_unit_settlement(raw,fund_id,data,token):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=writable) as (p,fund):
        fund=locked_fund(p,fund)
        cleaned,before,after,evidence,proof=prepare(p,fund,data)
        check_token(token,SALT,proof)
        fund.state=Fund.State.CLOSED
        fund.close_date=cleaned["close_date"]
        fund.save(update_fields=["state","close_date"])
        sequence=(FundVersion.objects.filter(tenant_id=p.tenant_id,fund=fund).aggregate(last=Max("sequence"))["last"] or 0)+1
        after=dict(after,lock_evidence=evidence)
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=fund,sequence=sequence,action="unit_settle",
            before=before,after=after,reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="finance.unit_settle",object_kind="fund",object_id=str(fund.pk),result="success",
            reason=cleaned["reason"],before={"state":before["state"]},after={"state":after["state"],"close_date":after["close_date"]})
        return fund.pk


def financial_closure_ready(fund):
    """Internal boolean preflight only, not authority to read or close a fund."""
    if fund.kind!=Fund.Kind.UNIT or fund.state!=Fund.State.CLOSED or not fund.close_date:
        return False
    latest=FundVersion.objects.filter(tenant_id=fund.tenant_id,fund=fund).order_by("-sequence").first()
    if not latest or latest.action!="unit_settle":
        return False
    try:
        return (latest.after.get("lock_evidence")==reconciliation(fund,fund.close_date)
                and latest.after.get("close_date")==fund.close_date.isoformat())
    except ValidationError:
        return False


REPROCESS_SALT="finance-unit-reprocess"


class UnitReprocessForm(forms.Form):
    expected_sequence=forms.IntegerField(min_value=1,max_value=2**31-2)
    reason=forms.CharField(max_length=10000)


def closed_unit(fund):
    return fund.kind==Fund.Kind.UNIT and fund.state==Fund.State.CLOSED and bool(fund.close_date)


def latest_version(fund):
    return FundVersion.objects.filter(tenant_id=fund.tenant_id,fund=fund).order_by("-sequence").first()


def correction_pending(fund):
    if not closed_unit(fund):
        return False
    latest=latest_version(fund)
    return bool(latest and latest.action=="unit_reprocess")


def require_correction(p,fund):
    require_scoped_permission(p,Scope("fund",fund.pk),"finance.settle",business_guard=correction_pending)


def prepare_reprocess(p,fund,data):
    cleaned=clean_fields(UnitReprocessForm(data),data)
    latest=latest_version(fund)
    if not latest or latest.action!="unit_settle" or latest.sequence!=cleaned["expected_sequence"] or not financial_closure_ready(fund):
        raise ValidationError("Quyết toán không hợp lệ hoặc đã thay đổi.")
    proof={"tenant":p.tenant_id,"actor":p.account_id,"fund":fund.pk,"sequence":latest.sequence,
        "fund_digest":digest(fund_state(fund)),"reason_digest":digest(cleaned["reason"]),
        "audit_marker":AuditEvent.objects.filter(tenant_id=p.tenant_id).aggregate(last=Max("pk"))["last"]}
    return cleaned,proof


def preview_unit_reprocess(raw,fund_id,data):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=closed_unit) as (p,fund):
        fund=locked_fund(p,fund)
        _,proof=prepare_reprocess(p,fund,data)
        return {"token":signing.dumps(proof,salt=REPROCESS_SALT)}


def confirm_unit_reprocess(raw,fund_id,data,token):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=closed_unit) as (p,fund):
        fund=locked_fund(p,fund)
        cleaned,proof=prepare_reprocess(p,fund,data)
        check_token(token,REPROCESS_SALT,proof)
        state=fund_state(fund)
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=fund,sequence=proof["sequence"]+1,
            action="unit_reprocess",before=state,after=state,reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="finance.unit_reprocess",object_kind="fund",object_id=str(fund.pk),result="success",
            reason=cleaned["reason"],after={"state":fund.state,"sequence":proof["sequence"]+1})
        return fund.pk


def preview_unit_resettle(raw,fund_id,data):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=correction_pending) as (p,fund):
        fund=locked_fund(p,fund)
        cleaned,_,_,evidence,proof=prepare(p,fund,data)
        if cleaned["close_date"]!=fund.close_date:
            raise ValidationError("Giữ nguyên ngày quyết toán của đơn vị đã đóng.")
        return {"closing":0,"locked_months":len(evidence),"token":signing.dumps(proof,salt="finance-unit-resettle")}


def confirm_unit_resettle(raw,fund_id,data,token):
    with scoped_access(raw,Scope("fund",fund_id),"finance.settle",business_guard=correction_pending) as (p,fund):
        fund=locked_fund(p,fund)
        cleaned,before,after,evidence,proof=prepare(p,fund,data)
        if cleaned["close_date"]!=fund.close_date:
            raise ValidationError("Giữ nguyên ngày quyết toán của đơn vị đã đóng.")
        check_token(token,"finance-unit-resettle",proof)
        latest=latest_version(fund)
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=fund,sequence=latest.sequence+1,
            action="unit_settle",before=before,after=dict(after,lock_evidence=evidence),
            reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="finance.unit_resettle",object_kind="fund",object_id=str(fund.pk),result="success",
            reason=cleaned["reason"],after={"state":fund.state,"close_date":fund.close_date.isoformat()})
        return fund.pk
