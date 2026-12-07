"""Independent attendance intervals for HN/DN, using shared person records."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q, OuterRef, Subquery
from django.utils import timezone
from urllib.parse import urlencode

from accounts.security import normalize_identity
from .models import BaseAttendance, Person, PersonCapacity, MemberState, PersonVersion, AuditEvent
from .organization import authorized, clean_fields
from .people import next_position, close_period
from .scope_policy import Scope, permission_tuple_exists

PICK_SALT="base-attendance-pick"
MOVE_SALT="base-attendance-move"


def attendance_scope(principal,unit,*,manage=False,history=False):
    if unit.kind not in ("hn","dn") or (not unit.active and (not history or manage)):
        return None
    required=[("org.view",""),("person.view","identity"),("person.view","state")]
    if manage:
        required.extend([("person.search","identity"),("base.attendance","")])
    if history:
        required.append(("audit.view","history"))
    scopes=[Scope("church",principal.tenant_id)]
    if unit.active:
        scopes.append(Scope("unit",unit.pk))
    for scope in scopes:
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def require_scope(principal,unit,**kwargs):
    scope=attendance_scope(principal,unit,**kwargs)
    if scope is None:
        raise PermissionDenied()
    return scope


def capacities(principal):
    return PersonCapacity.objects.filter(tenant_id=principal.tenant_id,valid_to__isnull=True)


def deceased(principal):
    return MemberState.objects.filter(tenant_id=principal.tenant_id,state="deceased",valid_to__isnull=True)


def current_people(principal):
    return Person.objects.filter(tenant_id=principal.tenant_id,
        pk__in=capacities(principal).values("person_id"))


def export_scope(principal,unit):
    if unit.kind not in ("hn","dn") or not unit.active:
        return None
    required=[("org.view",""),("person.view","identity"),("person.view","state"),
              ("report.export",""),("report.export","identity"),("report.export","state")]
    for scope in (Scope("church",principal.tenant_id),Scope("unit",unit.pk)):
        if all(permission_tuple_exists(principal,scope,a,f) for a,f in required):
            return scope
    return None


def list_attendance(raw,unit_id,params,*,export=False):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        scope=export_scope(principal,unit) if export else require_scope(principal,unit)
        if scope is None:
            raise PermissionDenied()
        if export:
            from .context import admit_excel_work
            admit_excel_work()
            from .access import effective_grants
            initial_grants=set(effective_grants(principal.tenant_id,principal.member_id,timezone.now()).values_list("pk",flat=True))
        has=lambda a,f="":permission_tuple_exists(principal,scope,a,f)
        state=params.get("state","active")
        capacity=params.get("capacity","")
        if state not in ("active","inactive") or capacity not in ("","official","external"):
            raise ValidationError("Bộ lọc không hợp lệ.")
        relations=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit)
        latest=relations.filter(person_id=OuterRef("person_id")).order_by("-valid_from","-from_sequence","-pk")
        rows=relations.filter(pk=Subquery(latest.values("pk")[:1]))
        if state=="active":
            rows=rows.filter(valid_to__isnull=True).exclude(person_id__in=deceased(principal).values("person_id"))
        else:
            rows=rows.filter(valid_to__isnull=False)
        cap=capacities(principal)
        if state=="active":
            rows=rows.filter(person_id__in=cap.values("person_id"))
            if capacity:
                rows=rows.filter(person_id__in=cap.filter(kind=capacity).values("person_id"))
        elif capacity:
            rows=rows.filter(end_capacity=capacity)
        q=params.get("q","").strip()[:250]
        search=has("person.search","identity")
        if q:
            if not search:
                raise PermissionDenied()
            if state=="active":
                rows=rows.filter(Q(person__normalized_name__contains=normalize_identity(q))|Q(person__member_code__icontains=q))
            else:
                rows=rows.filter(Q(end_name__icontains=q)|Q(end_code__icontains=q))
        order="person__normalized_name" if state=="active" else "end_name"
        ordered=rows.select_related("person").order_by(order,"person_id")
        if export:
            from .people import EXPORT_LIMIT
            items=list(ordered[:EXPORT_LIMIT+1])
            if len(items)>EXPORT_LIMIT:
                raise ValidationError("Danh sách vượt 20.000 dòng. Hãy thu hẹp bộ lọc.")
            page=None
        else:
            page=Paginator(ordered,50).get_page(params.get("page"))
            items=list(page.object_list)
        kinds=dict(cap.filter(person_id__in=[row.person_id for row in items]).values_list("person_id","kind"))
        contact=state=="active" and has("person.view","contact") and (not export or has("report.export","contact"))
        notes=not export and has("person.view","state_reason")
        from .external_people import external_scope
        external=external_scope(principal,unit) is not None
        projected=[]
        for row in items:
            person=row.person
            kind=kinds[person.pk] if state=="active" else row.end_capacity
            item={"id":person.pk,"name":person.full_name if state=="active" else row.end_name,
                  "code":person.member_code if state=="active" else row.end_code,
                  "capacity":"Tín Hữu chính thức" if kind=="official" else "Người sinh hoạt bên ngoài" if kind=="external" else "Chưa có dữ liệu",
                  "start":row.valid_from,"end":row.valid_to,
                  "can_edit_external":external and state=="active" and kind=="external",
                  "can_profile":state=="active", "official":kind=="official"}
            if contact:
                item.update(address=person.address,phone=person.phone)
            if notes:
                item.update(start_note=row.start_note,end_note=row.end_note)
            projected.append(item)
        filters={"state":state,"capacity":capacity,"q":q}
        if export:
            from .member_xlsx import member_workbook
            from .models import Tenant
            columns=[("code","Mã Tín Hữu"),("name","Họ tên"),("capacity","Tư cách"),("start","Bắt đầu"),("end","Ngưng")]
            if contact:
                columns.extend((("address","Địa chỉ"),("phone","Điện thoại")))
            metadata=[("Hội Thánh",Tenant.objects.get(pk=principal.tenant_id).name),("Cơ sở",unit.name),
                ("Phạm vi",scope.kind),("Thời điểm",timezone.localtime().isoformat()),
                ("Bộ lọc",urlencode(filters)),("Số dòng",len(projected)),
                ("Lưu ý","Không xuất ghi chú hoặc liên hệ hiện tại của người đã ngưng.")]
            data=member_workbook(columns,projected,metadata)
            if len(data)>20*1024*1024:
                raise ValidationError("File vượt 20 MiB. Hãy thu hẹp bộ lọc.")
            final_grants=set(effective_grants(principal.tenant_id,principal.member_id,timezone.now()).values_list("pk",flat=True))
            if not initial_grants.issubset(final_grants) or export_scope(principal,unit)!=scope:
                raise PermissionDenied()
            AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
                action="report.export",object_kind="base_member_list",object_id=str(unit.pk),result="success",
                after={"format":"xlsx","scope":scope.kind,"unit_id":unit.pk,"rows":len(projected),
                       "fields":[key for key,_ in columns],"filters":{"state":state,"capacity":capacity},"has_query":bool(q)})
            return data
        page.object_list=projected
        return {"can_export":export_scope(principal,unit) is not None,"page":page,"unit_id":unit.pk,"name":unit.name,"filters":filters,
                "filter_query":urlencode(filters),"can_search":search,"show_contact":contact,"show_notes":notes,
                "can_manage":attendance_scope(principal,unit,manage=True) is not None,
                "can_history":attendance_scope(principal,unit,history=True) is not None,
                "can_external":external}


def move_meta(raw,unit_id):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        require_scope(principal,unit,manage=True)
        return {"unit_id":unit.pk,"name":unit.name,"today":timezone.localdate().isoformat()}


def pick_person(raw,unit_id,query):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        require_scope(principal,unit,manage=True)
        q=query.strip()
        if not q or len(q)>250:
            raise ValidationError("Nhập họ tên đầy đủ hoặc mã Tín Hữu.")
        rows=list(current_people(principal).exclude(pk__in=deceased(principal).values("person_id")).filter(
            Q(normalized_name=normalize_identity(q))|Q(member_code__iexact=q)).order_by("pk").values("pk","full_name","member_code")[:51])
        if len(rows)>50:
            raise ValidationError("Có quá nhiều hồ sơ trùng tên; cần đối chiếu tại Hội Thánh.")
        own=set(BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit,
            valid_to__isnull=True,person_id__in=[row["pk"] for row in rows]).values_list("person_id",flat=True))
        return [{"name":row["full_name"],"code":row["member_code"],"operation":"leave" if row["pk"] in own else "join",
                 "selection":signing.dumps({"tenant":principal.tenant_id,"actor":principal.account_id,
                     "unit":unit.pk,"person":row["pk"]},salt=PICK_SALT)} for row in rows]


class MoveForm(forms.Form):
    operation=forms.ChoiceField(choices=[("join","Đang sinh hoạt"),("leave","Ngưng sinh hoạt")])
    effective_on=forms.DateField()
    note=forms.CharField(max_length=1000,required=False)


def prepare(principal,unit,selection,data):
    require_scope(principal,unit,manage=True)
    try:
        picked=signing.loads(selection,salt=PICK_SALT,max_age=1800)
    except signing.BadSignature as exc:
        raise ValidationError("Lựa chọn không hợp lệ hoặc hết hạn.") from exc
    if not isinstance(picked,dict) or picked.get("tenant")!=principal.tenant_id or picked.get("actor")!=principal.account_id or picked.get("unit")!=unit.pk or type(picked.get("person")) is not int:
        raise PermissionDenied()
    person=current_people(principal).filter(pk=picked["person"]).first()
    if person is None:
        raise PermissionDenied()
    cleaned=clean_fields(MoveForm(data),data)
    effective=cleaned["effective_on"]
    if effective>timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    seq,head=next_position(person,effective)
    old=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit,person=person,valid_to__isnull=True).first()
    join=cleaned["operation"]=="join"
    if join and deceased(principal).filter(person=person).exists():
        raise ValidationError("Không thể thêm người đã qua đời.")
    if join==bool(old):
        raise ValidationError("Không có thay đổi trạng thái tại cơ sở.")
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk,"unit_name":unit.name,
           "person":person.pk,"old":old.pk if old else None,"head":head,"seq":seq,
           "date":effective.isoformat(),"operation":cleaned["operation"],"note":cleaned["note"]}
    return person,old,cleaned,effective,seq,proof


def preview_move(raw,unit_id,selection,data):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        person,*_,proof=prepare(principal,unit,selection,data)
        return {"name":person.full_name,"status":"Đang sinh hoạt" if proof["operation"]=="join" else "Ngưng sinh hoạt",
                "token":signing.dumps(proof,salt=MOVE_SALT)}


def record_audit(principal,person,unit_id,operation,effective,seq):
    AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
        action="base.attendance",object_kind="person",object_id=str(person.pk),result="success",
        after={"unit_id":unit_id,"state":operation,"effective_on":effective.isoformat(),"sequence":seq})


def confirm_move(raw,unit_id,selection,data,token):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        person,old,cleaned,effective,seq,proof=prepare(principal,unit,selection,data)
        try:
            signed=signing.loads(token,salt=MOVE_SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if signed!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        join=cleaned["operation"]=="join"
        if join:
            BaseAttendance.objects.create(tenant_id=principal.tenant_id,person=person,unit=unit,
                valid_from=effective,from_sequence=seq,actor_id=principal.account_id,start_note=cleaned["note"])
        else:
            finish_interval(principal,old,person,effective,seq,cleaned["note"])
        # Sequence shares the person event timeline, but never includes private notes
        # or other base identities in the general field-projected profile history.
        PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="base.attendance",effective_on=effective,sequence=seq,
            before={},after={"base_attendance":{"unit_id":unit.pk,"state":"active" if join else "inactive"}})
        record_audit(principal,person,unit.pk,"active" if join else "inactive",effective,seq)
        return person.pk


def finish_interval(principal,row,person,effective,seq,note):
    close_period(row,effective,seq)
    row.end_note=note
    row.end_name=person.full_name
    row.end_code=person.member_code or ""
    row.end_capacity=capacities(principal).filter(person=person).values_list("kind",flat=True).first() or ""
    row.save(update_fields=["end_note","end_name","end_code","end_capacity"])


def end_on_death(principal,person,effective,seq):
    for row in BaseAttendance.objects.filter(tenant_id=principal.tenant_id,person=person,valid_to__isnull=True):
        finish_interval(principal,row,person,effective,seq,"Kết thúc do ghi nhận Qua đời tại Hội Thánh.")
        record_audit(principal,person,row.unit_id,"inactive",effective,seq)


def attendance_history(raw,unit_id,person_id,page):
    with authorized(raw,["org.view"],unit_id=unit_id,include_inactive=True) as (principal,unit):
        scope=require_scope(principal,unit,history=True)
        notes=permission_tuple_exists(principal,scope,"person.view","state_reason")
        rows=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit,person_id=person_id)
        if not rows.exists():
            raise PermissionDenied()
        fields=["valid_from","from_sequence","valid_to","to_sequence","recorded_at","actor_id"]
        if notes:
            fields.extend(["start_note","end_note"])
        result=Paginator(rows.order_by("-valid_from","-from_sequence").values(*fields),50).get_page(page)
        result.object_list=list(result.object_list)
        from .people import FIELDS, LABELS, history_key_filter
        keys=set(FIELDS["identity"])
        if permission_tuple_exists(principal,scope,"person.view","contact"):
            keys.update(FIELDS["contact"])
        if permission_tuple_exists(principal,scope,"person.view","spiritual"):
            keys.update(FIELDS["spiritual"])
            keys.add("new_believer")
        # Do not project unrelated unit IDs or church-state reasons into base history.
        predicate=Q(pk__in=[])
        for period in rows:
            start=Q(effective_on__gt=period.valid_from)|Q(effective_on=period.valid_from,sequence__gte=period.from_sequence)
            end=Q() if period.valid_to is None else (Q(effective_on__lt=period.valid_to)|Q(effective_on=period.valid_to,sequence__lt=period.to_sequence))
            predicate |= start & end & history_key_filter(keys)
        versions=PersonVersion.objects.filter(tenant_id=principal.tenant_id,person_id=person_id).filter(predicate)
        history=Paginator(versions.order_by("-effective_on","-sequence"),50).get_page(page)
        history.object_list=[{"effective":v.effective_on,"recorded":v.recorded_at,"sequence":v.sequence,
            "fields":[(LABELS[k],v.before.get(k),v.after.get(k)) for k in sorted(keys) if k in v.before or k in v.after]}
            for v in history.object_list]
        return {"page":result,"history":history,"unit_id":unit.pk,"name":unit.name,"show_notes":notes,"active":unit.active}


def external_detail(raw,unit_id,person_id):
    with authorized(raw,[],unit_id=unit_id) as (principal,unit):
        scope=require_scope(principal,unit)
        from .external_people import target, external_scope
        p=target(principal,unit,person_id)
        has=lambda a,f="":permission_tuple_exists(principal,scope,a,f)
        fields=[("Họ tên",p.full_name),("Giới tính",{"male":"Nam","female":"Nữ"}.get(p.gender,"Chưa khai báo")),("Ngày sinh",p.birth_date)]
        if has("person.view","contact"):
            fields.extend((("Địa chỉ",p.address),("Điện thoại",p.phone)))
        if has("person.view","state_reason"):
            fields.extend((("Hội Thánh trực thuộc",p.external_church),("Ghi chú",p.note)))
        return {"fields":fields,"unit_id":unit.pk,"person_id":p.pk,"name":unit.name,
                "can_edit":external_scope(principal,unit) is not None,"can_history":attendance_scope(principal,unit,history=True) is not None}



def closed_attendance_list(raw,unit_id,page):
    with authorized(raw,["org.view"],unit_id=unit_id,include_inactive=True) as (principal,unit):
        if unit.active or attendance_scope(principal,unit,history=True) is None:
            raise PermissionDenied()
        rows=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,unit=unit,
            valid_to__isnull=False).order_by("-valid_to","-to_sequence","-pk").values(
            "person_id","end_name","end_code","end_capacity","valid_from","valid_to")
        result=Paginator(rows,50).get_page(page)
        result.object_list=list(result.object_list)
        return {"page":result,"unit_id":unit.pk,"name":unit.name}
