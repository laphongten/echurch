"""Optional women's membership: explicit configured unit, no name heuristics."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone

from accounts.security import normalize_identity
from .departments import select_subgroup, version_for
from .models import BnMembership, SubgroupMembership, MemberState, PersonVersion, AuditEvent
from .organization import authorized, clean_fields
from .people import official_query, current_state, next_position, close_period, age_at
from .scope_policy import Scope, permission_tuple_exists

PICK_SALT="bn-women-pick"
MOVE_SALT="bn-women-move"


def supplement_scope(principal,unit):
    if unit.kind!="bn" or unit.department_mode!="manual" or not unit.women_supplement or not unit.active:
        return None
    required=[("org.view",""),("person.view","identity"),("person.view","state"),
              ("person.search","identity"),("bn.supplement","")]
    for scope in (Scope("church",principal.tenant_id),Scope("unit",unit.pk)):
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def require_supplement(principal,unit):
    if supplement_scope(principal,unit) is None:
        raise PermissionDenied()


def supplement_meta(raw,department_id):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        require_supplement(principal,unit)
        return {"department_id":unit.pk,"name":unit.name,"today":timezone.localdate().isoformat()}


def pick_women(raw,department_id,query):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        require_supplement(principal,unit)
        q=query.strip()
        if not q or len(q)>250:
            raise ValidationError("Nhập họ tên đầy đủ hoặc mã Tín Hữu.")
        memberships=BnMembership.objects.filter(tenant_id=principal.tenant_id,kind="supplement",valid_to__isnull=True)
        own=memberships.filter(department=unit)
        states=MemberState.objects.filter(tenant_id=principal.tenant_id,state="active",valid_to__isnull=True)
        rows=official_query(principal).filter(gender="female").filter(
            Q(normalized_name=normalize_identity(q)) | Q(member_code__iexact=q)).filter(
            Q(pk__in=own.values("person_id")) |
            (Q(pk__in=states.values("person_id")) & ~Q(pk__in=memberships.values("person_id"))))
        rows=list(rows.order_by("pk").values("pk","full_name","member_code")[:51])
        if len(rows)>50:
            raise ValidationError("Dùng mã Tín Hữu để xác định hồ sơ.")
        own_ids=set(own.filter(person_id__in=[r["pk"] for r in rows]).values_list("person_id",flat=True))
        return [{"name":r["full_name"],"code":r["member_code"],"operation":"leave" if r["pk"] in own_ids else "join",
                 "selection":signing.dumps({"tenant":principal.tenant_id,"actor":principal.account_id,
                     "unit":unit.pk,"person":r["pk"]},salt=PICK_SALT)} for r in rows]


class SupplementForm(forms.Form):
    operation=forms.ChoiceField(choices=[("join","Tham gia"),("leave","Kết thúc tham gia")])
    effective_on=forms.DateField()


def prepare(principal,unit,selection,data):
    require_supplement(principal,unit)
    try:
        picked=signing.loads(selection,salt=PICK_SALT,max_age=1800)
    except signing.BadSignature as exc:
        raise ValidationError("Lựa chọn không hợp lệ hoặc hết hạn.") from exc
    if not isinstance(picked,dict) or picked.get("tenant")!=principal.tenant_id or picked.get("actor")!=principal.account_id or picked.get("unit")!=unit.pk or type(picked.get("person")) is not int:
        raise PermissionDenied()
    person=official_query(principal).filter(pk=picked["person"],gender="female").first()
    if person is None:
        raise PermissionDenied()
    cleaned=clean_fields(SupplementForm(data),data)
    effective=cleaned["effective_on"]
    operation=cleaned["operation"]
    if effective>timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    seq,head=next_position(person,effective)
    old=BnMembership.objects.filter(tenant_id=principal.tenant_id,person=person,kind="supplement",valid_to__isnull=True).first()
    old_group=SubgroupMembership.objects.filter(tenant_id=principal.tenant_id,person=person,department=unit,valid_to__isnull=True).first()
    primary=BnMembership.objects.filter(tenant_id=principal.tenant_id,person=person,kind="primary",valid_to__isnull=True).first()
    group_id=None
    if operation=="join":
        if old or old_group or (primary and primary.department_id==unit.pk) or current_state(person).state!="active":
            raise ValidationError("Không đủ điều kiện tham gia Phụ Nữ bổ sung.")
        current=version_for(principal.tenant_id,"current")
        if current and effective>=current.effective_on:
            group_id=select_subgroup(principal.tenant_id,unit.pk,age_at(person.birth_date,effective))
    elif not old or old.department_id!=unit.pk:
        raise PermissionDenied()
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk,
           "unit_name":unit.name,"person":person.pk,"operation":operation,"head":head,
           "old":old.pk if old else None,"old_group":old_group.pk if old_group else None,
           "new_group":group_id,"date":effective.isoformat(),"seq":seq}
    if operation=="leave":
        from .unit_offices import impact_proof
        proof["office_impact"]=impact_proof(principal,person.pk,unit.pk,effective,seq)
    return person,old,old_group,group_id,effective,seq,proof


def preview_supplement(raw,department_id,selection,data):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        person,*_,proof=prepare(principal,unit,selection,data)
        return {"name":person.full_name,"code":person.member_code,
                "operation":"Tham gia" if proof["operation"]=="join" else "Kết thúc tham gia",
                "review_unit_leadership":proof.get("office_impact",{}).get("review",False),
                "token":signing.dumps(proof,salt=MOVE_SALT)}


def confirm_supplement(raw,department_id,selection,data,token):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        person,old,old_group,group_id,effective,seq,proof=prepare(principal,unit,selection,data)
        try:
            signed=signing.loads(token,salt=MOVE_SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if signed!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        join=proof["operation"]=="join"
        if join:
            common={"tenant_id":principal.tenant_id,"person":person,"department":unit,
                    "valid_from":effective,"from_sequence":seq,"actor_id":principal.account_id}
            BnMembership.objects.create(**common,kind="supplement")
            if group_id:
                SubgroupMembership.objects.create(**common,subgroup_id=group_id)
        else:
            if old_group:
                close_period(old_group,effective,seq)
            close_period(old,effective,seq)
        before={"phu_nu":None if join else unit.name}
        after={"phu_nu":unit.name if join else None}
        event=PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="bn.supplement",effective_on=effective,sequence=seq,before=before,after=after)
        if not join:
            from .unit_offices import record_unit_warnings
            record_unit_warnings(event,lost_bn=unit.pk)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,action="bn.supplement",
            object_kind="person",object_id=str(person.pk),result="success",
            before={"department_id":None if join else unit.pk,"group_id":old_group.subgroup_id if old_group else None},
            after={"department_id":unit.pk if join else None,"group_id":group_id,"effective_on":effective.isoformat()})
        return person.pk
