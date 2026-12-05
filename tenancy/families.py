"""Family source records, scoped reverse lookup and explicit roster changes."""
import uuid
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q, Count, Sum
from urllib.parse import urlencode
from accounts.security import normalize_identity
from django.utils import timezone

from .models import (Family,FamilyMember,FamilyRepresentative,FamilyVersion,PersonVersion,
                     MemberState,AuditEvent,OrganizationUnit,CpMembership,BnMembership,BaseAttendance)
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


def projection(p,family,people,*,partial,show_declaration,show_address,manage=False):
    rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=family,valid_to__isnull=True).first()
    visible=[]
    for row in current_members(family).filter(person_id__in=people.values("pk")).select_related("person").order_by("person__normalized_name","pk"):
        visible.append({"id":row.person_id,"name":row.person.full_name,"code":row.person.member_code,
            "relationship":RELATIONS[row.relationship] if rep else "Chờ xác định theo đại diện mới",
            "representative":bool(rep and rep.member_id==row.pk)})
    return {"linked":True,"id":family.pk,"code":family.code,"name":family.name,
            "address":family.address if show_address else None,
            "show_address":show_address,"show_declaration":show_declaration,
            "declaration":DECLARATIONS[family.declaration] if show_declaration else None,
            "count":family.unbelieving_count if show_declaration else None,
            "waiting":rep is None if not partial else False,"members":visible,"partial":partial,
            "can_manage":manage}


def reverse_lookup(p,person):
    if not can_view_person(p,person):
        return None
    link=FamilyMember.objects.filter(tenant_id=p.tenant_id,person=person,valid_to__isnull=True,
                                    family__closed_on__isnull=True).select_related("family").first()
    if not link:
        return {"can_manage":can_manage(p),"linked":False}
    family=link.family
    if church_view(p):
        return projection(p,family,official_query(p),partial=False,show_declaration=True,show_address=True,manage=can_manage(p))
    source=scope_ids(p,person)
    # Resolve the matching scope of each related person; never expose a relative
    # simply because someone in the household is visible.
    visible_ids=[row.person_id for row in current_members(family).select_related("person")
                 if scope_ids(p,row.person) & source]
    bn_ids=OrganizationUnit.objects.filter(tenant_id=p.tenant_id,pk__in=source,kind="bn").values_list("pk",flat=True)
    return projection(p,family,official_query(p).filter(pk__in=visible_ids),partial=True,
                      show_declaration=bool(bn_ids),show_address=False)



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


def parse_roster(value):
    roster={}
    for line in value.splitlines():
        if not line.strip():
            continue
        parts=[v.strip() for v in line.split("|")]
        if len(parts)!=2 or parts[1] not in RELATIONS or not parts[0] or parts[0] in roster:
            raise ValidationError("Mỗi dòng cần mã Tín Hữu duy nhất và mã quan hệ hợp lệ.")
        roster[parts[0]]=parts[1]
    if len(roster)>1000:
        raise ValidationError("Hãy cập nhật không quá 1.000 thành viên mỗi lần.")
    return roster


def prepare(p,family_id,data):
    family=target(p,family_id)
    d=clean_fields(FamilyForm(data),data)
    roster=parse_roster(d.pop("roster"))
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


LIST_RIGHTS=(("family.view","family"),("person.view","family"),("person.view","identity"),("person.view","state"))


def scope_has(p,scope,rights):
    return all(permission_tuple_exists(p,scope,a,f) for a,f in rights)


def scope_choices(p):
    church=Scope("church",p.tenant_id)
    choices=[]
    if scope_has(p,church,LIST_RIGHTS):
        choices.append(("church","Hội Thánh",None,church))
        if scope_has(p,church,[("org.view","")]):
            choices.append(("outside","Ngoài Chi Phái",None,church))
    for unit in OrganizationUnit.objects.filter(tenant_id=p.tenant_id,active=True,
                                                kind__in=("cp","bn","hn","dn")).order_by("kind","name","pk"):
        scoped=Scope("unit",unit.pk)
        required=[*LIST_RIGHTS,("org.view","")]
        authority=church if scope_has(p,church,required) else scoped if scope_has(p,scoped,required) else None
        if authority:
            choices.append((str(unit.pk),unit.name,unit,authority))
    return choices


def list_context(p,params):
    choices=scope_choices(p)
    if not choices:
        raise PermissionDenied()
    selected=params.get("scope") or choices[0][0]
    match=next((choice for choice in choices if choice[0]==selected),None)
    if not match:
        raise PermissionDenied()
    _,label,unit,authority=match
    base=bool(unit and unit.kind in ("hn","dn"))
    state=params.get("state") or ("base" if base else "active")
    states=[("base","Đang sinh hoạt tại cơ sở")] if base else [
        ("active","Đang sinh hoạt"),("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"),("all","Mọi trạng thái")]
    if state not in dict(states):
        raise ValidationError("Bộ lọc trạng thái không hợp lệ.")
    people=official_query(p)
    if base:
        people=people.filter(pk__in=BaseAttendance.objects.filter(tenant_id=p.tenant_id,unit=unit,
            valid_to__isnull=True).values("person_id")).exclude(pk__in=MemberState.objects.filter(
            tenant_id=p.tenant_id,state="deceased",valid_to__isnull=True).values("person_id"))
    else:
        if state!="all":
            people=people.filter(pk__in=MemberState.objects.filter(tenant_id=p.tenant_id,state=state,
                valid_to__isnull=True).values("person_id"))
        cp=CpMembership.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True)
        if selected=="outside":
            people=people.exclude(pk__in=cp.values("person_id"))
        elif unit and unit.kind=="cp":
            people=people.filter(pk__in=cp.filter(branch=unit).values("person_id"))
        elif unit and unit.kind=="bn":
            people=people.filter(pk__in=BnMembership.objects.filter(tenant_id=p.tenant_id,
                department=unit,valid_to__isnull=True).values("person_id"))
    search=scope_has(p,authority,[("person.search","identity")])
    q=params.get("q","").strip()[:200]
    if q and not search:
        raise PermissionDenied()
    links=FamilyMember.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,
        family__closed_on__isnull=True,person_id__in=people.values("pk"))
    if q:
        links=links.filter(Q(family__name__icontains=q)|Q(family__code__icontains=q)|
                           Q(person__normalized_name__contains=normalize_identity(q))|Q(person__member_code__icontains=q))
    families=Family.objects.filter(tenant_id=p.tenant_id,closed_on__isnull=True,pk__in=links.values("family_id"))
    sensitive=(selected=="church" or bool(unit and unit.kind=="bn"))
    stats_allowed=sensitive and scope_has(p,authority,[("family.stats","family"),("report.view","")])
    return {"choices":choices,"selected":selected,"label":label,"unit":unit,"authority":authority,
            "state":state,"states":states,"people":people,"families":families,"q":q,"search":search,
            "sensitive":sensitive,"stats_allowed":stats_allowed}


def family_stats(families):
    # Aggregate on Family rows, not member joins: one code counted once.
    values=families.aggregate(total=Count("pk"),yes=Count("pk",filter=Q(declaration="yes")),
        no=Count("pk",filter=Q(declaration="no")),unknown=Count("pk",filter=Q(declaration="unknown")),
        missing=Count("pk",filter=Q(declaration="yes",unbelieving_count__isnull=True)),
        declared=Sum("unbelieving_count",filter=Q(declaration="yes")))
    values["declared"]=values["declared"] or 0
    values["rate"]=round(100*values["yes"]/values["total"],1) if values["total"] else None
    return values


def family_list(raw,page,params=None):
    with authorized(raw,[]) as (p,_):
        ctx=list_context(p,params or {})
        rows=ctx["families"].order_by("name","pk").values("pk","code","name")
        result=Paginator(rows,50).get_page(page)
        result.object_list=list(result.object_list)
        query=urlencode({"scope":ctx["selected"],"state":ctx["state"],"q":ctx["q"]})
        return {"page":result,"can_manage":can_manage(p),"choices":[(k,n) for k,n,_,_ in ctx["choices"]],
                "scope":ctx["selected"],"scope_label":ctx["label"],"state":ctx["state"],
                "states":ctx["states"],"q":ctx["q"],"search":ctx["search"],"query":query,
                "stats":family_stats(ctx["families"]) if ctx["stats_allowed"] else None,
                "as_of":timezone.localdate()}


def detail(raw,family_id,page,params=None):
    with authorized(raw,[]) as (p,_):
        if params and params.get("scope"):
            ctx=list_context(p,params)
            family=ctx["families"].filter(pk=family_id).first()
            if not family:
                raise PermissionDenied()
            if ctx["selected"]!="church" or not church_view(p):
                return projection(p,family,ctx["people"],partial=True,
                    show_declaration=ctx["sensitive"],show_address=False)
        if not church_view(p):
            raise PermissionDenied()
        family=Family.objects.filter(tenant_id=p.tenant_id,pk=family_id).first()
        if not family:
            raise PermissionDenied()
        first=current_members(family).select_related("person").first()
        data=reverse_lookup(p,first.person) if first else {"linked":True,"id":family.pk,"code":family.code,"name":family.name,
            "address":family.address,"show_address":True,"show_declaration":True,
            "declaration":DECLARATIONS[family.declaration],"count":family.unbelieving_count,
            "members":[],"waiting":False,"can_manage":False,"closed":True}
        if allowed(p,"audit.view","history"):
            events=FamilyVersion.objects.filter(tenant_id=p.tenant_id,family=family).order_by("-pk")
            result=Paginator(events,50).get_page(page)
            result.object_list=history_projection(p,list(result.object_list.values("action","effective_on","recorded_at","actor_id","before","after")))
            data["history"]=result
        return data


def pick_members(raw,family_id,query):
    with authorized(raw,[]) as (p,_):
        family=target(p,family_id)
        q=(query or "").strip()[:200]
        if len(q)<2:
            return []
        people=official_query(p).filter(Q(normalized_name__contains=normalize_identity(q))|Q(member_code__icontains=q))
        linked=FamilyMember.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True)
        if family:
            linked=linked.exclude(family=family)
        people=people.exclude(pk__in=linked.values("person_id")).order_by("normalized_name","pk")
        return list(people.values("member_code","full_name")[:50])


class TransferForm(forms.Form):
    member_code=forms.ChoiceField(label="Tín Hữu cần chuyển")
    destination_code=forms.CharField(label="Mã gia đình đích",max_length=40)
    relationship=forms.ChoiceField(label="Quan hệ với đại diện gia đình đích",
        choices=[(k,v) for k,v in RELATIONS.items() if k!="representative"])
    def __init__(self,*args,members=(),**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["member_code"].choices=members


def transfer_choices(family):
    return [(row.person.member_code,row.person.full_name+" — "+row.person.member_code) for row in
            current_members(family).select_related("person").order_by("person__normalized_name","pk")]


def transfer_meta(raw,family_id):
    with authorized(raw,[]) as (p,_):
        source=target(p,family_id)
        return {"family_id":source.pk,"source_name":source.name,"members":transfer_choices(source)}


def prepare_transfer(p,family_id,data):
    source=target(p,family_id)
    d=clean_fields(TransferForm(data,members=transfer_choices(source)),data)
    destination=Family.objects.filter(tenant_id=p.tenant_id,code=d["destination_code"],
        closed_on__isnull=True).exclude(pk=source.pk).first()
    if not destination:
        raise ValidationError("Gia đình đích không hợp lệ.")
    person=official_query(p).filter(member_code=d["member_code"]).first()
    if not person:
        raise ValidationError("Tín Hữu không còn tư cách chính thức.")
    link=current_members(source).filter(person=person).first()
    if not link:
        raise ValidationError("Liên kết gia đình đã thay đổi.")
    dest_rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=destination,
        valid_to__isnull=True,member__valid_to__isnull=True).first()
    if not dest_rep or not official_query(p).filter(pk=dest_rep.member.person_id).exclude(
        pk__in=MemberState.objects.filter(tenant_id=p.tenant_id,state="deceased",valid_to__isnull=True).values("person_id")).exists():
        raise ValidationError("Gia đình đích cần chọn Người đại diện hợp lệ trước.")
    rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=source,member=link,valid_to__isnull=True).first()
    closing=not current_members(source).exclude(pk=link.pk).exists()
    if rep and not closing:
        raise ValidationError("Hãy chọn người đại diện thay thế và cập nhật quan hệ gia đình nguồn trước khi chuyển.")
    day=timezone.localdate()
    seq,head=next_position(person,day)
    before_source,before_destination=snapshot(source),snapshot(destination)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"family":source.pk,
           "digest":digest_data({"data":d,"source":before_source,"destination":before_destination,
            "destination_id":destination.pk,"link":link.pk,"seq":seq,"head":head,"day":day},[])}
    return source,destination,person,link,rep,closing,d,day,seq,before_source,before_destination,proof


def preview_transfer(raw,family_id,data):
    with authorized(raw,[]) as (p,_):
        source,destination,person,link,rep,closing,d,day,seq,before_source,before_destination,proof=prepare_transfer(p,family_id,data)
        return {"token":signing.dumps(proof,salt="family-transfer"),"person":person.full_name,
            "source":source.name,"destination":destination.name,"relationship":RELATIONS[d["relationship"]],
            "closing":closing}


def confirm_transfer(raw,family_id,data,token):
    with authorized(raw,[]) as (p,_):
        source,destination,person,link,rep,closing,d,day,seq,before_source,before_destination,proof=prepare_transfer(p,family_id,data)
        try:
            submitted=signing.loads(token,salt="family-transfer",max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if submitted!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        if rep:
            close_period(rep,day,seq)
        close_period(link,day,seq)
        if closing:
            source.closed_on=day
            source.save(update_fields=["closed_on"])
        FamilyMember.objects.create(tenant_id=p.tenant_id,family=destination,person=person,
            relationship=d["relationship"],valid_from=day,from_sequence=seq,actor_id=p.account_id)
        PersonVersion.objects.create(tenant_id=p.tenant_id,person=person,actor_id=p.account_id,
            action="family.transfer",effective_on=day,sequence=seq,
            before={"family_link":True},after={"family_link":True})
        write_history(p,source,before_source,"family.transfer_out",day)
        write_history(p,destination,before_destination,"family.transfer_in",day)
        return destination.pk


def split_meta(raw,family_id):
    with authorized(raw,[]) as (p,_):
        source=target(p,family_id)
        return {"family_id":source.pk,"source_name":source.name,"members":transfer_choices(source),
                "relations":list(RELATIONS.items()),"initial":{"declaration":"unknown"}}


def prepare_split(p,family_id,data):
    source=target(p,family_id)
    d=clean_fields(FamilyForm(data),data)
    roster=parse_roster(d.pop("roster"))
    rep_codes=[code for code,rel in roster.items() if rel=="representative"]
    if not roster or len(rep_codes)!=1:
        raise ValidationError("Gia đình mới cần đúng một Người đại diện.")
    links={row.person.member_code:row for row in current_members(source).select_related("person")}
    if not set(roster).issubset(links):
        raise ValidationError("Chỉ chọn Tín Hữu đang liên kết gia đình nguồn.")
    chosen=[links[code] for code in roster]
    if official_query(p).filter(pk__in=[row.person_id for row in chosen]).count()!=len(chosen):
        raise ValidationError("Thành viên phải còn tư cách Tín Hữu chính thức.")
    rep_person=links[rep_codes[0]].person
    if not MemberState.objects.filter(tenant_id=p.tenant_id,person=rep_person,
            valid_to__isnull=True).exclude(state="deceased").exists():
        raise ValidationError("Người đại diện mới phải đủ điều kiện.")
    old_rep=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,family=source,
        valid_to__isnull=True).select_related("member").first()
    closing=len(chosen)==len(links)
    if closing:
        raise ValidationError("Tách hộ phải giữ lại thành viên gia đình nguồn. Nếu chỉ đổi tên hoặc đại diện, hãy cập nhật gia đình hiện có.")
    if old_rep and old_rep.member.person_id in {row.person_id for row in chosen}:
        raise ValidationError("Hãy chọn Người đại diện thay thế cho gia đình nguồn trước khi tách hộ.")
    day=timezone.localdate()
    positions={row.person_id:next_position(row.person,day) for row in chosen}
    before=snapshot(source)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"family":source.pk,
           "digest":digest_data({"data":d,"roster":roster,"source":before,
                "links":sorted((row.person_id,row.pk) for row in chosen),
                "positions":positions,"day":day},[])}
    return source,d,roster,chosen,positions,before,day,proof


def preview_split(raw,family_id,data):
    with authorized(raw,[]) as (p,_):
        source,d,roster,chosen,positions,before,day,proof=prepare_split(p,family_id,data)
        return {"token":signing.dumps(proof,salt="family-split"),"source":source.name,
                "destination":d["name"],"members":[(row.person.full_name,RELATIONS[roster[row.person.member_code]]) for row in chosen],
                "declaration":DECLARATIONS[d["declaration"]],"count":d["unbelieving_count"],
                "remaining":len(before["members"])-len(chosen)}


def confirm_split(raw,family_id,data,token):
    with authorized(raw,[]) as (p,_):
        source,d,roster,chosen,positions,before,day,proof=prepare_split(p,family_id,data)
        try:
            submitted=signing.loads(token,salt="family-split",max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if submitted!=proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        destination=Family.objects.create(tenant_id=p.tenant_id,code="GD-"+uuid.uuid4().hex.upper(),**d)
        for row in sorted(chosen,key=lambda r:r.person_id):
            seq,_=positions[row.person_id]
            close_period(row,day,seq)
            relation=roster[row.person.member_code]
            member=FamilyMember.objects.create(tenant_id=p.tenant_id,family=destination,person=row.person,
                relationship=relation,valid_from=day,from_sequence=seq,actor_id=p.account_id)
            if relation=="representative":
                FamilyRepresentative.objects.create(tenant_id=p.tenant_id,family=destination,member=member,
                    valid_from=day,from_sequence=seq,actor_id=p.account_id)
            PersonVersion.objects.create(tenant_id=p.tenant_id,person=row.person,actor_id=p.account_id,
                action="family.split",effective_on=day,sequence=seq,
                before={"family_link":True},after={"family_link":True})
        write_history(p,source,before,"family.split_out",day)
        write_history(p,destination,{},"family.split_in",day)
        return destination.pk


def history_projection(p,rows):
    ids=set()
    for row in rows:
        for data in (row["before"],row["after"]):
            ids.update(m["person_id"] for m in data.get("members",[]))
    from .models import Person
    people=dict(Person.objects.filter(tenant_id=p.tenant_id,pk__in=ids).values_list("pk","member_code"))
    labels={"family.manage":"Cập nhật gia đình","family.capacity":"Thay đổi tư cách Tín Hữu",
            "family.death":"Đại diện qua đời","family.transfer_in":"Tiếp nhận thành viên",
            "family.transfer_out":"Chuyển thành viên đi",
            "family.split_out":"Tách hộ — chuyển thành viên đi","family.split_in":"Tách hộ — tạo gia đình mới"}
    def present(data):
        if not data:
            return None
        return {"name":data.get("name"),"address":data.get("address"),
                "declaration":DECLARATIONS.get(data.get("declaration"),"Chưa khai báo"),
                "count":data.get("unbelieving_count"),"closed_on":data.get("closed_on"),
                "representative":people.get(data.get("representative")) or "Chờ chọn",
                "members":[{"code":people.get(m["person_id"]) or "Mã không còn khả dụng",
                            "relationship":RELATIONS.get(m["relationship"],"Khác")} for m in data.get("members",[])]}
    for row in rows:
        row["action_label"]=labels.get(row["action"],"Thay đổi gia đình")
        row["before"]=present(row["before"])
        row["after"]=present(row["after"])
    return rows
