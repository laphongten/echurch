"""Official person intake and church-scope field projection.

Relationship changes, external intake, merge, and state transitions are
separate services; no arbitrary model updates from a client.
"""
import hashlib
import json
import re
import uuid
from datetime import date

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone

from accounts.security import normalize_identity
from .departments import select_department, select_subgroup
from .models import (Person, PersonCapacity, MemberState, PersonVersion, NewBelieverPeriod,
                     BnMembership, SubgroupMembership, AuditEvent)
from .organization import authorized, clean_fields
from .scope_policy import Scope, permission_tuple_exists

FIELDS = {
    "identity": ("member_code", "full_name", "gender", "birth_date"),
    "contact": ("address", "phone", "email"),
    "spiritual": ("marital", "belief_date", "baptism_date", "baptism_place"),
}
LABELS = {"member_code":"Mã Tín Hữu", "full_name":"Họ tên", "gender":"Giới tính", "birth_date":"Ngày sinh",
          "address":"Địa chỉ", "phone":"Điện thoại", "email":"Email", "marital":"Hôn nhân",
          "belief_date":"Ngày tin Chúa", "baptism_date":"Ngày Báp-tem", "baptism_place":"Nơi Báp-tem",
          "state":"Trạng thái", "reason":"Nguyên nhân ngưng", "note":"Ghi chú ngưng", "new_believer":"Mới tin Chúa"}

class PersonForm(forms.Form):
    full_name = forms.CharField(label="Họ tên", max_length=250)
    gender = forms.ChoiceField(label="Giới tính", choices=[("male", "Nam"), ("female", "Nữ")])
    address = forms.CharField(label="Địa chỉ", max_length=500)
    birth_date = forms.DateField(label="Ngày sinh", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    phone = forms.CharField(label="Điện thoại", max_length=50, required=False)
    email = forms.EmailField(label="Email", required=False)
    marital = forms.CharField(label="Tình trạng hôn nhân", max_length=100, required=False)
    belief_date = forms.DateField(label="Ngày tin Chúa", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    baptism_date = forms.DateField(label="Ngày Báp-tem", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    baptism_place = forms.CharField(label="Nơi Báp-tem", max_length=250, required=False)
    state = forms.ChoiceField(label="Trạng thái", choices=MemberState._meta.get_field("state").choices, initial="active")
    effective_on = forms.DateField(label="Ngày hiệu lực", widget=forms.DateInput(attrs={"type":"date"}), initial=timezone.localdate)
    reason = forms.CharField(label="Nguyên nhân ngưng sinh hoạt", max_length=500, required=False)
    note = forms.CharField(label="Ghi chú ngưng sinh hoạt", max_length=1000, required=False, widget=forms.Textarea)
    new_believer = forms.BooleanField(label="Tín Hữu mới tin Chúa", required=False)

    def clean(self):
        d = super().clean()
        effective = d.get("effective_on")
        if effective and effective > timezone.localdate():
            raise ValidationError("Ngày hiệu lực không được ở tương lai.")
        for key in ("birth_date", "belief_date", "baptism_date"):
            if d.get(key) and d[key] > timezone.localdate():
                self.add_error(key, "Ngày không được ở tương lai.")
        if d.get("birth_date") and effective and d["birth_date"] > effective:
            self.add_error("birth_date", "Ngày sinh sau ngày hiệu lực.")
        if d.get("state") == "inactive" and not d.get("reason"):
            self.add_error("reason", "Cần ghi nguyên nhân ngưng sinh hoạt.")
        if d.get("state") != "inactive" and (d.get("reason") or d.get("note")):
            raise ValidationError("Nguyên nhân và ghi chú ngưng chỉ dùng khi Ngưng sinh hoạt.")
        if d.get("new_believer") and not d.get("belief_date"):
            self.add_error("belief_date", "Cần ghi ngày cầu nguyện tin Chúa.")
        return d


def allowed(principal, action, field=""):
    return permission_tuple_exists(principal, Scope("church", principal.tenant_id), action, field)


def phone_key(value):
    return re.sub(r"[\s().-]", "", value).casefold()


def duplicates(tenant_id, d):
    name = normalize_identity(d["full_name"])
    address = normalize_identity(d["address"])
    phone = phone_key(d["phone"])
    rows = Person.objects.filter(tenant_id=tenant_id).filter(Q(normalized_name=name) | (Q(normalized_phone=phone) if phone else Q(pk__in=[]))).order_by("pk")
    result = []
    for p in rows:
        same_name = p.normalized_name == name
        signals = []
        if same_name and d["birth_date"] and p.birth_date == d["birth_date"]:
            signals.append("name_birth")
        if phone and p.normalized_phone == phone:
            signals.append("phone")
        if same_name and address and p.normalized_address == address:
            signals.append("name_address")
        if same_name:
            signals.append("name")
        if signals:
            result.append((p.pk, signals))
    return result


def encode(value):
    return value.isoformat() if isinstance(value, date) else value


def digest_data(d, candidates):
    return hashlib.sha256(json.dumps([d, candidates], default=encode, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def clean_intake(principal, data):
    d = clean_fields(PersonForm(data), data)
    # Explicit create is necessary; independent field grants are required
    # to submit restricted spiritual/state-reason information.
    if not allowed(principal, "person.view", "identity"):
        raise PermissionDenied()
    if (d["state"] != "active" and not allowed(principal, "person.edit_state", "state")) or (
            (d["reason"] or d["note"]) and not allowed(principal, "person.edit_state", "state_reason")):
        raise PermissionDenied()
    if any(d[k] for k in (*FIELDS["spiritual"], "new_believer")) and not allowed(principal, "person.edit_spiritual", "spiritual"):
        raise PermissionDenied()
    return d


def preview_intake(raw, data):
    with authorized(raw, ["person.create"]) as (principal, _):
        d = clean_intake(principal, data)
        candidates = duplicates(principal.tenant_id, d)
        # Do not return candidate identities, contact data, or counts.
        token = signing.dumps({"tenant": principal.tenant_id, "actor": principal.account_id,
            "digest": digest_data(d, candidates)}, salt="person-intake")
        return {"token": token, "suspected": bool(candidates)}


def age_at(birth, effective):
    if not birth or birth > effective:
        return None
    return effective.year - birth.year - ((effective.month, effective.day) < (birth.month, birth.day))


def allocate_initial(principal, person, effective):
    age = age_at(person.birth_date, effective)
    department = select_department(principal.tenant_id, age)
    if department is None:
        return "missing_birth" if age is None else "missing_configuration"
    BnMembership.objects.create(tenant_id=principal.tenant_id, person=person, department_id=department,
        kind="primary", valid_from=effective, actor_id=principal.account_id)
    subgroup = select_subgroup(principal.tenant_id, department, age)
    if subgroup:
        SubgroupMembership.objects.create(tenant_id=principal.tenant_id, person=person,
            department_id=department, subgroup_id=subgroup, valid_from=effective, actor_id=principal.account_id)
    return ""


def confirm_intake(raw, data, token, different_person=False):
    with authorized(raw, ["person.create"]) as (principal, _):
        d = clean_intake(principal, data)
        candidates = duplicates(principal.tenant_id, d)
        try:
            proof = signing.loads(token, salt="person-intake", max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.") from exc
        if proof != {"tenant":principal.tenant_id, "actor":principal.account_id, "digest":digest_data(d, candidates)}:
            raise ValidationError("Thông tin đã thay đổi. Cần xem trước lại.")
        if candidates and not different_person:
            raise ValidationError("Cần xác minh là người khác hoặc tái sử dụng hồ sơ đã có.")
        effective = d["effective_on"]
        data_fields = {k:d[k] for k in ("full_name", "gender", "birth_date", "address", "phone", "email",
            "marital", "belief_date", "baptism_date", "baptism_place")}
        person = Person.objects.create(tenant_id=principal.tenant_id,
            member_code="TH-" + uuid.uuid4().hex.upper(), normalized_name=normalize_identity(d["full_name"]),
            normalized_address=normalize_identity(d["address"]), normalized_phone=phone_key(d["phone"]), **data_fields)
        common = {"tenant_id":principal.tenant_id, "person":person, "actor_id":principal.account_id, "valid_from":effective}
        PersonCapacity.objects.create(**common, kind="official")
        MemberState.objects.create(**common, state=d["state"], reason=d["reason"], note=d["note"])
        if d["new_believer"]:
            NewBelieverPeriod.objects.create(**common)
        warning = allocate_initial(principal, person, effective) if d["state"] == "active" else ""
        PersonVersion.objects.create(tenant_id=principal.tenant_id, person=person, actor_id=principal.account_id,
            action="intake", effective_on=effective, sequence=1, before={},
            after={**{k:encode(v) for k,v in data_fields.items()}, "state":d["state"], "reason":d["reason"],
                   "note":d["note"], "new_believer":d["new_believer"], "allocation_warning":warning})
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="person.create", object_kind="person", object_id=str(person.pk), result="success",
            before={}, after={"member_code":person.member_code, "allocation_warning":warning,
                             "different_person_confirmed":bool(candidates and different_person)})
        return person.pk


def official_query(principal):
    return Person.objects.filter(tenant_id=principal.tenant_id,
        pk__in=PersonCapacity.objects.filter(tenant_id=principal.tenant_id, kind="official",
            valid_to__isnull=True).values("person_id"))


def list_people(raw, query, state, page):
    with authorized(raw, []) as (principal, _):
        if not allowed(principal, "person.view", "identity") or not allowed(principal, "person.view", "state"):
            raise PermissionDenied()
        if state not in ("active", "inactive", "deceased"):
            state = "active"
        rows = official_query(principal).filter(pk__in=MemberState.objects.filter(state=state,
            valid_to__isnull=True).values("person_id"))
        search = allowed(principal, "person.search", "identity")
        query = query.strip()[:200]
        if query:
            if not search:
                raise PermissionDenied()
            rows = rows.filter(Q(normalized_name__contains=normalize_identity(query)) | Q(member_code__icontains=query))
        result = Paginator(rows.order_by("normalized_name", "pk").values("pk", "member_code", "full_name"), 50).get_page(page)
        result.object_list = list(result.object_list)
        return {"page":result, "state":state, "query":query, "can_search":search, "can_create":allowed(principal,"person.create")}


def person_detail(raw, person_id):
    with authorized(raw, []) as (principal, _):
        if not any(allowed(principal,"person.view",field) for field in (*FIELDS, "state", "state_reason")):
            raise PermissionDenied()
        p = official_query(principal).filter(pk=person_id).first()
        if not p:
            raise PermissionDenied()
        result = []
        for group, fields in FIELDS.items():
            if allowed(principal,"person.view",group):
                result.extend((LABELS[k], ("Nam" if p.gender=="male" else "Nữ") if k=="gender" else getattr(p,k)) for k in fields)
        if allowed(principal,"person.view","spiritual"):
            result.append((LABELS["new_believer"],"Có" if NewBelieverPeriod.objects.filter(person=p,valid_to__isnull=True).exists() else "Không"))
        if allowed(principal,"person.view","state"):
            state = MemberState.objects.get(person=p,valid_to__isnull=True)
            result.append((LABELS["state"],state.get_state_display()))
            if allowed(principal,"person.view","state_reason"):
                result.extend(((LABELS["reason"],state.reason),(LABELS["note"],state.note)))
            warning = state.state=="active" and not BnMembership.objects.filter(person=p,kind="primary",valid_to__isnull=True).exists()
        else:
            warning = False
        return {"fields":result,"warning":warning}
