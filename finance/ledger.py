"""Ordinary receipts/payments, under exact fund grants and tenant/fund locks.

No HTTP endpoint, transfers, adjustment, donor or receipt data yet. Future
ledger sources must be integrated before enabling mutations with those models.
"""
import hashlib
import json

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.utils import timezone

from tenancy.external_people import check_token
from tenancy.models import AuditEvent
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, scoped_access

from .models import FinCategory, FinEntry, FinEntryRevision, Fund, FundPeriod
from .services import MAX_VND, fund_state, require_known_ledger, writable

SALT = "finance-entry-create"


class EntryForm(forms.Form):
    request_id = forms.UUIDField()
    event_date = forms.DateField(required=False)
    kind = forms.ChoiceField(choices=FinCategory.Kind.choices)
    category_id = forms.IntegerField(min_value=1, max_value=MAX_VND)
    amount = forms.IntegerField(min_value=1, max_value=MAX_VND)
    method = forms.ChoiceField(choices=[("cash","Tiền mặt"),("bank","Chuyển khoản")])
    content = forms.CharField(max_length=10000)
    note = forms.CharField(max_length=10000, required=False)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(",",":")).encode()).hexdigest()


def normalized(data):
    cleaned = clean_fields(EntryForm(data), data)
    cleaned["event_date"] = cleaned["event_date"] or timezone.localdate()
    request_id = str(cleaned.pop("request_id"))
    return request_id, cleaned


def request_code(principal, request_id):
    return "GD-"+digest([principal.account_id, request_id])[:60]


def payload(cleaned):
    return dict(cleaned, event_date=cleaned["event_date"].isoformat())


def locked_fund(principal, fund):
    require_known_ledger()
    return Fund.objects.select_for_update().get(tenant_id=principal.tenant_id, pk=fund.pk)


def check_date_and_period(fund, day):
    if not fund.start_date or day < fund.start_date:
        raise ValidationError("Ngày phát sinh phải từ ngày bắt đầu quản lý quỹ.")
    # Any ordinary entry changes closing balance and later carry-forward.
    if FundPeriod.objects.filter(tenant_id=fund.tenant_id, fund=fund,
            locked=True, month__gte=day.replace(day=1)).exists():
        raise ValidationError("Giao dịch ảnh hưởng kỳ đã khóa; cần đối chiếu và mở lại đúng quyền.")


def check_balance(fund, day, kind, amount):
    if fund.kind == Fund.Kind.SEASON:
        return
    # Group by effective day, not creation order. Check all subsequent
    # daily balances, including retroactive postings and later expenses.
    balance = fund.opening_amount
    deltas = {}
    rows = FinEntry.objects.filter(tenant_id=fund.tenant_id, fund=fund,
        status="effective").values("event_date","kind").annotate(total=Sum("amount"))
    for row in rows:
        d = row["event_date"]
        if not fund.start_date or d < fund.start_date:
            raise ValidationError("Sổ có giao dịch trước ngày quản lý; cần đối chiếu.")
        deltas[d] = deltas.get(d,0) + (row["total"] if row["kind"]=="income" else -row["total"])
    deltas[day] = deltas.get(day,0) + (amount if kind=="income" else -amount)
    for d in sorted(deltas):
        balance += deltas[d]
        if balance < 0:
            raise ValidationError("Giao dịch làm âm số dư quỹ tại ngày bị ảnh hưởng.")


def entry_proof(principal, fund, request_id, cleaned):
    check_date_and_period(fund, cleaned["event_date"])
    category = FinCategory.objects.filter(tenant_id=principal.tenant_id, fund=fund,
        pk=cleaned["category_id"], kind=cleaned["kind"], active=True).first()
    if category is None:
        raise ValidationError("Danh mục không hợp lệ cho quỹ và loại giao dịch.")
    check_balance(fund, cleaned["event_date"], cleaned["kind"], cleaned["amount"])
    # Warn without revealing other transaction details. A legitimate
    # distinct request may still be confirmed after reviewing the warning.
    duplicate = FinEntry.objects.filter(tenant_id=principal.tenant_id, fund=fund,
        status="effective", event_date=cleaned["event_date"], kind=cleaned["kind"],
        amount=cleaned["amount"], category=category, method=cleaned["method"]).exists()
    from django.db.models import Max
    marker = AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    return {"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
        "request_id":request_id,"digest":digest(payload(cleaned)),
        "fund_digest":digest(fund_state(fund)), "category_name":category.name,
        "duplicate":duplicate,"audit_marker":marker}


def preview_entry(raw, fund_id, data):
    with scoped_access(raw, Scope("fund",fund_id), "finance.create",
                       business_guard=writable) as (principal,fund):
        fund = locked_fund(principal,fund)
        request_id, cleaned = normalized(data)
        proof = entry_proof(principal,fund,request_id,cleaned)
        return {"token":signing.dumps(proof,salt=SALT), "duplicate_warning":proof["duplicate"]}


def confirm_entry(raw, fund_id, data, token):
    with scoped_access(raw, Scope("fund",fund_id), "finance.create",
                       business_guard=writable) as (principal,fund):
        fund = locked_fund(principal,fund)
        request_id, cleaned = normalized(data)
        expected = {"tenant":principal.tenant_id,"actor":principal.account_id,
            "fund":fund.pk,"request_id":request_id,"digest":digest(payload(cleaned))}
        try:
            signed = signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if not isinstance(signed,dict) or any(signed.get(k)!=v for k,v in expected.items()):
            raise ValidationError("Yêu cầu đã thay đổi; cần xem trước lại.")
        code = request_code(principal,request_id)
        existing = FinEntry.objects.filter(tenant_id=principal.tenant_id,
            creator_id=principal.account_id,code=code).first()
        if existing:
            # Same operation returns its original outcome even if the
            # ledger was subsequently edited. Never disclose another fund.
            if existing.fund_id != fund.pk:
                raise ValidationError("Mã yêu cầu đã được sử dụng.")
            original = FinEntryRevision.objects.filter(tenant_id=principal.tenant_id,
                fund=fund,entry=existing,sequence=1,action="create").first()
            if not original or original.after.get("request_digest") != expected["digest"]:
                raise ValidationError("Mã yêu cầu đã được sử dụng.")
            return existing.pk
        proof = entry_proof(principal,fund,request_id,cleaned)
        check_token(token,SALT,proof)
        entry = FinEntry.objects.create(tenant_id=principal.tenant_id,fund=fund,
            code=code,creator_id=principal.account_id,**cleaned)
        after = dict(payload(cleaned),code=code,status="effective",version=1,
            request_digest=expected["digest"])
        FinEntryRevision.objects.create(tenant_id=principal.tenant_id,fund=fund,
            entry=entry,category_id=entry.category_id,sequence=1,action="create",
            actor_id=principal.account_id,after=after)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="finance.entry_create",object_kind="fin_entry",object_id=str(entry.pk),
            result="success",after={"fund_id":fund.pk,"version":1,"request_digest":expected["digest"]})
        return entry.pk
