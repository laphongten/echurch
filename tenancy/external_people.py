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
                     BaseAttendance,NewBelieverPeriod,CpMembership,BnMembership,SubgroupMembership)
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
    # Former members are still external profiles; preserve their stable code
    # and required identity fields when updating through the allowed scope.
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
    if person and person.member_code and (not values["address"] or values["gender"] not in ("male","female")):
        raise ValidationError("Giữ địa chỉ và giới tính hợp lệ của hồ sơ từng là Tín Hữu.")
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
        from .person_merge import can_merge
        from .mistaken_records import can_delete
        merge=can_manage and can_merge(principal)
        if not can_manage and not can_promote:
            raise PermissionDenied()
        q=params.get("q","").strip()[:250]
        if q and not allowed(principal,"person.search","identity"):
            raise PermissionDenied()
        rows=external_rows(principal)
        if q:
            predicate=Q(normalized_name__contains=normalize_identity(q))|Q(member_code__iexact=q)
            if can_manage and allowed(principal,"person.view","identity"):
                from .models import PersonMerge
                predicate |= Q(pk__in=PersonMerge.objects.filter(tenant_id=principal.tenant_id,duplicate__member_code__iexact=q).values("canonical_id"))
            rows=rows.filter(predicate)
        page=Paginator(rows.order_by("normalized_name","pk").values("pk","full_name","member_code"),50).get_page(params.get("page"))
        # Materialize under the tenant transaction; templates must not query
        # RLS-protected records after the tenant context has been released.
        page.object_list=list(page.object_list)
        return {"page":page,"q":q,"can_promote":can_promote,"can_manage":can_manage,
                "can_delete":can_manage and can_delete(principal),"can_merge":merge,"can_search":allowed(principal,"person.search","identity"),
                "can_history":allowed(principal,"audit.view","history") and allowed(principal,"person.view","identity")}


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
        initial={key:getattr(person,key) for key in ("full_name","gender","birth_date","address","phone","email","occupation")}
        initial.update(state="active",effective_on=timezone.localdate())
        return {"initial":initial,"person_id":person_id,"name":person.full_name,"branches":intake_branches(principal),
                "returning":bool(person.member_code)}


def prepare_promotion(principal,person_id,data):
    person=require_promotion(principal,person_id)
    returning=bool(person.member_code)
    from .people import CIRCUMSTANCES
    if set(data) & {"family_mode", "family_id", "relationship", "own_branch"}:
        raise ValidationError("Liên kết gia đình sau khi tiếp nhận.")
    spiritual=("marital","belief_date","baptism_date","baptism_place","baptism_status","family_condition",*CIRCUMSTANCES,"new_believer")
    if returning and any(data.get(k) for k in spiritual):
        raise PermissionDenied("Tái tiếp nhận giữ thông tin thuộc linh; chỉnh sửa bằng nghiệp vụ riêng.")
    d=clean_intake(principal,data)
    if returning:
        for k in spiritual[:-1]:
            d[k]=getattr(person,k)
        d["new_believer"]=NewBelieverPeriod.objects.filter(person=person,valid_to__isnull=True).exists()
    if MemberState.objects.filter(person=person,valid_to__isnull=True).exists():
        raise ValidationError("Hồ sơ có trạng thái chính thức chưa kết thúc; cần xử lý dữ liệu nguồn.")
    effective=d["effective_on"]
    seq,head=next_position(person,effective)
    old=PersonCapacity.objects.get(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True)
    if (effective,seq)<=(old.valid_from,old.from_sequence):
        raise ValidationError("Ngày tiếp nhận không hợp lệ.")
    candidates=[(pk,signals) for pk,signals in duplicates(principal.tenant_id,d) if pk!=person.pk]
    from .people import allocation_plan
    plan=allocation_plan(principal,person,d["birth_date"],effective) if d["state"]=="active" else None
    bases=list(BaseAttendance.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True)
               .order_by("pk").values_list("pk",flat=True))
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"person":person.pk,
           "old":old.pk,"head":head,"seq":seq,"digest":digest_data(d,candidates),
           "impact_digest":digest_data({"allocation":plan,"bases":bases},[])}
    return person,old,d,candidates,seq,proof,plan


def preview_promotion(raw,person_id,data):
    with authorized(raw,[]) as (principal,_):
        person,old,d,candidates,seq,proof,plan=prepare_promotion(principal,person_id,data)
        labels=[]
        if plan and allowed(principal,"org.view"):
            from .models import OrganizationUnit,Subgroup
            for label,key,model in (("Ban chính dự kiến","new",OrganizationUnit),("Ban con dự kiến","new_group",Subgroup)):
                name=model.objects.filter(tenant_id=principal.tenant_id,pk=plan[key]).values_list("name",flat=True).first() if plan[key] else None
                labels.append((label,name or "Chưa phân"))
        return {"token":signing.dumps(proof,salt=PROMOTE),"suspected":bool(candidates),"branch_name":d["branch_name"],
                "state":d["state"],"allocation_labels":labels,"allocation_warning":bool(plan and plan["warning"])}


def confirm_promotion(raw,person_id,data,token,different=False):
    with authorized(raw,[]) as (principal,_):
        person,old,d,candidates,seq,proof,_=prepare_promotion(principal,person_id,data)
        check_token(token,PROMOTE,proof)
        if candidates and not different:
            raise ValidationError("Cần xác minh hồ sơ nghi trùng.")
        effective=d["effective_on"]
        from .people import CIRCUMSTANCES
        keys=("full_name","gender","birth_date","address","phone","email","marital","belief_date","baptism_date","baptism_place","occupation","baptism_status","family_condition",*CIRCUMSTANCES)
        before={key:encode(getattr(person,key)) for key in keys}
        before["capacity"]="Hồ sơ bổ sung"
        values={key:d[key] for key in keys}
        values["member_code"]=person.member_code or "TH-"+uuid.uuid4().hex.upper()
        write_values(person,values)
        close_period(old,effective,seq)
        common={"tenant_id":principal.tenant_id,"person":person,"actor_id":principal.account_id,
                "valid_from":effective,"from_sequence":seq}
        PersonCapacity.objects.create(**common,kind="official")
        MemberState.objects.create(**common,state=d["state"],reason=d["reason"],note=d["note"])
        if d["new_believer"] and not NewBelieverPeriod.objects.filter(person=person,valid_to__isnull=True).exists():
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


DEMOTE="official-to-external"


def demotion_allowed(principal):
    return all(allowed(principal,a,f) for a,f in (
        ("person.change_capacity",""),("person.view","identity"),("person.view","state"),
        ("person.view","state_reason"),("org.view","")))


def demotion_target(principal,person_id):
    from .people import official_query,current_state
    if not demotion_allowed(principal):
        raise PermissionDenied()
    person=official_query(principal).filter(pk=person_id).first()
    if person is None:
        raise PermissionDenied()
    state=current_state(person)
    if state.state!="inactive":
        raise ValidationError("Chỉ chuyển tư cách sau khi ghi nhận Ngưng sinh hoạt do chuyển Hội Thánh.")
    if not BaseAttendance.objects.filter(tenant_id=principal.tenant_id,person=person,unit__active=True,
                                         valid_to__isnull=True).exists():
        raise ValidationError("Chỉ chuyển theo luồng này nếu thực tế còn sinh hoạt tại Hội Nhánh/Điểm Nhóm.")
    return person,state


class DemotionForm(forms.Form):
    effective_on=forms.DateField(label="Ngày hiệu lực",widget=forms.DateInput(attrs={"type":"date"}),initial=timezone.localdate)
    confirmed=forms.BooleanField(label="Xác nhận đã chuyển Hội Thánh và vẫn sinh hoạt tại cơ sở")


def demotion_meta(raw,person_id):
    with authorized(raw,[]) as (principal,_):
        person,state=demotion_target(principal,person_id)
        return {"name":person.full_name,"person_id":person.pk,"reason":state.reason}


def prepare_demotion(principal,person_id,data):
    person,state=demotion_target(principal,person_id)
    d=clean_fields(DemotionForm(data),data)
    effective=d["effective_on"]
    if effective>timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    seq,head=next_position(person,effective)
    old=PersonCapacity.objects.get(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True)
    cp=CpMembership.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True).select_related("branch").first()
    bn=list(BnMembership.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True).select_related("department").order_by("pk"))
    groups=list(SubgroupMembership.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True).order_by("pk"))
    bases=list(BaseAttendance.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True).order_by("pk").values_list("pk",flat=True))
    from .models import DeaconMembership,BtsAssignment,UnitOfficeAssignment
    from .church_leadership import snapshot as leadership_snapshot
    from .unit_offices import snapshot as office_snapshot
    bcs=list(DeaconMembership.objects.filter(tenant_id=principal.tenant_id,person=person,
        valid_to__isnull=True).order_by("pk"))
    bts=list(BtsAssignment.objects.filter(tenant_id=principal.tenant_id,deacon__in=bcs,
        valid_to__isnull=True).order_by("pk"))
    unit_offices=list(UnitOfficeAssignment.objects.filter(tenant_id=principal.tenant_id,person=person,
        unit__kind__in=("cp","bn"),valid_to__isnull=True).order_by("pk"))
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"person":person.pk,
           "date":effective.isoformat(),"seq":seq,"head":head,"capacity":old.pk,"state":state.pk,
           "unit_offices":[office_snapshot(row) for row in unit_offices],
           "bcs":[leadership_snapshot(row) for row in bcs],"bts":[leadership_snapshot(row) for row in bts],
           "cp":cp.pk if cp else None,"bn":[row.pk for row in bn],"groups":[row.pk for row in groups],"bases":bases}
    return person,state,old,cp,bn,groups,effective,seq,proof


def preview_demotion(raw,person_id,data):
    with authorized(raw,[]) as (principal,_):
        person,state,old,cp,bn,groups,effective,seq,proof=prepare_demotion(principal,person_id,data)
        return {"token":signing.dumps(proof,salt=DEMOTE),"cp":cp.branch.name if cp else "Ngoài Chi Phái",
                "departments":[row.department.name for row in bn],"groups":len(groups),"bases":len(proof["bases"]),
                "review_church_leadership":bool(proof["bcs"] or proof["bts"]),
                "review_unit_leadership":bool(proof["unit_offices"])}


def confirm_demotion(raw,person_id,data,token):
    with authorized(raw,[]) as (principal,_):
        person,state,old,cp,bn,groups,effective,seq,proof=prepare_demotion(principal,person_id,data)
        check_token(token,DEMOTE,proof)
        for row in groups+bn:
            close_period(row,effective,seq)
        from .families import end_eligibility
        end_eligibility(principal,person,effective,seq,lost_capacity=True)
        close_period(state,effective,seq)
        close_period(old,effective,seq)
        PersonCapacity.objects.create(tenant_id=principal.tenant_id,person=person,kind="external",
            valid_from=effective,from_sequence=seq,actor_id=principal.account_id)
        # A capacity change is not an explicit end of the new-believer classification.
        # Keep it in source; official-only statistics exclude the external interval.
        event=PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="person.change_capacity",effective_on=effective,sequence=seq,
            before={"capacity":"Tín Hữu chính thức","state":state.state},
            after={"capacity":"Hồ sơ bổ sung","state":None})
        from .church_leadership import record_deacon_warnings
        record_deacon_warnings(event)
        from .unit_offices import record_unit_warnings
        record_unit_warnings(event)
        if cp:
            from .chi_phai import persist_move
            persist_move(principal,person,cp,None,effective,seq+1,"cp.transfer",
                {"old":cp.branch_id,"new":None,"old_name":cp.branch.name,"new_name":"Ngoài Chi Phái"})
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="person.change_capacity",object_kind="person",object_id=str(person.pk),result="success",
            before={"capacity":"official"},after={"capacity":"external","effective_on":effective.isoformat(),
                "closed_departments":[row.department_id for row in bn],"preserved_base_count":len(proof["bases"]),
                "review_leadership":True})
        return person.pk
