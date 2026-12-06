"""Atomic internal transfers and season settlement; no unit fund transfers."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max, Q, Sum
from django.utils import timezone

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, require_scoped_permission, scoped_access

from .ledger import check_balance, check_date_and_period, digest
from .models import FinEntry, Fund, FundAdjustment, FundPeriod, FundTransfer, FundVersion
from .services import MAX_VND, fund_state, require_known_ledger, writable

SALT="finance-transfer"
FIXED={Fund.Kind.SELF_SUPPORT,Fund.Kind.CONSTRUCTION}


class TransferForm(forms.Form):
    request_id=forms.UUIDField()
    target_id=forms.IntegerField(min_value=1,max_value=MAX_VND)
    event_date=forms.DateField()
    amount=forms.IntegerField(min_value=1,max_value=MAX_VND)
    reason=forms.CharField(max_length=10000)


class SettleForm(forms.Form):
    request_id=forms.UUIDField()
    fixed_id=forms.IntegerField(min_value=1,max_value=MAX_VND,required=False)
    event_date=forms.DateField()
    reason=forms.CharField(max_length=10000)


def balance_at(fund,day,*,remove_transfer=None):
    entries=FinEntry.objects.filter(tenant_id=fund.tenant_id,fund=fund,status="effective",event_date__lte=day)
    def total(q):
        return q.aggregate(total=Sum("amount"))["total"] or 0
    transfers=FundTransfer.objects.filter(tenant_id=fund.tenant_id,status="effective",event_date__lte=day)
    if remove_transfer is not None:
        transfers=transfers.exclude(pk=remove_transfer)
    return (fund.opening_amount+total(entries.filter(kind="income"))-total(entries.filter(kind="expense"))
        +total(FundAdjustment.objects.filter(tenant_id=fund.tenant_id,fund=fund,event_date__lte=day))
        +total(transfers.filter(target=fund))
        -total(transfers.filter(source=fund)))


def pair(principal,first_id,second_id):
    require_known_ledger()
    ids={first_id,second_id}
    if len(ids)!=2:
        raise ValidationError("Hai quỹ phải khác nhau.")
    for fid in sorted(ids):
        require_scoped_permission(principal,Scope("fund",fid),"finance.transfer",business_guard=writable)
    rows={f.pk:f for f in Fund.objects.select_for_update().filter(tenant_id=principal.tenant_id,pk__in=ids).order_by("pk")}
    if len(rows)!=2:
        raise PermissionDenied()
    first,second=rows[first_id],rows[second_id]
    if first.kind==Fund.Kind.UNIT or second.kind==Fund.Kind.UNIT or not ({first.kind,second.kind}&FIXED):
        raise ValidationError("Chỉ chuyển nội bộ giữa quỹ chính Hội Thánh theo quy định.")
    return first,second


def check_pair(source,target,day,amount):
    for fund in (source,target):
        check_date_and_period(fund,day)
    if balance_at(source,day)<amount:
        raise ValidationError("Quỹ chuyển không đủ số dư.")
    check_balance(source,day,"expense",amount)
    check_balance(target,day,"income",amount)


def proof_for(principal,operation,request_id,day,reason,source,target,amount,season=None):
    marker=AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    return {"tenant":principal.tenant_id,"actor":principal.account_id,"operation":operation,
            "request_id":str(request_id),"day":day.isoformat(),"reason_digest":digest(reason),
            "source":source.pk if source else None,"target":target.pk if target else None,"amount":amount,
            "funds":[digest(fund_state(f)) for f in (source,target,season) if f],
            "season":season.pk if season else None,"audit_marker":marker}


def prepare_transfer(principal,fund,data):
    cleaned=clean_fields(TransferForm(data),data)
    source,target=pair(principal,fund.pk,cleaned["target_id"])
    day,amount=cleaned["event_date"],cleaned["amount"]
    check_pair(source,target,day,amount)
    proof=proof_for(principal,"transfer",cleaned["request_id"],day,cleaned["reason"],source,target,amount)
    return source,target,cleaned,proof


def record_transfer(principal,source,target,cleaned,proof):
    return FundTransfer.objects.create(tenant_id=principal.tenant_id,source=source,target=target,
        event_date=cleaned["event_date"],amount=proof["amount"],reason=cleaned["reason"],
        actor_id=principal.account_id,request_id=cleaned["request_id"],request_digest=digest(proof))


def preview_transfer(raw,source_id,data):
    with scoped_access(raw,Scope("fund",source_id),"finance.transfer",business_guard=writable) as (p,fund):
        _,_,_,proof=prepare_transfer(p,fund,data)
        return {"amount":proof["amount"],"token":signing.dumps(proof,salt=SALT)}


def confirm_transfer(raw,source_id,data,token):
    with scoped_access(raw,Scope("fund",source_id),"finance.transfer",business_guard=writable) as (p,fund):
        cleaned=clean_fields(TransferForm(data),data)
        source,target=pair(p,fund.pk,cleaned["target_id"])
        try:
            signed=signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ.") from exc
        expected={"tenant":p.tenant_id,"actor":p.account_id,"operation":"transfer","source":source.pk,
            "target":target.pk,"request_id":str(cleaned["request_id"]),"day":cleaned["event_date"].isoformat(),
            "amount":cleaned["amount"],"reason_digest":digest(cleaned["reason"])}
        if not isinstance(signed,dict) or any(signed.get(k)!=v for k,v in expected.items()):
            raise ValidationError("Yêu cầu thay đổi.")
        previous=FundTransfer.objects.filter(tenant_id=p.tenant_id,actor_id=p.account_id,request_id=cleaned["request_id"]).first()
        if previous:
            if previous.request_digest!=digest(signed):
                raise ValidationError("Mã yêu cầu đã sử dụng.")
            return previous.pk
        source,target,cleaned,proof=prepare_transfer(p,fund,data)
        check_token(token,SALT,proof)
        row=record_transfer(p,source,target,cleaned,proof)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="finance.transfer",
            object_kind="fund_transfer",object_id=str(row.pk),result="success",
            after={"source_id":source.pk,"target_id":target.pk,"amount":row.amount,"event_date":row.event_date.isoformat()})
        return row.pk


def prepare_settlement(p,fund,data):
    require_known_ledger()
    cleaned=clean_fields(SettleForm(data),data)
    day=cleaned["event_date"]
    if day>timezone.localdate() or fund.kind!=Fund.Kind.SEASON:
        raise ValidationError("Chỉ quyết toán quỹ phát sinh đến ngày hiện tại.")
    # The access guard already holds the tenant lock. Lock all involved funds in ID order.
    fixed_id=cleaned["fixed_id"]
    if fixed_id is not None:
        require_scoped_permission(p,Scope("fund",fixed_id),"finance.settle",business_guard=writable)
        season,fixed=pair(p,fund.pk,fixed_id)
        if fixed.kind not in FIXED:
            raise ValidationError("Chọn quỹ cố định.")
    else:
        season=Fund.objects.select_for_update().get(tenant_id=p.tenant_id,pk=fund.pk)
        fixed=None
    check_date_and_period(season,day)
    if (FinEntry.objects.filter(tenant_id=p.tenant_id,fund=season,status="effective",event_date__gt=day).exists()
        or FundAdjustment.objects.filter(tenant_id=p.tenant_id,fund=season,event_date__gt=day).exists()
        or FundTransfer.objects.filter(Q(source=season)|Q(target=season),tenant_id=p.tenant_id,status="effective",event_date__gt=day).exists()):
        raise ValidationError("Còn biến động sau ngày quyết toán.")
    balance=balance_at(season,day)
    if bool(balance)!=bool(fixed):
        raise ValidationError("Tồn khác 0 phải chọn đúng một quỹ cố định; tồn 0 không chuyển.")
    source,target=(season,fixed) if balance>0 else (fixed,season) if balance<0 else (None,None)
    if balance:
        if abs(balance)>MAX_VND:
            raise ValidationError("Số tiền vượt giới hạn.")
        check_pair(source,target,day,abs(balance))
    proof=proof_for(p,"settle",cleaned["request_id"],day,cleaned["reason"],source,target,abs(balance),season)
    return season,source,target,cleaned,proof


def preview_settlement(raw,season_id,data):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",business_guard=writable) as (p,fund):
        _,_,_,_,proof=prepare_settlement(p,fund,data)
        return {"amount":proof["amount"],"source_id":proof["source"],"target_id":proof["target"],
                "token":signing.dumps(proof,salt=SALT)}


def confirm_settlement(raw,season_id,data,token):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",business_guard=writable) as (p,fund):
        season,source,target,cleaned,proof=prepare_settlement(p,fund,data)
        check_token(token,SALT,proof)
        row=record_transfer(p,source,target,cleaned,proof) if proof["amount"] else None
        if balance_at(season,cleaned["event_date"])!=0:
            raise ValidationError("Quỹ chưa về 0.")
        before=fund_state(season)
        season.state=Fund.State.CLOSED
        season.close_date=cleaned["event_date"]
        season.save(update_fields=["state","close_date"])
        after=dict(fund_state(season),transfer_id=row.pk if row else None)
        seq=(FundVersion.objects.filter(tenant_id=p.tenant_id,fund=season).aggregate(last=Max("sequence"))["last"] or 0)+1
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=season,sequence=seq,action="settle",
            before=before,after=after,reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="finance.settle",
            object_kind="fund",object_id=str(season.pk),result="success",after=after)
        return season.pk
