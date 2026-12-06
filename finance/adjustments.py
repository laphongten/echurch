"""Explicit signed correction of opening balances without rewriting opening data."""
from django import forms
from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Max

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, scoped_access

from .ledger import check_balance, check_date_and_period, digest, locked_fund, payload
from .models import FinEntry, FundAdjustment, FundPeriod, FundTransfer
from .services import MAX_VND, fund_state, writable

SALT="finance-opening-adjustment"


class AdjustmentForm(forms.Form):
    request_id=forms.UUIDField()
    event_date=forms.DateField()
    amount=forms.IntegerField(min_value=-MAX_VND,max_value=MAX_VND)
    reason=forms.CharField(max_length=10000)


def normalize(data):
    cleaned=clean_fields(AdjustmentForm(data),data)
    if not cleaned["amount"]:
        raise ValidationError("Điều chỉnh phải khác 0.")
    return cleaned.pop("request_id"),cleaned


def prepare(principal,fund,request_id,cleaned):
    day=cleaned["event_date"]
    if not (FinEntry.objects.filter(tenant_id=fund.tenant_id,fund=fund).exists()
            or FundAdjustment.objects.filter(tenant_id=fund.tenant_id,fund=fund).exists()
            or FundPeriod.objects.filter(tenant_id=fund.tenant_id,fund=fund).exists()
            or FundTransfer.objects.filter(tenant_id=fund.tenant_id,source=fund).exists()
            or FundTransfer.objects.filter(tenant_id=fund.tenant_id,target=fund).exists()):
        raise ValidationError("Quỹ chưa phát sinh; sử dụng khai báo số dư khởi tạo.")
    check_date_and_period(fund,day)
    check_balance(fund,day,"income",0,adjustment=cleaned["amount"])
    marker=AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    return {"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
            "request_id":str(request_id),"digest":digest(payload(cleaned)),
            "fund_digest":digest(fund_state(fund)),"audit_marker":marker}


def preview_adjustment(raw,fund_id,data):
    with scoped_access(raw,Scope("fund",fund_id),"finance.opening_adjust",
                       business_guard=writable) as (principal,fund):
        fund=locked_fund(principal,fund)
        request_id,cleaned=normalize(data)
        proof=prepare(principal,fund,request_id,cleaned)
        from .transfers import balance_at
        before=balance_at(fund,cleaned["event_date"])
        return {"adjustment":payload(cleaned),"before_balance":before,
                "after_balance":before+cleaned["amount"],"token":signing.dumps(proof,salt=SALT)}


def confirm_adjustment(raw,fund_id,data,token):
    with scoped_access(raw,Scope("fund",fund_id),"finance.opening_adjust",
                       business_guard=writable) as (principal,fund):
        fund=locked_fund(principal,fund)
        request_id,cleaned=normalize(data)
        expected={"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
                  "request_id":str(request_id),"digest":digest(payload(cleaned))}
        try:
            signed=signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if not isinstance(signed,dict) or any(signed.get(k)!=v for k,v in expected.items()):
            raise ValidationError("Yêu cầu đã thay đổi; cần xem trước lại.")
        previous=FundAdjustment.objects.filter(tenant_id=principal.tenant_id,
            actor_id=principal.account_id,request_id=request_id).first()
        if previous:
            if previous.fund_id!=fund.pk or previous.request_digest!=expected["digest"]:
                raise ValidationError("Mã yêu cầu đã được sử dụng.")
            return previous.pk
        proof=prepare(principal,fund,request_id,cleaned)
        check_token(token,SALT,proof)
        row=FundAdjustment.objects.create(tenant_id=principal.tenant_id,fund=fund,
            actor_id=principal.account_id,request_id=request_id,request_digest=expected["digest"],**cleaned)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="finance.opening_adjustment",object_kind="fund_adjustment",object_id=str(row.pk),
            result="success",reason=cleaned["reason"],
            after={"fund_id":fund.pk,"event_date":row.event_date.isoformat(),"amount":row.amount})
        return row.pk
