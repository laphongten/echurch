"""FR-CP-01/FR-BN-08/FR-HN-DN-01: recorded unit offices, independent of membership/grants."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone
from accounts.security import normalize_identity
from .models import (AuditEvent, BnMembership, CpMembership, MemberState, Person,
    PersonCapacity, PersonMerge, PersonVersion, UnitOfficeAssignment, UnitOfficeRole, UnitOfficeWarning,
    MinistryAssignment, DeaconMembership, Subgroup)
from .organization import authorized, can, clean_fields
from .scope_policy import Scope, permission_tuple_exists
from .people import allowed, close_period, digest_data
from .church_leadership import position
from .external_people import check_token

SALT="unit-office"
FIXED=("head","treasurer")
BASE_KINDS=("hn","dn")


class RoleForm(forms.Form):
    kind=forms.ChoiceField(choices=UnitOfficeRole._meta.get_field("kind").choices)
    name=forms.CharField(max_length=250,required=False)


class AssignForm(forms.Form):
    person_id=forms.IntegerField(min_value=1,max_value=2**63-1)
    kind=forms.ChoiceField(choices=[*UnitOfficeRole._meta.get_field("kind").choices,("subgroup","Người phụ trách Ban con")])
    name=forms.CharField(max_length=250,required=False)
    effective_on=forms.DateField()


class EndForm(forms.Form):
    effective_on=forms.DateField()


def unit_guard(unit):
    if unit.kind not in ("cp","bn",*BASE_KINDS):
        raise PermissionDenied()


def field_allowed(p,unit,action,field,*,within=True):
    return allowed(p,action,field) or (within and permission_tuple_exists(p,Scope("unit",unit.pk),action,field))


def office_can(p,action,unit):
    if unit.kind in BASE_KINDS:
        return allowed(p,"org.view") and allowed(p,action)
    return can(p,action,unit)


def fixed_name(unit,kind):
    if kind=="treasurer":
        return "Thủ quỹ"
    return {"cp":"Trưởng Chi Phái","bn":"Trưởng Ban","hn":"Người phụ trách","dn":"Người phụ trách"}[unit.kind]


def role_data(unit,kind,name):
    if kind in FIXED:
        if name:
            raise ValidationError("Dùng tên chức danh cố định.")
        name=fixed_name(unit,kind)
    norm=normalize_identity(name)
    reserved={normalize_identity(fixed_name(unit,k)) for k in FIXED}
    reserved.update(normalize_identity(x) for x in ("Trưởng","Trưởng Ban","Trưởng Chi Phái","Người phụ trách","Thủ quỹ"))
    if not norm or len(norm)>250 or (kind=="additional" and norm in reserved):
        raise ValidationError("Tên chức danh bổ sung không hợp lệ.")
    return name,norm


def role_label(role):
    return "Người phụ trách — "+role.subgroup.name if role.subgroup_id else role.name


def role_input(role):
    return "subgroup|"+str(role.subgroup_id) if role.subgroup_id else role.kind+"|"+(role.name if role.kind=="additional" else "")


def role_catalog(p,unit):
    rows=list(UnitOfficeRole.objects.filter(tenant_id=p.tenant_id,unit=unit,subgroup__isnull=True).order_by("kind","normalized_name"))
    result=[{"id":row.pk,"kind":row.kind,"name":row.name} for row in rows]
    if unit.kind in ("cp",*BASE_KINDS):
        result.extend({"id":None,"kind":k,"name":fixed_name(unit,k)} for k in FIXED if not any(row.kind==k for row in rows))
    if unit.kind=="bn":
        linked={r.subgroup_id:r.pk for r in UnitOfficeRole.objects.filter(tenant_id=p.tenant_id,unit=unit,subgroup__isnull=False)}
        result.extend({"id":linked.get(group.pk),"kind":"subgroup","name":"Người phụ trách — "+group.name,
            "subgroup_id":group.pk} for group in Subgroup.objects.filter(tenant_id=p.tenant_id,department=unit,active=True).order_by("name","pk"))
    return result


def catalog(raw,unit_id):
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        unit_guard(unit)
        return role_catalog(p,unit)


def roster(raw,unit_id,*,history=False,page=None):
    """Office-specific identity only; never grant access to a source profile."""
    from django.core.paginator import Paginator
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        unit_guard(unit)
        if not field_allowed(p,unit,"person.view","identity"):
            raise PermissionDenied()
        can_history=field_allowed(p,unit,"audit.view","history")
        if history and not can_history:
            raise PermissionDenied()
        rows=UnitOfficeAssignment.objects.filter(tenant_id=p.tenant_id,unit=unit)
        current=rows.filter(valid_to__isnull=True)
        roles=role_catalog(p,unit)
        for role in roles:
            role["input"]="subgroup|"+str(role["subgroup_id"]) if role["kind"]=="subgroup" else role["kind"]+"|"+(role["name"] if role["kind"]=="additional" else "")
            role["occupied"]=bool(role["id"] and current.filter(role_id=role["id"]).exists())
        pg=Paginator(rows.filter(valid_to__isnull=not history).select_related("person","role","role__subgroup").order_by(
            "kind","role__normalized_name","person__normalized_name","-valid_from","-from_sequence","-pk"),25).get_page(page)
        # The assignment is the scoped relation here, including after a
        # member leaves. No contact, DOB, reason or source history is exposed.
        office_rows=[dict(snapshot(row),name=row.person.full_name,label=role_label(row.role),
            role_kind=row.role.kind,role_input=role_input(row.role)) for row in pg]
        return {"unit_id":unit.pk,"unit_name":unit.name,"unit_kind":unit.kind,
            "history":history,"can_history":can_history,
            "can_assign":office_can(p,"leadership.assign",unit),
            "can_choose":office_can(p,"leadership.assign",unit) and all(source_field_allowed(p,unit,a,f) for a,f in (
                ("person.search","identity"),("person.view","state"))),
            "can_end":office_can(p,"leadership.end",unit),
            "can_review":office_can(p,"leadership.review",unit) and source_field_allowed(p,unit,"person.view","state") and source_field_allowed(p,unit,"person.view","identity"),
            "can_configure":office_can(p,"leadership.assign",unit) if unit.kind!="cp" else can(p,"leadership.assign"),
            "roles":roles,"rows":office_rows,"count":pg.paginator.count,
            "current_people":current.values("person_id").distinct().count(),
            "nav":{"number":pg.number,"previous":pg.previous_page_number() if pg.has_previous() else None,
                "next":pg.next_page_number() if pg.has_next() else None},
            "today":timezone.localdate().isoformat()}


def source_field_allowed(p,unit,action,field):
    if unit.kind in BASE_KINDS:
        return allowed(p,action,field)
    return field_allowed(p,unit,action,field)


def base_eligible_query(tenant_id,day):
    common={"tenant_id":tenant_id,"valid_to__isnull":True,"valid_from__lte":day}
    official=Q(pk__in=PersonCapacity.objects.filter(kind="official",**common).values("person_id"))
    external=Q(pk__in=PersonCapacity.objects.filter(kind="external",**common).values("person_id"))
    active=Q(pk__in=MemberState.objects.filter(state="active",**common).values("person_id"))
    inactive=Q(pk__in=MemberState.objects.filter(state="inactive",**common).values("person_id"))
    ministry=Q(pk__in=MinistryAssignment.objects.filter(**common).values("person_id"))
    deacon=Q(pk__in=DeaconMembership.objects.filter(**common).values("person_id"))
    return (official & (active | (inactive & (ministry | deacon)))) | (external & ministry)


def base_eligibility(tenant_id,person,day):
    common={"tenant_id":tenant_id,"person":person,"valid_to__isnull":True,"valid_from__lte":day}
    if not Person.objects.filter(tenant_id=tenant_id,pk=person.pk).filter(base_eligible_query(tenant_id,day)).exists():
        return None
    if PersonMerge.objects.filter(tenant_id=tenant_id,duplicate=person).exists():
        return None
    capacity=PersonCapacity.objects.get(**common)
    state=MemberState.objects.filter(**common).first()
    if state and state.state=="deceased":
        return None
    return {"capacity":capacity.pk,"state":state.pk if state else None,
        "ministry":list(MinistryAssignment.objects.filter(**common).order_by("pk").values_list("pk",flat=True)),
        "deacon":list(DeaconMembership.objects.filter(**common).order_by("pk").values_list("pk",flat=True))}


def pick_sources(raw,unit_id,query):
    """Exact name/code search; constrain source rows before limiting results."""
    with authorized(raw,["org.view","leadership.assign"],unit_id=unit_id) as (p,unit):
        unit_guard(unit)
        requirements=(("person.search","identity"),("person.view","identity"),("person.view","state"))
        if not office_can(p,"leadership.assign",unit) or not all(source_field_allowed(p,unit,a,f) for a,f in requirements):
            raise PermissionDenied()
        queries=[q.strip() for q in query.splitlines() if q.strip()]
        if not queries or len(queries)>50 or any(len(q)>250 for q in queries):
            raise ValidationError("Nhập tối đa 50 họ tên đầy đủ hoặc mã Tín Hữu, mỗi dòng một giá trị.")
        match=Q()
        for q in queries:
            match |= Q(normalized_name=normalize_identity(q)) | Q(member_code__iexact=q)
        common={"tenant_id":p.tenant_id,"valid_to__isnull":True,"valid_from__lte":timezone.localdate()}
        rows=Person.objects.filter(tenant_id=p.tenant_id).exclude(pk__in=PersonMerge.objects.filter(
            tenant_id=p.tenant_id).values("duplicate_id")).filter(match)
        if unit.kind in BASE_KINDS:
            rows=rows.filter(base_eligible_query(p.tenant_id,timezone.localdate()))
        else:
            rows=rows.filter(pk__in=PersonCapacity.objects.filter(kind="official",**common).values("person_id")).filter(
                pk__in=MemberState.objects.filter(state="active",**common).values("person_id"))
        if unit.kind=="cp":
            rows=rows.filter(pk__in=CpMembership.objects.filter(branch=unit,**common).values("person_id"))
        elif unit.kind=="bn" and not all(allowed(p,a,f) for a,f in requirements):
            rows=rows.filter(pk__in=BnMembership.objects.filter(department=unit,**common).values("person_id"))
        result=list(rows.order_by("normalized_name","pk").values("pk","full_name","member_code")[:51])
        if len(result)>50:
            raise ValidationError("Dùng mã Tín Hữu để xác định hồ sơ.")
        return result


def snapshot(row):
    return None if row is None else {"id":row.pk,"unit_id":row.unit_id,"person_id":row.person_id,
        "role_id":row.role_id,"subgroup_id":row.role.subgroup_id,"kind":row.kind,"valid_from":row.valid_from.isoformat(),
        "from_sequence":row.from_sequence,"valid_to":row.valid_to.isoformat() if row.valid_to else None,
        "to_sequence":row.to_sequence}


def membership(p,unit,person,day):
    if unit.kind in BASE_KINDS:
        return []
    common={"tenant_id":p.tenant_id,"person":person,"valid_to__isnull":True,"valid_from__lte":day}
    return list((CpMembership.objects.filter(branch=unit,**common) if unit.kind=="cp" else
        BnMembership.objects.filter(department=unit,**common)).order_by("pk").values_list("pk",flat=True))


def source(p,unit,person_id,day):
    person=Person.objects.filter(tenant_id=p.tenant_id,pk=person_id).first()
    if person is None:
        raise PermissionDenied()
    if unit.kind in BASE_KINDS:
        if not all(source_field_allowed(p,unit,a,f) for a,f in (("person.search","identity"),("person.view","identity"),("person.view","state"))):
            raise PermissionDenied()
        eligibility=base_eligibility(p.tenant_id,person,day)
        if eligibility is None:
            raise ValidationError("Chỉ chọn người đủ điều kiện nguồn Mục vụ, Chấp sự hoặc Tín Hữu đang sinh hoạt.")
        return person,eligibility
    members=membership(p,unit,person,day)
    if not all(field_allowed(p,unit,a,f,within=bool(members)) for a,f in (
            ("person.search","identity"),("person.view","identity"),("person.view","state"))):
        raise PermissionDenied()
    common={"tenant_id":p.tenant_id,"person":person,"valid_to__isnull":True,"valid_from__lte":day}
    capacity=PersonCapacity.objects.filter(kind="official",**common).first()
    state=MemberState.objects.filter(state="active",**common).first()
    if not capacity or not state or PersonMerge.objects.filter(tenant_id=p.tenant_id,duplicate=person).exists():
        raise ValidationError("Chỉ chọn Tín Hữu chính thức Đang sinh hoạt tại ngày hiệu lực.")
    if unit.kind=="cp" and not members:
        raise ValidationError("Tín Hữu chưa thuộc Chi Phái này tại ngày hiệu lực.")
    return person,[capacity.pk,state.pk,members]


def prepare(p,unit,operation,target,data):
    unit_guard(unit)
    forms_by_op={"role":RoleForm,"assign":AssignForm,"change":AssignForm,"replace":AssignForm,"end":EndForm}
    if operation not in forms_by_op:
        raise ValidationError("Thao tác không hợp lệ.")
    actions=("leadership.assign",) if operation in ("role","assign") else (
        ("leadership.end",) if operation=="end" else ("leadership.assign","leadership.end"))
    if not all(office_can(p,a,unit) for a in actions):
        raise PermissionDenied()
    if operation!="role" and not source_field_allowed(p,unit,"person.view","identity"):
        raise PermissionDenied()
    if operation in ("role","assign") and target is not None:
        raise ValidationError("Không chọn chức vụ cũ khi thêm.")
    d=clean_fields(forms_by_op[operation](data),data)
    all_roles=UnitOfficeRole.objects.filter(tenant_id=p.tenant_id,unit=unit)
    roles=all_roles.filter(subgroup__isnull=True)
    assignments=UnitOfficeAssignment.objects.filter(tenant_id=p.tenant_id,unit=unit)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"unit":unit.pk,"operation":operation,"target":target}
    if operation=="role":
        if unit.kind=="cp" and not can(p,"leadership.assign"):
            raise PermissionDenied()
        if unit.kind in ("cp",*BASE_KINDS) and d["kind"] in FIXED:
            raise ValidationError("Đơn vị đã có chức danh cố định.")
        name,norm=role_data(unit,d["kind"],d["name"])
        if roles.filter(normalized_name=norm).exists() or (d["kind"] in FIXED and roles.filter(kind=d["kind"]).exists()):
            raise ValidationError("Chức danh đã được thiết lập.")
        proof["digest"]=digest_data({"name":name,"norm":norm,"kind":d["kind"],"unit_kind":unit.kind},[])
        return {"proof":proof,"role_values":{"kind":d["kind"],"name":name,"normalized_name":norm},
            "name":name}
    day=d["effective_on"]
    if day>timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    old=None
    person=None
    role=None
    kind=None
    eligibility=None
    subgroup=None
    if operation!="assign":
        old=assignments.filter(pk=target,valid_to__isnull=True).select_related("person","role").first()
        if old is None:
            raise PermissionDenied()
    if operation!="end":
        person,eligibility=source(p,unit,d["person_id"],day)
        kind=d["kind"]
        if kind=="subgroup":
            key=d["name"]
            if unit.kind!="bn" or not key.isascii() or not key.isdecimal() or len(key)>19 or not 0<int(key)<2**63:
                raise ValidationError("Chọn Ban con hợp lệ.")
            subgroup=Subgroup.objects.filter(tenant_id=p.tenant_id,department=unit,pk=int(key),active=True).first()
            if subgroup is None:
                raise PermissionDenied()
            kind="additional"
            name="Người phụ trách — "+subgroup.name
            norm=normalize_identity("Người phụ trách")
            role=all_roles.filter(subgroup=subgroup).first()
        else:
            name,norm=role_data(unit,kind,d["name"])
            role=roles.filter(kind=kind,normalized_name=norm).first()
        if role is None and subgroup is None and not (unit.kind in ("cp",*BASE_KINDS) and kind in FIXED):
            raise ValidationError("Chức danh chưa được thiết lập tại đơn vị.")
        if operation=="change" and (old.person_id!=person.pk or old.role_id==(role.pk if role else None)):
            raise ValidationError("Đổi chức danh phải giữ người và chọn chức danh khác.")
        if operation=="replace" and (old.person_id==person.pk or old.role_id!=(role.pk if role else None)):
            raise ValidationError("Thay người phải giữ chức danh và chọn người khác.")
        current=assignments.filter(valid_to__isnull=True).exclude(pk=old.pk if old else None)
        if kind in FIXED and (current.filter(kind=kind).exists() or current.filter(person=person,kind__in=FIXED).exists()):
            raise ValidationError("Vị trí đã có người hoặc vi phạm cặp chức danh cố định.")
        if role and current.filter(person=person,role=role).exists():
            raise ValidationError("Người này đang giữ chức danh.")
    else:
        name=role_label(old.role)
        norm=old.role.normalized_name
    people={row.pk:row for row in (person,old.person if old else None) if row is not None}
    query=Q(person_id__in=list(people))
    if kind in FIXED:
        query |= Q(kind=kind)
    if old and old.kind in FIXED:
        query |= Q(kind=old.kind)
    history=list(assignments.filter(query).order_by("pk"))
    seq,heads=position(list(people.values()),day,history)
    proof["digest"]=digest_data({"data":d,"old":snapshot(old),"role":role.pk if role else None,
        "name":name,"norm":norm,"subgroup":subgroup.pk if subgroup else None,"eligibility":eligibility,"unit_kind":unit.kind,"history":[snapshot(row) for row in history],
        "heads":heads,"seq":seq},[])
    return {"proof":proof,"old":old,"person":person,"role":role,"kind":kind,"name":name,"norm":norm,
        "day":day,"seq":seq,"people":people,"subgroup":subgroup}


def preview(raw,unit_id,operation,target,data):
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        plan=prepare(p,unit,operation,target,data)
        old=plan.get("old")
        person=plan.get("person")
        return {"token":signing.dumps(plan["proof"],salt=SALT),"name":plan["name"],
            "person":person.full_name if person else None,"old":snapshot(old),
            "old_person":old.person.full_name if old else None,
            "effective_on":plan["day"].isoformat() if "day" in plan else None,"rights_change":False}


def confirm(raw,unit_id,operation,target,data,token):
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        plan=prepare(p,unit,operation,target,data)
        check_token(token,SALT,plan["proof"])
        common={"tenant_id":p.tenant_id,"unit":unit,"actor_id":p.account_id}
        if operation=="role":
            role=UnitOfficeRole.objects.create(**common,**plan["role_values"])
            AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.assign",
                object_kind="unit_office_role",object_id=str(role.pk),result="success",
                after={"unit_id":unit.pk,"kind":role.kind,"name":role.name})
            return role.pk
        old=plan["old"]
        before=snapshot(old)
        day,seq=plan["day"],plan["seq"]
        if old:
            close_period(old,day,seq)
        new=None
        if operation!="end":
            role=plan["role"]
            if role is None:
                role=UnitOfficeRole.objects.create(**common,kind=plan["kind"],subgroup=plan["subgroup"],
                    name="Người phụ trách" if plan["subgroup"] else plan["name"],normalized_name=plan["norm"])
            new=UnitOfficeAssignment.objects.create(**common,person=plan["person"],role=role,kind=plan["kind"],
                valid_from=day,from_sequence=seq)
        action="leadership.end" if operation=="end" else "leadership.assign"
        for person in plan["people"].values():
            PersonVersion.objects.create(tenant_id=p.tenant_id,person=person,actor_id=p.account_id,
                action=action,effective_on=day,sequence=seq,
                before={"unit_office":before if old and old.person_id==person.pk else None},
                after={"closed":snapshot(old) if old and old.person_id==person.pk else None,
                    "unit_office":snapshot(new) if new and new.person_id==person.pk else None})
        obj=new or old
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action=action,
            object_kind="unit_office_assignment",object_id=str(obj.pk),result="success",
            before={"unit_office":before},after={"closed":snapshot(old),"new":snapshot(new),"operation":operation})
        return obj.pk


def affected_offices(tenant_id,person_id,day,sequence,*,unit_id=None):
    """Internal snapshot for a signed digest, not a source-profile projection."""
    rows=UnitOfficeAssignment.objects.filter(tenant_id=tenant_id,person_id=person_id,
        valid_to__isnull=True,unit__kind__in=("cp","bn")).filter(
        Q(valid_from__lt=day)|Q(valid_from=day,from_sequence__lte=sequence))
    if unit_id is not None:
        rows=rows.filter(unit_id=unit_id)
    return [snapshot(row) for row in rows.order_by("pk")]


def impact_proof(p,person_id,unit_id,day,sequence):
    """Expose a flag only to reviewers of the affected unit; never sign raw IDs."""
    rows=affected_offices(p.tenant_id,person_id,day,sequence,unit_id=unit_id)
    scope=Scope("unit",unit_id)
    permitted=all(allowed(p,a,f) or permission_tuple_exists(p,scope,a,f)
        for a,f in (("org.view",""),("leadership.review",""),("person.view","identity"),("person.view","state")))
    return {"digest":digest_data({"offices":rows},[]),"review":bool(rows) and permitted}


WARNING_SALT="unit-office-warning"


def record_unit_warnings(event, *, lost_cp=None, lost_bn=None, service_ended=False):
    """Called only from trusted writers, in the transaction of the source event."""
    candidates=UnitOfficeAssignment.objects.filter(tenant_id=event.tenant_id,
        person_id=event.person_id,valid_to__isnull=True,unit__kind__in=("cp","bn",*BASE_KINDS))
    kinds=[]
    if service_ended:
        kinds.append(("service_end",candidates.filter(unit__kind__in=BASE_KINDS)))
    if event.action=="person.state":
        kind=event.after.get("state")
        if kind in ("inactive","deceased") and event.before.get("state")!=kind:
            kinds.append((kind,candidates))
    if event.action=="person.change_capacity" and event.after.get("capacity")=="Hồ sơ bổ sung":
        kinds.append(("capacity",candidates))
    if lost_cp is not None:
        kinds.append(("cp_move",candidates.filter(unit_id=lost_cp,unit__kind="cp")))
    if lost_bn is not None and not BnMembership.objects.filter(tenant_id=event.tenant_id,
            person_id=event.person_id,department_id=lost_bn,valid_to__isnull=True).exists():
        kinds.append(("bn_move",candidates.filter(unit_id=lost_bn,unit__kind="bn")))
    for kind,rows in kinds:
        for row in rows.filter(Q(valid_from__lt=event.effective_on)|Q(valid_from=event.effective_on,
                from_sequence__lte=event.sequence)):
            UnitOfficeWarning.objects.get_or_create(tenant_id=event.tenant_id,assignment=row,
                cause_event=event,kind=kind)


class WarningForm(forms.Form):
    resolution=forms.CharField(max_length=500)


def require_review(p,unit):
    if not office_can(p,"leadership.review",unit) or not all(source_field_allowed(p,unit,"person.view",f)
            for f in ("identity","state")):
        raise PermissionDenied()


def warning_rows(raw,unit_id,*,history=False,page=None):
    from django.core.paginator import Paginator
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        unit_guard(unit)
        require_review(p,unit)
        if history and not field_allowed(p,unit,"audit.view","history"):
            raise PermissionDenied()
        rows=UnitOfficeWarning.objects.filter(tenant_id=p.tenant_id,assignment__unit=unit,
            resolved_at__isnull=not history).select_related("assignment__person","assignment__role","cause_event")
        pg=Paginator(rows.order_by("-cause_event__effective_on","-pk"),25).get_page(page)
        return {"rows":[{"id":row.pk,"name":row.assignment.person.full_name,"role":role_label(row.assignment.role),
            "kind":row.get_kind_display(),"day":row.cause_event.effective_on,"ended":row.assignment.valid_to is not None,
            **({"resolution":row.resolution,"resolved_at":row.resolved_at,"resolved_by":row.resolved_by_id} if history else {})}
            for row in pg],"count":pg.paginator.count,"nav":{"number":pg.number,
            "previous":pg.previous_page_number() if pg.has_previous() else None,
            "next":pg.next_page_number() if pg.has_next() else None}}


def prepare_warning(p,unit,warning_id,data):
    unit_guard(unit)
    require_review(p,unit)
    row=UnitOfficeWarning.objects.filter(tenant_id=p.tenant_id,assignment__unit=unit,pk=warning_id,
        resolved_at__isnull=True).select_related("assignment__person","assignment__role","cause_event").first()
    if row is None:
        raise PermissionDenied()
    d=clean_fields(WarningForm(data),data)
    office=row.assignment
    state=MemberState.objects.filter(tenant_id=p.tenant_id,person_id=office.person_id,valid_to__isnull=True).first()
    capacity=PersonCapacity.objects.filter(tenant_id=p.tenant_id,person_id=office.person_id,valid_to__isnull=True).first()
    members=membership(p,unit,office.person,timezone.localdate())
    eligible=base_eligibility(p.tenant_id,office.person,timezone.localdate()) if unit.kind in BASE_KINDS else None
    if office.valid_to is None and unit.kind in BASE_KINDS:
        if row.kind=="deceased" or eligible is None:
            raise ValidationError("Cần xác nhận kết thúc chức vụ trước khi xử lý cảnh báo.")
    elif office.valid_to is None:
        if row.kind=="deceased" or (state and state.state=="deceased") or not capacity or capacity.kind!="official":
            raise ValidationError("Cần xác nhận kết thúc chức vụ trước khi xử lý cảnh báo.")
        if unit.kind=="cp" and not members:
            raise ValidationError("Cần kết thúc chức vụ tại Chi Phái cũ trước khi xử lý cảnh báo.")
        if row.kind=="bn_move" and (not state or state.state!="active"):
            raise ValidationError("Chỉ xác nhận tiếp tục theo ngoại lệ khi Tín Hữu đang sinh hoạt.")
    proof={"tenant":p.tenant_id,"actor":p.account_id,"unit":unit.pk,"warning":row.pk,
        "digest":digest_data({"event":row.cause_event_id,"office":snapshot(office),"state":state.pk if state else None,
            "capacity":capacity.pk if capacity else None,"members":members,"base_eligibility":eligible,"resolution":d["resolution"]},[])}
    return row,d,proof


def preview_warning(raw,unit_id,warning_id,data):
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        row,d,proof=prepare_warning(p,unit,warning_id,data)
        return {"token":signing.dumps(proof,salt=WARNING_SALT),"name":row.assignment.person.full_name,
            "role":role_label(row.assignment.role),"kind":row.get_kind_display(),"ended":row.assignment.valid_to is not None,
            "resolution":d["resolution"]}


def confirm_warning(raw,unit_id,warning_id,data,token):
    with authorized(raw,["org.view"],unit_id=unit_id) as (p,unit):
        row,d,proof=prepare_warning(p,unit,warning_id,data)
        check_token(token,WARNING_SALT,proof)
        row.resolved_by_id=p.account_id
        row.resolved_at=timezone.now()
        row.resolution=d["resolution"]
        row.save(update_fields=["resolved_by","resolved_at","resolution"])
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.review",
            object_kind="unit_office_warning",object_id=str(row.pk),result="success",reason=row.resolution,
            after={"unit_id":unit.pk,"assignment_id":row.assignment_id,"cause_event_id":row.cause_event_id})
        return row.pk
