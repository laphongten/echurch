"""Family source records, scoped reverse lookup and explicit roster changes."""
import uuid
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.utils import timezone

from .models import (Family,FamilyMember,FamilyRepresentative,FamilyVersion,PersonVersion,
                     MemberState,AuditEvent,OrganizationUnit)
from .organization import authorized, clean_fields
from .scope_policy import Scope, permission_tuple_exists
from .people import (allowed,official_query,current_cp_id,current_bn_ids,base_scope_ids,
                     next_position,close_period,digest_data)

RELATIONS={"representative":"Người đại diện gia đình","wife":"Vợ","husband":"Chồng",
           "child":"Con","grandchild":"Cháu","grandfather":"Ông","grandmother":"Bà",
           "father":"Cha","mother":"Mẹ","other":"Khác"}
DECLARATIONS={"unknown":"Chưa khai báo","no":"Không","yes":"Có"}


def church_view(p):
    return all(allowed(p,a,f) for a,f in (("family.view","family"),("person.view","family"),("person.view","identity")))


def can_manage(p):
    return church_view(p) and allowed(p,"family.manage","family") and allowed(p,"person.search","identity")


def scope_ids(p, person):
    required=[("org.view",""),("family.view","family"),("person.view","family"),("person.view","identity")]
    ids=current_bn_ids(person)
    cp=current_cp_id(person)
    if cp:
        ids.add(cp)
    units={i for i in ids if all(permission_tuple_exists(p,Scope("unit",i),a,f) for a,f in required)}
    return units | base_scope_ids(p,person,required)


def can_view_person(p,person):
    return church_view(p) or bool(scope_ids(p,person))


def current_members(family):
    return FamilyMember.objects.filter(tenant_id=family.tenant_id,family=family,valid_to__isnull=True)


def snapshot(family):
    if not family:
        return {}
    return {"name":family.name,"address":family.address,"declaration":family.declaration,
            "unbelieving_count":family.unbelieving_count,
            "closed_on":family.closed_on.isoformat() if family.closed_on else None,
            "members":list(current_members(family).order_by("person_id").values("person_id","relationship")),
            "representative":FamilyRepresentative.objects.filter(family=family,valid_to__isnull=True).values_list("member__person_id",flat=True).first()}


def write_history(p,family,before,action,day):
    FamilyVersion.objects.create(tenant_id=p.tenant_id,family=family,before=before,after=snapshot(family),
        action=action,effective_on=day,actor_id=p.account_id)
    AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action=action,
        object_kind="family",object_id=str(family.pk),result="success",after={"effective_on":day.isoformat()})


def reverse_lookup(p,person):
    if not can_view_person(p,person):
        return None
    link=FamilyMember.objects.filter(tenant_id=p.tenant_id,person=person,valid_to__isnull=True,
                                    family__closed_on__isnull=True).select_related("family").first()
    if not link:
        return {"can_manage":can_manage(p),"linked":False}
    family=link.family
    source=scope_ids(p,person) if not church_view(p) else None
    rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=family,valid_to__isnull=True).first()
    visible=[]
    for row in current_members(family).select_related("person").order_by("person__normalized_name","pk"):
        if source is not None and not (scope_ids(p,row.person) & source):
            continue
        visible.append({"id":row.person_id,"name":row.person.full_name,"code":row.person.member_code,
            "relationship":RELATIONS[row.relationship] if rep else "Chờ xác định theo đại diện mới",
            "representative":bool(rep and rep.member_id==row.pk)})
    return {"linked":True,"id":family.pk,"code":family.code,"name":family.name,"address":family.address,
            "declaration":DECLARATIONS[family.declaration],"count":family.unbelieving_count,
            "waiting":rep is None,"members":visible,"partial":source is not None,"can_manage":can_manage(p)}


class FamilyForm(forms.Form):
    name=forms.CharField(label="Tên gia đình",max_length=250)
    address=forms.CharField(label="Địa chỉ",max_length=500,required=False)
    declaration=forms.ChoiceField(label="Có người chưa tin Chúa",choices=list(DECLARATIONS.items()))
    unbelieving_count=forms.IntegerField(label="Số người chưa tin Chúa (nếu biết)",min_value=0,max_value=2147483647,required=False)
    roster=forms.CharField(label="Thành viên (mã Tín Hữu | quan hệ, mỗi người một dòng)",widget=forms.Textarea,required=False)
    def clean(self):
        d=super().clean()
        state,count=d.get("declaration"),d.get("unbelieving_count")
        if state=="no":
            if count not in (None,0):
                raise ValidationError("Không tương ứng số lượng 0.")
            d["unbelieving_count"]=0
        elif state=="unknown" and count is not None:
            raise ValidationError("Chưa khai báo không nhập số lượng.")
        elif state=="yes" and count==0:
            raise ValidationError("Có phải là số dương hoặc chưa biết.")
        return d


def target(p,family_id):
    if not can_manage(p):
        raise PermissionDenied()
    if family_id is None:
        return None
    family=Family.objects.filter(tenant_id=p.tenant_id,pk=family_id,closed_on__isnull=True).first()
    if not family:
        raise PermissionDenied()
    return family


def meta(raw,family_id=None,person_id=None):
    with authorized(raw,[]) as (p,_):
        family=target(p,family_id)
        initial={"declaration":"unknown"}
        if family:
            initial={k:getattr(family,k) for k in ("name","address","declaration","unbelieving_count")}
            initial["roster"]="\n".join(f"{r.person.member_code} | {r.relationship}" for r in
                current_members(family).select_related("person").order_by("person__member_code"))
        elif person_id:
            person=official_query(p).filter(pk=person_id).first()
            if not person:
                raise PermissionDenied()
            initial["roster"]=f"{person.member_code} | representative"
            initial["address"]=person.address if allowed(p,"person.view","contact") else ""
        return {"initial":initial,"relations":list(RELATIONS.items()),"family_id":family_id}


def prepare(p,family_id,data):
    family=target(p,family_id)
    d=clean_fields(FamilyForm(data),data)
    roster={}
    for line in d.pop("roster").splitlines():
        if not line.strip():
            continue
        parts=[v.strip() for v in line.split("|")]
        if len(parts)!=2 or parts[1] not in RELATIONS or not parts[0] or parts[0] in roster:
            raise ValidationError("Mỗi dòng cần mã Tín Hữu duy nhất và mã quan hệ hợp lệ.")
        roster[parts[0]]=parts[1]
    if len(roster)>1000:
        raise ValidationError("Hãy cập nhật không quá 1.000 thành viên mỗi lần.")
    people={r.member_code:r for r in official_query(p).filter(member_code__in=roster)}
    if len(people)!=len(roster):
        raise ValidationError("Có mã không phải Tín Hữu chính thức trong Hội Thánh.")
    rep_codes=[code for code,rel in roster.items() if rel=="representative"]
    if (roster and len(rep_codes)!=1) or (not roster and not family):
        raise ValidationError("Gia đình cần một Người đại diện hợp lệ.")
    if rep_codes and MemberState.objects.filter(tenant_id=p.tenant_id,person=people[rep_codes[0]],
            state="deceased",valid_to__isnull=True).exists():
        raise ValidationError("Người đại diện không được ở trạng thái Qua đời.")
    old={r.person_id:r for r in current_members(family)} if family else {}
    if FamilyMember.objects.filter(tenant_id=p.tenant_id,person_id__in=[r.pk for r in people.values()],
            valid_to__isnull=True).exclude(family_id=family.pk if family else None).exists():
        raise ValidationError("Có Tín Hữu thuộc gia đình khác; xử lý liên kết cũ trước khi chuyển.")
    desired={people[code].pk:rel for code,rel in roster.items()}
    before=snapshot(family)
    day=timezone.localdate()
    proof={"tenant":p.tenant_id,"actor":p.account_id,"family":family_id,
        "digest":digest_data({"data":d,"roster":desired,"before":before,"day":day},[])}
    return family,d,old,desired,people,before,day,proof


def preview(raw,family_id,data):
    with authorized(raw,[]) as (p,_):
        family,d,old,desired,people,before,day,proof=prepare(p,family_id,data)
        return {"token":signing.dumps(proof,salt="family-edit"),
                "members":[(person.full_name,RELATIONS[desired[person.pk]]) for person in people.values()],
                "removed":len(set(old)-set(desired)),"closing":not desired}


def confirm(raw,family_id,data,token):
    with authorized(raw,[]) as (p,_):
        family,d,old,desired,people,before,day,proof=prepare(p,family_id,data)
        try:
            submitted=signing.loads(token,salt="family-edit",max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if submitted!=proof:
            raise ValidationError("Dữ liệu hoặc quan hệ đã thay đổi; cần xem trước lại.")
        if not family:
            family=Family.objects.create(tenant_id=p.tenant_id,code="GD-"+uuid.uuid4().hex.upper(),**d)
        else:
            for key,value in d.items():
                setattr(family,key,value)
            if not desired:
                family.closed_on=day
            family.save(update_fields=[*d,"closed_on"])
        rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=family,valid_to__isnull=True).select_related("member").first()
        new_rep=next((pid for pid,rel in desired.items() if rel=="representative"),None)
        changed=set(pid for pid in set(old)|set(desired) if pid not in old or pid not in desired or old[pid].relationship!=desired[pid])
        if rep and rep.member.person_id!=new_rep:
            changed.add(rep.member.person_id)
        if new_rep and (not rep or rep.member.person_id!=new_rep):
            changed.add(new_rep)
        people_by_id={person.pk:person for person in people.values()}
        # End the previous representative before opening a replacement, regardless of person ID order.
        if rep and rep.member.person_id in changed:
            old_seq,_=next_position(rep.member.person,day)
            close_period(rep,day,old_seq)
        for pid in sorted(changed):
            row=old.get(pid)
            person=people_by_id.get(pid) or row.person
            seq,_=next_position(person,day)
            if row:
                close_period(row,day,seq)
            if pid in desired:
                member=FamilyMember.objects.create(tenant_id=p.tenant_id,family=family,person=person,
                    relationship=desired[pid],valid_from=day,from_sequence=seq,actor_id=p.account_id)
                if pid==new_rep:
                    FamilyRepresentative.objects.create(tenant_id=p.tenant_id,family=family,member=member,
                        valid_from=day,from_sequence=seq,actor_id=p.account_id)
            PersonVersion.objects.create(tenant_id=p.tenant_id,person=person,actor_id=p.account_id,
                action="family.change",effective_on=day,sequence=seq,
                before={"family_link":bool(row)},after={"family_link":pid in desired})
        write_history(p,family,before,"family.manage",day)
        return family.pk


def end_eligibility(p,person,day,seq,*,lost_capacity):
    """Called in the same locked transaction as death or loss of official status."""
    link=FamilyMember.objects.filter(tenant_id=p.tenant_id,person=person,valid_to__isnull=True).select_related("family").first()
    if not link:
        return
    family=link.family
    rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=family,member=link,valid_to__isnull=True).first()
    if not lost_capacity and not rep:
        return
    before=snapshot(family)
    if rep:
        close_period(rep,day,seq)
    if lost_capacity:
        close_period(link,day,seq)
        if not current_members(family).exists():
            family.closed_on=day
            family.save(update_fields=["closed_on"])
    write_history(p,family,before,"family.capacity" if lost_capacity else "family.death",day)


def family_list(raw,page):
    with authorized(raw,[]) as (p,_):
        if not church_view(p):
            raise PermissionDenied()
        rows=Family.objects.filter(tenant_id=p.tenant_id,closed_on__isnull=True).order_by("name","pk").values("pk","code","name","declaration","unbelieving_count")
        result=Paginator(rows,50).get_page(page)
        result.object_list=list(result.object_list)
        return {"page":result,"can_manage":can_manage(p)}


def detail(raw,family_id,page):
    with authorized(raw,[]) as (p,_):
        if not church_view(p):
            raise PermissionDenied()
        family=Family.objects.filter(tenant_id=p.tenant_id,pk=family_id).first()
        if not family:
            raise PermissionDenied()
        first=current_members(family).select_related("person").first()
        data=reverse_lookup(p,first.person) if first else {"linked":True,"id":family.pk,"code":family.code,"name":family.name,
            "address":family.address,"declaration":DECLARATIONS[family.declaration],"count":family.unbelieving_count,
            "members":[],"waiting":False,"can_manage":False,"closed":True}
        if allowed(p,"audit.view","history"):
            events=FamilyVersion.objects.filter(tenant_id=p.tenant_id,family=family).order_by("-pk")
            result=Paginator(events,50).get_page(page)
            result.object_list=list(result.object_list.values("action","effective_on","recorded_at","actor_id","before","after"))
            data["history"]=result
        return data
