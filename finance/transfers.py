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


def pair(principal,first_id,second_id,*,action="finance.transfer"):
    require_known_ledger()
    ids={first_id,second_id}
    if len(ids)!=2:
        raise ValidationError("Hai quỹ phải khác nhau.")
    for fid in sorted(ids):
        require_scoped_permission(principal,Scope("fund",fid),action,business_guard=writable)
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


def preview_transfer(raw,source_id,data,*,uploads=()):
    with scoped_access(raw,Scope("fund",source_id),"finance.transfer",business_guard=writable) as (p,fund):
        from .transfer_receipts import prepare_initial, receipt_metadata
        source,target,_,proof=prepare_transfer(p,fund,data)
        proof["files"]=receipt_metadata(prepare_initial(p,source,target,uploads))
        return {"amount":proof["amount"],"receipt_count":len(proof["files"]),"token":signing.dumps(proof,salt=SALT)}


def confirm_transfer(raw,source_id,data,token,*,uploads=()):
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
        from .transfer_receipts import prepare_initial, receipt_metadata, store
        blobs=prepare_initial(p,source,target,uploads)
        if signed.get("files",[])!=receipt_metadata(blobs):
            raise ValidationError("Chứng từ đã thay đổi; cần xem trước lại.")
        previous=FundTransfer.objects.filter(tenant_id=p.tenant_id,actor_id=p.account_id,request_id=cleaned["request_id"]).first()
        if previous:
            if previous.request_digest!=digest(signed):
                raise ValidationError("Mã yêu cầu đã sử dụng.")
            return previous.pk
        source,target,cleaned,proof=prepare_transfer(p,fund,data)
        proof["files"]=receipt_metadata(blobs)
        check_token(token,SALT,proof)
        row=record_transfer(p,source,target,cleaned,proof)
        ids=store(p,row,blobs)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="finance.transfer",
            object_kind="fund_transfer",object_id=str(row.pk),result="success",reason=cleaned["reason"],
            after={"source_id":source.pk,"target_id":target.pk,"amount":row.amount,"event_date":row.event_date.isoformat(),"receipt_ids":ids})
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


def preview_settlement(raw,season_id,data,*,uploads=()):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",business_guard=writable) as (p,fund):
        from .transfer_receipts import prepare_initial, receipt_metadata
        _,source,target,_,proof=prepare_settlement(p,fund,data)
        proof["files"]=receipt_metadata(prepare_initial(p,source,target,uploads))
        return {"amount":proof["amount"],"source_id":proof["source"],"target_id":proof["target"],"receipt_count":len(proof["files"]),
                "token":signing.dumps(proof,salt=SALT)}


def confirm_settlement(raw,season_id,data,token,*,uploads=()):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",business_guard=writable) as (p,fund):
        from .transfer_receipts import prepare_initial, receipt_metadata, store
        season,source,target,cleaned,proof=prepare_settlement(p,fund,data)
        blobs=prepare_initial(p,source,target,uploads)
        proof["files"]=receipt_metadata(blobs)
        check_token(token,SALT,proof)
        row=record_transfer(p,source,target,cleaned,proof) if proof["amount"] else None
        ids=store(p,row,blobs) if row else []
        if balance_at(season,cleaned["event_date"])!=0:
            raise ValidationError("Quỹ chưa về 0.")
        before=fund_state(season)
        season.state=Fund.State.CLOSED
        season.close_date=cleaned["event_date"]
        season.save(update_fields=["state","close_date"])
        after=dict(fund_state(season),transfer_id=row.pk if row else None,receipt_ids=ids)
        seq=(FundVersion.objects.filter(tenant_id=p.tenant_id,fund=season).aggregate(last=Max("sequence"))["last"] or 0)+1
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=season,sequence=seq,action="settle",
            before=before,after=after,reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="finance.settle",
            object_kind="fund",object_id=str(season.pk),result="success",reason=cleaned["reason"],
            before=before,after=after)
        return season.pk


CHANGE_SALT="finance-transfer-change"


class TransferChangeForm(forms.Form):
    expected_version=forms.IntegerField(min_value=1,max_value=2**31-2)
    reason=forms.CharField(max_length=10000)


class TransferEditForm(TransferChangeForm):
    event_date=forms.DateField()
    amount=forms.IntegerField(min_value=1,max_value=MAX_VND)


def transfer_state(row):
    return {"id":row.pk,"source_id":row.source_id,"target_id":row.target_id,
            "event_date":row.event_date.isoformat(),"amount":row.amount,"status":row.status,
            "version":row.version,"reason":row.reason}


def prepare_transfer_change(p,fund,transfer_id,operation,data):
    require_known_ledger()
    if operation not in ("edit","cancel") or type(transfer_id) is not int or transfer_id<=0:
        raise PermissionDenied()
    row=FundTransfer.objects.filter(tenant_id=p.tenant_id,source=fund,pk=transfer_id).first()
    if not row:
        raise PermissionDenied()
    source,target=pair(p,row.source_id,row.target_id,action="finance."+operation)
    row=FundTransfer.objects.select_for_update().get(tenant_id=p.tenant_id,pk=row.pk)
    cleaned=clean_fields((TransferEditForm if operation=="edit" else TransferChangeForm)(data),data)
    if row.status!="effective" or row.version!=cleaned["expected_version"]:
        raise ValidationError("Giao dịch đã thay đổi hoặc đã hủy.")
    day=cleaned.get("event_date")
    amount=cleaned.get("amount",0)
    old_month=row.event_date.replace(day=1)
    new_month=day.replace(day=1) if day else old_month
    for f,sign in ((source,-1),(target,1)):
        if not f.start_date or row.event_date<f.start_date or (day and day<f.start_date):
            raise ValidationError("Ngày trước ngày quản lý quỹ.")
        for month in FundPeriod.objects.filter(tenant_id=p.tenant_id,fund=f,locked=True,
                month__gte=min(old_month,new_month)).order_by("month").values_list("month",flat=True):
            delta=(-sign*row.amount if old_month<month else 0)+(sign*amount if day and new_month<month else 0)
            if month in (old_month,new_month) or delta:
                raise ValidationError("Thay đổi ảnh hưởng kỳ đã khóa.")
        check_balance(f,day,"income" if sign==1 else "expense",amount,remove_transfer=row.pk)
    if day and balance_at(source,day,remove_transfer=row.pk)<amount:
        raise ValidationError("Quỹ chuyển không đủ số dư.")
    before=transfer_state(row)
    after=dict(before,version=row.version+1)
    if day:
        after.update(event_date=day.isoformat(),amount=amount)
    else:
        after["status"]="cancelled"
    marker=AuditEvent.objects.filter(tenant_id=p.tenant_id).aggregate(last=Max("pk"))["last"]
    proof={"tenant":p.tenant_id,"actor":p.account_id,"operation":operation,
           "before_digest":digest(before),"after_digest":digest(after),
           "reason_digest":digest(cleaned["reason"]),"audit_marker":marker}
    return row,cleaned,before,after,proof


def preview_transfer_change(raw,source_id,transfer_id,operation,data):
    if operation not in ("edit","cancel"):
        raise PermissionDenied()
    with scoped_access(raw,Scope("fund",source_id),"finance."+operation,business_guard=writable) as (p,fund):
        _,_,before,after,proof=prepare_transfer_change(p,fund,transfer_id,operation,data)
        return {"before":{k:v for k,v in before.items() if k!="reason"},
                "after":{k:v for k,v in after.items() if k!="reason"},
                "token":signing.dumps(proof,salt=CHANGE_SALT)}


def confirm_transfer_change(raw,source_id,transfer_id,operation,data,token):
    if operation not in ("edit","cancel"):
        raise PermissionDenied()
    with scoped_access(raw,Scope("fund",source_id),"finance."+operation,business_guard=writable) as (p,fund):
        row,cleaned,before,after,proof=prepare_transfer_change(p,fund,transfer_id,operation,data)
        check_token(token,CHANGE_SALT,proof)
        fields=["version"]
        if operation=="edit":
            row.event_date=cleaned["event_date"]
            row.amount=cleaned["amount"]
            fields+=["event_date","amount"]
        else:
            row.status="cancelled"
            fields+=["status"]
        row.version+=1
        row.save(update_fields=fields)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="finance.transfer_"+operation,object_kind="fund_transfer",object_id=str(row.pk),
            result="success",reason=cleaned["reason"],before=before,after=after)
        return row.pk


REOPEN_SALT="finance-settlement-reopen"


class ReprocessForm(forms.Form):
    reason=forms.CharField(max_length=10000)
    expected_sequence=forms.IntegerField(min_value=1,max_value=2**31-2)


def prepare_reprocess(p,fund,data):
    require_known_ledger()
    if fund.kind!=Fund.Kind.SEASON or fund.state!=Fund.State.CLOSED or not fund.close_date:
        raise ValidationError("Chỉ xử lý lại quỹ phát sinh đã quyết toán.")
    cleaned=clean_fields(ReprocessForm(data),data)
    latest=FundVersion.objects.filter(tenant_id=p.tenant_id,fund=fund).order_by("-sequence").first()
    if not latest or latest.sequence!=cleaned["expected_sequence"] or latest.action!="settle":
        raise ValidationError("Phiên bản quyết toán đã thay đổi.")
    transfer_id=latest.after.get("transfer_id")
    transfer=None
    ids={fund.pk}
    if transfer_id:
        transfer=FundTransfer.objects.filter(tenant_id=p.tenant_id,pk=transfer_id,status="effective").first()
        if not transfer or fund.pk not in (transfer.source_id,transfer.target_id):
            raise ValidationError("Không xác định được chuyển quỹ quyết toán.")
        ids.update((transfer.source_id,transfer.target_id))
        for fid in sorted(ids):
            require_scoped_permission(p,Scope("fund",fid),"finance.transfer",
                business_guard=lambda f:f.pk==fund.pk or writable(f))
    # Keep the previous settlement movement intact. Reopening only permits
    # subsequent explicit correction, followed by a fresh settlement.
    for fid in sorted(ids):
        require_scoped_permission(p,Scope("fund",fid),"finance.settle",
            business_guard=lambda f:f.pk==fund.pk or writable(f))
    rows={f.pk:f for f in Fund.objects.select_for_update().filter(tenant_id=p.tenant_id,pk__in=ids).order_by("pk")}
    season=rows[fund.pk]
    # Reprocessing changes lifecycle only, never money or period locks.
    # Reopen any affected month explicitly after this transition, using
    # finance.reopen before a correction that changes locked figures.
    before=fund_state(season)
    after=dict(before,state=Fund.State.ACTIVE,close_date=None)
    marker=AuditEvent.objects.filter(tenant_id=p.tenant_id).aggregate(last=Max("pk"))["last"]
    proof={"tenant":p.tenant_id,"actor":p.account_id,"fund":season.pk,
           "sequence":latest.sequence,"before_digest":digest(before),"after_digest":digest(after),
           "reason_digest":digest(cleaned["reason"]),"audit_marker":marker}
    return season,cleaned,before,after,proof


def preview_reprocess(raw,season_id,data):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",
                       business_guard=lambda f:f.kind==Fund.Kind.SEASON and f.state==Fund.State.CLOSED) as (p,fund):
        _,_,_,_,proof=prepare_reprocess(p,fund,data)
        return {"token":signing.dumps(proof,salt=REOPEN_SALT)}


def confirm_reprocess(raw,season_id,data,token):
    with scoped_access(raw,Scope("fund",season_id),"finance.settle",
                       business_guard=lambda f:f.kind==Fund.Kind.SEASON and f.state==Fund.State.CLOSED) as (p,fund):
        season,cleaned,before,after,proof=prepare_reprocess(p,fund,data)
        check_token(token,REOPEN_SALT,proof)
        season.state=Fund.State.ACTIVE
        season.close_date=None
        season.save(update_fields=["state","close_date"])
        FundVersion.objects.create(tenant_id=p.tenant_id,fund=season,sequence=proof["sequence"]+1,
            action="reprocess",before=before,after=after,reason=cleaned["reason"],actor_id=p.account_id)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="finance.settlement_reprocess",
            object_kind="fund",object_id=str(season.pk),result="success",reason=cleaned["reason"],
            before=before,after=after)
        return season.pk
