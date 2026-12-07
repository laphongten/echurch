"""Membership lists and manual subgroup assignments, with exact BN scope."""
from urllib.parse import urlencode
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone

from accounts.security import normalize_identity
from .departments import require_department
from .models import (BnMembership, SubgroupMembership, Subgroup, MemberState,
                     NewBelieverPeriod, PersonVersion, AuditEvent, CpMembership, OrganizationUnit)
from .organization import authorized, clean_fields
from .people import (allowed, official_query, age_at, parse_age_bound, birth_cutoff,
                     next_position, close_period, current_state)
from .scope_policy import Scope, permission_tuple_exists

SALT = "bn-subgroup-move"


def member_scope(principal, unit, *, manage=False):
    required = [("org.view",""),("person.view","identity"),("person.view","state")]
    if manage:
        required.append(("bn.assign_group",""))
    for scope in (Scope("church",principal.tenant_id),Scope("unit",unit.pk)):
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def require_scope(principal, unit, *, manage=False):
    require_department(unit)
    scope = member_scope(principal,unit,manage=manage)
    if scope is None:
        raise PermissionDenied()
    return scope


def current_members(principal, unit):
    return BnMembership.objects.filter(tenant_id=principal.tenant_id,department=unit,valid_to__isnull=True)


def export_scope(principal,unit):
    required = [("org.view",""),("person.view","identity"),("person.view","state"),
                ("report.export",""),("report.export","identity"),("report.export","state")]
    for scope in (Scope("church",principal.tenant_id),Scope("unit",unit.pk)):
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def history_scope(principal,unit):
    required=[("org.view",""),("person.view","identity"),("audit.view","history")]
    scopes=[Scope("church",principal.tenant_id)]
    if unit.active:
        scopes.append(Scope("unit",unit.pk))
    for scope in scopes:
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def members(raw, department_id, params, *, export=False):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        require_department(unit)
        scope = export_scope(principal,unit) if export else member_scope(principal,unit)
        if scope is None:
            raise PermissionDenied()
        has = lambda action,field="": permission_tuple_exists(principal,scope,action,field)
        if export:
            from .context import admit_excel_work
            admit_excel_work()
            from .access import effective_grants
            initial_grants = set(effective_grants(principal.tenant_id,principal.member_id,timezone.now()).values_list("pk",flat=True))
        relationships = current_members(principal,unit)
        state = params.get("state","active")
        if state not in ("active","inactive","deceased"):
            raise ValidationError("Trạng thái không hợp lệ.")
        states = MemberState.objects.filter(tenant_id=principal.tenant_id,state=state,valid_to__isnull=True)
        rows = official_query(principal).filter(pk__in=relationships.values("person_id")).filter(
            pk__in=states.values("person_id"))
        groups = list(Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,active=True)
                      .order_by("name","pk").values_list("pk","name"))
        group_map = {str(pk):pk for pk,_ in groups}
        current_groups = SubgroupMembership.objects.filter(tenant_id=principal.tenant_id,department=unit,valid_to__isnull=True)
        group = params.get("group","")
        if group == "none":
            rows = rows.exclude(pk__in=current_groups.values("person_id"))
        elif group:
            if group not in group_map:
                raise PermissionDenied()
            rows = rows.filter(pk__in=current_groups.filter(subgroup_id=group_map[group]).values("person_id"))
        q = params.get("q","").strip()[:200]
        gender, low, high = (params.get(k,"") for k in ("gender","age_min","age_max"))
        search = has("person.search","identity")
        if q or gender or low or high:
            if not search:
                raise PermissionDenied()
            if q:
                rows = rows.filter(Q(normalized_name__contains=normalize_identity(q)) | Q(member_code__icontains=q))
            if gender:
                if gender not in ("male","female"):
                    raise ValidationError("Giới tính không hợp lệ.")
                rows = rows.filter(gender=gender)
            lower,upper = parse_age_bound(low),parse_age_bound(high)
            if lower is not None and upper is not None and lower>upper:
                raise ValidationError("Khoảng tuổi không hợp lệ.")
            today = timezone.localdate()
            if lower is not None or upper is not None:
                rows = rows.filter(birth_date__isnull=False,birth_date__lte=today)
            if lower is not None:
                cutoff = birth_cutoff(today,lower)
                rows = rows.filter(birth_date__lte=cutoff) if cutoff else rows.none()
            if upper is not None:
                cutoff = birth_cutoff(today,upper+1)
                if cutoff:
                    rows = rows.filter(birth_date__gt=cutoff)
        new = params.get("new_believer","")
        believers = NewBelieverPeriod.objects.filter(tenant_id=principal.tenant_id,valid_to__isnull=True)
        spiritual = has("person.view","spiritual") and (not export or has("report.export","spiritual"))
        can_filter_spiritual = spiritual and has("person.search","spiritual")
        if new:
            if not can_filter_spiritual:
                raise PermissionDenied()
            if new not in ("yes","no"):
                raise ValidationError("Phân loại không hợp lệ.")
            ids = believers.values("person_id")
            rows = rows.filter(pk__in=ids) if new=="yes" else rows.exclude(pk__in=ids)
        church_org = scope.kind=="church"
        cp_filter = params.get("branch","")
        cp_options = list(OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,kind="cp").order_by("name","pk").values_list("pk","name")) if church_org else []
        if cp_filter:
            if not church_org:
                raise PermissionDenied()
            cp_rows = CpMembership.objects.filter(tenant_id=principal.tenant_id,valid_to__isnull=True)
            if cp_filter=="outside":
                rows = rows.exclude(pk__in=cp_rows.values("person_id"))
            else:
                known = {str(pk):pk for pk,_ in cp_options}
                if cp_filter not in known:
                    raise PermissionDenied()
                rows = rows.filter(pk__in=cp_rows.filter(branch_id=known[cp_filter]).values("person_id"))
        ordered = rows.order_by("normalized_name","pk")
        if export:
            from .people import EXPORT_LIMIT
            people = list(ordered[:EXPORT_LIMIT+1])
            if len(people)>EXPORT_LIMIT:
                raise ValidationError("Danh sách vượt 20.000 dòng. Hãy thu hẹp bộ lọc.")
            page = None
        else:
            page = Paginator(ordered,50).get_page(params.get("page"))
            people = list(page.object_list)
        ids = [person.pk for person in people]
        group_info = {pid:(name,mode) for pid,name,mode in current_groups.filter(person_id__in=ids).values_list("person_id","subgroup__name","subgroup__mode")}
        kinds = dict(relationships.filter(person_id__in=ids).values_list("person_id","kind"))
        believer_ids = set(believers.filter(person_id__in=ids).values_list("person_id",flat=True)) if spiritual else set()
        contact = has("person.view","contact") and (not export or has("report.export","contact"))
        # No separate export grant for state_reason; never include private reasons.
        reason = not export and has("person.view","state_reason")
        state_notes = {r.person_id:r for r in states.filter(person_id__in=ids)} if reason else {}
        # Unit rights do not imply access to the names of unrelated CPs.
        cp_names = dict(CpMembership.objects.filter(tenant_id=principal.tenant_id,person_id__in=ids,
                        valid_to__isnull=True).values_list("person_id","branch__name")) if church_org else {}
        can_manage = member_scope(principal,unit,manage=True) is not None
        from .women_members import supplement_scope
        can_supplement = supplement_scope(principal,unit) is not None
        projected = []
        for person in people:
            item = {"id":person.pk,"name":person.full_name,"code":person.member_code,
                    "gender":"Nam" if person.gender=="male" else "Nữ",
                    "age":age_at(person.birth_date,timezone.localdate()),
                    "state":dict(MemberState._meta.get_field("state").choices)[state],
                    "group":group_info.get(person.pk,("Chưa phân nhóm",""))[0],
                    "can_group":can_manage and state=="active" and group_info.get(person.pk,("",""))[1]!="age",
                    "kind":"Ban chính" if kinds[person.pk]=="primary" else "Phụ Nữ bổ sung"}
            if church_org:
                item["cp"] = cp_names.get(person.pk,"Ngoài Chi Phái")
            if contact:
                item.update(address=person.address,phone=person.phone)
            if spiritual:
                item["new_believer"] = "Có" if person.pk in believer_ids else "Không"
            if reason:
                note=state_notes[person.pk]
                item.update(reason=note.reason,note=note.note,since=note.valid_from)
            projected.append(item)
        if page is not None:
            page.object_list = projected
        filters={"state":state,"group":group,"q":q,"gender":gender,"age_min":low,"age_max":high,"new_believer":new,"branch":cp_filter}
        if export:
            from .member_xlsx import member_workbook
            from .models import Tenant
            columns=[("code","Mã Tín Hữu"),("name","Họ tên"),("gender","Giới tính"),("age","Tuổi"),
                     ("kind","Quan hệ"),("group","Ban con"),("state","Trạng thái")]
            if church_org:
                columns.append(("cp","Chi Phái"))
            if contact:
                columns.extend((("address","Địa chỉ"),("phone","Điện thoại")))
            if spiritual:
                columns.append(("new_believer","Mới tin Chúa"))
            metadata=[("Hội Thánh",Tenant.objects.get(pk=principal.tenant_id).name),("Ban Ngành",unit.name),
                ("Phạm vi","Ban Ngành được cấp quyền"),("Thời điểm",timezone.localtime().isoformat()),
                ("Trạng thái",dict(MemberState._meta.get_field("state").choices)[state]),
                ("Bộ lọc",urlencode({k:v for k,v in filters.items() if v})),("Số dòng",len(projected)),
                ("Lưu ý","Không gồm lý do trạng thái hoặc chức vụ.")]
            data=member_workbook(columns,projected,metadata)
            if len(data)>20*1024*1024:
                raise ValidationError("File vượt 20 MiB. Hãy thu hẹp bộ lọc.")
            final_grants=set(effective_grants(principal.tenant_id,principal.member_id,timezone.now()).values_list("pk",flat=True))
            if not initial_grants.issubset(final_grants):
                raise PermissionDenied()
            AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
                action="report.export",object_kind="bn_member_list",object_id=str(unit.pk),result="success",
                after={"format":"xlsx","scope":scope.kind,"department_id":unit.pk,"rows":len(projected),
                       "fields":[key for key,_ in columns],"filters":{k:v for k,v in filters.items() if k!="q" and v},
                       "has_query":bool(q)})
            return data
        return {"page":page,"department_id":unit.pk,"name":unit.name,"groups":groups,"filters":filters,"cp_options":cp_options,
                "filter_query":urlencode({k:v for k,v in filters.items() if v}),
                "can_search":search,"can_filter_spiritual":can_filter_spiritual,"show_contact":contact,
                "show_spiritual":spiritual,"show_reason":reason,"show_cp":church_org,
                "can_manage":can_manage and state=="active","can_profile":True,"can_supplement":can_supplement,
                "can_export":export_scope(principal,unit) is not None,"can_history":history_scope(principal,unit) is not None}


def target(principal,unit,person_id):
    require_scope(principal,unit,manage=True)
    person = official_query(principal).filter(pk=person_id,
        pk__in=current_members(principal,unit).values("person_id")).first()
    if not person:
        raise PermissionDenied()
    if current_state(person).state != "active":
        raise ValidationError("Chỉ phân nhóm thủ công cho Tín Hữu đang sinh hoạt.")
    membership = current_members(principal,unit).get(person=person)
    old = SubgroupMembership.objects.filter(tenant_id=principal.tenant_id,person=person,
        department=unit,valid_to__isnull=True).select_related("subgroup").first()
    if old and old.subgroup.mode != "manual":
        raise ValidationError("Ban con theo tuổi được xử lý theo cấu hình và Tiễn–Đón.")
    groups = list(Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,
        active=True,mode="manual").order_by("name","pk").values_list("pk","name"))
    return person,membership,old,groups


def move_form(raw,department_id,person_id):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        person,membership,old,groups = target(principal,unit,person_id)
        return {"department_id":unit.pk,"name":unit.name,"person":person.full_name,"groups":groups,
                "current":old.subgroup.name if old else "Chưa phân nhóm",
                "data":{"group":str(old.subgroup_id) if old else "", "effective_on":timezone.localdate().isoformat()}}


class MoveForm(forms.Form):
    group = forms.ChoiceField(required=False)
    effective_on = forms.DateField()
    def __init__(self,data,groups):
        super().__init__(data)
        self.fields["group"].choices=[("","Chưa phân nhóm"),*((str(pk),name) for pk,name in groups)]


def prepare(principal,unit,person_id,data):
    person,membership,old,groups = target(principal,unit,person_id)
    cleaned=clean_fields(MoveForm(data,groups),data)
    effective=cleaned["effective_on"]
    if effective>timezone.localdate() or effective<membership.valid_from:
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    seq,head=next_position(person,effective)
    if (effective,seq)<(membership.valid_from,membership.from_sequence):
        raise ValidationError("Ngày hiệu lực trước quan hệ Ban.")
    new=int(cleaned["group"]) if cleaned["group"] else None
    old_id=old.subgroup_id if old else None
    if new==old_id:
        raise ValidationError("Không có thay đổi.")
    before=old.subgroup.name if old else "Chưa phân nhóm"
    after=dict(groups).get(new,"Chưa phân nhóm")
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"department":unit.pk,
           "person":person.pk,"membership":membership.pk,"head":head,"old":old_id,"new":new,
           "before":before,"after":after,"date":effective.isoformat(),"seq":seq}
    return person,old,new,effective,seq,proof


def preview_group(raw,department_id,person_id,data):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        *_,proof=prepare(principal,unit,person_id,data)
        return {"before":proof["before"],"after":proof["after"],"token":signing.dumps(proof,salt=SALT)}


def confirm_group(raw,department_id,person_id,data,token):
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        person,old,new,effective,seq,proof=prepare(principal,unit,person_id,data)
        try:
            signed=signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if signed!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        if old:
            close_period(old,effective,seq)
        if new:
            SubgroupMembership.objects.create(tenant_id=principal.tenant_id,person=person,department=unit,
                subgroup_id=new,valid_from=effective,from_sequence=seq,actor_id=principal.account_id)
        PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="bn.assign_group",effective_on=effective,sequence=seq,
            before={"ban_con":proof["before"]},after={"ban_con":proof["after"]})
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="bn.assign_group",object_kind="person",object_id=str(person.pk),result="success",
            before={"department_id":unit.pk,"group_id":proof["old"]},
            after={"department_id":unit.pk,"group_id":new,"effective_on":effective.isoformat()})
        return person.pk


def membership_history(raw,department_id,page):
    with authorized(raw,["org.view"],unit_id=department_id,include_inactive=True) as (principal,unit):
        require_department(unit)
        if history_scope(principal,unit) is None:
            raise PermissionDenied()
        rows=BnMembership.objects.filter(tenant_id=principal.tenant_id,department=unit).order_by(
            "-valid_from","-from_sequence","-pk").values("person_id","person__member_code","valid_from","from_sequence","valid_to","to_sequence","kind")
        result=Paginator(rows,50).get_page(page)
        result.object_list=list(result.object_list)
        return {"page":result,"name":unit.name,"department_id":unit.pk,"active":unit.active}


def member_history(raw,department_id,person_id,page):
    from .people import history_keys, history_key_filter, LABELS
    with authorized(raw,["org.view"],unit_id=department_id,include_inactive=True) as (principal,unit):
        require_department(unit)
        scope=history_scope(principal,unit)
        if scope is None:
            raise PermissionDenied()
        periods=list(BnMembership.objects.filter(tenant_id=principal.tenant_id,department=unit,
            person_id=person_id).order_by("-valid_from","-from_sequence"))
        if not periods:
            raise PermissionDenied()
        keys=history_keys(lambda a,f:permission_tuple_exists(principal,scope,a,f))-{"chi_phai"}
        predicate=Q(pk__in=[])
        for period in periods:
            start=Q(effective_on__gt=period.valid_from)|Q(effective_on=period.valid_from,sequence__gte=period.from_sequence)
            end=Q() if period.valid_to is None else (Q(effective_on__lt=period.valid_to)|
                Q(effective_on=period.valid_to,sequence__lt=period.to_sequence))
            predicate |= start & end & history_key_filter(keys)
        rows=PersonVersion.objects.filter(tenant_id=principal.tenant_id,person_id=person_id).filter(predicate)
        result=Paginator(rows.order_by("-effective_on","-sequence"),50).get_page(page)
        result.object_list=[{"effective":r.effective_on,"recorded":r.recorded_at,"sequence":r.sequence,"actor":r.actor_id,
            "fields":[(LABELS[k],r.before.get(k),r.after.get(k)) for k in sorted(keys) if k in r.before or k in r.after]}
            for r in result.object_list]
        # Relation history comes from this exact unit's intervals, not a
        # person-version payload that could name an unrelated unit.
        subgroups=list(SubgroupMembership.objects.filter(tenant_id=principal.tenant_id,department=unit,
            person_id=person_id).order_by("-valid_from","-from_sequence").values(
            "subgroup__name","valid_from","from_sequence","valid_to","to_sequence"))
        result.can_current=bool(unit.active and official_query(principal).filter(pk=person_id).exists() and
                               any(r.valid_to is None for r in periods))
        return {"page":result,"name":unit.name,"department_id":unit.pk,"person_id":person_id,
                "periods":periods,"subgroups":subgroups,"active":unit.active}
