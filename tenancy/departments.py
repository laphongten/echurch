"""Department and age configuration. No membership or period activation here."""
import hashlib
import json
from datetime import timedelta

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max
from django.utils import timezone

from finance.models import Fund
from .models import AgeRule, AgeRuleVersion, AuditEvent, OrganizationUnit, Subgroup
from .organization import authorized, can, clean_fields, audit


class DepartmentForm(forms.Form):
    name = forms.CharField(label="Tên Ban Ngành", max_length=250)
    mode = forms.ChoiceField(label="Phân loại", choices=[("age", "Theo tuổi"), ("manual", "Không theo tuổi")])
    min_age = forms.IntegerField(label="Tuổi tối thiểu", min_value=0, max_value=2147483647, required=False)
    max_age = forms.IntegerField(label="Tuổi tối đa (để trống nếu không giới hạn)", min_value=0, max_value=2147483647, required=False)

    def clean(self):
        data = super().clean()
        mode, low, high = data.get("mode"), data.get("min_age"), data.get("max_age")
        if mode == "age" and (low is None or (high is not None and high < low)):
            raise ValidationError("Khoảng tuổi không hợp lệ.")
        if mode == "manual" and (low is not None or high is not None):
            raise ValidationError("Ban không theo tuổi không nhập khoảng tuổi.")
        return data


class DepartmentCreateForm(DepartmentForm):
    mode = forms.ChoiceField(label="Phân loại", choices=[
        ("age", "Theo tuổi"), ("manual", "Không theo tuổi"),
        ("women", "Không theo tuổi — Phụ Nữ bổ sung")])

    def clean(self):
        data = super().clean()
        if data.get("mode") == "women" and (data.get("min_age") is not None or data.get("max_age") is not None):
            raise ValidationError("Ban Phụ Nữ bổ sung không có khoảng tuổi Ban chính.")
        return data


class SubgroupNameForm(forms.Form):
    name = forms.CharField(label="Tên Ban con", max_length=250)


class AgeForm(forms.Form):
    min_age = forms.IntegerField(label="Tuổi tối thiểu", min_value=0, max_value=2147483647)
    max_age = forms.IntegerField(label="Tuổi tối đa (để trống nếu không giới hạn)", min_value=0, max_value=2147483647, required=False)

    def clean(self):
        data = super().clean()
        if data.get("min_age") is not None and data.get("max_age") is not None and data["max_age"] < data["min_age"]:
            raise ValidationError("Khoảng tuổi không hợp lệ.")
        return data


def version_for(tenant_id, state):
    return AgeRuleVersion.objects.filter(tenant_id=tenant_id, state=state).first()


def draft_for(tenant_id):
    draft = version_for(tenant_id, "draft")
    if draft:
        return draft
    number = (AgeRuleVersion.objects.filter(tenant_id=tenant_id).aggregate(last=Max("number"))["last"] or 0) + 1
    current = version_for(tenant_id, "current")
    draft = AgeRuleVersion.objects.create(tenant_id=tenant_id, state="draft", number=number,
        retiring_department_ids=list(current.retiring_department_ids) if current else [])
    if current:
        AgeRule.objects.bulk_create([AgeRule(tenant_id=tenant_id, version=draft,
            department_id=r.department_id, subgroup_id=r.subgroup_id, min_age=r.min_age, max_age=r.max_age)
            for r in AgeRule.objects.filter(version=current)])
    return draft


def interval(rule):
    return {"min_age": rule.min_age, "max_age": rule.max_age} if rule else None


def save_draft_rule(principal, department, subgroup, data):
    from .age_cycles import guard_age_edit
    guard_age_edit(principal.tenant_id)
    draft = draft_for(principal.tenant_id)
    if department.pk in draft.retiring_department_ids:
        if subgroup:
            raise ValidationError("Hãy cấu hình lại Ban chính trước khi cấu hình Ban con.")
        draft.retiring_department_ids=[pk for pk in draft.retiring_department_ids if pk!=department.pk]
        draft.save(update_fields=["retiring_department_ids"])
    old = AgeRule.objects.filter(version=draft, department=department, subgroup=subgroup).first()
    before = interval(old)
    rule, _ = AgeRule.objects.update_or_create(tenant_id=principal.tenant_id, version=draft,
        department=department, subgroup=subgroup, defaults={"min_age": data["min_age"], "max_age": data["max_age"]})
    AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
        action="age.configure", object_kind="age_rule", object_id=str(rule.pk), result="success",
        before=before or {}, after={"version": draft.number, "department_id": department.pk,
            "subgroup_id": subgroup.pk if subgroup else None, **interval(rule)})


def create_department(raw, data):
    with authorized(raw, ["org.create"]) as (principal, _):
        cleaned = clean_fields(DepartmentCreateForm(data), data)
        if cleaned["mode"] == "age" and not can(principal, "age.configure"):
            raise PermissionDenied()
        department = OrganizationUnit.objects.create(tenant_id=principal.tenant_id, kind="bn",
            name=cleaned["name"], department_mode="manual" if cleaned["mode"]=="women" else cleaned["mode"],
            women_supplement=cleaned["mode"]=="women")
        Fund.objects.create(tenant_id=principal.tenant_id, unit=department, kind=Fund.Kind.UNIT, name="Quỹ " + department.name)
        audit(principal, "org.create", department, {}, {"kind": "bn", "name": department.name, "mode": department.department_mode,
            "women_supplement":department.women_supplement})
        if department.department_mode == "age":
            save_draft_rule(principal, department, None, cleaned)
        return department.pk


def require_department(unit):
    if unit.kind != "bn" or unit.department_mode not in ("age", "manual"):
        raise PermissionDenied()


def create_subgroup(raw, department_id, data):
    with authorized(raw, ["org.view", "org.update"], unit_id=department_id) as (principal, unit):
        require_department(unit)
        cleaned = clean_fields(DepartmentForm(data), data)
        if cleaned["mode"] == "age" and not can(principal, "age.configure"):
            raise PermissionDenied()
        subgroup = Subgroup.objects.create(tenant_id=principal.tenant_id, department=unit,
            name=cleaned["name"], mode=cleaned["mode"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="org.subgroup_create", object_kind="subgroup", object_id=str(subgroup.pk), result="success",
            before={}, after={"department_id": unit.pk, "name": subgroup.name, "mode": subgroup.mode})
        if subgroup.mode == "age":
            save_draft_rule(principal, unit, subgroup, cleaned)
        return subgroup.pk


def rename_subgroup(raw, department_id, subgroup_id, data):
    with authorized(raw, ["org.view", "org.update"], unit_id=department_id) as (principal, unit):
        require_department(unit)
        group = Subgroup.objects.filter(pk=subgroup_id, department=unit, active=True).first()
        if not group:
            raise PermissionDenied()
        cleaned = clean_fields(SubgroupNameForm(data), data)
        before = {"name": group.name}
        group.name = cleaned["name"]
        group.save(update_fields=["name"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="org.subgroup_update", object_kind="subgroup", object_id=str(group.pk), result="success",
            before=before, after={"name": group.name, "department_id": unit.pk})


def configure_age(raw, department_id, data, subgroup_id=None):
    # Age configuration always requires church-level authority, even for a subgroup.
    with authorized(raw, ["org.view", "age.configure"], unit_id=department_id) as (principal, unit):
        require_department(unit)
        subgroup = None
        if subgroup_id is not None:
            subgroup = Subgroup.objects.filter(pk=subgroup_id, department=unit, active=True, mode="age").first()
            if not subgroup:
                raise PermissionDenied()
        elif unit.department_mode != "age":
            raise PermissionDenied()
        cleaned = clean_fields(AgeForm(data), data)
        save_draft_rule(principal, unit, subgroup, cleaned)


def coverage(tenant_id, version, *, removing_department=None):
    """Return completeness of a specific version; never infer a gap is a match."""
    if not version:
        return False
    query=AgeRule.objects.filter(tenant_id=tenant_id,version=version,subgroup__isnull=True)
    if removing_department is not None:
        query=query.exclude(department_id=removing_department)
    bands=list(query.select_related("department").order_by("min_age","pk"))
    if not bands or any(r.department.kind != "bn" or not r.department.active or r.department.department_mode != "age" for r in bands):
        return False
    excluded=version.retiring_department_ids
    if not isinstance(excluded,list) or any(type(pk) is not int or pk<=0 for pk in excluded) or len(set(excluded))!=len(excluded):
        return False
    excluded=set(excluded)
    if excluded and (OrganizationUnit.objects.filter(tenant_id=tenant_id,kind="bn",department_mode="age",
            pk__in=excluded).count()!=len(excluded) or AgeRule.objects.filter(tenant_id=tenant_id,
            version=version,department_id__in=excluded).exists()):
        return False
    # A new future department must not invalidate a previously active version.
    # Draft completeness additionally requires every currently configured age department.
    if version.state == "draft":
        expected = set(OrganizationUnit.objects.filter(tenant_id=tenant_id, kind="bn", active=True,
            department_mode="age").values_list("pk", flat=True))
        if removing_department is not None:
            expected.discard(removing_department)
        if expected-excluded != {r.department_id for r in bands}:
            return False
    next_age = 0
    for i, band in enumerate(bands):
        if band.min_age != next_age:
            return False
        if band.max_age is None:
            return i == len(bands) - 1
        next_age = band.max_age + 1
    return False


def select_department(tenant_id, age):
    """Internal allocator for later membership service; current configuration only."""
    if type(age) is not int or age < 0:
        return None
    current = version_for(tenant_id, "current")
    if not coverage(tenant_id, current):
        return None
    from django.db.models import Q
    return AgeRule.objects.filter(tenant_id=tenant_id, version=current, subgroup__isnull=True,
        min_age__lte=age).filter(Q(max_age__isnull=True) | Q(max_age__gte=age)).values_list("department_id", flat=True).first()


def select_subgroup(tenant_id, department_id, age):
    """Only one matching active age subgroup may be selected; ambiguity is not resolved arbitrarily."""
    if type(age) is not int or age < 0:
        return None
    current = version_for(tenant_id, "current")
    if not current:
        return None
    from django.db.models import Q
    matches = list(AgeRule.objects.filter(tenant_id=tenant_id, version=current, department_id=department_id,
        department__active=True, department__kind="bn", subgroup__active=True, subgroup__mode="age",
        min_age__lte=age).filter(Q(max_age__isnull=True) | Q(max_age__gte=age)).values_list("subgroup_id", flat=True)[:2])
    return matches[0] if len(matches) == 1 else None


def version_snapshot(tenant_id, version):
    if not version:
        return []
    return list(AgeRule.objects.filter(tenant_id=tenant_id, version=version).order_by("department_id", "subgroup_id", "pk")
        .values("department_id", "subgroup_id", "min_age", "max_age"))


def version_proof_payload(tenant_id,version):
    rows=version_snapshot(tenant_id,version)
    # Existing empty-marker proofs stay byte-compatible across upgrade.
    if version and version.retiring_department_ids:
        return {"rules":rows,"retiring_department_ids":version.retiring_department_ids}
    return rows


class RetireAgeRuleForm(forms.Form):
    reason=forms.CharField(label="Lý do",max_length=10000,widget=forms.Textarea)


def retirement_scope(principal):
    return all(can(principal,action) for action in ("org.view","org.update","org.disable","age.configure"))


def prepare_retirement(principal,unit,subgroup_id,data):
    from .age_cycles import guard_age_edit
    from .models import AgeCycle
    from finance.ledger import digest
    if not retirement_scope(principal):
        raise PermissionDenied()
    require_department(unit)
    guard_age_edit(principal.tenant_id)
    if AgeCycle.objects.filter(tenant_id=principal.tenant_id,state="running").exists():
        raise ValidationError("Cần hoàn thành kỳ Tiễn–Đón đang chạy.")
    reason=clean_fields(RetireAgeRuleForm(data),data)["reason"]
    current=version_for(principal.tenant_id,"current")
    draft=version_for(principal.tenant_id,"draft")
    version=draft or current
    if not version:
        raise ValidationError("Chưa có cấu hình tuổi.")
    subgroup=None
    if subgroup_id is not None:
        subgroup=Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,
            pk=subgroup_id,active=True,mode="age").first()
        if not subgroup:
            raise PermissionDenied()
    elif unit.department_mode!="age":
        raise PermissionDenied()
    query=AgeRule.objects.filter(tenant_id=principal.tenant_id,version=version,department=unit)
    if subgroup:
        query=query.filter(subgroup=subgroup)
    rows=list(query.order_by("pk").values("department_id","subgroup_id","min_age","max_age"))
    if not rows:
        raise ValidationError("Không còn quy tắc tuổi dự kiến cần loại.")
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"department":unit.pk,
        "subgroup":subgroup_id,"reason_digest":digest(reason),"version":version.pk,
        "current":current.pk if current else None,"draft":draft.pk if draft else None,
        "configuration":digest(version_proof_payload(principal.tenant_id,version))}
    return reason,rows,proof


def preview_retire_age_rule(raw,department_id,subgroup_id,data):
    from django.core import signing
    with authorized(raw,["org.view","age.configure"],unit_id=department_id) as (principal,unit):
        _,rows,proof=prepare_retirement(principal,unit,subgroup_id,data)
        return {"rules":rows,"token":signing.dumps(proof,salt="age-retire-rule")}


def confirm_retire_age_rule(raw,department_id,subgroup_id,data,token):
    from .external_people import check_token
    with authorized(raw,["org.view","age.configure"],unit_id=department_id) as (principal,unit):
        reason,rows,proof=prepare_retirement(principal,unit,subgroup_id,data)
        check_token(token,"age-retire-rule",proof)
        draft=draft_for(principal.tenant_id)
        query=AgeRule.objects.filter(tenant_id=principal.tenant_id,version=draft,department=unit)
        if subgroup_id is not None:
            query=query.filter(subgroup_id=subgroup_id)
        else:
            draft.retiring_department_ids=sorted(set(draft.retiring_department_ids)|{unit.pk})
            draft.save(update_fields=["retiring_department_ids"])
        # Draft rows are editable; current/retired rows and memberships never change.
        query.delete()
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="age.configure",object_kind="age_version",object_id=str(draft.pk),result="success",
            reason=reason,before={"rules":rows},after={"operation":"retire_rule","department_id":unit.pk,
                "subgroup_id":subgroup_id,"version":draft.number,"retiring_department_ids":draft.retiring_department_ids})
        return draft.pk


def impact_preview(principal, draft, effective, page, *, unit=None):
    """Read-only simulation at a chosen cutoff; never activates a draft."""
    from django.core.paginator import Paginator
    from .people import allowed
    tid = principal.tenant_id
    if unit is None:
        if not all(allowed(principal, "person.view", field) for field in ("identity", "state")):
            raise PermissionDenied()
    else:
        from .department_members import require_scope
        require_scope(principal,unit)
    rows,counts=impact_rows(tid,draft,effective,unit=unit)
    return {"counts":counts,"page":Paginator(rows,50).get_page(page),"effective":effective}


def impact_rows(tid, draft, effective, *, unit=None, include_unchanged=False, person_id=None):
    """Shared internal projection; caller must establish trusted tenant scope."""
    from .models import Person, PersonCapacity, MemberState, BnMembership, SubgroupMembership, UnitOfficeAssignment
    from .people import age_at
    if not coverage(tid, draft):
        raise ValidationError("Cấu hình Ban chính chưa hợp lệ; không thể dự kiến phân Ban.")
    rules = list(AgeRule.objects.filter(tenant_id=tid, version=draft, department__active=True)
                 .select_related("department", "subgroup"))
    bands = [r for r in rules if r.subgroup_id is None]
    subbands = {}
    for rule in rules:
        if rule.subgroup_id and rule.subgroup.active and rule.subgroup.mode == "age":
            subbands.setdefault(rule.department_id, []).append(rule)
    def matches(rule, age):
        return rule.min_age <= age and (rule.max_age is None or age <= rule.max_age)
    def target_group(department, age, old):
        if old and old.subgroup.active and old.subgroup.mode == "manual":
            return old.subgroup_id, ""
        candidates = [r.subgroup_id for r in subbands.get(department, []) if matches(r, age)]
        if len(candidates) > 1:
            return None, "Khoảng tuổi Ban con chồng lấn"
        return (candidates[0] if candidates else None), ""
    active = MemberState.objects.filter(tenant_id=tid, state="active", valid_to__isnull=True).values("person_id")
    official = PersonCapacity.objects.filter(tenant_id=tid, kind="official", valid_to__isnull=True).values("person_id")
    # Two simultaneous filters, not a union of state and capacity.
    people = Person.objects.filter(tenant_id=tid, pk__in=active).filter(pk__in=official).order_by("normalized_name", "pk")
    if person_id is not None:
        people = people.filter(pk=person_id)
    primary = {r.person_id:r for r in BnMembership.objects.filter(tenant_id=tid, kind="primary",
        valid_to__isnull=True, person_id__in=people.values("pk")).select_related("department")}
    supplement = {r.person_id:r for r in BnMembership.objects.filter(tenant_id=tid, kind="supplement",
        valid_to__isnull=True, person_id__in=people.values("pk")).select_related("department")}
    groups = {(r.person_id,r.department_id):r for r in SubgroupMembership.objects.filter(tenant_id=tid,
        valid_to__isnull=True, person_id__in=people.values("pk")).select_related("subgroup")}
    names = dict(OrganizationUnit.objects.filter(tenant_id=tid,kind="bn").values_list("pk","name"))
    group_names = dict(Subgroup.objects.filter(tenant_id=tid).values_list("pk","name"))
    offices={}
    office_query=UnitOfficeAssignment.objects.filter(tenant_id=tid,unit__kind="bn",valid_to__isnull=True,
        person_id__in=people.values("pk"))
    if unit is not None:
        office_query=office_query.filter(unit=unit)
    for pid,department,group_id in office_query.values_list("person_id","unit_id","role__subgroup_id"):
        offices.setdefault((pid,department),set()).add(group_id)
    rows = []
    counts = {"people":0,"affected":0,"exceptions":0}
    visible_affected,visible_exceptions=set(),set()
    def add(person, age, before, after, old_group, new_group, warning, kind):
        if unit is not None and unit.pk not in (before,after):
            return
        if before!=after or old_group!=new_group:
            visible_affected.add(person.pk)
        if warning:
            visible_exceptions.add(person.pk)
        held=offices.get((person.pk,before),set())
        office_warning=bool((before!=after and held) or (old_group is not None and old_group!=new_group and old_group in held))
        rows.append({"person_id":person.pk,"source_department_id":before,"target_department_id":after,
            "source_subgroup_id":old_group,"target_subgroup_id":new_group,
            "relation_kind":"primary" if kind=="Ban chính" else "supplement",
            "name":person.full_name,"code":person.member_code,"age":age,"kind":kind,
            "office_warning":office_warning,
            "before":names.get(before,"Chưa phân"),"after":names.get(after,"Chưa phân"),
            "old_group":group_names.get(old_group,"Chưa phân"),"new_group":group_names.get(new_group,"Chưa phân"),
            "warning":warning})
    for person in people.iterator(chunk_size=1000):
        counts["people"] += 1
        age = age_at(person.birth_date,effective)
        old = primary.get(person.pk)
        before = old.department_id if old else None
        old_group = groups.get((person.pk,before))
        old_id = old_group.subgroup_id if old_group else None
        affected = exception = False
        if age is None:
            add(person,age,before,before,old_id,old_id,"Thiếu ngày sinh hợp lệ; không tự chuyển","Ban chính")
            exception = True
        else:
            targets = [r.department_id for r in bands if matches(r,age)]
            after = targets[0] if len(targets)==1 else None
            if after is None:
                add(person,age,before,before,old_id,old_id,"Không xác định được Ban phù hợp; không tự chuyển","Ban chính")
                exception = True
            else:
                new_id, warning = target_group(after,age,old_group if before==after else None)
                if warning:
                    exception = True
                    new_id = old_id if before==after else None
                if include_unchanged or before!=after or old_id!=new_id or warning:
                    add(person,age,before,after,old_id,new_id,warning,"Ban chính")
                    affected |= before!=after or old_id!=new_id
                extra = supplement.get(person.pk)
                if extra and extra.department.active:
                    supplement_unit = extra.department_id
                    existing = groups.get((person.pk,supplement_unit))
                    existing_id = existing.subgroup_id if existing else None
                    proposed, warning = target_group(supplement_unit,age,existing)
                    if warning:
                        exception = True
                        proposed = existing_id
                    if include_unchanged or existing_id!=proposed or warning:
                        add(person,age,supplement_unit,supplement_unit,existing_id,proposed,warning,"Phụ Nữ bổ sung")
                        affected |= existing_id!=proposed
        counts["affected"] += int(affected)
        counts["exceptions"] += int(exception)
    if unit is not None:
        counts={"affected":len(visible_affected),"exceptions":len(visible_exceptions)}
    return rows,counts


class AgeCycleForm(forms.Form):
    notice_date = forms.DateField(label="Ngày thông báo", widget=forms.DateInput(attrs={"type":"date"}))
    cutoff_date = forms.DateField(label="Ngày giới hạn", widget=forms.DateInput(attrs={"type":"date"}))
    recurring = forms.BooleanField(label="Lặp hằng năm", required=False)

    def clean(self):
        data=super().clean()
        notice,cutoff=data.get("notice_date"),data.get("cutoff_date")
        if notice and cutoff and (notice>cutoff or cutoff<timezone.localdate()):
            raise ValidationError("Ngày thông báo không sau ngày giới hạn; ngày giới hạn không trước hôm nay.")
        return data


def cycle_snapshot(cycle):
    if cycle is None:
        return {}
    return {"id":cycle.pk,"notice_date":cycle.notice_date.isoformat(),
        "cutoff_date":cycle.cutoff_date.isoformat(),"recurring":cycle.recurring,"state":cycle.state}


def save_age_cycle(raw,data):
    """Configure a single upcoming church-wide cycle; never execute it here."""
    from .models import AgeCycle
    with authorized(raw,["org.view","age.configure"]) as (principal,_):
        from .age_cycles import lock_age_configuration
        lock_age_configuration(principal.tenant_id)
        cleaned=clean_fields(AgeCycleForm(data),data)
        cycle=AgeCycle.objects.select_for_update().filter(tenant_id=principal.tenant_id,state__in=["scheduled","running"]).first()
        if cycle and (cycle.state!="scheduled" or cycle.cutoff_date<timezone.localdate()):
            raise ValidationError("Kỳ đã đến hạn xử lý; không ghi đè lịch.")
        if AgeCycle.objects.filter(tenant_id=principal.tenant_id,cutoff_date=cleaned["cutoff_date"]).exclude(pk=cycle.pk if cycle else None).exists():
            raise ValidationError("Ngày giới hạn đã có kỳ Tiễn–Đón.")
        before=cycle_snapshot(cycle)
        if cycle is None:
            cycle=AgeCycle.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,**cleaned)
        else:
            dates_changed=any(getattr(cycle,k)!=cleaned[k] for k in ("notice_date","cutoff_date"))
            for field,value in cleaned.items():
                setattr(cycle,field,value)
            if dates_changed:
                cycle.preview_digest,cycle.previewed_on="",None
            cycle.save(update_fields=[*cleaned,"preview_digest","previewed_on"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="age.configure",object_kind="age_cycle",object_id=str(cycle.pk),result="success",
            before=before,after=cycle_snapshot(cycle))
        return cycle.pk


def scheduled_preview(principal, *, unit=None, page=None):
    """Live read-only in-app notice for the configured review window."""
    from .models import AgeCycle
    today=timezone.localdate()
    cycle=AgeCycle.objects.filter(tenant_id=principal.tenant_id,state="scheduled",
        notice_date__lte=today,cutoff_date__gte=today).first()
    if cycle is None:
        return None
    version=version_for(principal.tenant_id,"draft") or version_for(principal.tenant_id,"current")
    try:
        impact=impact_preview(principal,version,cycle.cutoff_date,page,unit=unit)
    except ValidationError as exc:
        return {"cutoff":cycle.cutoff_date,"error":exc.messages[0]}
    return {"cutoff":cycle.cutoff_date,"impact":impact}



def can_view_age_results(principal, *, unit=None):
    from .scope_policy import Scope, permission_tuple_exists
    required=(("org.view",""),("person.view","identity"),("person.view","state"),("audit.view","history"))
    scopes=[Scope("church",principal.tenant_id)]
    if unit is not None:
        require_department(unit)
        if unit.active:
            scopes.append(Scope("unit",unit.pk))
    return any(all(permission_tuple_exists(principal,scope,a,f) for a,f in required) for scope in scopes)


def church_age_history(raw, *, cycle_id=None, page=None, notice_page=None):
    """Read-only church history and scheduled notice, without age.configure."""
    with authorized(raw,["org.view"]) as (principal,_):
        if not can_view_age_results(principal):
            raise PermissionDenied()
        return {"results":age_results(principal,cycle_id=cycle_id,page=page),
            "notice":scheduled_preview(principal,page=notice_page)}


def age_results(principal, *, unit=None, cycle_id=None, page=None):
    """Read recorded outcomes only, scoped to the exact history permission."""
    from datetime import timedelta
    from django.core.paginator import Paginator
    from django.db.models import Q
    from .models import AgeCandidate, AgeCycle
    if not can_view_age_results(principal,unit=unit):
        if cycle_id or page:
            raise PermissionDenied()
        return None
    tid=principal.tenant_id
    rows=AgeCandidate.objects.filter(tenant_id=tid,cycle__state__in=("running","completed"))
    if unit is not None:
        rows=rows.filter(Q(source_department=unit)|Q(target_department=unit))
    cycles=AgeCycle.objects.filter(tenant_id=tid,state__in=("running","completed"))
    if unit is not None:
        cycles=cycles.filter(pk__in=rows.values("cycle_id"))
    options=list(cycles.order_by("-cutoff_date","-pk").values("pk","cutoff_date"))
    selected=next((item for item in options if str(item["pk"])==str(cycle_id)),None) if cycle_id else (options[0] if options else None)
    if cycle_id and selected is None:
        raise PermissionDenied()
    if selected is None:
        return {"options":[]}
    cycle=cycles.get(pk=selected["pk"])
    rows=rows.filter(cycle=cycle).select_related("person","source_department","target_department",
        "source_subgroup","target_subgroup","agemove","agemove__event").order_by("person__normalized_name","person_id","kind","pk")
    # Scope filtering precedes pagination and counts. No full event payload or actor.
    data=Paginator(rows,50).get_page(page)
    projected=[]
    for row in data.object_list:
        move=getattr(row,"agemove",None)
        projected.append({"name":row.person.full_name,"code":row.person.member_code,
            "kind":row.get_kind_display(),"source":row.source_department.name if row.source_department else "Chưa phân",
            "target":row.target_department.name if row.target_department else "Chưa phân",
            "source_group":row.source_subgroup.name if row.source_subgroup else "Chưa phân",
            "target_group":row.target_subgroup.name if row.target_subgroup else "Chưa phân",
            "result":move.get_result_display() if move else "Chờ xử lý",
            "reason":move.reason if move else row.warning,
            "effective":move.event.effective_on if move and move.result=="success" else None,
            "recorded":move.updated_at if move else None})
    data.object_list=projected
    return {"options":options,"id":cycle.pk,"cutoff":cycle.cutoff_date,
        "state":cycle.get_state_display(),"page":data,"effective":cycle.cutoff_date+timedelta(days=1)}


def overview(raw, cutoff=None, page=None, *, result_cycle=None, result_page=None):
    with authorized(raw, ["org.view", "age.configure"]) as (principal, _):
        current, draft = (version_for(principal.tenant_id, state) for state in ("current", "draft"))
        rows = version_proof_payload(principal.tenant_id, draft)
        token = hashlib.sha256(json.dumps([draft.pk if draft else None, rows], sort_keys=True).encode()).hexdigest()
        def labels(version):
            return [{"department_name": r.department.name, "subgroup_name": r.subgroup.name if r.subgroup_id else "",
                **interval(r)} for r in AgeRule.objects.filter(version=version).select_related("department", "subgroup")
                .order_by("department_id", "subgroup_id", "pk")] if version else []
        primary_rows, table_proof = primary_age_table(principal)
        from .people import allowed
        can_preview = bool(draft and all(allowed(principal,"person.view",f) for f in ("identity","state")))
        impact = None
        impact_error = ""
        if cutoff is not None:
            if not can_preview:
                raise PermissionDenied()
            try:
                effective = forms.DateField().clean(cutoff)
                if effective < timezone.localdate():
                    raise ValidationError("Ngày dự kiến không được trước hôm nay.")
                impact = impact_preview(principal,draft,effective,page)
            except ValidationError as exc:
                impact_error = exc.messages[0]
        from .models import AgeCycle
        cycle=AgeCycle.objects.filter(tenant_id=principal.tenant_id,state__in=["scheduled","running"]).first()
        notice=scheduled_preview(principal,page=page) if all(allowed(principal,"person.view",f) for f in ("identity","state")) else None
        return {"results":age_results(principal,cycle_id=result_cycle,page=result_page),"notice":notice,"cycle":cycle_snapshot(cycle),"cycle_editable":not cycle or (cycle.state=="scheduled" and cycle.cutoff_date>=timezone.localdate()),
            "current": sorted(labels(current),key=lambda r:(bool(r["subgroup_name"]),r["min_age"])), "draft": sorted(labels(draft),key=lambda r:(bool(r["subgroup_name"]),r["min_age"])),
            "primary_rows":primary_rows,"table_proof":table_proof,"can_create_department":can(principal,"org.create"),
            "execution_day":(cycle.cutoff_date+timedelta(days=1)).isoformat() if cycle else None,
            "retiring":list(OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,pk__in=draft.retiring_department_ids,active=True).order_by("name").values_list("name",flat=True)) if draft else [],
            "valid": coverage(principal.tenant_id, draft), "initial": current is None, "snapshot": token,
            "can_preview":can_preview,"impact":impact,"impact_error":impact_error,
            "cutoff":cutoff if cutoff is not None else timezone.localdate().isoformat()}


def confirm_initial(raw, snapshot):
    with authorized(raw, ["org.view", "age.configure"]) as (principal, _):
        from .age_cycles import guard_age_edit
        guard_age_edit(principal.tenant_id)
        # No promotion of an existing current version here. Subsequent
        # promotion requires person-impact preview and the DEV-03 period job.
        if version_for(principal.tenant_id, "current"):
            raise ValidationError("Cấu hình kỳ sau chưa được phép áp dụng ngay.")
        draft = version_for(principal.tenant_id, "draft")
        rows = version_proof_payload(principal.tenant_id, draft)
        expected = hashlib.sha256(json.dumps([draft.pk if draft else None, rows], sort_keys=True).encode()).hexdigest()
        if snapshot != expected or not coverage(principal.tenant_id, draft):
            raise ValidationError("Cấu hình đã thay đổi hoặc chưa phủ đủ độ tuổi.")
        draft.state, draft.effective_on = "current", timezone.localdate()
        draft.save(update_fields=["state", "effective_on"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="age.initial_confirm", object_kind="age_version", object_id=str(draft.pk), result="success",
            before={"state": "draft"}, after={"state": "current", "version": draft.number})


def department_detail(raw, department_id, page=None, *, result_cycle=None, result_page=None):
    from .department_members import member_scope, history_scope
    from .women_members import supplement_scope
    from .unit_offices import field_allowed
    from .organization import closure_blockers
    with authorized(raw, ["org.view"], unit_id=department_id,include_inactive=True) as (principal, unit):
        require_department(unit)
        if not unit.active:
            return {"id":unit.pk,"name":unit.name,"mode":unit.department_mode,"active":False,
                "women_supplement":unit.women_supplement,"can_history":history_scope(principal,unit) is not None,
                "results":age_results(principal,unit=unit,cycle_id=result_cycle,page=result_page),
                "inactive_groups":list(Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,active=False).order_by("name","pk").values("id","name","mode")) if history_scope(principal,unit) is not None else []}
        current, draft = (version_for(principal.tenant_id, state) for state in ("current", "draft"))
        rules = AgeRule.objects.filter(department=unit, version__in=[v.pk for v in (current, draft) if v])
        rows = {(r.version_id, r.subgroup_id): interval(r) for r in rules}
        groups = [{"id": g.pk, "name": g.name, "mode": g.mode,
            "current": rows.get((current.pk if current else None, g.pk)),
            "draft": rows.get((draft.pk if draft else None, g.pk))}
            for g in Subgroup.objects.filter(department=unit, active=True).order_by("name", "pk")]
        can_review_closure=can(principal,"org.view") and can(principal,"org.update")
        if can_review_closure:
            for group in groups:
                child=Subgroup.objects.get(tenant_id=principal.tenant_id,department=unit,pk=group["id"],active=True)
                group["closure_blockers"]=closure_blockers(principal,unit,child)
        notice=scheduled_preview(principal,unit=unit,page=page) if member_scope(principal,unit) is not None else None
        return {"results":age_results(principal,unit=unit,cycle_id=result_cycle,page=result_page),"notice":notice,"closure_blockers":closure_blockers(principal,unit) if can_review_closure else None,
            "can_review_closure":can_review_closure,
            "can_disable":can_review_closure and can(principal,"org.disable"),
            "can_delete":can(principal,"org.view") and can(principal,"org.delete"),
            "can_retire_rule":retirement_scope(principal),
            "retiring":bool(draft and unit.pk in draft.retiring_department_ids),
            "inactive_groups":list(Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,active=False).order_by("name","pk").values("id","name","mode")) if history_scope(principal,unit) is not None else [],
            "can_leadership":field_allowed(principal,unit,"person.view","identity"),
            "id": unit.pk, "name": unit.name, "mode": unit.department_mode,"active":True,
            "current": rows.get((current.pk if current else None, None)), "draft": rows.get((draft.pk if draft else None, None)),
            "groups": groups, "can_manage": can(principal, "org.update", unit), "can_configure": can(principal, "age.configure"),
            "can_members": member_scope(principal, unit) is not None,
            "can_history":history_scope(principal,unit) is not None,
            "women_supplement":unit.women_supplement,
            "can_supplement":supplement_scope(principal,unit) is not None,
            "can_designate":unit.department_mode=="manual" and not unit.women_supplement
                            and can(principal,"org.view") and can(principal,"org.update")}


def designate_women(raw, department_id):
    # Church-level classification only, not a new unit or permission grant.
    with authorized(raw,[],unit_id=department_id) as (principal,unit):
        require_department(unit)
        if not can(principal,"org.view") or not can(principal,"org.update"):
            raise PermissionDenied()
        if unit.department_mode!="manual" or unit.women_supplement:
            raise ValidationError("Chỉ phân loại Ban không theo tuổi chưa được xác định.")
        unit.women_supplement=True
        unit.save(update_fields=["women_supplement"])
        audit(principal,"org.update",unit,{"women_supplement":False},{"women_supplement":True})


def primary_age_table(principal):
    """Current/draft source rows and a proof covering every editable band."""
    tid=principal.tenant_id
    current,draft=(version_for(tid,state) for state in ("current","draft"))
    base=draft or current
    retiring=set(base.retiring_department_ids) if base else set()
    units=list(OrganizationUnit.objects.filter(tenant_id=tid,kind="bn",active=True,
        department_mode="age").order_by("pk"))
    rules={r.department_id:r for r in AgeRule.objects.filter(tenant_id=tid,
        version=base,subgroup__isnull=True)} if base else {}
    rows=[{"id":u.pk,"name":u.name,"min_age":rules[u.pk].min_age if u.pk in rules else None,
           "max_age":rules[u.pk].max_age if u.pk in rules else None}
          for u in units if u.pk not in retiring]
    rows.sort(key=lambda row:(row["min_age"] is None,row["min_age"] or 0,row["id"]))
    proof=hashlib.sha256(json.dumps([base.pk if base else None,version_proof_payload(tid,base),
        [(u.pk,u.name) for u in units]],sort_keys=True).encode()).hexdigest()
    return rows,proof


def save_primary_age_table(raw, data):
    """Save the whole primary band set atomically, to draft only."""
    with authorized(raw,["org.view","age.configure"]) as (principal,_):
        from .age_cycles import guard_age_edit
        guard_age_edit(principal.tenant_id)
        rows,proof=primary_age_table(principal)
        if data.get("table_proof")!=proof:
            raise ValidationError("Cấu hình đã thay đổi; tải lại trước khi lưu.")
        keys={"table_proof"} | {f"{field}_{row['id']}" for row in rows for field in ("min","max")}
        if set(data)!=keys or not rows:
            raise ValidationError("Bảng khoảng tuổi không đầy đủ hoặc có Ban ngoài phạm vi.")
        proposed=[]
        for row in rows:
            pk=row["id"]
            form=AgeForm({"min_age":data[f"min_{pk}"],"max_age":data[f"max_{pk}"]})
            if not form.is_valid():
                raise ValidationError(f"Khoảng tuổi không hợp lệ: {row['name']}.")
            proposed.append((pk,form.cleaned_data))
        ordered=sorted(proposed,key=lambda item:item[1]["min_age"])
        next_age=0
        for index,(_,band) in enumerate(ordered):
            if band["min_age"]!=next_age:
                raise ValidationError("Khoảng tuổi Ban chính bị thiếu hoặc chồng lấn.")
            if band["max_age"] is None:
                if index!=len(ordered)-1:
                    raise ValidationError("Khoảng không giới hạn phải ở cuối.")
                break
            next_age=band["max_age"]+1
        else:
            raise ValidationError("Khoảng tuổi Ban chính phải có giới hạn trên mở.")
        for pk,band in proposed:
            unit=OrganizationUnit.objects.get(tenant_id=principal.tenant_id,pk=pk,active=True)
            save_draft_rule(principal,unit,None,band)
        if not coverage(principal.tenant_id,version_for(principal.tenant_id,"draft")):
            raise ValidationError("Cấu hình dự kiến chưa hợp lệ.")
