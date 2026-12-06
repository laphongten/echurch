"""BCS/BTS: explicit recorded election results, not online voting.

All mutations are tenant-locked, signed preview/confirm and append history.
No grant or account change follows an office.
"""
from django import forms
from accounts.security import normalize_identity
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from .models import (AuditEvent, BtsAssignment, BtsRole, DeaconMembership, LeadershipTerm,
    MemberState, Person, PersonCapacity, PersonMerge, PersonVersion)
from .organization import authorized, clean_fields
from .people import allowed, close_period, digest_data, next_position
from .external_people import check_token

SALT = "church-leadership"
FIXED = ("secretary","treasurer")


class TermForm(forms.Form):
    name=forms.CharField(max_length=250)
    starts_on=forms.DateField()
    expected_end=forms.DateField(required=False)
    notice_on=forms.DateField(required=False)
    note=forms.CharField(required=False)


class ElectionForm(forms.Form):
    people=forms.CharField(max_length=5000)
    term_id=forms.IntegerField(min_value=1,required=False)
    effective_on=forms.DateField()
    elected=forms.BooleanField()


class OfficeForm(forms.Form):
    deacon_id=forms.IntegerField(min_value=1)
    kind=forms.ChoiceField(choices=BtsAssignment._meta.get_field("kind").choices)
    title=forms.CharField(required=False,max_length=250)
    effective_on=forms.DateField()
    elected=forms.BooleanField()


class EndForm(forms.Form):
    effective_on=forms.DateField()


class RenewForm(forms.Form):
    term_id=forms.IntegerField(min_value=1,required=False)
    effective_on=forms.DateField()
    elected=forms.BooleanField()
    offices=forms.JSONField(required=False)


class RenewOfficeForm(forms.Form):
    kind=forms.ChoiceField(choices=BtsAssignment._meta.get_field("kind").choices)
    title=forms.CharField(required=False,max_length=250)


def require(p,*actions):
    if not allowed(p,"person.view","identity") or not all(allowed(p,a) for a in actions):
        raise PermissionDenied()


def snapshot(row):
    if row is None:
        return None
    common={"id":row.pk,"valid_from":row.valid_from.isoformat(),"from_sequence":row.from_sequence,
        "valid_to":row.valid_to.isoformat() if row.valid_to else None,"to_sequence":row.to_sequence}
    if isinstance(row,DeaconMembership):
        return dict(common,person_id=row.person_id,term_id=row.term_id)
    return dict(common,deacon_id=row.deacon_id,kind=row.kind,title=row.title)


def term_snapshot(row):
    if row is None:
        return None
    return {"id":row.pk,"name":row.name,"starts_on":row.starts_on.isoformat(),
        "expected_end":row.expected_end.isoformat() if row.expected_end else None,
        "notice_on":row.notice_on.isoformat() if row.notice_on else None,"note":row.note}


def term_for(p,pk,day):
    if pk is None:
        return None
    row=LeadershipTerm.objects.filter(tenant_id=p.tenant_id,pk=pk).first()
    if not row:
        raise PermissionDenied()
    if row.starts_on>day:
        raise ValidationError("Ngày đảm nhiệm trước ngày bắt đầu nhiệm kỳ.")
    return row


def eligible(p,person,day):
    require(p,"leadership.assign")
    if not allowed(p,"person.search","identity") or not allowed(p,"person.view","state"):
        raise PermissionDenied()
    capacity=PersonCapacity.objects.filter(tenant_id=p.tenant_id,person=person,
        kind="official",valid_to__isnull=True,valid_from__lte=day).first()
    state=MemberState.objects.filter(tenant_id=p.tenant_id,person=person,
        state="active",valid_to__isnull=True,valid_from__lte=day).first()
    if not capacity or not state or PersonMerge.objects.filter(tenant_id=p.tenant_id,duplicate=person).exists():
        raise ValidationError("Chỉ chọn Tín Hữu chính thức Đang sinh hoạt tại ngày hiệu lực.")
    return [capacity.pk,state.pk]


def get_person(p,pk):
    row=Person.objects.filter(tenant_id=p.tenant_id,pk=pk).first()
    if not row:
        raise PermissionDenied()
    return row


def position(people,day,rows):
    seq=1
    heads={}
    for person in people:
        n,head=next_position(person,day)
        seq=max(seq,n)
        heads[str(person.pk)]=head
    for row in rows:
        for date,n in ((row.valid_from,row.from_sequence),(row.valid_to,row.to_sequence)):
            if date is None:
                continue
            if date>day:
                raise ValidationError("Ngày hiệu lực trước lịch sử chức vụ gần nhất.")
            if date==day:
                seq=max(seq,n+1)
    return seq,heads


def role_label(row):
    return row.title if row.kind=="additional" else row.get_kind_display()


class RoleForm(forms.Form):
    name=forms.CharField(max_length=250)


def prepare_role(p,data):
    require(p,"leadership.assign")
    name=clean_fields(RoleForm(data),data)["name"]
    normalized=normalize_identity(name)
    fixed_names={normalize_identity(label) for value,label in BtsAssignment._meta.get_field("kind").choices if value in FIXED}
    if not normalized or len(normalized)>250 or normalized in fixed_names or normalized in {
        normalize_identity("Thư ký"),normalize_identity("Thủ quỹ")}:
        raise ValidationError("Dùng chức danh cố định hoặc nhập tên bổ sung hợp lệ.")
    if BtsRole.objects.filter(tenant_id=p.tenant_id,normalized_name=normalized).exists():
        raise ValidationError("Chức danh bổ sung đã được thiết lập.")
    return {"name":name,"normalized_name":normalized}


def configured_role(p,title):
    role=BtsRole.objects.filter(tenant_id=p.tenant_id,normalized_name=normalize_identity(title)).first()
    if not role:
        raise ValidationError("Chức danh bổ sung chưa được thiết lập tại Hội Thánh.")
    return role


def renewal_offices(p,old,rows,closing_ids=None):
    """Validate explicitly confirmed new BTS results against offices not closing."""
    if rows is None:
        rows=[]
    if not isinstance(rows,list) or len(rows)>100:
        raise ValidationError("Danh sách chức danh mới không hợp lệ (tối đa 100 dòng mỗi lần ghi).")
    current=BtsAssignment.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True).exclude(deacon_id__in=closing_ids if closing_ids is not None else [old.pk])
    chosen=[]
    seen=set()
    fixed=False
    errors=[]
    for index,row in enumerate(rows,1):
        try:
            if not isinstance(row,dict):
                raise ValidationError("Dòng dữ liệu không hợp lệ.")
            value=clean_fields(RenewOfficeForm(row),row)
            kind,title=value["kind"],value["title"]
            role=None
            if kind in FIXED:
                if title:
                    raise ValidationError("Dùng tên chức danh cố định.")
                if fixed or current.filter(kind=kind).exists():
                    raise ValidationError("Trùng chức danh cố định hoặc kiêm cặp Thư ký/Thủ quỹ.")
            else:
                role=configured_role(p,title)
                title=role.name
            key=(kind,title)
            if key in seen:
                raise ValidationError("Chức danh bị trùng.")
            seen.add(key)
            if kind in FIXED:
                fixed=True
            chosen.append({"kind":kind,"title":title,"role_id":role.pk if role else None})
        except ValidationError as exc:
            errors.append("Dòng "+str(index)+": "+"; ".join(exc.messages))
    if errors:
        raise ValidationError(errors)
    return chosen


def prepare(p,operation,target_id,data,*,renew_closing_ids=None):
    forms_by_op={"role":RoleForm,"term":TermForm,"elect":ElectionForm,"renew":RenewForm,
        "end_deacon":EndForm,"assign_office":OfficeForm,"change_office":OfficeForm,
        "replace_office":OfficeForm,"end_office":EndForm}
    if operation not in forms_by_op:
        raise ValidationError("Thao tác không hợp lệ.")
    actions=("leadership.assign",) if operation in ("role","term","elect","assign_office") else (
        ("leadership.end",) if operation in ("end_deacon","end_office") else ("leadership.assign","leadership.end"))
    require(p,*actions)
    d=clean_fields(forms_by_op[operation](data),data)
    if operation in ("role","term","elect","assign_office") and target_id is not None:
        raise ValidationError("Thao tác thêm không nhận chức vụ cũ.")
    if operation=="role":
        d=prepare_role(p,data)
        return {"data":d,"proof":{"tenant":p.tenant_id,"actor":p.account_id,"operation":operation,
            "digest":digest_data(d,[])},"names":[],"closing":[]}
    if operation=="term":
        if d["expected_end"] and d["expected_end"]<d["starts_on"]:
            raise ValidationError("Hạn dự kiến trước ngày bắt đầu.")
        if d["notice_on"] and (not d["expected_end"] or d["notice_on"]>d["expected_end"]):
            raise ValidationError("Ngày nhắc không hợp lệ.")
        if LeadershipTerm.objects.filter(tenant_id=p.tenant_id,**d).exists():
            raise ValidationError("Nhiệm kỳ này đã được ghi nhận.")
        proof={"tenant":p.tenant_id,"actor":p.account_id,"operation":operation,
            "digest":digest_data(d,[])}
        return {"data":d,"proof":proof,"names":[],"closing":[]}
    day=d.pop("effective_on")
    if day>timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    members=DeaconMembership.objects.filter(tenant_id=p.tenant_id)
    offices=BtsAssignment.objects.filter(tenant_id=p.tenant_id)
    people=[]
    old=None
    member=None
    term=None
    closing=[]
    eligibility={}
    selected_role=None
    renewal=[]
    if operation=="elect":
        tokens=d["people"].replace(","," ").split()
        if not tokens or any(not x.isascii() or not x.isdecimal() or len(x)>18 or int(x)<1 for x in tokens):
            raise ValidationError("Danh sách hồ sơ không hợp lệ.")
        ids=[int(x) for x in tokens]
        if len(ids)!=len(set(ids)):
            raise ValidationError("Danh sách có người trùng.")
        term=term_for(p,d["term_id"],day)
        errors=[]
        for index,pk in enumerate(ids,1):
            person=get_person(p,pk)
            try:
                eligibility[str(pk)]=eligible(p,person,day)
                if members.filter(person=person,valid_to__isnull=True).exists():
                    raise ValidationError("Đã có Chấp sự đang đảm nhiệm.")
                people.append(person)
            except ValidationError as exc:
                errors.append("Dòng "+str(index)+" ("+person.full_name+"): "+"; ".join(exc.messages))
        if errors:
            raise ValidationError(errors)
    elif operation in ("renew","end_deacon"):
        old=members.filter(pk=target_id,valid_to__isnull=True).select_related("person").first()
        if old is None:
            raise PermissionDenied()
        people=[old.person]
        closing=list(offices.filter(deacon=old,valid_to__isnull=True).order_by("pk"))
        if operation=="renew":
            eligibility[str(old.person_id)]=eligible(p,old.person,day)
            term=term_for(p,d["term_id"],day)
            renewal=renewal_offices(p,old,d["offices"],renew_closing_ids)
    else:
        if operation!="assign_office":
            old=offices.filter(pk=target_id,valid_to__isnull=True).select_related("deacon__person").first()
            if old is None:
                raise PermissionDenied()
        if operation=="end_office":
            people=[old.deacon.person]
        else:
            member=members.filter(pk=d["deacon_id"],valid_to__isnull=True).select_related("person").first()
            if member is None:
                raise PermissionDenied()
            eligibility[str(member.person_id)]=eligible(p,member.person,day)
            if member.valid_from>day:
                raise ValidationError("Chưa đảm nhiệm Chấp sự tại ngày hiệu lực.")
            if d["kind"]=="additional":
                selected_role=configured_role(p,d["title"])
                d["title"]=selected_role.name
            if d["kind"] in FIXED and d["title"]:
                raise ValidationError("Dùng tên chức danh cố định.")
            if operation=="change_office":
                if member.pk!=old.deacon_id:
                    raise ValidationError("Đổi chức danh phải giữ Chấp sự.")
                if (d["kind"],d["title"])==(old.kind,old.title):
                    raise ValidationError("Không có thay đổi.")
            if operation=="replace_office" and (member.pk==old.deacon_id or (d["kind"],d["title"])!=(old.kind,old.title)):
                raise ValidationError("Thay người phải giữ chức danh và chọn Chấp sự khác.")
            current=offices.filter(valid_to__isnull=True).exclude(pk=old.pk if old else None)
            if d["kind"] in FIXED:
                if current.filter(kind=d["kind"]).exists() or current.filter(deacon=member,kind__in=FIXED).exists():
                    raise ValidationError("Vị trí đã có người hoặc vi phạm cặp Thư ký/Thủ quỹ.")
            elif current.filter(deacon=member,kind="additional",title=d["title"]).exists():
                raise ValidationError("Chức danh đã được ghi nhận.")
            people=[member.person]
            if old and old.deacon.person_id!=member.person_id:
                people.append(old.deacon.person)
    # Locking is provided by authorized(). Check complete affected history,
    # including all fixed office history, before accepting a new interval.
    ids=[person.pk for person in people]
    member_history=list(members.filter(person_id__in=ids).order_by("pk"))
    from django.db.models import Q
    office_history=list(offices.filter(Q(deacon__person_id__in=ids)|Q(kind__in=FIXED)).order_by("pk"))
    seq,heads=position(people,day,member_history+office_history)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"operation":operation,
        "digest":digest_data({"target":target_id,"data":d,"day":day,"seq":seq,"heads":heads,
        "people":[[obj.pk,obj.full_name] for obj in people],"eligibility":eligibility,"term":term_snapshot(term),
        "members":[snapshot(row) for row in member_history],"offices":[snapshot(row) for row in office_history],
        "role":selected_role.pk if selected_role else None,"renewal":renewal},[])}
    return {"data":d,"proof":proof,"people":people,"names":[obj.full_name for obj in people],
        "old":old,"member":member,"term":term,"day":day,"seq":seq,"closing":closing,"renewal":renewal}


def preview(raw,operation,target_id,data):
    with authorized(raw,["org.view"]) as (p,_):
        plan=prepare(p,operation,target_id,data)
        return {"token":signing.dumps(plan["proof"],salt=SALT),"names":plan["names"],
            "closing":[{"id":row.pk,"label":role_label(row)} for row in plan["closing"]],
            "old":snapshot(plan.get("old")),"effective_on":plan["day"].isoformat() if "day" in plan else None,
            "data":plan["data"],"new_offices":plan.get("renewal",[]),"rights_change":False}


def confirm(raw,operation,target_id,data,token):
    with authorized(raw,["org.view"]) as (p,_):
        plan=prepare(p,operation,target_id,data)
        check_token(token,SALT,plan["proof"])
        d=plan["data"]
        if operation=="role":
            row=BtsRole.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,**d)
            AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.assign",
                object_kind="bts_role",object_id=str(row.pk),result="success",after={"name":row.name})
            return [row.pk]
        if operation=="term":
            row=LeadershipTerm.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,**d)
            AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
                action="leadership.assign",object_kind="leadership_term",object_id=str(row.pk),
                result="success",after=term_snapshot(row))
            return [row.pk]
        day,seq=plan["day"],plan["seq"]
        old=plan["old"]
        before=snapshot(old)
        closed=[snapshot(row) for row in plan["closing"]]
        for row in plan["closing"]:
            close_period(row,day,seq)
        if old:
            close_period(old,day,seq)
        common={"tenant_id":p.tenant_id,"actor_id":p.account_id,"valid_from":day,"from_sequence":seq}
        created=[]
        if operation in ("elect","renew"):
            for person in plan["people"]:
                created.append(DeaconMembership.objects.create(**common,person=person,term=plan["term"]))
            if operation=="renew":
                new_deacon=created[0]
                for role in plan["renewal"]:
                    created.append(BtsAssignment.objects.create(**common,deacon=new_deacon,
                        kind=role["kind"],title=role["title"]))
        elif operation in ("assign_office","change_office","replace_office"):
            created.append(BtsAssignment.objects.create(**common,deacon=plan["member"],kind=d["kind"],title=d["title"]))
        action="leadership.end" if operation.startswith("end_") else "leadership.assign"
        after=[snapshot(row) for row in created]
        def person_id(row):
            return row.person_id if isinstance(row,DeaconMembership) else row.deacon.person_id
        for person in plan["people"]:
            event=PersonVersion.objects.create(tenant_id=p.tenant_id,person=person,actor_id=p.account_id,
                action=action,effective_on=day,sequence=seq,
                before={"church_leadership":before if old and person_id(old)==person.pk else None,
                    "closed_bts":[snapshot_ for row,snapshot_ in zip(plan["closing"],closed) if row.deacon.person_id==person.pk]},
                after={"church_leadership":[snapshot(row) for row in created if person_id(row)==person.pk],"operation":operation})
            if isinstance(old,DeaconMembership) and old.person_id==person.pk and not any(isinstance(row,DeaconMembership) and row.person_id==person.pk for row in created):
                from .unit_offices import record_unit_warnings
                record_unit_warnings(event,service_ended=True)
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action=action,
            object_kind="church_leadership",object_id=str((created[0] if created else old).pk),
            result="success",before={"old":before,"closed_bts":closed},
            after={"created":after,"operation":operation,"effective_on":day.isoformat(),"sequence":seq})
        return [row.pk for row in created] if created else [old.pk]


class OfficeBatchForm(forms.Form):
    rows=forms.JSONField()
    effective_on=forms.DateField()
    elected=forms.BooleanField()


def prepare_office_batch(p,data):
    require(p,"leadership.assign")
    d=clean_fields(OfficeBatchForm(data),data)
    rows=d["rows"]
    if not isinstance(rows,list) or not 1<=len(rows)<=100:
        raise ValidationError("Chọn từ 1 đến 100 dòng kết quả trong mỗi lần ghi.")
    plans=[]
    errors=[]
    fixed_roles=set()
    fixed_people=set()
    extras=set()
    for index,row in enumerate(rows,1):
        try:
            if not isinstance(row,dict) or set(row)-{"deacon_id","kind","title"}:
                raise ValidationError("Dòng dữ liệu không hợp lệ.")
            plan=prepare(p,"assign_office",None,dict(row,effective_on=d["effective_on"],elected=True))
            role=plan["data"]
            member=plan["member"]
            if role["kind"] in FIXED:
                if role["kind"] in fixed_roles or member.person_id in fixed_people:
                    raise ValidationError("Trùng vị trí hoặc kiêm cặp Thư ký/Thủ quỹ trong danh sách.")
                fixed_roles.add(role["kind"])
                fixed_people.add(member.person_id)
            else:
                key=(member.person_id,role["title"])
                if key in extras:
                    raise ValidationError("Chức danh bổ sung bị trùng trong danh sách.")
                extras.add(key)
            plans.append(plan)
        except ValidationError as exc:
            errors.append("Dòng "+str(index)+": "+"; ".join(exc.messages))
        except PermissionDenied:
            # Do not disclose whether a foreign or inaccessible ID exists.
            raise PermissionDenied()
    if errors:
        raise ValidationError(errors)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"operation":"batch_office",
        "digest":digest_data({"rows":[plan["proof"] for plan in plans],"day":d["effective_on"]},[])}
    return plans,proof


def preview_office_batch(raw,data):
    with authorized(raw,["org.view"]) as (p,_):
        plans,proof=prepare_office_batch(p,data)
        return {"token":signing.dumps(proof,salt=SALT),"effective_on":plans[0]["day"].isoformat(),
            "rows":[{"name":plan["member"].person.full_name,"kind":plan["data"]["kind"],
                "title":plan["data"]["title"]} for plan in plans],"rights_change":False}


def confirm_office_batch(raw,data,token):
    with authorized(raw,["org.view"]) as (p,_):
        plans,proof=prepare_office_batch(p,data)
        check_token(token,SALT,proof)
        day=plans[0]["day"]
        seq=max(plan["seq"] for plan in plans)
        by_person={}
        created=[]
        for plan in plans:
            member=plan["member"]
            row=BtsAssignment.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,deacon=member,
                kind=plan["data"]["kind"],title=plan["data"]["title"],valid_from=day,from_sequence=seq)
            created.append(row)
            by_person.setdefault(member.person_id,[]).append(snapshot(row))
        for person_id,items in by_person.items():
            PersonVersion.objects.create(tenant_id=p.tenant_id,person_id=person_id,actor_id=p.account_id,
                action="leadership.assign",effective_on=day,sequence=seq,
                before={},after={"church_leadership":items,"operation":"batch_office"})
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.assign",
            object_kind="church_leadership",object_id=str(created[0].pk),result="success",
            after={"created":[snapshot(row) for row in created],"operation":"batch_office",
                "effective_on":day.isoformat(),"sequence":seq})
        return [row.pk for row in created]


class RenewalBatchForm(OfficeBatchForm):
    term_id=forms.IntegerField(min_value=1,required=False)


def prepare_renewal_batch(p,data):
    require(p,"leadership.assign","leadership.end")
    d=clean_fields(RenewalBatchForm(data),data)
    rows=d["rows"]
    if not isinstance(rows,list) or not 1<=len(rows)<=100:
        raise ValidationError("Chọn từ 1 đến 100 Chấp sự mỗi lần gia hạn.")
    ids=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"deacon_id","offices"}:
            raise ValidationError("Dòng gia hạn không hợp lệ.")
        pk=row["deacon_id"]
        if type(pk) is not int or not 1<=pk<=999999999999999999 or not isinstance(row["offices"],list):
            raise ValidationError("Dòng gia hạn không hợp lệ.")
        ids.append(pk)
    if len(set(ids))!=len(ids):
        raise ValidationError("Danh sách có Chấp sự trùng.")
    if sum(len(row["offices"]) for row in rows)>100:
        raise ValidationError("Tối đa 100 dòng chức danh mới mỗi lần gia hạn.")
    plans=[]
    errors=[]
    fixed=set()
    for index,row in enumerate(rows,1):
        try:
            plan=prepare(p,"renew",row["deacon_id"],{
                "term_id":d["term_id"],"effective_on":d["effective_on"],"elected":True,
                "offices":row["offices"]},renew_closing_ids=ids)
            kinds={role["kind"] for role in plan["renewal"] if role["kind"] in FIXED}
            if fixed & kinds:
                raise ValidationError("Trùng chức danh cố định trong danh sách gia hạn.")
            fixed.update(kinds)
            plans.append(plan)
        except ValidationError as exc:
            errors.extend("Dòng "+str(index)+": "+message for message in exc.messages)
    if errors:
        raise ValidationError(errors)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"operation":"batch_renew",
        "digest":digest_data({"plans":[plan["proof"] for plan in plans],"ids":ids},[])}
    return plans,proof


def preview_renewal_batch(raw,data):
    with authorized(raw,["org.view"]) as (p,_):
        plans,proof=prepare_renewal_batch(p,data)
        return {"token":signing.dumps(proof,salt=SALT),"effective_on":plans[0]["day"].isoformat(),
            "term":plans[0]["term"].name if plans[0]["term"] else "",
            "rows":[{"name":plan["old"].person.full_name,"valid_from":plan["old"].valid_from.isoformat(),
                "closing":[role_label(row) for row in plan["closing"]],"new_offices":plan["renewal"]} for plan in plans],
            "rights_change":False}


def confirm_renewal_batch(raw,data,token):
    with authorized(raw,["org.view"]) as (p,_):
        plans,proof=prepare_renewal_batch(p,data)
        check_token(token,SALT,proof)
        day=plans[0]["day"]
        seq=max(plan["seq"] for plan in plans)
        common={"tenant_id":p.tenant_id,"actor_id":p.account_id,"valid_from":day,"from_sequence":seq}
        before=[]
        for plan in plans:
            old=plan["old"]
            closed={"church_leadership":snapshot(old),"closed_bts":[snapshot(row) for row in plan["closing"]]}
            before.append(closed)
            for row in plan["closing"]:
                close_period(row,day,seq)
            close_period(old,day,seq)
        created=[]
        for plan,previous in zip(plans,before):
            old=plan["old"]
            new=DeaconMembership.objects.create(**common,person=old.person,term=plan["term"])
            rows=[new]
            for role in plan["renewal"]:
                rows.append(BtsAssignment.objects.create(**common,deacon=new,kind=role["kind"],title=role["title"]))
            created.extend(rows)
            PersonVersion.objects.create(tenant_id=p.tenant_id,person=old.person,actor_id=p.account_id,
                action="leadership.assign",effective_on=day,sequence=seq,before=previous,
                after={"church_leadership":[snapshot(row) for row in rows],"operation":"batch_renew"})
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.assign",
            object_kind="church_leadership",object_id=str(created[0].pk),result="success",
            before={"members":before},after={"created":[snapshot(row) for row in created],
                "operation":"batch_renew","effective_on":day.isoformat(),"sequence":seq})
        return [row.pk for row in created]


def configured_titles(raw):
    with authorized(raw,["org.view"]) as (p,_):
        require(p)
        return list(BtsRole.objects.filter(tenant_id=p.tenant_id).order_by("normalized_name").values("id","name"))

WARNING_SALT = "deacon-warning"


def record_deacon_warnings(event):
    """Same tenant transaction as the state/capacity event. Never end offices."""
    from .models import DeaconWarning
    if event.action=="person.state":
        kind=event.after.get("state")
        if kind not in ("inactive","deceased") or event.before.get("state")==kind:
            return
    elif event.action=="person.change_capacity" and event.after.get("capacity")=="Hồ sơ bổ sung":
        kind="capacity"
    else:
        return
    for member in DeaconMembership.objects.filter(tenant_id=event.tenant_id,
            person_id=event.person_id,valid_to__isnull=True):
        offices=BtsAssignment.objects.filter(tenant_id=event.tenant_id,
            deacon=member,valid_to__isnull=True).order_by("pk")
        DeaconWarning.objects.get_or_create(tenant_id=event.tenant_id,deacon=member,
            cause_event=event,kind=kind,defaults={"affected_offices":[snapshot(row) for row in offices]})


class WarningReviewForm(forms.Form):
    resolution=forms.CharField(max_length=500)


def require_review(p):
    require(p,"leadership.review")
    if not allowed(p,"person.view","state"):
        raise PermissionDenied()


def prepare_warning(p,warning_id,data):
    from .models import DeaconWarning
    require_review(p)
    warning=DeaconWarning.objects.filter(tenant_id=p.tenant_id,pk=warning_id,
        resolved_at__isnull=True).select_related("deacon__person","cause_event").first()
    if not warning:
        raise PermissionDenied()
    d=clean_fields(WarningReviewForm(data),data)
    member=warning.deacon
    state=MemberState.objects.filter(tenant_id=p.tenant_id,person_id=member.person_id,
        valid_to__isnull=True).first()
    capacity=PersonCapacity.objects.filter(tenant_id=p.tenant_id,person_id=member.person_id,
        valid_to__isnull=True).first()
    offices=list(BtsAssignment.objects.filter(tenant_id=p.tenant_id,deacon=member,
        valid_to__isnull=True).order_by("pk"))
    if warning.kind=="deceased" or (state and state.state=="deceased"):
        if member.valid_to is None or offices:
            raise ValidationError("Cần xác nhận kết thúc BCS và chức danh BTS trước khi xử lý cảnh báo Qua đời.")
    if warning.kind=="capacity" or not capacity or capacity.kind!="official":
        if (not capacity or capacity.kind!="official") and (member.valid_to is None or offices):
            raise ValidationError("Cần xử lý chức vụ khi không còn tư cách Tín Hữu chính thức.")
    proof={"tenant":p.tenant_id,"actor":p.account_id,"digest":digest_data({
        "warning":warning.pk,"event":warning.cause_event_id,"member":snapshot(member),
        "offices":[snapshot(row) for row in offices],"state":state.pk if state else None,
        "capacity":capacity.pk if capacity else None,"resolution":d["resolution"]},[])}
    return warning,d,proof


def warning_office_labels(rows):
    labels=dict(BtsAssignment._meta.get_field("kind").choices)
    return [row["title"] if row["kind"]=="additional" else labels[row["kind"]] for row in rows]


def preview_warning(raw,warning_id,data):
    with authorized(raw,["org.view"]) as (p,_):
        row,d,proof=prepare_warning(p,warning_id,data)
        return {"token":signing.dumps(proof,salt=WARNING_SALT),"name":row.deacon.person.full_name,
            "cause":row.get_kind_display(),"affected_offices":row.affected_offices,
            "office_labels":warning_office_labels(row.affected_offices),
            "day":row.cause_event.effective_on,"ended":row.deacon.valid_to is not None,
            "resolution":d["resolution"]}


def confirm_warning(raw,warning_id,data,token):
    with authorized(raw,["org.view"]) as (p,_):
        row,d,proof=prepare_warning(p,warning_id,data)
        check_token(token,WARNING_SALT,proof)
        row.resolved_by_id=p.account_id
        row.resolved_at=timezone.now()
        row.resolution=d["resolution"]
        row.save(update_fields=["resolved_by","resolved_at","resolution"])
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.review",
            object_kind="deacon_warning",object_id=str(row.pk),result="success",reason=row.resolution,
            after={"deacon_id":row.deacon_id,"cause_event_id":row.cause_event_id})
        return row.pk


def review_queue(raw):
    """Read-only reminders; expected dates never mutate actual intervals."""
    from .models import DeaconWarning
    from django.db.models import Q
    with authorized(raw,["org.view"]) as (p,_):
        require_review(p)
        today=timezone.localdate()
        terms=LeadershipTerm.objects.filter(tenant_id=p.tenant_id,expected_end__isnull=False,
            deaconmembership__valid_to__isnull=True,deaconmembership__isnull=False).filter(
            Q(expected_end__lte=today)|Q(notice_on__lte=today)).distinct().order_by("expected_end","pk")
        warnings=DeaconWarning.objects.filter(tenant_id=p.tenant_id,resolved_at__isnull=True).select_related(
            "deacon__person","cause_event").order_by("cause_event__effective_on","pk")
        return {"terms":[dict(term_snapshot(row),overdue=row.expected_end<today) for row in terms],
            "warnings":[{"id":row.pk,"name":row.deacon.person.full_name,"kind":row.get_kind_display(),
                "day":row.cause_event.effective_on,"affected_offices":row.affected_offices,
                "ended":row.deacon.valid_to is not None} for row in warnings]}



def can_view(p):
    return allowed(p,"org.view") and allowed(p,"person.view","identity")


def leadership_roster(raw, *, history=False, page=None, office_page=None, term_page=None, warning_page=None):
    from django.core.paginator import Paginator
    from django.db.models import Q
    from .models import DeaconWarning
    with authorized(raw,["org.view"]) as (p,_):
        require(p)
        can_history=allowed(p,"audit.view","history")
        if history and not can_history:
            raise PermissionDenied()
        assign=allowed(p,"leadership.assign")
        choose=assign and allowed(p,"person.search","identity") and allowed(p,"person.view","state")
        end=allowed(p,"leadership.end")
        review=allowed(p,"leadership.review") and allowed(p,"person.view","state")
        members=DeaconMembership.objects.filter(tenant_id=p.tenant_id)
        offices=BtsAssignment.objects.filter(tenant_id=p.tenant_id)
        terms=LeadershipTerm.objects.filter(tenant_id=p.tenant_id).order_by("-starts_on","-pk")
        mp=Paginator(members.filter(valid_to__isnull=not history).select_related("person","term").order_by(
            "person__normalized_name","-valid_from","-from_sequence","-pk"),25).get_page(page)
        op=Paginator(offices.filter(valid_to__isnull=not history).select_related("deacon__person").order_by(
            "kind","deacon__person__normalized_name","-valid_from","-from_sequence","-pk"),25).get_page(office_page)
        tp=Paginator(terms,25).get_page(term_page)
        def navigation(pg):
            return {"number":pg.number,"previous":pg.previous_page_number() if pg.has_previous() else None,
                "next":pg.next_page_number() if pg.has_next() else None}
        def project_member(row):
            item=dict(snapshot(row),name=row.person.full_name,code=row.person.member_code,
                term=row.term.name if row.term else "",office_labels=[
                    role_label(o) for o in offices.filter(deacon=row,valid_to__isnull=not history).order_by("kind","title","pk")])
            if not history and allowed(p,"person.view","state"):
                state=MemberState.objects.filter(tenant_id=p.tenant_id,person=row.person,valid_to__isnull=True).first()
                capacity=PersonCapacity.objects.filter(tenant_id=p.tenant_id,person=row.person,valid_to__isnull=True).first()
                item["eligible"]=bool(state and state.state=="active" and capacity and capacity.kind=="official")
                if not item["eligible"]:
                    item["warning"]=state.get_state_display() if state and capacity and capacity.kind=="official" else "Không còn tư cách Tín Hữu chính thức"
            return item
        warnings=[]
        wp=None
        due=[]
        if review and not history:
            today=timezone.localdate()
            due=list(terms.filter(expected_end__isnull=False,deaconmembership__valid_to__isnull=True,
                deaconmembership__isnull=False).filter(Q(expected_end__lte=today)|Q(notice_on__lte=today)
                ).distinct().values_list("pk",flat=True))
            wp=Paginator(DeaconWarning.objects.filter(tenant_id=p.tenant_id,resolved_at__isnull=True).select_related(
                "deacon__person","cause_event").order_by("cause_event__effective_on","pk"),25).get_page(warning_page)
        if review and history:
            wp=Paginator(DeaconWarning.objects.filter(tenant_id=p.tenant_id,resolved_at__isnull=False).select_related(
                "deacon__person","cause_event").order_by("-resolved_at","-pk"),25).get_page(warning_page)
        if wp is not None:
            warnings=[{"id":w.pk,"name":w.deacon.person.full_name,"kind":w.get_kind_display(),
                "day":w.cause_event.effective_on,"ended":w.deacon.valid_to is not None,
                "office_labels":warning_office_labels(w.affected_offices),
                **({"resolved_at":w.resolved_at,"resolved_by":w.resolved_by_id,"resolution":w.resolution}
                    if history else {})} for w in wp]
        return {"history":history,"can_history":can_history,"can_assign":assign,"can_choose":choose,
            "can_end":end,"can_change":choose and end,"can_review":review,
            "members":[project_member(row) for row in mp],
            "offices":[dict(snapshot(row),name=row.deacon.person.full_name,label=role_label(row)) for row in op],
            "terms":[dict(term_snapshot(row),due=row.pk in due) for row in tp],
            "term_choices":list(terms.values("id","name")),
            "titles":list(BtsRole.objects.filter(tenant_id=p.tenant_id).order_by("normalized_name").values("name")),
            "fixed": [(kind,label) for kind,label in BtsAssignment._meta.get_field("kind").choices if kind in FIXED],
            "vacant":[label for kind,label in BtsAssignment._meta.get_field("kind").choices
                if kind in FIXED and not offices.filter(kind=kind,valid_to__isnull=True).exists()],
            "member_count":members.filter(valid_to__isnull=True).count(),
            "office_person_count":offices.filter(valid_to__isnull=True).values("deacon__person_id").distinct().count(),
            "warnings":warnings,"due_count":len(due),"member_nav":navigation(mp),"office_nav":navigation(op),
            "term_nav":navigation(tp),"warning_nav":navigation(wp) if wp is not None else {},
            "today":timezone.localdate().isoformat()}


def pick_deacons(raw,query):
    from django.db.models import Q
    with authorized(raw,["org.view","leadership.assign"]) as (p,_):
        require(p)
        if not allowed(p,"person.search","identity") or not allowed(p,"person.view","state"):
            raise PermissionDenied()
        queries=[q.strip() for q in query.splitlines() if q.strip()]
        if not queries or len(queries)>50 or any(len(q)>250 for q in queries):
            raise ValidationError("Nhập tối đa 50 họ tên đầy đủ hoặc mã Tín Hữu, mỗi dòng một giá trị.")
        match=Q()
        for q in queries:
            match |= Q(normalized_name=normalize_identity(q)) | Q(member_code__iexact=q)
        rows=Person.objects.filter(tenant_id=p.tenant_id,
            pk__in=PersonCapacity.objects.filter(tenant_id=p.tenant_id,kind="official",valid_to__isnull=True).values("person_id"),
            ).filter(pk__in=MemberState.objects.filter(tenant_id=p.tenant_id,state="active",valid_to__isnull=True).values("person_id")
            ).exclude(pk__in=DeaconMembership.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True).values("person_id")
            ).exclude(pk__in=PersonMerge.objects.filter(tenant_id=p.tenant_id).values("duplicate_id")
            ).filter(match)
        matches=list(rows.order_by("pk").values("pk","full_name","member_code")[:51])
        if len(matches)>50:
            raise ValidationError("Dùng mã Tín Hữu để xác định hồ sơ.")
        return matches
