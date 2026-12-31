from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from tenancy import people
from tenancy.access import account_access
from accounts.security import normalize_identity
from django.db.models import Q
from .views import raw_session

def authorize(p):
    if not (people.allowed(p,"person.view","identity") and people.allowed(p,"person.search","identity")
            and people.can_edit_group(p,"spiritual")):
        raise PermissionDenied()

@never_cache
@require_http_methods(["GET"])
def member_lookup(request):
    query=request.GET.get("q","").strip()
    with account_access(raw_session(request)) as p:
        authorize(p)
        if len(query)<2 or len(query)>100:
            return JsonResponse({"people":[]})
        rows=people.official_query(p).filter(Q(normalized_name__contains=normalize_identity(query)) |
             Q(member_code__icontains=query)).order_by("normalized_name","pk")[:15]
        data=[{"id":row.pk,"name":row.full_name,"code":row.member_code} for row in rows]
    return JsonResponse({"people":data})

class BaptismForm(forms.Form):
    person=forms.IntegerField(min_value=1,widget=forms.HiddenInput)
    baptism_date=forms.DateField(label="Ngày Báp-têm",widget=forms.DateInput(attrs={"type":"date"}))
    preview=forms.CharField(required=False,widget=forms.HiddenInput)
    def clean_baptism_date(self):
        value=self.cleaned_data["baptism_date"]
        if value>timezone.localdate():
            raise ValidationError("Ngày Báp-têm không được ở tương lai.")
        return value

@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def member_baptism(request):
    raw=raw_session(request)
    with account_access(raw) as p:
        authorize(p)
    form=BaptismForm(request.POST if request.method=="POST" else None)
    selected=None
    token=None
    if request.method=="POST" and form.is_valid():
        try:
            if set(request.POST)-{"csrfmiddlewaretoken","person","baptism_date","preview"} or any(len(request.POST.getlist(k))!=1 for k in request.POST):
                raise ValidationError("Thông tin gửi không hợp lệ.")
            pid=form.cleaned_data["person"]
            with account_access(raw) as p:
                authorize(p)
                person=people.edit_target(p,pid,"spiritual")
                selected={"name":person.full_name,"code":person.member_code}
                if person.birth_date and form.cleaned_data["baptism_date"]<person.birth_date:
                    raise ValidationError("Ngày Báp-têm trước ngày sinh.")
                data=people.edit_values(person,"spiritual")
                data.update(baptism_status="",baptism_date=form.cleaned_data["baptism_date"],effective_on=timezone.localdate(),correction_reason="")
                # Use canonical server snapshot, never client-supplied spiritual fields.
                data={key:people.encode(value) if value is not None else "" for key,value in data.items()}
            if form.cleaned_data["preview"]:
                people.confirm_edit(raw,pid,"spiritual",data,form.cleaned_data["preview"])
                return redirect("home_changes")
            token=people.preview_edit(raw,pid,"spiritual",data)["token"]
        except ValidationError as exc:
            form.add_error(None,exc)
    return render(request,"people/baptism.html",{"form":form,"selected":selected,"preview":token})

from django.core import signing
from django.forms import formset_factory
from tenancy import member_catalogs as catalogs
from tenancy.families import can_manage as can_manage_family
from tenancy.models import FamilyRepresentative, MemberMovement, MemberState, Person, AuditEvent

EVENTS = dict(catalogs.DEFINITIONS["event"][3])
GENERAL = {
    "marriage": (("partner_name","Vợ / chồng (nếu chưa có hồ sơ)",None,False),("venue","Nơi tổ chức","venue",False)),
    "in": (("previous_church","Hội Thánh chuyển đến từ","church",False),("join","Hình thức tiếp nhận","join",False)),
    "pause": (("reason","Lý do ngưng sinh hoạt","pauseReason",True),),
    "transfer": (("destination","Hội Thánh chuyển đến","church",True),("reason","Lý do chuyển Hội Thánh","transferReason",False)),
    "deceased": (("place","Nơi qua đời","deathPlace",False),),
}

def may_record(p,event):
    # Drafts have no independent grant; require the existing permissions for the corresponding data.
    base=all(people.allowed(p,a,f) for a,f in (("person.view","identity"),("person.search","identity"),("person.view","state")))
    if not base:
        return False
    if event=="baby":
        return (people.allowed(p,"person.create") and can_manage_family(p) and
                people.allowed(p,"person.view","contact") and people.allowed(p,"org.view"))
    if event=="prayer":
        return all(people.allowed(p,a,f) for a,f in (("person.create",""),("person.view","spiritual"),
            ("person.edit_spiritual","spiritual"),("person.view","contact"),("person.edit_contact","contact"),
            ("family.view","family"),("person.view","family")))
    if event in ("pause","transfer","deceased","in"):
        return people.can_edit_group(p,"state") and (event!="in" or people.allowed(p,"person.view","spiritual"))
    return people.can_edit_group(p,"spiritual")

def enabled_events(p,config):
    return [(value,label) for value,label in catalogs.choices(config,"event") if may_record(p,value)]

def require_event(p,config,event):
    if event not in dict(enabled_events(p,config)):
        raise PermissionDenied()

def save_movement(p,event,day,person,payload,status="draft",existing=None):
    if existing:
        if existing.tenant_id!=p.tenant_id or existing.event!=event or existing.status!="draft" or status!="draft":
            raise PermissionDenied()
        existing.occurred_on=day; existing.person=person; existing.payload=payload
        existing.save(update_fields=["occurred_on","person","payload"])
        row=existing
    else:
        row=MemberMovement.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,event=event,
            occurred_on=day,person=person,payload=payload,status=status)
    AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="person.movement_record",
        object_kind="member_movement",object_id=str(row.pk),result="success",after={"event":event,"status":status})
    return row

def pick_field(config,key,label,required=False):
    options=catalogs.choices(config,key)
    if options or key in config:
        return forms.ChoiceField(label=label,choices=[("","—"),*options],required=required)
    return forms.CharField(label=label,max_length=250,required=required)

class EventForm(forms.Form):
    occurred_on=forms.DateField(label="Ngày ghi nhận sự việc",initial=timezone.localdate,widget=forms.DateInput(attrs={"type":"date"}))
    note=forms.CharField(label="Ghi chú",max_length=1000,required=False,widget=forms.Textarea(attrs={"rows":3}))
    def clean_occurred_on(self):
        day=self.cleaned_data["occurred_on"]
        if day>timezone.localdate():
            raise ValidationError("Ngày sự việc không được ở tương lai.")
        return day

class GeneralMovementForm(EventForm):
    person=forms.IntegerField(min_value=1,widget=forms.HiddenInput)
    def __init__(self,*args,event,config,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["note"].required=False
        for key,label,cat,required in GENERAL[event]:
            self.fields[key]=pick_field(config,cat,label,required) if cat else forms.CharField(label=label,max_length=250,required=required)
        if event=="marriage":
            self.fields["partner_id"]=forms.IntegerField(min_value=1,required=False,widget=forms.HiddenInput)

class BabyForm(EventForm):
    name=forms.CharField(label="Tên con trẻ",max_length=150)
    birth=forms.DateField(label="Ngày sinh",widget=forms.DateInput(attrs={"type":"date"}))
    gender=forms.ChoiceField(label="Giới tính",choices=[("male","Nam"),("female","Nữ")])
    head=forms.IntegerField(min_value=1,widget=forms.HiddenInput)
    relation=forms.ChoiceField(label="Quan hệ với chủ hộ")
    proof=forms.CharField(required=False,widget=forms.HiddenInput)
    different_person=forms.BooleanField(label="Đã xác minh là người khác",required=False)
    def __init__(self,*args,config,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["occurred_on"].label="Ngày dâng con"
        self.fields["relation"].choices=catalogs.choices(config,"babyRelation")
    def clean(self):
        data=super().clean()
        if data.get("birth") and data.get("occurred_on") and data["birth"]>data["occurred_on"]:
            self.add_error("birth","Ngày sinh không thể sau ngày dâng con.")
        return data

class PrayerForm(EventForm):
    def __init__(self,*args,config,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["occurred_on"].label="Ngày cầu nguyện tin Chúa"
        self.fields["occasion"]=pick_field(config,"occasion","Chương trình / địa điểm")

class PrayerPersonForm(forms.Form):
    name=forms.CharField(label="Họ và tên",max_length=150)
    gender=forms.ChoiceField(label="Giới tính",choices=[("male","Nam"),("female","Nữ")])
    birth=forms.DateField(label="Ngày sinh",required=False,widget=forms.DateInput(attrs={"type":"date"}))
    phone=forms.CharField(label="Điện thoại",max_length=50,required=False)
    email=forms.EmailField(label="Email",required=False)
    city=forms.CharField(label="Tỉnh / Thành phố",max_length=100,required=False)
    ward=forms.CharField(label="Phường / Xã",max_length=100,required=False)
    locality=forms.CharField(label="Tổ dân phố / Thôn",max_length=100,required=False)
    address=forms.CharField(label="Địa chỉ cụ thể",max_length=250,required=False)
    relative_id=forms.IntegerField(min_value=1,required=False,widget=forms.HiddenInput)
    relative_name=forms.CharField(label="Tên người thân ngoài Hội Thánh",max_length=150,required=False)
    relative_phone=forms.CharField(label="Điện thoại người thân",max_length=50,required=False)
    def __init__(self,*args,config,**kwargs):
        super().__init__(*args,**kwargs)
        for key,label in (("occupation","Nghề nghiệp"),("marital","Tình trạng hôn nhân"),("family","Hoàn cảnh gia đình"),("relation","Quan hệ người thân")):
            self.fields[key]=pick_field(config,key,label)
        self.fields["special"]=forms.MultipleChoiceField(label="Hoàn cảnh đặc biệt",choices=catalogs.choices(config,"special"),required=False,widget=forms.CheckboxSelectMultiple)
    def clean(self):
        d=super().clean()
        if d.get("relative_id") and d.get("relative_name"):
            raise ValidationError("Chọn người thân trong hoặc ngoài Hội Thánh, không chọn cả hai.")
        if (d.get("relative_id") or d.get("relative_name")) and not d.get("relation"):
            self.add_error("relation","Cần chọn quan hệ người thân.")
        return d

def baby_heads(p):
    return FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,
        family__closed_on__isnull=True,member__valid_to__isnull=True,
        member__person_id__in=people.current_official_query(p,"active").values("pk")).select_related("member__person","family")

@never_cache
@require_http_methods(["GET"])
def movement_lookup(request,event):
    query=request.GET.get("q","").strip()
    with account_access(raw_session(request)) as p:
        require_event(p,catalogs.load(p),event)
        if not 2<=len(query)<=100:
            return JsonResponse({"people":[]})
        match=Q(normalized_name__contains=normalize_identity(query))|Q(member_code__icontains=query)
        if event=="baby":
            rows=baby_heads(p).filter(member__person_id__in=Person.objects.filter(tenant_id=p.tenant_id).filter(match).values("pk"))[:15]
            out=[]
            for r in rows:
                person=r.member.person
                branch=people.current_cp_id(person)
                from tenancy.models import OrganizationUnit
                branch_name=OrganizationUnit.objects.filter(tenant_id=p.tenant_id,pk=branch).values_list("name",flat=True).first() if branch else "Ngoài Chi Phái"
                out.append({"id":person.pk,"name":person.full_name,"code":person.member_code,"address":person.address,"branch":branch_name,"family":r.family.name})
        else:
            out=[{"id":r.pk,"name":r.full_name,"code":r.member_code} for r in people.official_query(p).filter(match).order_by("normalized_name","pk")[:15]]
    return JsonResponse({"people":out})

def serialize(data):
    return {k:people.encode(v) for k,v in data.items()}

@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def movement_form(request,event,record_id=None):
    if event=="baptism":
        return redirect("member_baptism")
    if event not in EVENTS:
        raise PermissionDenied()
    raw=raw_session(request); post=request.POST if request.method=="POST" else None
    context={"event":event,"title":EVENTS[event]}
    with account_access(raw) as p:
        config=catalogs.load(p)
        require_event(p,config,event)
        existing=None
        initial={}
        if record_id:
            existing=MemberMovement.objects.filter(tenant_id=p.tenant_id,pk=record_id,event=event,status="draft").select_related("person").first()
            if not existing or event=="baby": raise PermissionDenied()
            initial={**existing.payload,"occurred_on":existing.occurred_on,"person":existing.person_id}
            if existing.person:
                context["selected"]={"name":existing.person.full_name,"code":existing.person.member_code}
        if event=="baby":
            form=BabyForm(post,config=config)
        elif event=="prayer":
            form=PrayerForm(post,config=config,initial=initial)
            roster=formset_factory(PrayerPersonForm,extra=1,min_num=1,validate_min=True,max_num=30,validate_max=True,absolute_max=30)(post,prefix="people",initial=initial.get("participants",[]),form_kwargs={"config":config})
            context["roster"]=roster
        else:
            form=GeneralMovementForm(post,event=event,config=config,initial=initial)
        if request.method=="POST" and form.is_valid() and (event!="prayer" or roster.is_valid()):
            try:
                d=form.cleaned_data
                if event=="prayer":
                    participants=[]
                    for entry in roster.cleaned_data:
                        if not entry:
                            continue
                        if entry.get("birth") and entry["birth"]>d["occurred_on"]:
                            raise ValidationError("Ngày sinh không thể sau ngày tin Chúa.")
                        if entry.get("relative_id") and not people.official_query(p).filter(pk=entry["relative_id"]).exists():
                            raise PermissionDenied()
                        participants.append(serialize(entry))
                    save_movement(p,event,d["occurred_on"],None,{"participants":participants,"occasion":d["occasion"],"note":d["note"]},existing=existing)
                    return redirect("home_changes")
                if event=="baby":
                    rep=baby_heads(p).filter(member__person_id=d["head"]).first()
                    if not rep:
                        raise ValidationError("Chủ hộ không còn hợp lệ.")
                    head=rep.member.person
                    context["selected"]={"name":head.full_name,"code":head.member_code}
                    intake={"full_name":d["name"],"gender":d["gender"],"birth_date":d["birth"].isoformat(),"address":"","state":"active",
                        "effective_on":timezone.localdate().isoformat(),"family_mode":"existing","family_id":str(rep.family_id),"relationship":d["relation"],"branch":""}
                    cleaned=people.clean_intake(p,intake,relationship_catalog="babyRelation")
                    candidates=people.duplicates(p.tenant_id,cleaned)
                    digest=people.digest_data({"intake":cleaned,"date":d["occurred_on"],"note":d["note"]},candidates)
                    proof={"tenant":p.tenant_id,"actor":p.account_id,"digest":digest}
                    if d["proof"]:
                        try:
                            old=signing.loads(d["proof"],salt="member-baby",max_age=1800)
                        except signing.BadSignature as exc:
                            raise ValidationError("Xem trước đã hết hạn.") from exc
                        if old!=proof or candidates and not d["different_person"]:
                            raise ValidationError("Thông tin thay đổi hoặc chưa xác minh trùng. Cần xem trước lại.")
                        pid=people.persist_intake(p,cleaned,bool(candidates))
                        child=Person.objects.get(tenant_id=p.tenant_id,pk=pid)
                        save_movement(p,event,d["occurred_on"],child,{"note":d["note"],"relation":d["relation"]},"recorded")
                        return redirect("home_changes")
                    context.update(proof=signing.dumps(proof,salt="member-baby"),suspected=bool(candidates),
                        inherited_address=cleaned["address"],inherited_branch=cleaned["branch_name"])
                else:
                    person=people.official_query(p).filter(pk=d["person"]).first()
                    if not person:
                        raise PermissionDenied()
                    context["selected"]={"name":person.full_name,"code":person.member_code}
                    partner=d.get("partner_id")
                    if partner and (partner==person.pk or not people.official_query(p).filter(pk=partner).exists()):
                        raise ValidationError("Người phối ngẫu không hợp lệ.")
                    if person.birth_date and d["occurred_on"]<person.birth_date:
                        raise ValidationError("Ngày sự việc trước ngày sinh.")
                    save_movement(p,event,d["occurred_on"],person,serialize({k:v for k,v in d.items() if k not in ("person","occurred_on")}),existing=existing)
                    return redirect("home_changes")
            except ValidationError as exc:
                form.add_error(None,exc)
    context["form"]=form
    return render(request,"people/movement_form.html",context)

@never_cache
@require_http_methods(["GET"])
def movement_detail(request,record_id):
    with account_access(raw_session(request)) as p:
        row=MemberMovement.objects.filter(tenant_id=p.tenant_id,pk=record_id).select_related("person").first()
        if not row or not may_record(p,row.event) or not people.allowed(p,"audit.view","history"):
            raise PermissionDenied()
        config=catalogs.load(p)
        labels={"note":"Ghi chú","relation":"Quan hệ với chủ hộ","name":"Họ và tên","gender":"Giới tính","birth":"Ngày sinh","phone":"Điện thoại",
            "email":"Email","city":"Tỉnh / Thành phố","ward":"Phường / Xã","locality":"Tổ dân phố / Thôn","address":"Địa chỉ cụ thể",
            "relative_name":"Người thân ngoài Hội Thánh","relative_phone":"Điện thoại người thân","relative_id":"Người thân trong Hội Thánh",
            "occupation":"Nghề nghiệp","marital":"Hôn nhân","family":"Hoàn cảnh gia đình","special":"Hoàn cảnh đặc biệt","occasion":"Chương trình / địa điểm",
            "partner_id":"Vợ / chồng","partner_name":"Tên vợ / chồng","venue":"Nơi tổ chức","previous_church":"Hội Thánh chuyển đến từ",
            "join":"Hình thức tiếp nhận","reason":"Lý do","destination":"Hội Thánh chuyển đến","place":"Nơi qua đời"}
        mapping={"previous_church":"church","destination":"church","reason":"pauseReason" if row.event=="pause" else "transferReason","place":"deathPlace",
                 "relation":"babyRelation" if row.event=="baby" else "relation"}
        def project(payload):
            out=[]
            for key,value in payload.items():
                if key not in labels or value in (None,"",[]):continue
                if key in ("relative_id","partner_id"):
                    value=people.official_query(p).filter(pk=value).values_list("full_name",flat=True).first() or "Hồ sơ không còn khả dụng"
                elif key=="gender":
                    value={"male":"Nam","female":"Nữ"}.get(value,value)
                else:
                    cat=mapping.get(key,key)
                    if cat in catalogs.DEFINITIONS:
                        if isinstance(value,list):value=", ".join(dict(catalogs.choices(config,cat,retain=v)).get(v,v) for v in value)
                        else:value=dict(catalogs.choices(config,cat,retain=value)).get(value,value)
                out.append((labels[key],value))
            return out
        context={"record":row,"title":dict(catalogs.choices(config,"event",retain=row.event)).get(row.event,EVENTS[row.event]),
                 "fields":project(row.payload),"participants":[project(x) for x in row.payload.get("participants",[])],
                 "can_edit":row.status=="draft" and row.event in dict(enabled_events(p,config))}
    return render(request,"people/movement_detail.html",context)
