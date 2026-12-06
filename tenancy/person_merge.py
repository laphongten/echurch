"""FR-TH-12: explicit duplicate consolidation, without rewriting old history."""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied,ValidationError
from django.db.models import Q
from django.utils import timezone
from accounts.security import normalize_identity
from .models import (Person,PersonMerge,PersonCapacity,PersonVersion,MemberState,NewBelieverPeriod,
    CpMembership,BnMembership,SubgroupMembership,BaseAttendance,FamilyMember,FamilyRepresentative,
    PrivateFile,AuditEvent,MinistryAssignment,DeaconMembership,BtsAssignment,DeaconWarning)
from .organization import authorized,clean_fields
from .people import (allowed,official_query,duplicates,digest_data,encode,phone_key,next_position,close_period,
    EDIT_FIELDS,EDIT_ACTIONS,LABELS,PersonForm,age_at,select_department,select_subgroup)
from .families import snapshot,write_history,can_manage
from .base_attendance import finish_interval
from .external_people import external_rows,external_scope,ExternalForm

FIELDS=tuple(k for group in ("identity","contact","spiritual") for k in EDIT_FIELDS[group] if k!="new_believer")
RIGHTS=[("person.merge",""),("person.search","identity"),("org.view",""),("audit.view","history"),
        *(("person.view",g) for g in ("identity","contact","spiritual","state","state_reason"))]
RELATIONS=[
    ("Chi Phái",CpMembership,(),("branch_id",)),
    ("Ban Ngành",BnMembership,("kind",),("department_id",)),
    ("Ban con",SubgroupMembership,("department_id",),("subgroup_id",)),
    ("Cơ sở",BaseAttendance,("unit_id",),()),
]
SIGNALS={"name_birth":"Trùng họ tên và ngày sinh","phone":"Trùng điện thoại",
         "name_address":"Trùng họ tên và địa chỉ","name":"Trùng họ tên"}


def can_merge(p):
    return all(allowed(p,a,f) for a,f in RIGHTS)


def require(p,action,field=""):
    if not allowed(p,action,field):
        raise PermissionDenied()


def target(p,person_id):
    if not can_merge(p):
        raise PermissionDenied()
    person=official_query(p).filter(pk=person_id).first()
    if not person and external_scope(p,None) is not None:
        person=external_rows(p).filter(pk=person_id).first()
    if not person:
        raise PermissionDenied()
    return person


def candidates(raw,person_id,query=""):
    with authorized(raw,[]) as (p,_):
        main=target(p,person_id)
        signals=dict(duplicates(p.tenant_id,{k:getattr(main,k) for k in ("full_name","birth_date","address","phone")}))
        q=query.strip()[:200]
        rows=official_query(p)
        if external_scope(p,None) is not None:
            rows=Person.objects.filter(tenant_id=p.tenant_id,pk__in=PersonCapacity.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True).values("person_id"))
        rows=rows.exclude(pk=main.pk)
        if q:
            rows=rows.filter(Q(normalized_name__contains=normalize_identity(q))|Q(member_code__icontains=q))
        else:
            rows=rows.filter(pk__in=signals)
        return {"main":main,"main_external":single(PersonCapacity,main).kind=="external","q":q,"candidates":[{"id":r.pk,"name":r.full_name,"code":r.member_code or "Hồ sơ bổ sung",
                 "signals":[SIGNALS[s] for s in signals.get(r.pk,[])]} for r in rows.order_by("normalized_name","pk")[:50]]}


def pair(p,main_id,duplicate_id):
    main,dup=target(p,main_id),target(p,duplicate_id)
    if main.pk==dup.pk:
        raise ValidationError("Cần chọn hai hồ sơ khác nhau.")
    if single(PersonCapacity,main).kind=="external" and single(PersonCapacity,dup).kind=="official":
        raise ValidationError("Giữ hồ sơ Tín Hữu chính thức làm hồ sơ chính; không đổi tư cách khi hợp nhất.")
    if main.member_code is None and dup.member_code is not None:
        raise ValidationError("Giữ hồ sơ đã có mã Tín Hữu làm hồ sơ chính để bảo toàn mã ổn định.")
    # Do not create alias chains; keep the established canonical when it already has aliases.
    if PersonMerge.objects.filter(canonical=dup).exists():
        raise ValidationError("Hồ sơ trùng đã là hồ sơ chính của mã cũ. Hãy giữ hồ sơ đó làm hồ sơ chính.")
    return main,dup


def current(model,person):
    return model.objects.filter(tenant_id=person.tenant_id,person=person,valid_to__isnull=True)


def single(model,person):
    return current(model,person).first()


def photo(person):
    return PrivateFile.objects.filter(tenant_id=person.tenant_id,person=person,kind="person_photo",retired_at__isnull=True).first()


def differences(main,dup):
    return [(k,getattr(main,k),getattr(dup,k)) for k in merge_fields(main,dup) if getattr(main,k)!=getattr(dup,k)]


def merge_fields(main,dup):
    return (*FIELDS,"external_church","note") if single(PersonCapacity,dup).kind=="external" or single(PersonCapacity,main).kind=="external" else FIELDS


class MergeForm(forms.Form):
    reason=forms.CharField(label="Căn cứ xác minh cùng một người",max_length=500,widget=forms.Textarea)
    confirmed=forms.BooleanField(label="Tôi xác nhận đây là cùng một người và đã kiểm tra dữ liệu, quan hệ.")
    def __init__(self,*args,main,dup,**kwargs):
        super().__init__(*args,**kwargs)
        for key,a,b in differences(main,dup):
            self.fields["choose_"+key]=forms.ChoiceField(label=LABELS.get(key,"Hội Thánh trực thuộc" if key=="external_church" else "Ghi chú hồ sơ bổ sung"),choices=[
                ("main","Hồ sơ chính: "+str(encode(a) if a not in (None,"") else "Chưa khai báo")),
                ("duplicate","Hồ sơ trùng: "+str(encode(b) if b not in (None,"") else "Chưa khai báo"))],widget=forms.RadioSelect)
        if bool(single(NewBelieverPeriod,main))!=bool(single(NewBelieverPeriod,dup)):
            self.fields["choose_believer"]=forms.ChoiceField(label="Phân loại mới tin Chúa",choices=[
                ("main","Giữ phân loại hồ sơ chính"),("duplicate","Giữ phân loại hồ sơ trùng")],widget=forms.RadioSelect)
        if photo(main) or photo(dup):
            self.fields["choose_photo"]=forms.ChoiceField(label="Ảnh hiện hành sau hợp nhất",choices=[
                ("main","Giữ ảnh hồ sơ chính"),("duplicate","Giữ ảnh hồ sơ trùng")],widget=forms.RadioSelect)


def row_data(row,fields):
    return {k:getattr(row,k) for k in fields}


def row_signature(row,fields):
    return {"id":row.pk,"from":row.valid_from,"seq":row.from_sequence,**row_data(row,fields)}


def plan_relations(p,main,dup,chosen,day):
    moves=[]
    summary=[]
    signature=[]
    blocks=[]
    combined={}
    for label,model,keys,fields in RELATIONS:
        key=lambda r:tuple(getattr(r,k) for k in keys)
        left={key(r):r for r in current(model,main)}
        right={key(r):r for r in current(model,dup)}
        signature.append((label,[row_signature(r,(*keys,*fields)) for r in sorted(left.values(),key=lambda row:row.pk)],
                          [row_signature(r,(*keys,*fields)) for r in sorted(right.values(),key=lambda row:row.pk)]))
        combined[model]={**right,**left}
        for k,r in sorted(right.items()):
            prior=left.get(k)
            if prior and row_data(prior,fields)!=row_data(r,fields):
                blocks.append(label+": hai quan hệ hiện hành xung đột; xử lý tại nghiệp vụ nguồn trước.")
                continue
            if prior:
                summary.append(label+": giữ một quan hệ chung, bảo toàn lịch sử hồ sơ trùng.")
            else:
                # A source-only relationship can be moved, never inferred from names.
                if model==CpMembership:
                    require(p,"cp.allocate")
                    if not r.branch.active:
                        blocks.append("Chi Phái nguồn đã ngừng.")
                elif model==BnMembership:
                    require(p,"age.review" if r.kind=="primary" else "bn.supplement")
                    if not r.department.active:
                        blocks.append("Ban Ngành nguồn đã ngừng.")
                    if r.kind=="primary" and select_department(p.tenant_id,age_at(chosen["birth_date"],day))!=r.department_id:
                        blocks.append("Ban chính nguồn không khớp cấu hình tuổi hiện hành; xử lý trước.")
                elif model==SubgroupMembership:
                    require(p,"bn.assign_group")
                    if not r.subgroup.active or not r.department.active:
                        blocks.append("Ban con nguồn đã ngừng.")
                    if r.subgroup.mode=="age" and select_subgroup(p.tenant_id,r.department_id,age_at(chosen["birth_date"],day))!=r.subgroup_id:
                        blocks.append("Ban con nguồn không khớp cấu hình tuổi hiện hành; xử lý trước.")
                else:
                    require(p,"base.attendance")
                    if not r.unit.active:
                        blocks.append("Cơ sở nguồn đã ngừng.")
                summary.append(label+": chuyển quan hệ hiện hành từ hồ sơ trùng.")
            moves.append((model,r,not prior,(*keys,*fields)))
    bn=combined[BnMembership]
    primary=bn.get(("primary",))
    supplement=bn.get(("supplement",))
    if supplement and (chosen["gender"]!="female" or (primary and primary.department_id==supplement.department_id)):
        blocks.append("Quan hệ Phụ Nữ bổ sung không hợp lệ sau hợp nhất.")
    if any((r.department_id not in {v.department_id for v in bn.values()}) for r in combined[SubgroupMembership].values()):
        blocks.append("Ban con không có Ban chính tương ứng.")
    if primary and chosen["birth_date"]!=main.birth_date and select_department(p.tenant_id,age_at(chosen["birth_date"],day))!=primary.department_id:
        blocks.append("Ngày sinh đã chọn không phù hợp Ban chính hiện hành; cập nhật tại hồ sơ trước.")
    return moves,summary,signature,blocks


def plan_ministry(p,main,dup,day,seq,dseq):
    """Preserve historical assignments; rebind only current intervals at merge."""
    from .ministry import snapshot as ministry_snapshot, FIELDS as role_fields
    source = list(MinistryAssignment.objects.filter(tenant_id=p.tenant_id,person=dup).order_by("pk"))
    target = list(MinistryAssignment.objects.filter(tenant_id=p.tenant_id,person=main).order_by("pk"))
    active = [row for row in source if row.valid_to is None]
    signature = [[ministry_snapshot(row) for row in rows] for rows in (target,source)]
    if not active:
        return [],signature,[],seq,dseq
    require(p,"leadership.assign")
    require(p,"leadership.end")
    # One common position closes source and starts canonical without a gap,
    # including when both people have multiple same-day historical events.
    position = max(seq,dseq)
    for row in target+source:
        for date,sequence in ((row.valid_from,row.from_sequence),(row.valid_to,row.to_sequence)):
            if date is None:
                continue
            if date>day:
                raise ValidationError("Ngày hợp nhất trước lịch sử Mục vụ.")
            if date==day:
                position=max(position,sequence+1)
    def key(row):
        return tuple(getattr(row,k) for k in role_fields)
    existing={key(row) for row in target if row.valid_to is None}
    moves=[]
    for row in active:
        add=key(row) not in existing
        existing.add(key(row))
        moves.append((row,add))
    summary=["Mục vụ: chuyển phân công hiện hành sang hồ sơ chính; giữ lịch sử nguồn, gộp phân công hoàn toàn trùng nhau; không thay đổi quyền."]
    return moves,signature,summary,position,position


def plan_church_leadership(p,main,dup,day,seq,dseq,official,left_state):
    """Rebind current BCS/BTS intervals only; never choose conflicting offices."""
    from .church_leadership import snapshot as leadership_snapshot, FIXED, role_label
    members=list(DeaconMembership.objects.filter(tenant_id=p.tenant_id,
        person_id__in=[main.pk,dup.pk]).order_by("pk"))
    offices=list(BtsAssignment.objects.filter(tenant_id=p.tenant_id,
        deacon__person_id__in=[main.pk,dup.pk]).order_by("pk"))
    pending=list(DeaconWarning.objects.filter(tenant_id=p.tenant_id,
        deacon__person=dup,resolved_at__isnull=True).order_by("pk").values_list("pk",flat=True))
    signature={"members":[leadership_snapshot(row) for row in members],
        "offices":[leadership_snapshot(row) for row in offices],"pending":pending}
    source=next((row for row in members if row.person_id==dup.pk and row.valid_to is None),None)
    target=next((row for row in members if row.person_id==main.pk and row.valid_to is None),None)
    if pending:
        require(p,"leadership.review")
        raise ValidationError("Hồ sơ trùng còn cảnh báo BCS/BTS chưa xử lý; rà soát tại nghiệp vụ nguồn trước.")
    source_offices=[row for row in offices if row.deacon.person_id==dup.pk and row.valid_to is None]
    target_offices=[row for row in offices if row.deacon.person_id==main.pk and row.valid_to is None]
    if any(row.deacon_id!=(source.pk if source else None) for row in source_offices) or any(
        row.deacon_id!=(target.pk if target else None) for row in target_offices):
        raise ValidationError("Quan hệ BCS/BTS hiện hành không nhất quán; xử lý trước.")
    if not source:
        return None,signature,[],seq,dseq
    require(p,"leadership.assign")
    require(p,"leadership.end")
    source_capacity=single(PersonCapacity,dup)
    source_state=single(MemberState,dup)
    if not source_capacity or source_capacity.kind!="official" or not source_state or source_state.state!="active":
        raise ValidationError("Chức vụ BCS/BTS của hồ sơ trùng cần rà soát điều kiện nguồn trước khi hợp nhất.")
    if not official or not left_state or left_state.state!="active":
        raise ValidationError("Không chuyển chức vụ BCS/BTS vào hồ sơ chưa đủ điều kiện Đang sinh hoạt.")
    if target and target.term_id!=source.term_id:
        raise ValidationError("Nhiệm kỳ Chấp sự xung đột; xác nhận tại nghiệp vụ BCS trước.")
    position=max(seq,dseq)
    for row in members+offices:
        for date,n in ((row.valid_from,row.from_sequence),(row.valid_to,row.to_sequence)):
            if date is None:
                continue
            if date>day:
                raise ValidationError("Ngày hợp nhất trước lịch sử BCS/BTS.")
            if date==day:
                position=max(position,n+1)
    existing={(row.kind,row.title) for row in target_offices}
    moves=[]
    for row in source_offices:
        key=(row.kind,row.title)
        if row.kind in FIXED and any(kind in FIXED and kind!=row.kind for kind,_ in existing):
            raise ValidationError("Xung đột cặp Thư ký/Thủ quỹ; xác nhận xử lý trước hợp nhất.")
        add=key not in existing
        existing.add(key)
        moves.append((row,add))
    summary=["BCS: "+("giữ giai đoạn Chấp sự chính cùng nhiệm kỳ, kết thúc giai đoạn trùng." if target else
        "chuyển giai đoạn Chấp sự hiện hành sang hồ sơ chính; giữ lịch sử nguồn.")]
    summary.extend("BTS — "+role_label(row)+": "+("chuyển sang Chấp sự chính." if add else
        "giữ chức danh chung, kết thúc giai đoạn trùng.") for row,add in moves)
    return (source,target,moves),signature,summary,position,position


def plan_unit_offices(p,main,dup,day,seq,dseq,official,left_state):
    """Keep historical intervals and warnings on their original source."""
    from .models import UnitOfficeAssignment,UnitOfficeWarning
    from .unit_offices import snapshot as office_snapshot,FIXED,BASE_KINDS,base_eligibility,role_label
    rows=list(UnitOfficeAssignment.objects.filter(tenant_id=p.tenant_id,
        person_id__in=[main.pk,dup.pk]).select_related("unit","role").order_by("pk"))
    pending=list(UnitOfficeWarning.objects.filter(tenant_id=p.tenant_id,
        assignment__person=dup,resolved_at__isnull=True).order_by("pk").values_list("pk",flat=True))
    signature={"rows":[office_snapshot(row) for row in rows],"pending":pending}
    if pending:
        require(p,"leadership.review")
        raise ValidationError("Hồ sơ trùng còn cảnh báo điều hành đơn vị chưa xử lý; rà soát tại nghiệp vụ nguồn trước.")
    source=[row for row in rows if row.person_id==dup.pk and row.valid_to is None]
    target=[row for row in rows if row.person_id==main.pk and row.valid_to is None]
    if not source:
        return [],signature,[],seq,dseq
    require(p,"leadership.assign")
    require(p,"leadership.end")
    capacity=single(PersonCapacity,dup)
    state=single(MemberState,dup)
    active_official=bool(official and left_state and left_state.state=="active" and capacity and capacity.kind=="official" and state and state.state=="active")
    # Ministry and BCS plans are validated earlier and applied before unit offices.
    # Preserve the source criteria; a transferred ministry relation can qualify
    # the canonical profile without changing its capacity or state.
    base_source=base_eligibility(p.tenant_id,dup,day) if any(row.unit.kind in BASE_KINDS for row in source) else None
    base_target=base_eligibility(p.tenant_id,main,day) if base_source else None
    base_projected=bool(base_target or (base_source and base_source["ministry"] and
        ((official and left_state and left_state.state in ("active","inactive")) or
         (not official and left_state is None))))
    signature["base_source"]=base_source
    signature["base_target"]=base_target
    branches=set(CpMembership.objects.filter(tenant_id=p.tenant_id,person_id__in=[main.pk,dup.pk],
        valid_to__isnull=True).values_list("branch_id",flat=True))
    existing={(row.unit_id,row.role_id) for row in target}
    fixed={(row.unit_id,row.kind) for row in target if row.kind in FIXED}
    moves=[]
    summary=[]
    for row in source:
        if not row.unit.active or row.unit.kind not in ("cp","bn",*BASE_KINDS):
            raise ValidationError("Chức vụ tại đơn vị chưa đủ điều kiện hợp nhất; xử lý tại nguồn trước.")
        if row.role.subgroup_id and not row.role.subgroup.active:
            raise ValidationError("Ban con đã ngừng; xử lý chức vụ tại nguồn trước hợp nhất.")
        if row.unit.kind in BASE_KINDS:
            if not base_source or not base_projected:
                raise ValidationError("Nhân sự Hội Nhánh/Điểm Nhóm chưa đủ điều kiện nguồn sau hợp nhất; xử lý tại nguồn trước.")
        elif not active_official:
            raise ValidationError("Chức vụ đơn vị cần nguồn Tín Hữu chính thức Đang sinh hoạt; xử lý trước hợp nhất.")
        if row.unit.kind=="cp" and (branches!={row.unit_id} or not CpMembership.objects.filter(
                tenant_id=p.tenant_id,person=dup,branch_id=row.unit_id,valid_to__isnull=True).exists()):
            raise ValidationError("Chức vụ Chi Phái không còn đủ điều kiện nguồn; xử lý trước hợp nhất.")
        key=(row.unit_id,row.role_id)
        if row.kind in FIXED and any(unit==row.unit_id and kind!=row.kind for unit,kind in fixed):
            raise ValidationError("Xung đột cặp chức danh Trưởng/Thủ quỹ; xử lý tại nguồn trước hợp nhất.")
        add=key not in existing
        existing.add(key)
        if row.kind in FIXED:
            fixed.add((row.unit_id,row.kind))
        moves.append((row,add))
        summary.append(row.unit.name+" — "+role_label(row.role)+": "+("chuyển chức vụ sang hồ sơ chính." if add else "giữ chức vụ chung, kết thúc giai đoạn trùng."))
    position=max(seq,dseq)
    for row in rows:
        for date,n in ((row.valid_from,row.from_sequence),(row.valid_to,row.to_sequence)):
            if date is None:
                continue
            if date>day:
                raise ValidationError("Ngày hợp nhất trước lịch sử chức vụ đơn vị.")
            if date==day:
                position=max(position,n+1)
    return moves,signature,summary,position,position


def apply_unit_offices(p,moves,main,day,seq):
    from .models import UnitOfficeAssignment
    from .unit_offices import snapshot as office_snapshot,BASE_KINDS,base_eligibility
    for row,add in moves:
        if row.unit.kind in BASE_KINDS and not base_eligibility(p.tenant_id,main,day):
            raise ValidationError("Hồ sơ chính không còn đủ điều kiện phụ trách cơ sở; không thực hiện hợp nhất.")
        before=office_snapshot(row)
        close_period(row,day,seq)
        new=UnitOfficeAssignment.objects.create(tenant_id=p.tenant_id,unit_id=row.unit_id,
            role_id=row.role_id,kind=row.kind,person=main,valid_from=day,from_sequence=seq,
            actor_id=p.account_id) if add else None
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="leadership.merge",
            object_kind="unit_office_assignment",object_id=str(row.pk),result="success",before=before,
            after={"closed":office_snapshot(row),"new":office_snapshot(new),"canonical_person_id":main.pk})


def apply_church_leadership(p,plan,main,day,seq):
    from .church_leadership import snapshot as leadership_snapshot
    if not plan:
        return
    source,target,moves=plan
    before={"deacon":leadership_snapshot(source),"offices":[leadership_snapshot(row) for row,_ in moves]}
    for row,_ in moves:
        close_period(row,day,seq)
    close_period(source,day,seq)
    common={"tenant_id":p.tenant_id,"actor_id":p.account_id,"valid_from":day,"from_sequence":seq}
    if target is None:
        target=DeaconMembership.objects.create(**common,person=main,term_id=source.term_id)
    created=[]
    for row,add in moves:
        if add:
            created.append(BtsAssignment.objects.create(**common,deacon=target,kind=row.kind,title=row.title))
    AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
        action="leadership.merge",object_kind="church_leadership",object_id=str(source.pk),
        result="success",before=before,after={"closed":leadership_snapshot(source),
            "closed_bts":[leadership_snapshot(row) for row,_ in moves],
            "canonical_person_id":main.pk,"canonical_deacon":leadership_snapshot(target),
            "new_bts":[leadership_snapshot(row) for row in created]})


def plan_family(p,main,dup):
    left,right=single(FamilyMember,main),single(FamilyMember,dup)
    if left or right:
        if not can_manage(p):
            raise PermissionDenied()
    if not right:
        return left,right,None,[],[snapshot(left.family) if left else None]
    rep=FamilyRepresentative.objects.filter(family=right.family,member=right,valid_to__isnull=True).first()
    blocks=[]
    if rep:
        blocks.append("Hồ sơ trùng đang là Người đại diện gia đình. Chọn đại diện hợp lệ tại hồ sơ gia đình trước khi hợp nhất.")
    if left and (left.family_id!=right.family_id or left.relationship!=right.relationship):
        blocks.append("Quan hệ gia đình xung đột. Xác nhận một liên kết hợp lệ bằng nghiệp vụ gia đình trước khi hợp nhất.")
    if not left and right.relationship=="representative":
        blocks.append("Quan hệ đại diện cũ cần xác định lại trước khi hợp nhất.")
    if right.family.closed_on:
        blocks.append("Gia đình nguồn đã kết thúc quản lý.")
    return left,right,rep,blocks,[snapshot(l.family) if l else None for l in (left,right)]


def prepare(p,main_id,duplicate_id,data):
    main,dup=pair(p,main_id,duplicate_id)
    from .account_person_link import links_for_person
    main_links=list(links_for_person(p.tenant_id,main.pk).order_by("pk").values_list("pk",flat=True))
    dup_links=list(links_for_person(p.tenant_id,dup.pk).order_by("pk").values_list("pk",flat=True))
    if main_links and dup_links:
        raise ValidationError("Hai hồ sơ có liên kết tài khoản cần đối chiếu trước khi hợp nhất.")
    if dup_links:
        from .grants import recheck_admin
        recheck_admin(p,"access.edit",timezone.now())
    left_state,right_state=single(MemberState,main),single(MemberState,dup)
    main_capacity,dup_capacity=(single(PersonCapacity,x) for x in (main,dup))
    official=main_capacity.kind=="official"
    if (official and not left_state) or (dup_capacity.kind=="official" and not right_state) or (not official and left_state) or (dup_capacity.kind=="external" and right_state):
        raise ValidationError("Tư cách và trạng thái hiện hành không nhất quán.")
    pics=(photo(main),photo(dup))
    if any(pics):
        require(p,"file.download")
    d=clean_fields(MergeForm(data,main=main,dup=dup),data)
    fields=merge_fields(main,dup)
    chosen={k:getattr(dup if d.get("choose_"+k)=="duplicate" else main,k) for k in fields}
    for group in ("identity","contact","spiritual"):
        if any(chosen[k]!=getattr(main,k) for k in EDIT_FIELDS[group] if k in chosen):
            require(p,EDIT_ACTIONS[group],group)
    if any(chosen[k]!=getattr(main,k) for k in ("external_church","note") if k in chosen):
        require(p,"person.external_manage")
    believer=(single(NewBelieverPeriod,main),single(NewBelieverPeriod,dup))
    desired_believer=bool(believer[1] if d.get("choose_believer")=="duplicate" else believer[0])
    if desired_believer!=bool(believer[0]):
        require(p,"person.edit_spiritual","spiritual")
    day=timezone.localdate()
    seq,head=next_position(main,day)
    dupseq,duphead=next_position(dup,day)
    if official or main.member_code:
        check=PersonForm({**{k:encode(chosen[k]) or "" for k in FIELDS},
            "state":left_state.state if left_state else "active","reason":left_state.reason if left_state else "",
            "note":left_state.note if left_state else "","effective_on":day.isoformat(),"new_believer":desired_believer})
    else:
        check=ExternalForm({**{k:encode(chosen[k]) or "" for k in ("full_name","gender","birth_date","address","phone","external_church","note")},
            "effective_on":day.isoformat()},fields=("full_name","gender","birth_date","address","phone","external_church","note"))
        if desired_believer:
            raise ValidationError("Hồ sơ bổ sung không có phân loại mới tin Chúa hiện hành.")
    if not check.is_valid():
        raise ValidationError("Giá trị được chọn không hợp lệ; kiểm tra các trường bắt buộc, ngày và phân loại.")
    moves,summary,rel_sig,blocks=plan_relations(p,main,dup,chosen,day)
    ministry_moves,ministry_sig,ministry_summary,seq,dupseq=plan_ministry(p,main,dup,day,seq,dupseq)
    summary.extend(ministry_summary)
    church_plan,church_sig,church_summary,seq,dupseq=plan_church_leadership(p,main,dup,day,seq,dupseq,official,left_state)
    summary.extend(church_summary)
    unit_moves,unit_sig,unit_summary,seq,dupseq=plan_unit_offices(p,main,dup,day,seq,dupseq,official,left_state)
    summary.extend(unit_summary)
    if left_state and right_state and row_data(left_state,("state","reason","note"))!=row_data(right_state,("state","reason","note")):
        blocks.append("Trạng thái hoặc lý do/ghi chú khác nhau; đối chiếu và cập nhật nghiệp vụ trạng thái trước.")
    if left_state and left_state.state=="deceased" and any(model==BaseAttendance and add for model,_,add,_ in moves):
        blocks.append("Không chuyển quan hệ sinh hoạt hiện hành vào hồ sơ Qua đời.")
    if dup_capacity.kind=="external" and any(current(model,dup).exists() for model in (CpMembership,BnMembership,SubgroupMembership,FamilyMember,NewBelieverPeriod)):
        blocks.append("Hồ sơ bổ sung nguồn có quan hệ chính thức chưa được xử lý.")
    if not official and any(current(model,person).exists() for model in (CpMembership,BnMembership,SubgroupMembership,FamilyMember) for person in (main,dup)):
        blocks.append("Hồ sơ bổ sung có quan hệ chính thức chưa được xử lý.")
    left,right,rep,family_blocks,family_sig=plan_family(p,main,dup)
    blocks.extend(family_blocks)
    if right:
        summary.append("Gia đình: "+("giữ một liên kết chung." if left else "chuyển liên kết nguồn; giữ nguyên khai báo và mã gia đình."))
    if any(pics):
        summary.append("Ảnh: giữ ảnh đã chọn, ảnh còn lại kết thúc hiện hành nhưng giữ tệp.")
    if blocks:
        raise ValidationError(blocks)
    proof={"tenant":p.tenant_id,"actor":p.account_id,"main":main.pk,"duplicate":dup.pk,
        "digest":digest_data({"input":d,"main_values":row_data(main,fields),"duplicate_values":row_data(dup,fields),
            "seq":seq,"head":head,"dupseq":dupseq,"duphead":duphead,"day":day,
            "relations":rel_sig,"family":family_sig,"ministry":ministry_sig,"church_leadership":church_sig,"unit_offices":unit_sig,"account_links":[main_links,dup_links],
            "states":[row_signature(x,("state","reason","note")) if x else None for x in (left_state,right_state)],
            "believer":[x.pk if x else None for x in believer],
            "photos":[str(x.storage_key) if x else None for x in pics],
            "capacities":[single(PersonCapacity,x).pk for x in (main,dup)]},[])}
    return {"main":main,"dup":dup,"data":d,"chosen":chosen,"day":day,"seq":seq,"dupseq":dupseq,
        "moves":moves,"ministry_moves":ministry_moves,"church_plan":church_plan,"unit_moves":unit_moves,"summary":summary,"left_family":left,"right_family":right,"pics":pics,
        "believer":believer,"desired_believer":desired_believer,"proof":proof,"state":right_state,"fields":fields,"dup_capacity":dup_capacity}


def meta(raw,main_id,duplicate_id,data=None):
    with authorized(raw,[]) as (p,_):
        main,dup=pair(p,main_id,duplicate_id)
        if photo(main) or photo(dup):
            require(p,"file.download")
        return {"main":main,"duplicate":dup,"form":MergeForm(data,main=main,dup=dup),
                "main_external":single(PersonCapacity,main).kind=="external"}


def preview(raw,main_id,duplicate_id,data):
    with authorized(raw,[]) as (p,_):
        plan=prepare(p,main_id,duplicate_id,data)
        return {"token":signing.dumps(plan["proof"],salt="person-merge"),"summary":plan["summary"],
                "chosen":[(LABELS.get(k,"Hội Thánh trực thuộc" if k=="external_church" else "Ghi chú hồ sơ bổ sung"),encode(v)) for k,v in plan["chosen"].items()]}


def confirm(raw,main_id,duplicate_id,data,token):
    with authorized(raw,[]) as (p,_):
        plan=prepare(p,main_id,duplicate_id,data)
        try:
            submitted=signing.loads(token,salt="person-merge",max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if submitted!=plan["proof"]:
            raise ValidationError("Dữ liệu đã thay đổi. Xem trước lại.")
        main,dup,day,seq,dseq=(plan[k] for k in ("main","dup","day","seq","dupseq"))
        # resolved_session serializes tenant writes; lock both people in ID order.
        list(Person.objects.select_for_update().filter(pk__in=[main.pk,dup.pk]).order_by("pk"))
        old={("external_note" if k=="note" else k):encode(getattr(main,k)) for k in plan["fields"]}
        for k,v in plan["chosen"].items():
            setattr(main,k,v)
        main.normalized_name=normalize_identity(main.full_name)
        main.normalized_address=normalize_identity(main.address)
        main.normalized_phone=phone_key(main.phone)
        main.save(update_fields=[*plan["fields"],"normalized_name","normalized_address","normalized_phone"])
        common={"tenant_id":p.tenant_id,"person":main,"valid_from":day,"from_sequence":seq,"actor_id":p.account_id}
        for model,row,add,fields in plan["moves"]:
            if model==BaseAttendance:
                finish_interval(p,row,dup,day,dseq,"Kết thúc hồ sơ trùng do hợp nhất.")
            else:
                close_period(row,day,dseq)
            if add:
                vals=row_data(row,fields)
                if model==BaseAttendance:
                    vals["start_note"]=row.start_note
                model.objects.create(**common,**vals)
        from .ministry import snapshot as ministry_snapshot, FIELDS as role_fields
        for row,add in plan["ministry_moves"]:
            before=ministry_snapshot(row)
            close_period(row,day,dseq)
            new=MinistryAssignment.objects.create(**common,**row_data(row,role_fields)) if add else None
            AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
                action="leadership.merge",object_kind="ministry_assignment",object_id=str(row.pk),
                result="success",before=before,after={"closed":ministry_snapshot(row),
                    "canonical_person_id":main.pk,"new_assignment":ministry_snapshot(new) if new else None})
        apply_church_leadership(p,plan["church_plan"],main,day,seq)
        apply_unit_offices(p,plan["unit_moves"],main,day,seq)
        left,right=plan["left_family"],plan["right_family"]
        if right:
            family=right.family
            before=snapshot(family)
            close_period(right,day,dseq)
            if not left:
                FamilyMember.objects.create(**common,family=family,relationship=right.relationship)
            write_history(p,family,before,"family.merge",day)
        bmain,bdup=plan["believer"]
        if bdup:
            close_period(bdup,day,dseq)
        if bmain and not plan["desired_believer"]:
            close_period(bmain,day,seq)
        elif not bmain and plan["desired_believer"]:
            NewBelieverPeriod.objects.create(**common)
        picmain,picdup=plan["pics"]
        keep=picdup if plan["data"].get("choose_photo")=="duplicate" else picmain
        for pic in (picmain,picdup):
            if pic and pic!=keep:
                pic.retired_at=timezone.now()
                pic.save(update_fields=["retired_at"])
        if keep and keep.person_id==dup.pk:
            keep.person=main
            keep.save(update_fields=["person"])
        if plan["state"]:
            close_period(plan["state"],day,dseq)
        close_period(plan["dup_capacity"],day,dseq)
        alias=PersonMerge.objects.create(tenant_id=p.tenant_id,canonical=main,duplicate=dup,actor_id=p.account_id,
            effective_on=day,decision={"choices":plan["data"],"relations":plan["summary"],
            "photos":[str(x.storage_key) if x else None for x in plan["pics"]]})
        PersonVersion.objects.create(tenant_id=p.tenant_id,person=main,actor_id=p.account_id,
            action="person.merge",effective_on=day,sequence=seq,before={**old,"new_believer":bool(bmain)},
            after={**{("external_note" if k=="note" else k):encode(v) for k,v in plan["chosen"].items()},"new_believer":plan["desired_believer"],
                   "merged_code":dup.member_code or "Hồ sơ bổ sung"})
        PersonVersion.objects.create(tenant_id=p.tenant_id,person=dup,actor_id=p.account_id,
            action="person.merged",effective_on=day,sequence=dseq,before={"capacity":"Tín Hữu chính thức" if plan["dup_capacity"].kind=="official" else "Hồ sơ bổ sung"},
            after={"capacity":"Đã hợp nhất"})
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="person.merge",
            object_kind="person",object_id=str(main.pk),result="success",after={"merge_id":alias.pk})
        return main.pk
