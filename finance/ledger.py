"""Ordinary receipts/payments, under exact fund grants and tenant/fund locks.

No HTTP endpoint or transfers yet. Future
ledger sources must be integrated before enabling mutations with those models.
"""
import hashlib
import json

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max, Sum, Q
from django.utils import timezone

from tenancy.external_people import check_token
from tenancy.models import AuditEvent, CpMembership, BnMembership, BaseAttendance
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access
from tenancy.people import allowed, official_query

from .models import FinCategory, FinEntry, FinEntryRevision, Fund, FundAdjustment, FundPeriod, FundTransfer
from .services import MAX_VND, fund_state, require_known_ledger, writable

SALT = "finance-entry-create"


DONOR_FIELDS=("donor_kind","donor_person_id","donor_name")


class DonorForm(forms.Form):
    donor_kind=forms.ChoiceField(choices=[("", "Không khai báo"),("person","Tín Hữu"),("external","Người ngoài"),("anonymous","Ẩn danh"),("collective","Dâng chung")],required=False)
    donor_person_id=forms.IntegerField(min_value=1,max_value=MAX_VND,required=False)
    donor_name=forms.CharField(max_length=250,required=False)


def donor_people(principal, fund, *, search=False):
    """One policy for donor selection and final validation; official persons only."""
    people=official_query(principal)
    if all(allowed(principal,"person.view",field) for field in ("identity","state")) and (
            not search or allowed(principal,"person.search","identity")):
        return people
    if not fund.unit_id or not fund.unit.active:
        return people.none()
    scope=Scope("unit",fund.unit_id)
    if not all(permission_tuple_exists(principal,scope,a,f)
               for a,f in (("org.view",""),("person.view","identity"),("person.view","state"))) or (
                search and not permission_tuple_exists(principal,scope,"person.search","identity")):
        return people.none()
    common={"tenant_id":principal.tenant_id,"valid_to__isnull":True}
    cp=CpMembership.objects.filter(**common,branch_id=fund.unit_id,branch__active=True).values("person_id")
    bn=BnMembership.objects.filter(**common,department_id=fund.unit_id,department__active=True).values("person_id")
    base=BaseAttendance.objects.filter(**common,unit_id=fund.unit_id,unit__active=True,
                                       unit__kind__in=("hn","dn")).values("person_id")
    return people.filter(Q(pk__in=cp)|Q(pk__in=bn)|Q(pk__in=base))


def validate_donor(principal,fund,action,data,cleaned):
    # Omitted donor fields preserve the existing identity during ordinary edits.
    if not any(key in data for key in DONOR_FIELDS):
        for key in DONOR_FIELDS:
            cleaned.pop(key,None)
        return
    scope=Scope("fund",fund.pk)
    if not permission_tuple_exists(principal,scope,action,"donor"):
        raise PermissionDenied()
    kind,person_id,name=(cleaned[k] for k in DONOR_FIELDS)
    if kind=="person":
        if not person_id or name:
            raise ValidationError("Chọn hồ sơ Tín Hữu, không nhập tên thay thế.")
        person=donor_people(principal,fund).filter(pk=person_id).first()
        if person is None:
            raise PermissionDenied()
        cleaned["donor_name"]=person.full_name
    elif kind=="external":
        if person_id or not name:
            raise ValidationError("Nhập tên người ngoài, không chọn hồ sơ.")
    elif person_id or name:
        raise ValidationError("Không nhập danh tính cho lựa chọn này.")


class EntryForm(DonorForm):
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


def check_balance(fund, day, kind, amount, *, remove=None, adjustment=0, remove_transfer=None):
    if fund.kind == Fund.Kind.SEASON:
        return
    # Group by effective day, not creation order. Check all subsequent
    # daily balances, including retroactive postings and later expenses.
    balance = fund.opening_amount
    deltas = {}
    rows = FinEntry.objects.filter(tenant_id=fund.tenant_id, fund=fund, status="effective")
    if remove is not None:
        rows = rows.exclude(pk=remove.pk)
    rows = rows.values("event_date","kind").annotate(total=Sum("amount"))
    for row in rows:
        d = row["event_date"]
        if not fund.start_date or d < fund.start_date:
            raise ValidationError("Sổ có giao dịch trước ngày quản lý; cần đối chiếu.")
        deltas[d] = deltas.get(d,0) + (row["total"] if row["kind"]=="income" else -row["total"])
    for row in FundAdjustment.objects.filter(tenant_id=fund.tenant_id,fund=fund).values("event_date").annotate(total=Sum("amount")):
        d=row["event_date"]
        if not fund.start_date or d<fund.start_date:
            raise ValidationError("Điều chỉnh trước ngày quản lý; cần đối chiếu.")
        deltas[d]=deltas.get(d,0)+row["total"]
    for field,sign in (("source", -1),("target", 1)):
        transfers=FundTransfer.objects.filter(tenant_id=fund.tenant_id,status="effective",**{field:fund})
        if remove_transfer is not None:
            transfers=transfers.exclude(pk=remove_transfer)
        for row in transfers.values("event_date").annotate(total=Sum("amount")):
            d=row["event_date"]
            if not fund.start_date or d<fund.start_date:
                raise ValidationError("Chuyển quỹ trước ngày quản lý.")
            deltas[d]=deltas.get(d,0)+sign*row["total"]
    if day is not None:
        deltas[day] = deltas.get(day,0) + (amount if kind=="income" else -amount) + adjustment
    for d in sorted(deltas):
        balance += deltas[d]
        if balance < 0:
            raise ValidationError("Giao dịch làm âm số dư quỹ tại ngày bị ảnh hưởng.")


def request_payload(cleaned,receipt_files):
    result=payload(cleaned)
    if receipt_files:
        result["receipt_files"]=receipt_files
    return result


def entry_proof(principal, fund, request_id, cleaned, receipt_files=()):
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
    marker = AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    return {"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
        "request_id":request_id,"digest":digest(request_payload(cleaned,receipt_files)),
        "fund_digest":digest(fund_state(fund)), "category_name":category.name,
        "duplicate":duplicate,"audit_marker":marker}


def preview_entry(raw, fund_id, data, *, uploads=()):
    from .receipts import prepare_initial,receipt_metadata
    from tenancy.private_files import quota,QUOTA_BYTES
    with scoped_access(raw, Scope("fund",fund_id), "finance.create",
                       business_guard=writable) as (principal,fund):
        fund = locked_fund(principal,fund)
        request_id, cleaned = normalized(data)
        validate_donor(principal,fund,"finance.create",data,cleaned)
        blobs=prepare_initial(principal,fund,uploads)
        if blobs and quota(principal)["used"]+sum(map(len,blobs))>QUOTA_BYTES:
            raise ValidationError("Kho riêng tư đã đầy (5 GiB).")
        proof = entry_proof(principal,fund,request_id,cleaned,receipt_metadata(blobs))
        return {"token":signing.dumps(proof,salt=SALT), "duplicate_warning":proof["duplicate"]}


def confirm_entry(raw, fund_id, data, token, *, uploads=()):
    from .receipts import prepare_initial,receipt_metadata,store_receipts
    with scoped_access(raw, Scope("fund",fund_id), "finance.create",
                       business_guard=writable) as (principal,fund):
        fund = locked_fund(principal,fund)
        request_id, cleaned = normalized(data)
        validate_donor(principal,fund,"finance.create",data,cleaned)
        blobs=prepare_initial(principal,fund,uploads)
        metadata=receipt_metadata(blobs)
        expected = {"tenant":principal.tenant_id,"actor":principal.account_id,
            "fund":fund.pk,"request_id":request_id,"digest":digest(request_payload(cleaned,metadata))}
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
        proof = entry_proof(principal,fund,request_id,cleaned,metadata)
        check_token(token,SALT,proof)
        entry = FinEntry.objects.create(tenant_id=principal.tenant_id,fund=fund,
            code=code,creator_id=principal.account_id,**cleaned)
        ids=store_receipts(principal,fund,entry,blobs)
        after = dict(payload(cleaned),code=code,status="effective",version=1,
            request_digest=expected["digest"],receipt_added_ids=ids)
        FinEntryRevision.objects.create(tenant_id=principal.tenant_id,fund=fund,
            entry=entry,category_id=entry.category_id,sequence=1,action="create",
            actor_id=principal.account_id,after=after)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="finance.entry_create",object_kind="fin_entry",object_id=str(entry.pk),
            result="success",after={"fund_id":fund.pk,"version":1,"request_digest":expected["digest"]})
        return entry.pk


EDIT_SALT = "finance-entry-change"


class ChangeForm(forms.Form):
    expected_version = forms.IntegerField(min_value=1, max_value=2**31-1)
    reason = forms.CharField(max_length=10000)


class EditForm(ChangeForm,DonorForm):
    event_date = forms.DateField()
    category_id = forms.IntegerField(min_value=1,max_value=MAX_VND)
    amount = forms.IntegerField(min_value=1,max_value=MAX_VND)
    method = forms.ChoiceField(choices=[("cash","Tiền mặt"),("bank","Chuyển khoản")])
    content = forms.CharField(max_length=10000)
    note = forms.CharField(max_length=10000,required=False)


def entry_state(entry):
    return {"id":entry.pk,"fund_id":entry.fund_id,"category_id":entry.category_id,
            "code":entry.code,"kind":entry.kind,"event_date":entry.event_date.isoformat(),
            "amount":entry.amount,"method":entry.method,"content":entry.content,"note":entry.note,
            "donor_kind":entry.donor_kind,"donor_person_id":entry.donor_person_id,"donor_name":entry.donor_name,
            "status":entry.status,"creator_id":entry.creator_id,
            "created_at":entry.created_at.isoformat(),"version":entry.version}


def change_action(operation):
    if operation not in ("edit","cancel"):
        raise PermissionDenied()
    return "finance."+operation


def require_change_periods(fund, entry, updated):
    # The original and destination months must both be open. Later
    # locked months need reopening only if their carried balance changes.
    old = entry.event_date.replace(day=1)
    new = updated["event_date"].replace(day=1) if updated else old
    sign = 1 if entry.kind=="income" else -1
    for month in FundPeriod.objects.filter(tenant_id=fund.tenant_id,fund=fund,locked=True,
            month__gte=min(old,new)).order_by("month").values_list("month",flat=True):
        delta = (-sign*entry.amount if old<month else 0)
        if updated and new<month:
            delta += sign*updated["amount"]
        if month in (old,new) or delta:
            raise ValidationError("Thay đổi ảnh hưởng kỳ đã khóa: "+month.isoformat())


def prepare_change(principal,fund,entry_id,operation,data):
    if type(entry_id) is not int or entry_id<=0:
        raise PermissionDenied()
    entry = FinEntry.objects.select_for_update().filter(tenant_id=principal.tenant_id,
        fund=fund,pk=entry_id).first()
    if entry is None:
        raise PermissionDenied()
    cleaned = clean_fields((EditForm if operation=="edit" else ChangeForm)(data),data)
    version = cleaned.pop("expected_version")
    reason = cleaned.pop("reason")
    if entry.status!="effective" or version!=entry.version or version>=2**31-1:
        raise ValidationError("Giao dịch đã thay đổi hoặc đã hủy.")
    if not fund.start_date or entry.event_date<fund.start_date:
        raise ValidationError("Cần đối chiếu ngày quản lý quỹ.")
    before = entry_state(entry)
    after = dict(before,version=entry.version+1)
    if operation=="edit":
        validate_donor(principal,fund,"finance.edit",data,cleaned)
        if cleaned["event_date"]<fund.start_date:
            raise ValidationError("Ngày phát sinh phải từ ngày bắt đầu quản lý quỹ.")
        category = FinCategory.objects.filter(tenant_id=principal.tenant_id,fund=fund,
            pk=cleaned["category_id"],kind=entry.kind).first()
        # An inactive historical category may remain, but cannot be newly selected.
        if category is None or (not category.active and category.pk!=entry.category_id):
            raise ValidationError("Danh mục không hợp lệ.")
        require_change_periods(fund,entry,cleaned)
        check_balance(fund,cleaned["event_date"],entry.kind,cleaned["amount"],remove=entry)
        after.update(payload(cleaned))
    else:
        require_change_periods(fund,entry,None)
        check_balance(fund,None,entry.kind,0,remove=entry)
        after["status"]="cancelled"
    marker=AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"fund":fund.pk,
           "entry":entry.pk,"operation":operation,"before_digest":digest(before),
           "after_digest":digest(after),"reason_digest":digest(reason),"audit_marker":marker}
    return entry,cleaned,before,after,reason,proof


def preview_change(raw,fund_id,entry_id,operation,data,*,_unit_correction=False):
    from .unit_settlement import correction_pending,require_correction
    guard=correction_pending if _unit_correction else writable
    with scoped_access(raw,Scope("fund",fund_id),change_action(operation),
                       business_guard=guard) as (principal,fund):
        fund=locked_fund(principal,fund)
        if _unit_correction:
            require_correction(principal,fund)
        entry,_,before,after,_,proof=prepare_change(principal,fund,entry_id,operation,data)
        if _unit_correction and (entry.event_date>fund.close_date or after["event_date"]>fund.close_date.isoformat()):
            raise ValidationError("Không ghi biến động sau ngày quyết toán.")
        # Content and notes are not returned by a mutation-only grant.
        fields=("id","event_date","category_id","amount","method","status","version")
        return {"before":{k:before[k] for k in fields},"after":{k:after[k] for k in fields},
                "token":signing.dumps(proof,salt=EDIT_SALT)}


def confirm_change(raw,fund_id,entry_id,operation,data,token,*,_unit_correction=False):
    from .unit_settlement import correction_pending,require_correction
    guard=correction_pending if _unit_correction else writable
    with scoped_access(raw,Scope("fund",fund_id),change_action(operation),
                       business_guard=guard) as (principal,fund):
        fund=locked_fund(principal,fund)
        if _unit_correction:
            require_correction(principal,fund)
        entry,cleaned,before,after,reason,proof=prepare_change(principal,fund,entry_id,operation,data)
        if _unit_correction and (entry.event_date>fund.close_date or after["event_date"]>fund.close_date.isoformat()):
            raise ValidationError("Không ghi biến động sau ngày quyết toán.")
        check_token(token,EDIT_SALT,proof)
        if operation=="edit":
            for key,value in cleaned.items():
                setattr(entry,key,value)
            fields=list(cleaned)
        else:
            entry.status="cancelled"
            fields=["status"]
        entry.version+=1
        entry.save(update_fields=fields+["version"])
        FinEntryRevision.objects.create(tenant_id=principal.tenant_id,fund=fund,
            entry=entry,category_id=entry.category_id,sequence=entry.version,action=operation,
            before=before,after=after,reason=reason,actor_id=principal.account_id)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="finance.entry_"+operation,object_kind="fin_entry",object_id=str(entry.pk),
            result="success",reason=reason,before={"fund_id":fund.pk,"version":before["version"]},
            after={"fund_id":fund.pk,"version":entry.version,"status":entry.status})
        return entry.pk
