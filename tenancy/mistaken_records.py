"""FR-TH-12: invalidate only an isolated mistaken intake, preserving mandatory audit.

No DELETE of immutable history or reuse of the old member code. A voided intake
is not a fourth member state; it has no current capacity. Future historical
business reports must exclude the invalidated intake, not count it as a transfer.
"""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied,ValidationError
from django.utils import timezone

from .models import Person,PersonCapacity,MemberState,PersonVersion,AuditEvent
from .organization import authorized,clean_fields
from .people import allowed,digest_data,next_position,close_period,official_query
from .external_people import external_scope,external_rows

SALT="person-mistaken-record"


class MistakenForm(forms.Form):
    reason=forms.CharField(label="Lý do xác nhận nhập nhầm",max_length=500,widget=forms.Textarea)
    confirmed=forms.BooleanField(label="Xác nhận đây là hồ sơ nhập nhầm, không phải người ngưng sinh hoạt hoặc chuyển đi.")


def can_delete(p):
    return all(allowed(p,a,f) for a,f in (("person.delete",""),("person.view","identity"),
        ("person.view","state"),("audit.view","history")))


def target(p,person_id):
    if not can_delete(p):
        raise PermissionDenied()
    person=official_query(p).filter(pk=person_id).first()
    if person is None and external_scope(p,None) is not None:
        person=external_rows(p).filter(pk=person_id).first()
    if person is None:
        raise PermissionDenied()
    return person


def eligibility(p,person):
    """Fail closed on all current/historical relational dependencies.

    The only permitted references are the mandatory original intake rows.
    Inspect reverse relations rather than a fixed list of current modules.
    New modules with non-FK references must integrate their own guard here.
    """
    capacities=list(PersonCapacity.objects.filter(tenant_id=p.tenant_id,person=person)[:2])
    states=list(MemberState.objects.filter(tenant_id=p.tenant_id,person=person)[:2])
    versions=list(PersonVersion.objects.filter(tenant_id=p.tenant_id,person=person)[:2])
    if len(capacities)!=1 or len(versions)!=1:
        raise ValidationError("Hồ sơ đã có lịch sử hoặc tư cách thay đổi; không được xóa nhập nhầm.")
    capacity,version=capacities[0],versions[0]
    official=capacity.kind=="official"
    expected_action="intake" if official else "person.external_manage"
    if capacity.valid_to is not None or version.sequence!=1 or version.before or version.action!=expected_action:
        raise ValidationError("Hồ sơ đã có lịch sử nghiệp vụ; không được xóa nhập nhầm.")
    if (capacity.valid_from,capacity.from_sequence)!=(version.effective_on,version.sequence):
        raise ValidationError("Dữ liệu khởi tạo không nhất quán.")
    if official:
        if len(states)!=1 or states[0].state!="active" or states[0].valid_to is not None or states[0].reason or states[0].note or (
            states[0].valid_from,states[0].from_sequence)!=(capacity.valid_from,capacity.from_sequence):
            raise ValidationError("Hồ sơ đã có trạng thái khác hoặc lịch sử trạng thái; không được xóa nhập nhầm.")
    elif states or person.member_code:
        raise ValidationError("Hồ sơ từng là Tín Hữu; không được xóa nhập nhầm.")
    for rel in Person._meta.related_objects:
        model=rel.related_model
        if model in (PersonCapacity,MemberState,PersonVersion):
            continue
        # Never disclose the type or existence of a specific hidden relation.
        if model._base_manager.filter(**{rel.field.attname:person.pk}).exists():
            raise ValidationError("Hồ sơ đã phát sinh dữ liệu liên quan; không được xóa nhập nhầm.")
    audit=list(AuditEvent.objects.filter(tenant_id=p.tenant_id,object_kind="person",object_id=str(person.pk)).order_by("pk")[:2])
    expected_audit="person.create" if official else "person.external_manage"
    if len(audit)!=1 or audit[0].action!=expected_audit or audit[0].result!="success" or (
        not official and audit[0].after.get("created") is not True):
        raise ValidationError("Hồ sơ đã có thao tác nghiệp vụ hoặc thiếu căn cứ khởi tạo.")
    return capacity,states[0] if states else None,version,audit[0]


def meta(raw,person_id):
    with authorized(raw,[]) as (p,_):
        person=target(p,person_id)
        result={"person_id":person.pk,"name":person.full_name,"code":person.member_code,
                "external":person.member_code is None}
        try:
            eligibility(p,person)
        except ValidationError as exc:
            result["error"]=exc.messages[0]
        return result


def prepare(p,person_id,data):
    person=target(p,person_id)
    capacity,state,version,audit=eligibility(p,person)
    d=clean_fields(MistakenForm(data),data)
    day=timezone.localdate()
    seq,head=next_position(person,day)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"person":person.pk,
           "digest":digest_data({"input":d,"capacity":capacity.pk,"state":state.pk if state else None,
             "version":version.pk,"audit":audit.pk,"day":day,"sequence":seq,"head":head,
             "identity":[person.member_code,person.full_name,person.gender,person.birth_date,person.address,
               person.phone,person.email,person.marital,person.belief_date,person.baptism_date,
               person.baptism_place,person.external_church,person.note]},[])}
    return person,capacity,state,d,day,seq,proof


def preview(raw,person_id,data):
    with authorized(raw,[]) as (p,_):
        *_,proof=prepare(p,person_id,data)
        return signing.dumps(proof,salt=SALT)


def confirm(raw,person_id,data,token):
    with authorized(raw,[]) as (p,_):
        person,capacity,state,d,day,seq,proof=prepare(p,person_id,data)
        try:
            signed=signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if signed!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        Person.objects.select_for_update().get(pk=person.pk)
        # Recheck immediately before mutation. Existing tenant guard also
        # serializes every business mutation and authorization change.
        eligibility(p,person)
        if state:
            close_period(state,day,seq)
        close_period(capacity,day,seq)
        PersonVersion.objects.create(tenant_id=p.tenant_id,person=person,actor_id=p.account_id,
            action="person.delete_mistaken",effective_on=day,sequence=seq,
            before={"capacity":"Tín Hữu chính thức" if state else "Hồ sơ bổ sung"},
            after={"capacity":"Đã hủy hồ sơ nhập nhầm"})
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="person.delete_mistaken",object_kind="person",object_id=str(person.pk),
            result="success",reason=d["reason"],after={"member_code":person.member_code,"voided_intake":True})
        return capacity.kind
