"""External profiles and explicit church-only promotion, reusing person IDs."""
import uuid
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone

from accounts.security import normalize_identity
from .models import (Person,PersonCapacity,MemberState,PersonVersion,AuditEvent,
                     BaseAttendance,NewBelieverPeriod)
from .organization import authorized, clean_fields
from .scope_policy import Scope, permission_tuple_exists
from .people import (allowed,duplicates,digest_data,encode,phone_key,next_position,close_period,
                     clean_intake,intake_branches,allocate_initial)

FIELDS=("full_name","gender","birth_date","address","phone","external_church","note")
CONTACT=("address","phone")
SALT="external-person"
PROMOTE="external-promote"


def external_scope(principal,unit):
    if unit and (unit.kind not in ("hn","dn") or not unit.active):
        return None
    required=[("person.external_manage",""),("person.view","identity"),("person.search","identity")]
    if unit:
        required.extend([("org.view",""),("person.view","state"),("base.attendance","")])
    scopes=[Scope("church",principal.tenant_id)]
    if unit:
        scopes.append(Scope("unit",unit.pk))
    for scope in scopes:
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def require_external(principal,unit):
    scope=external_scope(principal,unit)
    if scope is None:
        raise PermissionDenied()
    return scope


def external_rows(principal):
    return Person.objects.filter(tenant_id=principal.tenant_id,
        pk__in=PersonCapacity.objects.filter(tenant_id=principal.tenant_id,kind="external",
            valid_to__isnull=True).values("person_id"))


def target(principal,unit,person_id):
    rows=external_rows(principal)
    if unit:
        rows=rows.filter(pk__in=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit,
            valid_to__isnull=True).values("person_id"))
    person=rows.filter(pk=person_id).first()
    if person is None:
        raise PermissionDenied()
    # Former official profiles need separate capacity/history handling.
    if person.member_code is not None or MemberState.objects.filter(person=person).exists():
        raise ValidationError("Hồ sơ từng là Tín Hữu cần xử lý tại cấp Hội Thánh.")
    return person


def editable_fields(principal,scope):
    has=lambda a,f:permission_tuple_exists(principal,scope,a,f)
    fields=["full_name","gender","birth_date"]
    if has("person.view","contact") and has("person.edit_contact","contact"):
        fields.extend(CONTACT)
    if has("person.view","state_reason"):
        fields.extend(("external_church","note"))
    return fields


class ExternalForm(forms.Form):
    full_name=forms.CharField(label="Họ tên",max_length=250)
    gender=forms.ChoiceField(label="Giới tính",choices=[("","Chưa khai báo"),("male","Nam"),("female","Nữ")],required=False)
    birth_date=forms.DateField(label="Ngày sinh",required=False,widget=forms.DateInput(attrs={"type":"date"}))
    address=forms.CharField(label="Địa chỉ",max_length=500,required=False)
    phone=forms.CharField(label="Điện thoại",max_length=50,required=False)
    external_church=forms.CharField(label="Hội Thánh trực thuộc (nếu có)",max_length=250,required=False)
    note=forms.CharField(label="Ghi chú",max_length=1000,required=False,widget=forms.Textarea)
    effective_on=forms.DateField(label="Ngày hiệu lực",widget=forms.DateInput(attrs={"type":"date"}),initial=timezone.localdate)
    def __init__(self,*args,fields,**kwargs):
        super().__init__(*args,**kwargs)
        for key in FIELDS:
            if key not in fields:
                self.fields.pop(key)
    def clean(self):
        d=super().clean()
        effective=d.get("effective_on")
        birth=d.get("birth_date")
        if effective and (effective>timezone.localdate() or (birth and birth>effective)):
            raise ValidationError("Ngày hiệu lực hoặc ngày sinh không hợp lệ.")
        return d


def form_meta(raw,unit_id,person_id):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        scope=require_external(principal,unit)
        fields=editable_fields(principal,scope)
        person=target(principal,unit,person_id) if person_id else None
        initial={k:getattr(person,k) for k in fields} if person else {}
        initial["effective_on"]=timezone.localdate()
        return {"initial":initial,"editable":fields,"unit_id":unit_id,"person_id":person_id,
                "name":unit.name if unit else "Hội Thánh"}


def prepare_external(principal,unit,person_id,data):
    scope=require_external(principal,unit)
    fields=editable_fields(principal,scope)
    person=target(principal,unit,person_id) if person_id else None
    cleaned=clean_fields(ExternalForm(data,fields=fields),data)
    effective=cleaned.pop("effective_on")
    values={key:cleaned.get(key,getattr(person,key) if person else None if key=="birth_date" else "") for key in FIELDS}
    candidates=[(pk,signals) for pk,signals in duplicates(principal.tenant_id,values) if not person or pk!=person.pk]
    seq,head=next_position(person,effective) if person else (1,None)
    if person and not any(getattr(person,k)!=values[k] for k in fields):
        raise ValidationError("Không có thay đổi.")
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk if unit else None,
           "person":person_id,"head":head,"seq":seq,"date":effective.isoformat(),
           "scope":scope.kind,"fields":fields,
           "digest":digest_data(values,candidates)}
    return person,values,candidates,effective,seq,proof,scope


def preview_external(raw,unit_id,person_id,data):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        person,values,candidates,effective,seq,proof,scope=prepare_external(principal,unit,person_id,data)
        return {"token":signing.dumps(proof,salt=SALT),"suspected":bool(candidates),
                "can_verify":scope.kind=="church"}


def check_token(token,salt,proof):
    try:
        signed=signing.loads(token,salt=salt,max_age=1800)
    except signing.BadSignature as exc:
        raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
    if signed!=proof:
        raise ValidationError("Dữ liệu hoặc quyền đã thay đổi; cần xem trước lại.")


def write_values(person,values):
    values=dict(values,normalized_name=normalize_identity(values["full_name"]),
        normalized_address=normalize_identity(values["address"]),normalized_phone=phone_key(values["phone"]))
    for k,v in values.items():
        setattr(person,k,v)
    person.save(update_fields=list(values))


def confirm_external(raw,unit_id,person_id,data,token,different=False):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        person,values,candidates,effective,seq,proof,scope=prepare_external(principal,unit,person_id,data)
        check_token(token,SALT,proof)
        if candidates and (not different or scope.kind!="church"):
            raise ValidationError("Cần đối chiếu tại Hội Thánh; tái sử dụng hồ sơ nếu cùng người.")
        created=person is None
        before={} if created else {k:encode(getattr(person,k)) for k in FIELDS if getattr(person,k)!=values[k]}
        if created:
            person=Person.objects.create(tenant_id=principal.tenant_id,full_name=values["full_name"],
                normalized_name=normalize_identity(values["full_name"]))
        write_values(person,values)
        common={"tenant_id":principal.tenant_id,"person":person,"actor_id":principal.account_id,
                "valid_from":effective,"from_sequence":seq}
        if created:
            PersonCapacity.objects.create(**common,kind="external")
        after={k:encode(v) for k,v in values.items() if created or k in before}
        if created:
            after["capacity"]="Hồ sơ bổ sung"
        PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="person.external_manage",effective_on=effective,sequence=seq,before=before,after=after)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="person.external_manage",object_kind="person",object_id=str(person.pk),result="success",
            after={"created":created,"unit_id":unit.pk if unit else None,"different_person_confirmed":bool(candidates and different)})
        if created and unit:
            from .base_attendance import record_audit
            BaseAttendance.objects.create(**{**common,"from_sequence":seq+1},unit=unit)
            PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
                action="base.attendance",effective_on=effective,sequence=seq+1,
                after={"base_attendance":{"unit_id":unit.pk,"state":"active"}})
            record_audit(principal,person,unit.pk,"active",effective,seq+1)
        return person.pk


def external_list(raw,params):
    with authorized(raw,[]) as (principal,_):
        can_manage=external_scope(principal,None) is not None
        can_promote=promotion_allowed(principal)
        if not can_manage and not can_promote:
            raise PermissionDenied()
        q=params.get("q","").strip()[:250]
        if q and not allowed(principal,"person.search","identity"):
            raise PermissionDenied()
        rows=external_rows(principal)
        if q:
            rows=rows.filter(normalized_name__contains=normalize_identity(q))
        page=Paginator(rows.order_by("normalized_name","pk").values("pk","full_name","member_code"),50).get_page(params.get("page"))
        return {"page":page,"q":q,"can_promote":can_promote,"can_manage":can_manage,
                "can_search":allowed(principal,"person.search","identity")}


def promotion_allowed(principal):
    return all(allowed(principal,a,f) for a,f in (
        ("person.change_capacity",""),("person.create",""),("person.view","identity"),("person.view","contact")))


def require_promotion(principal,person_id):
    if not promotion_allowed(principal):
        raise PermissionDenied()
    return target(principal,None,person_id)


def promotion_meta(raw,person_id):
    with authorized(raw,[]) as (principal,_):
        person=require_promotion(principal,person_id)
        initial={key:getattr(person,key) for key in ("full_name","gender","birth_date","address","phone","email")}
        initial.update(state="active",effective_on=timezone.localdate())
        return {"initial":initial,"person_id":person_id,"name":person.full_name,"branches":intake_branches(principal)}


def prepare_promotion(principal,person_id,data):
    person=require_promotion(principal,person_id)
    d=clean_intake(principal,data)
    effective=d["effective_on"]
    seq,head=next_position(person,effective)
    old=PersonCapacity.objects.get(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True)
    if (effective,seq)<=(old.valid_from,old.from_sequence):
        raise ValidationError("Ngày tiếp nhận không hợp lệ.")
    candidates=[(pk,signals) for pk,signals in duplicates(principal.tenant_id,d) if pk!=person.pk]
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"person":person.pk,
           "old":old.pk,"head":head,"seq":seq,"digest":digest_data(d,candidates)}
    return person,old,d,candidates,seq,proof


def preview_promotion(raw,person_id,data):
    with authorized(raw,[]) as (principal,_):
        person,old,d,candidates,seq,proof=prepare_promotion(principal,person_id,data)
        return {"token":signing.dumps(proof,salt=PROMOTE),"suspected":bool(candidates),"branch_name":d["branch_name"]}


def confirm_promotion(raw,person_id,data,token,different=False):
    with authorized(raw,[]) as (principal,_):
        person,old,d,candidates,seq,proof=prepare_promotion(principal,person_id,data)
        check_token(token,PROMOTE,proof)
        if candidates and not different:
            raise ValidationError("Cần xác minh hồ sơ nghi trùng.")
        effective=d["effective_on"]
        keys=("full_name","gender","birth_date","address","phone","email","marital","belief_date","baptism_date","baptism_place")
        before={key:encode(getattr(person,key)) for key in keys}
        before["capacity"]="Hồ sơ bổ sung"
        values={key:d[key] for key in keys}
        values["member_code"]="TH-"+uuid.uuid4().hex.upper()
        write_values(person,values)
        close_period(old,effective,seq)
        common={"tenant_id":principal.tenant_id,"person":person,"actor_id":principal.account_id,
                "valid_from":effective,"from_sequence":seq}
        PersonCapacity.objects.create(**common,kind="official")
        MemberState.objects.create(**common,state=d["state"],reason=d["reason"],note=d["note"])
        if d["new_believer"]:
            NewBelieverPeriod.objects.create(**common)
        warning=allocate_initial(principal,person,effective,seq) if d["state"]=="active" else ""
        PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="person.change_capacity",effective_on=effective,sequence=seq,before=before,
            after={**{k:encode(v) for k,v in values.items()},"capacity":"Tín Hữu chính thức",
                "state":d["state"],"reason":d["reason"],"note":d["note"],"new_believer":d["new_believer"],"allocation_warning":warning})
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="person.change_capacity",object_kind="person",object_id=str(person.pk),result="success",
            before={"capacity":"external"},after={"capacity":"official","member_code":person.member_code,"different_person_confirmed":bool(candidates and different)})
        if d["branch"] is not None:
            from .chi_phai import persist_move
            persist_move(principal,person,None,d["branch"],effective,seq+1,"cp.allocate",
                {"old":None,"new":d["branch"],"old_name":"Ngoài Chi Phái","new_name":d["branch_name"]})
        if d["state"]=="deceased":
            from .base_attendance import end_on_death
            end_on_death(principal,person,effective,seq)
        return person.pk
