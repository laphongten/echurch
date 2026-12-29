"""Official person intake and church-scope field projection.

Relationship changes, external intake, merge, and state transitions are
separate services; no arbitrary model updates from a client.
"""
import hashlib
import json
import re
import uuid
from datetime import date
from urllib.parse import urlencode

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from accounts.security import normalize_identity
from .departments import select_department, select_subgroup, version_for
from .models import (Person, PersonCapacity, MemberState, PersonVersion, NewBelieverPeriod,
                     BnMembership, SubgroupMembership, CpMembership, AuditEvent, OrganizationUnit, Subgroup)
from .organization import authorized, clean_fields, visible_units
from .access import effective_grants
from .models import GroupPermission, Tenant
from .scope_policy import Scope, permission_tuple_exists
from . import member_catalogs as catalogs

CIRCUMSTANCES = {
    "elderly_alone": "Người già neo đơn",
    "hardship": "Hoàn cảnh khó khăn",
    "chronic_illness": "Bệnh tật lâu ngày",
}
MARITAL_CHOICES = (("", "—"), ("Độc thân", "Độc thân"), ("Đã kết hôn", "Đã kết hôn"),
                   ("Ly hôn", "Ly hôn"), ("Góa", "Góa"))

FIELDS = {
    "identity": ("member_code", "full_name", "gender", "birth_date", "occupation"),
    "contact": ("address", "phone", "email"),
    "spiritual": ("marital", "belief_date", "baptism_date", "baptism_place", "baptism_status", "family_condition", *CIRCUMSTANCES),
}
LABELS = {"capacity":"Tư cách", "external_church":"Hội Thánh trực thuộc", "external_note":"Ghi chú hồ sơ bổ sung", "merged_code":"Mã hồ sơ hợp nhất", "member_code":"Mã Tín Hữu", "full_name":"Họ tên", "gender":"Giới tính", "birth_date":"Ngày sinh",
          "address":"Địa chỉ", "phone":"Điện thoại", "email":"Email", "marital":"Hôn nhân",
          "belief_date":"Ngày tin Chúa", "baptism_date":"Ngày Báp-tem", "baptism_place":"Nơi Báp-tem",
          "chi_phai":"Chi Phái", "ban_con":"Ban con", "phu_nu":"Phụ Nữ bổ sung", "state":"Trạng thái", "reason":"Nguyên nhân ngưng", "note":"Ghi chú ngưng", "new_believer":"Mới tin Chúa"}

LABELS.update(CIRCUMSTANCES)
LABELS.update(occupation="Nghề nghiệp",family_condition="Hoàn cảnh gia đình",baptism_status="Cơ cấu tín hữu")


class PersonForm(forms.Form):
    full_name = forms.CharField(label="Họ tên", max_length=250)
    gender = forms.ChoiceField(label="Giới tính", choices=[("male", "Nam"), ("female", "Nữ")])
    address = forms.CharField(label="Địa chỉ", max_length=500)
    birth_date = forms.DateField(label="Ngày sinh", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    phone = forms.CharField(label="Điện thoại", max_length=50, required=False)
    email = forms.EmailField(label="Email", required=False)
    marital = forms.CharField(label="Tình trạng hôn nhân", max_length=100, required=False,
                              widget=forms.Select(choices=MARITAL_CHOICES))
    occupation = forms.CharField(label="Nghề nghiệp",max_length=100,required=False)
    family_condition = forms.CharField(label="Hoàn cảnh gia đình",max_length=100,required=False)
    baptism_status = forms.ChoiceField(label="Cơ cấu tín hữu",choices=[("","—"),("yes","Đã Báp-têm"),("no","Chưa Báp-têm"),("unknown","Chưa cập nhật")], required=False)
    elderly_alone = forms.BooleanField(label=CIRCUMSTANCES["elderly_alone"], required=False)
    hardship = forms.BooleanField(label=CIRCUMSTANCES["hardship"], required=False)
    chronic_illness = forms.BooleanField(label=CIRCUMSTANCES["chronic_illness"], required=False)
    belief_date = forms.DateField(label="Ngày tin Chúa", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    baptism_date = forms.DateField(label="Ngày Báp-tem", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    baptism_place = forms.CharField(label="Nơi Báp-tem", max_length=250, required=False)
    state = forms.ChoiceField(label="Trạng thái", choices=MemberState._meta.get_field("state").choices, initial="active")
    effective_on = forms.DateField(label="Ngày hiệu lực", widget=forms.DateInput(attrs={"type":"date"}), initial=timezone.localdate)
    reason = forms.CharField(label="Nguyên nhân ngưng sinh hoạt", max_length=500, required=False)
    note = forms.CharField(label="Ghi chú ngưng sinh hoạt", max_length=1000, required=False, widget=forms.Textarea)
    new_believer = forms.BooleanField(label="Tín Hữu mới tin Chúa", required=False)
    branch = forms.ChoiceField(label="Chi Phái", required=False)

    def __init__(self, *args, branches=None, catalog_config=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch"].choices = [("", "Ngoài Chi Phái"), *((str(pk), name) for pk, name in (branches or []))]
        if branches is None:
            self.fields["branch"].widget = forms.HiddenInput()
        self.catalog_config = catalog_config
        if catalog_config is not None:
            self.fields["marital"].widget.choices = [("", "—"), *catalogs.choices(catalog_config, "marital", retain=self.initial.get("marital"))]
            self.fields["state"].choices = catalogs.choices(catalog_config, "status", retain=self.initial.get("state"))
            self.fields["baptism_status"].choices = [("","—"),*catalogs.choices(catalog_config,"structure",retain=self.initial.get("baptism_status"))]
            for field,key in (("occupation","occupation"),("family_condition","family")):
                options=catalogs.choices(catalog_config,key,retain=self.initial.get(field))
                if options or key in catalog_config:
                    self.fields[field].widget=forms.Select(choices=[("","—"),*options])
            for key in CIRCUMSTANCES:
                choices = dict(catalogs.choices(catalog_config, "special", retain=key if self.initial.get(key) else None))
                if key in choices:
                    self.fields[key].label = choices[key]
                else:
                    self.fields[key].disabled = True
                    self.fields[key].widget = forms.HiddenInput()
            reasons = catalogs.choices(catalog_config,"pauseReason",retain=self.initial.get("reason"))
            if reasons or "pauseReason" in catalog_config:
                self.fields["reason"].widget = forms.Select(choices=[("","—"),*reasons])
        # Keep legacy values editable without presenting "Chưa khai" as a status.
        marital = self.initial.get("marital")
        if catalog_config is None and marital and marital not in dict(MARITAL_CHOICES):
            if "chưa khai" in marital.casefold():
                self.initial["marital"] = ""
            else:
                self.fields["marital"].widget.choices = (*MARITAL_CHOICES, (marital, marital))

    def clean_marital(self):
        value = self.cleaned_data["marital"]
        if "chưa khai" in value.casefold():
            return ""
        if value and self.catalog_config is not None and "marital" in self.catalog_config and value not in dict(self.fields["marital"].widget.choices):
            raise ValidationError("Tùy chọn hôn nhân không còn khả dụng.")
        return value

    def clean_occupation(self):
        return self._configured_text("occupation")
    def clean_family_condition(self):
        return self._configured_text("family_condition")
    def _configured_text(self,field):
        value=self.cleaned_data[field]
        widget=self.fields[field].widget
        if value and isinstance(widget,forms.Select) and value not in dict(widget.choices):
            raise ValidationError("Tùy chọn không còn khả dụng.")
        return value

    def clean_reason(self):
        value = self.cleaned_data["reason"]
        if value and self.catalog_config is not None and isinstance(self.fields["reason"].widget,forms.Select):
            if value not in dict(self.fields["reason"].widget.choices):
                raise ValidationError("Lý do ngưng sinh hoạt không còn khả dụng.")
        return value

    def clean(self):
        d = super().clean()
        if d.get("baptism_date") and d.get("baptism_status")=="no":
            self.add_error("baptism_status","Không thể chọn chưa Báp-têm nếu đã có ngày Báp-têm.")
        if d.get("baptism_date") and "baptism_status" in d:
            d["baptism_status"]="yes"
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
        return d


class IntakeForm(PersonForm):
    family_mode = forms.ChoiceField(label="Gia đình", choices=[
        ("new", "Tạo gia đình mới (người đại diện)"),
        ("existing", "Thêm vào gia đình hiện có"),
        ("", "Chưa liên kết gia đình"),
    ], required=False, initial="new")
    family_id = forms.ChoiceField(label="Gia đình hiện có", required=False)
    relationship = forms.ChoiceField(label="Quan hệ với người đại diện", required=False)
    own_branch = forms.BooleanField(label="Sử dụng Chi Phái riêng (kể cả Ngoài Chi Phái)", required=False)

    def __init__(self, *args, family_choices=None, relationship_catalog="relation", **kwargs):
        super().__init__(*args, **kwargs)
        from .families import RELATIONS
        self.fields["family_id"].choices = [("", "—"), *(family_choices or [])]
        self.fields["relationship"].choices = [("", "—"), *(catalogs.choices(self.catalog_config,relationship_catalog) if self.catalog_config is not None else ((k,v) for k,v in RELATIONS.items() if k!="representative"))]
        self.fields["address"].required = False
        self.fields["address"].help_text = "Để trống khi dùng địa chỉ của người đại diện gia đình."
        self.fields["phone"].help_text = "Để trống nếu dùng điện thoại của người đại diện gia đình."
        self.fields["branch"].help_text = "Để trống để kế thừa Chi Phái khi thêm vào gia đình."
        if kwargs.get("branches") is None:
            self.fields["own_branch"].widget = forms.HiddenInput()

    def clean(self):
        d = super().clean()
        if d.get("family_mode") == "existing":
            if not d.get("family_id") or not d.get("relationship"):
                raise ValidationError("Chọn gia đình và quan hệ với người đại diện.")
        else:
            if not d.get("address"):
                self.add_error("address", "Cần nhập địa chỉ.")
            if d.get("family_id") or d.get("relationship") or d.get("own_branch"):
                raise ValidationError("Thông tin gia đình không phù hợp.")
            if d.get("family_mode") == "new" and d.get("state") == "deceased":
                raise ValidationError("Người đại diện không được ở trạng thái Qua đời.")
        return d


def intake_families(principal):
    from .families import can_manage
    from .models import Family
    if not can_manage(principal) or not allowed(principal, "person.view", "contact"):
        return None
    return [(str(pk), f"{name} — {code}") for pk, name, code in
            Family.objects.filter(tenant_id=principal.tenant_id, closed_on__isnull=True,
                familyrepresentative__valid_to__isnull=True,
                familyrepresentative__member__valid_to__isnull=True)
            .exclude(familyrepresentative__isnull=True).distinct().order_by("name", "pk")
            .values_list("pk", "name", "code")]


def allowed(principal, action, field=""):
    return permission_tuple_exists(principal, Scope("church", principal.tenant_id), action, field)


def cp_scope_ids(principal, action, field=""):
    """Only live grants for active CPs; no inference from other unit types."""
    groups = GroupPermission.objects.filter(tenant_id=principal.tenant_id,
        action_code=action, field_group=field).values("group_id")
    ids = effective_grants(principal.tenant_id, principal.member_id, timezone.now()).filter(
        scope_type="unit", group__scope_types__contains=["unit"], group_id__in=groups
    ).values("scope_unit_id")
    return set(OrganizationUnit.objects.filter(tenant_id=principal.tenant_id, kind="cp",
        active=True, pk__in=ids).values_list("pk", flat=True))


def bn_scope_ids(principal, action, field=""):
    groups = GroupPermission.objects.filter(tenant_id=principal.tenant_id,
        action_code=action, field_group=field).values("group_id")
    ids = effective_grants(principal.tenant_id, principal.member_id, timezone.now()).filter(
        scope_type="unit", group__scope_types__contains=["unit"], group_id__in=groups
    ).values("scope_unit_id")
    return set(OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,kind="bn",
        active=True,pk__in=ids).values_list("pk",flat=True))


def current_bn_ids(person):
    return set(BnMembership.objects.filter(tenant_id=person.tenant_id,person=person,
        valid_to__isnull=True,department__active=True).values_list("department_id",flat=True))


def current_cp_id(person):
    return CpMembership.objects.filter(tenant_id=person.tenant_id, person=person,
        valid_to__isnull=True, branch__active=True).values_list("branch_id", flat=True).first()


def base_scope_ids(principal, person, requirements):
    """Current HN/DN relationships, all required tuples at one unit."""
    from .models import BaseAttendance
    ids = BaseAttendance.objects.filter(tenant_id=principal.tenant_id, person=person,
        valid_to__isnull=True, unit__active=True, unit__kind__in=("hn","dn")).values_list("unit_id",flat=True)
    required = [("org.view",""),("person.view","identity"),("person.view","state"),*requirements]
    return {unit_id for unit_id in ids if all(permission_tuple_exists(
        principal,Scope("unit",unit_id),a,f) for a,f in required)}


def person_allowed(principal, person, action, field=""):
    if allowed(principal, action, field):
        return True
    branch = current_cp_id(person)
    if branch is not None and branch in cp_scope_ids(principal, action, field):
        return True
    return bool(current_bn_ids(person) & bn_scope_ids(principal,action,field)) or bool(base_scope_ids(principal,person,[(action,field)]))


def cp_list_scopes(principal):
    identity = cp_scope_ids(principal, "person.view", "identity")
    return identity & cp_scope_ids(principal, "person.view", "state") if identity else set()


def can_list_people(principal):
    return all(allowed(principal, "person.view", f) for f in ("identity", "state")) or bool(cp_list_scopes(principal))


def phone_key(value):
    return re.sub(r"[\s().-]", "", value).casefold()


def duplicates(tenant_id, d):
    name = normalize_identity(d["full_name"])
    address = normalize_identity(d["address"])
    phone = phone_key(d["phone"])
    rows = Person.objects.filter(tenant_id=tenant_id,pk__in=PersonCapacity.objects.filter(tenant_id=tenant_id,valid_to__isnull=True).values("person_id")).filter(Q(normalized_name=name) | (Q(normalized_phone=phone) if phone else Q(pk__in=[]))).order_by("pk")
    family_id = d.get("family_id")
    related = set()
    if family_id:
        from .models import FamilyMember
        related = set(FamilyMember.objects.filter(tenant_id=tenant_id, family_id=family_id,
            valid_to__isnull=True).values_list("person_id", flat=True))
    result = []
    for p in rows:
        same_name = p.normalized_name == name
        signals = []
        if same_name and d["birth_date"] and p.birth_date == d["birth_date"]:
            signals.append("name_birth")
        if phone and p.normalized_phone == phone and p.pk not in related:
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


def intake_branches(principal):
    if not (allowed(principal, "cp.allocate") and allowed(principal, "org.view")):
        return None
    return list(OrganizationUnit.objects.filter(tenant_id=principal.tenant_id, kind="cp", active=True)
                .order_by("name", "pk").values_list("pk", "name"))


def clean_intake(principal, data, *, relationship_catalog="relation"):
    branches = intake_branches(principal)
    config = catalogs.load(principal)
    if data.get("branch") and branches is None:
        raise PermissionDenied()
    family_fields = {"family_mode", "family_id", "relationship", "own_branch"}
    if family_fields.intersection(data):
        choices = intake_families(principal)
        if choices is None:
            raise PermissionDenied()
        d = clean_fields(IntakeForm(data, branches=branches, family_choices=choices, catalog_config=config, relationship_catalog=relationship_catalog), data)
        if d["family_mode"] == "existing":
            from .models import FamilyRepresentative
            rep = FamilyRepresentative.objects.filter(tenant_id=principal.tenant_id,
                family_id=d["family_id"], family__closed_on__isnull=True,
                valid_to__isnull=True, member__valid_to__isnull=True).select_related("member__person").first()
            if not rep:
                raise ValidationError("Gia đình chưa có người đại diện hợp lệ.")
            head = rep.member.person
            d["family_rep"] = rep.pk
            d["inherit_family_address"] = not bool(d["address"])
            d["address"] = d["address"] or head.address
            d["family_phone"] = head.phone
            if not d["own_branch"] and not d["branch"]:
                branch = current_cp_id(head)
                if branch is not None:
                    if branches is None or branch not in dict(branches):
                        raise PermissionDenied()
                    d["branch"] = str(branch)
    else:
        d = clean_fields(PersonForm(data, branches=branches, catalog_config=config), data)
    branch_id = int(d["branch"]) if d["branch"] else None
    d["branch"] = branch_id
    d["branch_name"] = dict(branches or []).get(branch_id, "Ngoài Chi Phái")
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
        result={"token":token,"suspected":bool(candidates),"branch_name":d["branch_name"]}
        if d.get("family_mode") and allowed(principal,"person.view","contact"):
            result.update(family_mode=d["family_mode"],address=d["address"],
                          inherited_phone=d.get("family_phone") if not d["phone"] else "")
        return result


def age_at(birth, effective):
    if not birth or birth > effective:
        return None
    return effective.year - birth.year - ((effective.month, effective.day) < (birth.month, birth.day))


def allocate_initial(principal, person, effective, sequence=1):
    age = age_at(person.birth_date, effective)
    current = version_for(principal.tenant_id, "current")
    department = select_department(principal.tenant_id, age) if current and effective >= current.effective_on else None
    if department is None:
        return "missing_birth" if age is None else "missing_configuration"
    BnMembership.objects.create(tenant_id=principal.tenant_id, person=person, department_id=department,
        kind="primary", valid_from=effective, from_sequence=sequence, actor_id=principal.account_id)
    subgroup = select_subgroup(principal.tenant_id, department, age)
    if subgroup:
        SubgroupMembership.objects.create(tenant_id=principal.tenant_id, person=person,
            department_id=department, subgroup_id=subgroup, valid_from=effective, from_sequence=sequence, actor_id=principal.account_id)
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
        return persist_intake(principal, d, bool(candidates and different_person))


def persist_intake(principal, d, different_person_confirmed=False):
    """Called only inside an authorized, locked tenant transaction."""
    effective = d["effective_on"]
    data_fields = {k:d[k] for k in ("full_name", "gender", "birth_date", "address", "phone", "email",
        "marital", "belief_date", "baptism_date", "baptism_place", "occupation","baptism_status","family_condition", *CIRCUMSTANCES)}
    person = Person.objects.create(tenant_id=principal.tenant_id,
        member_code="TH-" + uuid.uuid4().hex.upper(), normalized_name=normalize_identity(d["full_name"]),
        normalized_address=normalize_identity(d["address"]), normalized_phone=phone_key(d["phone"]),
        inherit_family_address=d.get("inherit_family_address", False), **data_fields)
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
                         "different_person_confirmed":different_person_confirmed})
    if d["branch"] is not None:
        # Same transaction as intake, using the existing CP event writer.
        # Sequence 2 records the initial allocation after the intake event.
        from .chi_phai import persist_move
        persist_move(principal, person, None, d["branch"], effective, 2, "cp.allocate",
                     {"old":None, "new":d["branch"], "old_name":"Ngoài Chi Phái",
                      "new_name":d["branch_name"]})
    if d.get("family_mode") in ("new", "existing"):
        from .families import add_intake_member
        add_intake_member(principal, person, d)
    return person.pk


def household_contacts(principal, ids, *, church_contact=False, contact_units=()):
    """Return current representatives' contact only within the authorized contact scope."""
    from .models import FamilyMember, FamilyRepresentative
    links = dict(FamilyMember.objects.filter(tenant_id=principal.tenant_id,
        person_id__in=ids, valid_to__isnull=True, family__closed_on__isnull=True)
        .values_list("person_id", "family_id"))
    reps = FamilyRepresentative.objects.filter(tenant_id=principal.tenant_id,
        family_id__in=set(links.values()), valid_to__isnull=True, member__valid_to__isnull=True)
    if not church_contact:
        allowed_ids = CpMembership.objects.filter(tenant_id=principal.tenant_id,
            valid_to__isnull=True, branch_id__in=contact_units).values("person_id")
        reps = reps.filter(member__person_id__in=allowed_ids)
    by_family = {fid: (pid, address, phone) for fid, pid, address, phone in
        reps.values_list("family_id", "member__person_id", "member__person__address", "member__person__phone")}
    return {pid: by_family[fid] for pid, fid in links.items()
            if fid in by_family and by_family[fid][0] != pid}


def official_query(principal):
    # Correlate on the current-capacity person key (unique partial index).
    # Preserve tenant and capacity predicates, without projecting history rows.
    return Person.objects.filter(tenant_id=principal.tenant_id).filter(
        Exists(PersonCapacity.objects.filter(tenant_id=principal.tenant_id,
            person_id=OuterRef("pk"), kind="official", valid_to__isnull=True)))


def current_official_query(principal, state):
    return official_query(principal).filter(Exists(MemberState.objects.filter(
        tenant_id=principal.tenant_id, person_id=OuterRef("pk"), state=state, valid_to__isnull=True)))


def parse_age_bound(value):
    if value == "":
        return None
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal() or len(value) > 4:
        raise ValidationError("Tuổi phải là số nguyên không âm.")
    return int(value)


def birth_cutoff(today, age):
    year = today.year - age
    if year < 1:
        return None
    try:
        return today.replace(year=year)
    except ValueError:
        # 29 February -> 28 February in a non-leap birth year.
        return today.replace(year=year, day=28)


EXPORT_LIMIT = 20000


def export_permissions(principal, church_list, scoped):
    required = ("", "identity", "state")
    church = church_list and all(allowed(principal, "report.export", field) for field in required)
    # Once the intersection is empty, further permission queries cannot
    # add a unit. Do not change the exact tuple checks on surviving units.
    units = set(scoped)
    for field in required:
        if not units:
            break
        units &= cp_scope_ids(principal, "report.export", field)
    return church, units


def filter_values(value):
    """Canonical selections; legacy single values and comma-separated URLs work."""
    if not isinstance(value, str) or len(value) > 4096:
        raise ValidationError("Bộ lọc không hợp lệ.")
    values = list(dict.fromkeys(value.split(","))) if value else []
    if any(not v or v.strip() != v for v in values):
        raise ValidationError("Bộ lọc không hợp lệ.")
    return values


def list_people(raw, query, state, page, branch="", *, gender="", age_min="", age_max="", department="", new_believer="", circumstance="", marital="", structure="", faith="", family="", occupation="", relation="", contact="", roles="", missing="", quick="", _export=False):

    with authorized(raw, []) as (principal, _):
        church_list = all(allowed(principal, "person.view", f) for f in ("identity", "state"))
        scoped = cp_list_scopes(principal)
        if not church_list and not scoped:
            raise PermissionDenied()
        export_church, export_units = export_permissions(principal, church_list, scoped)
        can_export = bool(export_church or export_units)
        if _export:
            if not can_export:
                raise PermissionDenied()
            from .context import admit_excel_work
            admit_excel_work()
            # Restrict the base row set before any filters or counts.
            church_list, scoped = export_church, export_units
            initial_grants = set(effective_grants(principal.tenant_id, principal.member_id, timezone.now()).values_list("pk", flat=True))
        config = catalogs.load(principal)
        states = filter_values(state or "active")
        labels = dict(MemberState._meta.get_field("state").choices)
        if not states or any(v not in labels for v in states):
            raise ValidationError("Trạng thái không hợp lệ.")
        state = ",".join(states)
        current = CpMembership.objects.filter(tenant_id=principal.tenant_id, valid_to__isnull=True)
        state_rows = MemberState.objects.filter(tenant_id=principal.tenant_id, valid_to__isnull=True)
        rows = official_query(principal).filter(Exists(state_rows.filter(person_id=OuterRef("pk"), state__in=states)))
        if not church_list:
            rows = rows.filter(pk__in=current.filter(branch_id__in=scoped).values("person_id"))
        church_org = allowed(principal, "org.view")
        visible = OrganizationUnit.objects.filter(tenant_id=principal.tenant_id, kind="cp")
        if not church_org:
            visible = visible.filter(pk__in=cp_scope_ids(principal, "org.view"))
        if not church_list:
            visible = visible.filter(pk__in=scoped)
        if _export and not export_church:
            # Scope-level export cannot borrow organization view from an
            # unrelated unit or the church scope.
            visible = visible.filter(pk__in=cp_scope_ids(principal, "org.view"))
        branch_rows = list(visible.order_by("name", "pk").values_list("pk", "name", "active"))
        branches = [(pk, name) for pk, name, _active in branch_rows]
        selected_branches = filter_values(branch)
        if selected_branches:
            known = {str(pk): pk for pk, _name in branches}
            if any(v not in known and v != "outside" for v in selected_branches):
                raise PermissionDenied()
            predicate = Q(pk__in=current.filter(branch_id__in=[known[v] for v in selected_branches if v in known]).values("person_id"))
            if "outside" in selected_branches:
                if not (church_list and church_org):
                    raise PermissionDenied()
                predicate |= ~Q(pk__in=current.values("person_id"))
            rows = rows.filter(predicate)
        branch = ",".join(selected_branches)
        church_search = church_list and allowed(principal, "person.search", "identity")
        search_scopes = scoped & cp_scope_ids(principal, "person.search", "identity") if scoped else set()
        search = church_search or bool(search_scopes)
        query = query.strip()[:200]
        if query:
            if not search:
                raise PermissionDenied()
            if not church_search:
                rows = rows.filter(pk__in=current.filter(branch_id__in=search_scopes).values("person_id"))
            predicate = Q(normalized_name__contains=normalize_identity(query)) | Q(member_code__icontains=query)
            if church_search:
                from .models import PersonMerge
                predicate |= Q(pk__in=PersonMerge.objects.filter(tenant_id=principal.tenant_id,duplicate__member_code__iexact=query).values("canonical_id"))
            rows = rows.filter(predicate)
        # Filtering is an information disclosure too. Restrict to the
        # same scope with field view/search permission before counting.
        def field_filter(group):
            church = church_list and allowed(principal, "person.view", group) and allowed(principal, "person.search", group)
            units = scoped & cp_scope_ids(principal, "person.view", group) if scoped else set()
            if units:
                units &= cp_scope_ids(principal, "person.search", group)
            return church, units

        def restrict(rows, permission):
            church, units = permission
            if not church and not units:
                raise PermissionDenied()
            return rows if church else rows.filter(pk__in=current.filter(branch_id__in=units).values("person_id"))

        identity_filter = field_filter("identity")
        spiritual_filter = field_filter("spiritual")
        if _export:
            spiritual_filter = (spiritual_filter[0] and allowed(principal, "report.export", "spiritual"),
                                spiritual_filter[1] & cp_scope_ids(principal, "report.export", "spiritual"))
        genders = filter_values(gender)
        gender = ",".join(genders)
        if gender or age_min or age_max:
            rows = restrict(rows, identity_filter)
            if any(v not in ("male", "female") for v in genders):
                raise ValidationError("Giới tính không hợp lệ.")
            if genders:
                rows = rows.filter(gender__in=genders)
            lower, upper = parse_age_bound(age_min), parse_age_bound(age_max)
            if lower is not None and upper is not None and lower > upper:
                raise ValidationError("Tuổi tối thiểu không được lớn hơn tuổi tối đa.")
            today = timezone.localdate()
            rows = rows.filter(birth_date__isnull=False, birth_date__lte=today) if lower is not None or upper is not None else rows
            if lower is not None:
                cutoff = birth_cutoff(today, lower)
                rows = rows.filter(birth_date__lte=cutoff) if cutoff else rows.none()
            if upper is not None:
                cutoff = birth_cutoff(today, upper + 1)
                if cutoff:
                    rows = rows.filter(birth_date__gt=cutoff)
        believer_rows = NewBelieverPeriod.objects.filter(tenant_id=principal.tenant_id, valid_to__isnull=True)
        believer_choices = filter_values(new_believer)
        new_believer = ",".join(believer_choices)
        if believer_choices:
            rows = restrict(rows, spiritual_filter)
            if any(v not in ("yes", "no") for v in believer_choices):
                raise ValidationError("Phân loại mới tin Chúa không hợp lệ.")
            ids = believer_rows.values("person_id")
            if len(believer_choices) == 1:
                rows = rows.filter(pk__in=ids) if believer_choices[0] == "yes" else rows.exclude(pk__in=ids)
        if circumstance:
            rows = restrict(rows, spiritual_filter)
            if circumstance not in CIRCUMSTANCES:
                raise ValidationError("Hoàn cảnh đặc biệt không hợp lệ.")
            rows = rows.filter(**{circumstance: True})
        # A CP organization grant alone must not disclose another unit's
        # identity. Resolve BN visibility separately from person-row access.
        department_query = visible_units(principal).filter(kind="bn")
        if _export:
            # BN export will be extended when BN row scope is implemented.
            # A grant to export a CP is not permission to export BN records.
            if not (export_church and church_org):
                department_query = department_query.none()
        departments = list(department_query.order_by("name", "pk").values_list("pk", "name"))
        department_map = dict(departments)
        bn = BnMembership.objects.filter(tenant_id=principal.tenant_id, valid_to__isnull=True,
                                        department_id__in=department_map)
        selected_departments = filter_values(department)
        department = ",".join(selected_departments)
        if selected_departments:
            known = {str(pk): pk for pk in department_map}
            if any(v not in known for v in selected_departments):
                raise PermissionDenied()
            rows = rows.filter(pk__in=bn.filter(department_id__in=[known[v] for v in selected_departments]).values("person_id"))

        from .member_directory import apply as apply_catalog_filters
        extra_filters={"marital":marital,"structure":structure,"faith":faith,"family":family,"occupation":occupation,
                       "relation":relation,"contact":contact,"roles":roles,"missing":missing,"quick":quick}
        rows,catalog_filters=apply_catalog_filters(principal,rows,config,extra_filters,church_list,_export)
        # Project only the current page. Use batch queries, not per-person
        # lookups, and never return unprojected contact or spiritual values.
        values = rows.order_by("normalized_name", "pk").values(
            "pk", "member_code", "full_name", "gender", "birth_date", "address", "phone", "inherit_family_address")
        if _export:
            raw_rows = list(values[:EXPORT_LIMIT + 1])
            if len(raw_rows) > EXPORT_LIMIT:
                raise ValidationError("Danh sách vượt 20.000 dòng. Hãy thu hẹp bộ lọc.")
            result = None
        else:
            result = Paginator(values, 50).get_page(page)
            raw_rows = list(result.object_list)
        ids = [row["pk"] for row in raw_rows]
        state_by_person = dict(state_rows.filter(person_id__in=ids).values_list("person_id", "state"))
        branch_by_person = dict(current.filter(person_id__in=ids).values_list("person_id", "branch_id"))
        branch_names = dict(branches)
        contact_church = allowed(principal, "person.view", "contact")
        contact_units = cp_scope_ids(principal, "person.view", "contact")
        spiritual_church = allowed(principal, "person.view", "spiritual")
        spiritual_units = cp_scope_ids(principal, "person.view", "spiritual")
        if _export:
            contact_church = export_church and contact_church and allowed(principal, "report.export", "contact")
            contact_units &= export_units & cp_scope_ids(principal, "report.export", "contact")
            spiritual_church = export_church and spiritual_church and allowed(principal, "report.export", "spiritual")
            spiritual_units &= export_units & cp_scope_ids(principal, "report.export", "spiritual")
        contact_ids = ids if contact_church else [pk for pk in ids if branch_by_person.get(pk) in contact_units]
        household = household_contacts(principal, contact_ids, church_contact=contact_church, contact_units=contact_units)
        # Only fetch spiritual data for page rows the actor may actually see.
        spiritual_ids = ids if spiritual_church else [
            pk for pk in ids if branch_by_person.get(pk) in spiritual_units
        ]
        special_by_person = {row["pk"]: ", ".join(label for key, label in CIRCUMSTANCES.items() if row[key])
                             for row in Person.objects.filter(tenant_id=principal.tenant_id, pk__in=spiritual_ids)
                             .values("pk", *CIRCUMSTANCES)}
        believer_ids = set(believer_rows.filter(person_id__in=spiritual_ids).values_list("person_id", flat=True)) if spiritual_ids else set()
        bn_names = {}
        for pid, did in bn.filter(person_id__in=ids).order_by("kind", "department_id").values_list("person_id", "department_id"):
            bn_names.setdefault(pid, []).append(department_map[did])
        today = timezone.localdate()
        projected = []
        for row in raw_rows:
            pk = row["pk"]
            cp_id = branch_by_person.get(pk)
            age = age_at(row["birth_date"], today)
            item = {"pk":pk, "member_code":row["member_code"], "full_name":row["full_name"],
                    "gender":"Nam" if row["gender"]=="male" else "Nữ",
                    "age":age, "state":labels.get(state_by_person.get(pk), "Không đủ dữ liệu"),
                    "branch_name":branch_names.get(cp_id, "Ngoài Chi Phái" if cp_id is None and church_org and church_list else "Ngoài phạm vi"),
                    "departments":", ".join(bn_names.get(pk, [])) or (
                        "Chưa phân Ban" if church_org and (not _export or export_church) else "Chưa có Ban được phép xem")}
            if contact_church or cp_id in contact_units:
                head = household.get(pk)
                address = head[1] if head and row["inherit_family_address"] else row["address"]
                phone = row["phone"] or (head[2] if head else "")
                item.update(address=address or "Chưa khai báo", phone=phone or "Chưa khai báo")
            if spiritual_church or cp_id in spiritual_units:
                item["new_believer"] = "Có" if pk in believer_ids else "Không"
                item["circumstance"] = special_by_person.get(pk) or "—"
            projected.append(item)
        if result is not None:
            result.object_list = projected
        filters = {"state":state, "q":query, "branch":branch, "gender":gender, "age_min":age_min,
                   "age_max":age_max, "department":department, "new_believer":new_believer, "circumstance":circumstance, **extra_filters}
        filter_query = urlencode({k:v for k,v in filters.items() if v != ""})
        if _export:
            from .member_xlsx import member_workbook
            columns = [("member_code", "Mã Tín Hữu"), ("full_name", "Họ tên"),
                       ("gender", "Giới tính"), ("age", "Tuổi"), ("state", "Trạng thái")]
            if branches or (export_church and church_org):
                columns.append(("branch_name", "Chi Phái"))
            if export_church and church_org:
                columns.append(("departments", "Ban Ngành"))
            if contact_church or export_units & contact_units:
                columns.extend((("address", "Địa chỉ"), ("phone", "Điện thoại")))
            if spiritual_church or export_units & spiritual_units:
                columns.extend((("new_believer", "Mới tin Chúa"), ("circumstance", "Hoàn cảnh đặc biệt")))
            full_scope = (export_church and (not query or church_search)
                          and (not (gender or age_min or age_max) or identity_filter[0])
                          and (not (new_believer or circumstance) or spiritual_filter[0]))
            scope_label = ("Toàn Hội Thánh theo bộ lọc" if full_scope
                           else "Phạm vi Chi Phái được cấp quyền (một phần)")
            branch_label = ", ".join("Ngoài Chi Phái" if v == "outside" else dict(branches)[int(v)]
                                     for v in selected_branches) or "Tất cả trong phạm vi"
            # No raw filter text or member details in audit metadata.
            safe_filters = {key: value for key, value in filters.items() if key != "q" and value != ""}
            meta = [("Hội Thánh", Tenant.objects.get(pk=principal.tenant_id).name),
                    ("Phạm vi", scope_label), ("Chi Phái", branch_label),
                    ("Thời điểm xuất", timezone.localtime().isoformat()),
                    ("Trạng thái", ", ".join(labels[v] for v in states)),
                    ("Bộ lọc", filter_query), ("Số dòng", len(projected)),
                    ("Lưu ý", "Ô trống: thiếu dữ liệu hoặc không được phép xuất; không gồm chức vụ.")]
            data = member_workbook(columns, projected, meta)
            if len(data) > 20 * 1024 * 1024:
                raise ValidationError("File vượt 20 MiB. Hãy thu hẹp bộ lọc.")
            # The tenant lock serializes grant mutation. Recheck natural grant
            # expiration before returning bytes as well; never serve a stale file.
            final_grants = set(effective_grants(principal.tenant_id, principal.member_id, timezone.now()).values_list("pk", flat=True))
            if not initial_grants.issubset(final_grants):
                raise PermissionDenied()
            AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
                action="report.export", object_kind="person_list", object_id=str(principal.tenant_id),
                result="success", after={"format":"xlsx", "scope":"church" if full_scope else "partial",
                    "cp_ids":sorted(export_units) if not full_scope else [], "filters":safe_filters,
                    "has_query":bool(query), "rows":len(projected), "fields":[key for key, _ in columns]})
            return data
        from .external_people import external_scope, promotion_allowed
        return {"page":result, "state":state, "query":query, "can_search":search,
                "pref_key":f"echurch:directory:{principal.tenant_id}:{principal.account_id}",
                "can_external":external_scope(principal,None) is not None or promotion_allowed(principal),
                "can_create":church_list and allowed(principal,"person.create"),
                "can_import":allowed(principal,"person.create") and allowed(principal,"person.import") and allowed(principal,"person.view","identity"),
                "can_org":bool(branches) or (church_list and church_org), "branches":branches, "branch":branch,
                "can_outside":church_list and church_org, "partial_scope":not church_list,
                "filters":filters, "filter_query":filter_query, "departments":departments, "can_export":can_export,
                "catalog_filters":[{"key":key,"title":catalogs.DEFINITIONS[key][1],"options":values,"selected":filter_values(extra_filters[key])} for key,values in catalog_filters.items() if values],
                "selected_filters": {"state": states, "branch": selected_branches, "gender": genders,
                                     "department": selected_departments, "new_believer": believer_choices},
                "state_options": catalogs.choices(config,"status"),
                "age_presets": catalogs.choices(config,"age"),
                "gender_options": [("male", "Nam"), ("female", "Nữ")],
                "believer_options": [("yes", "Tín Hữu mới tin Chúa"), ("no", "Không thuộc nhóm mới tin Chúa")],
                "can_filter_identity":bool(identity_filter[0] or identity_filter[1]),
                "can_filter_spiritual":bool(spiritual_filter[0] or spiritual_filter[1]), "circumstances":catalogs.choices(config,"special"),
                "show_contact":bool(contact_church or scoped & contact_units),
                "show_spiritual":bool(spiritual_church or scoped & spiritual_units),
                "active_branches":[(pk, name) for pk, name, active in branch_rows if active],
                "can_bulk_cp":church_list and church_org and (allowed(principal,"cp.transfer") or allowed(principal,"cp.allocate"))}


def person_detail(raw, person_id):
    with authorized(raw, []) as (principal, _):
        p = official_query(principal).filter(pk=person_id).first()
        if not p or not any(person_allowed(principal,p,"person.view",field) for field in (*FIELDS, "state", "state_reason")):
            raise PermissionDenied()
        result = []
        for group, fields in FIELDS.items():
            if person_allowed(principal,p,"person.view",group):
                if group == "contact":
                    head = household_contacts(principal, [p.pk],
                        church_contact=allowed(principal, "person.view", "contact"),
                        contact_units=cp_scope_ids(principal, "person.view", "contact")).get(p.pk)
                    contact = {"address": head[1] if head and p.inherit_family_address else p.address,
                               "phone": p.phone or (head[2] if head else ""), "email": p.email}
                    result.extend((LABELS[k], contact[k]) for k in fields)
                elif group == "spiritual":
                    result.extend((LABELS[k], dict(catalogs.choices(catalogs.load(principal),"marital",retain=p.marital)).get(p.marital,p.marital) if k=="marital" else getattr(p,k)) for k in fields if k not in CIRCUMSTANCES)
                    result.append(("Hoàn cảnh đặc biệt", ", ".join(label for key, label in CIRCUMSTANCES.items()
                        if getattr(p, key)) or "Không có khai báo"))
                else:
                    result.extend((LABELS[k], ("Nam" if p.gender=="male" else "Nữ") if k=="gender" else getattr(p,k)) for k in fields)
        if person_allowed(principal,p,"person.view","spiritual"):
            result.append((LABELS["new_believer"],"Có" if NewBelieverPeriod.objects.filter(person=p,valid_to__isnull=True).exists() else "Không"))
        if person_allowed(principal,p,"person.view","state"):
            state = MemberState.objects.get(person=p,valid_to__isnull=True)
            result.append((LABELS["state"],state.get_state_display()))
            if person_allowed(principal,p,"person.view","state_reason"):
                result.extend(((LABELS["reason"],state.reason),(LABELS["note"],state.note)))
            warning = allowed(principal,"person.view","state") and state.state=="active" and not BnMembership.objects.filter(person=p,kind="primary",valid_to__isnull=True).exists()
        else:
            warning = False
        can_branch = False
        branch_id = current_cp_id(p)
        church_org = allowed(principal,"org.view") and allowed(principal,"person.view","identity")
        cp_visible = branch_id is not None and branch_id in (
            cp_scope_ids(principal,"org.view") & cp_scope_ids(principal,"person.view","identity"))
        if church_org or cp_visible:
            cp = CpMembership.objects.filter(person=p, valid_to__isnull=True).select_related("branch").first()
            result.append(("Chi Phái", cp.branch.name if cp else "Ngoài Chi Phái"))
            can_branch = allowed(principal, "org.view") and allowed(principal, "person.view", "identity") and allowed(principal, "cp.transfer" if cp else "cp.allocate")
        if allowed(principal,"org.view") and allowed(principal,"person.view","identity"):
            departments = dict(BnMembership.objects.filter(tenant_id=principal.tenant_id,person=p,
                               valid_to__isnull=True).values_list("kind","department__name"))
            result.append(("Ban chính",departments.get("primary","Chưa phân Ban chính")))
            result.append(("Phụ Nữ bổ sung",departments.get("supplement","Không tham gia")))
        else:
            visible_bn = current_bn_ids(p) & bn_scope_ids(principal,"org.view") & bn_scope_ids(principal,"person.view","identity")
            for kind,name in BnMembership.objects.filter(tenant_id=principal.tenant_id,person=p,
                    department_id__in=visible_bn,valid_to__isnull=True).values_list("kind","department__name"):
                result.append(("Ban chính" if kind=="primary" else "Phụ Nữ bổ sung",name))
        from .department_members import history_scope, member_scope
        bn_history_links=[]
        bn_list_links=[]
        related_ids=BnMembership.objects.filter(tenant_id=principal.tenant_id,person=p).values("department_id")
        current_ids=current_bn_ids(p)
        for unit in OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,kind="bn",active=True,pk__in=related_ids):
            if history_scope(principal,unit) is not None:
                bn_history_links.append((unit.pk,unit.name))
            if unit.pk in current_ids and member_scope(principal,unit) is not None:
                bn_list_links.append((unit.pk,unit.name))
        from .external_people import demotion_allowed
        from .base_attendance import attendance_scope
        from .models import BaseAttendance
        base_links = [(u.pk,u.name) for u in OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,kind__in=("hn","dn"),active=True,pk__in=BaseAttendance.objects.filter(tenant_id=principal.tenant_id,person=p,valid_to__isnull=True).values("unit_id")) if attendance_scope(principal,u) is not None]
        from .families import reverse_lookup,church_view
        from .private_files import image_meta
        family=reverse_lookup(principal,p)
        photo=image_meta(principal,"person_photo",p.pk)
        from .person_merge import can_merge
        from .mistaken_records import can_delete
        from .models import PersonMerge
        aliases=list(PersonMerge.objects.filter(tenant_id=principal.tenant_id,canonical=p).values("duplicate_id","duplicate__member_code","effective_on")) if allowed(principal,"person.view","identity") and allowed(principal,"audit.view","history") else []
        return {"can_delete":can_delete(principal),"can_merge":can_merge(principal),"aliases":aliases,"photo":photo,"family":family,"can_family_list":church_view(principal),"base_links":base_links,"fields":result,"warning":warning,"person_id":p.pk, "can_branch":can_branch,
                "can_demote":demotion_allowed(principal) and current_state(p).state=="inactive",
                "bn_history_links":bn_history_links,"bn_list_links":bn_list_links,"can_people_list":can_list_people(principal),
                "edit_groups": [(key, label) for key, label in EDIT_LABELS.items() if can_edit_group(principal, key, p)],
                "can_history": bool(church_history_keys(principal) or cp_history_periods(principal,p.pk))}


EDIT_LABELS = {"identity":"Nhận dạng", "contact":"Liên hệ", "spiritual":"Thuộc linh / hôn nhân", "state":"Trạng thái"}
EDIT_ACTIONS = {"identity":"person.edit_identity", "contact":"person.edit_contact", "spiritual":"person.edit_spiritual", "state":"person.edit_state"}
EDIT_FIELDS = {"identity":("full_name","gender","birth_date","occupation"), "contact":FIELDS["contact"],
               "spiritual":(*FIELDS["spiritual"],"new_believer"), "state":("state","reason","note")}


def can_edit_group(principal, group, person=None):
    if group == "contact" and person is not None:
        if allowed(principal, "person.view", "contact") and allowed(principal, "person.edit_contact", "contact"):
            return True
        branch = current_cp_id(person)
        if branch is not None and branch in (cp_scope_ids(principal, "person.view", "contact") & cp_scope_ids(principal, "person.edit_contact", "contact")):
            return True
        return bool(current_bn_ids(person) & bn_scope_ids(principal,"person.view","contact") &
                    bn_scope_ids(principal,"person.edit_contact","contact")) or bool(base_scope_ids(principal,person,[("person.view","contact"),("person.edit_contact","contact")]))
    return (group in EDIT_ACTIONS and allowed(principal, "person.view", group)
            and allowed(principal, EDIT_ACTIONS[group], group)
            and (group != "state" or (allowed(principal,"person.view","state_reason")
                                      and allowed(principal,"person.edit_state","state_reason"))))


class PersonEditForm(PersonForm):
    correction_reason = forms.CharField(label="Căn cứ sửa sai (nếu có)", required=False, max_length=500)

    def __init__(self, *args, group, **kwargs):
        super().__init__(*args, **kwargs)
        if group not in EDIT_FIELDS:
            raise PermissionDenied()
        self.group = group
        keep = set(EDIT_FIELDS[group]) | {"effective_on", "correction_reason"}
        for field in list(self.fields):
            if field not in keep:
                del self.fields[field]

    def clean(self):
        return super().clean()


def current_state(person):
    return MemberState.objects.get(person=person, valid_to__isnull=True)


def edit_target(principal, person_id, group):
    person = official_query(principal).filter(pk=person_id).first()
    if not person or not can_edit_group(principal, group, person):
        raise PermissionDenied()
    return person


def edit_values(person, group):
    if group == "state":
        state = current_state(person)
        return {k:getattr(state,k) for k in EDIT_FIELDS[group]}
    result = {k:getattr(person,k) for k in EDIT_FIELDS[group] if k!="new_believer"}
    if group == "spiritual":
        result["new_believer"] = NewBelieverPeriod.objects.filter(person=person,valid_to__isnull=True).exists()
    return result


def edit_form_initial(raw, person_id, group):
    with authorized(raw, []) as (principal,_):
        person = edit_target(principal,person_id,group)
        initial = edit_values(person,group)
        if group == "contact" and person.inherit_family_address:
            head = household_contacts(principal, [person.pk], church_contact=allowed(principal,"person.view","contact"),
                contact_units=cp_scope_ids(principal,"person.view","contact")).get(person.pk)
            if head:
                initial["address"] = head[1]
        return initial


def next_position(person, effective):
    last = PersonVersion.objects.filter(person=person).order_by("-effective_on","-sequence").first()
    # Append only. Corrections to historical data are recorded as a new
    # event, not inserted before later events with unreviewed consequences.
    if last and effective < last.effective_on:
        raise ValidationError("Ngày hiệu lực trước thay đổi gần nhất. Cần xử lý lịch sử trước.")
    return (last.sequence+1 if last and effective==last.effective_on else 1), (last.pk if last else None)


def close_period(row, effective, sequence):
    if (effective,sequence) <= (row.valid_from,row.from_sequence):
        raise ValidationError("Mốc hiệu lực không hợp lệ.")
    row.valid_to,row.to_sequence = effective,sequence
    row.save(update_fields=["valid_to","to_sequence"])


def allocation_plan(principal, person, birth, effective):
    old = BnMembership.objects.filter(person=person,kind="primary",valid_to__isnull=True).first()
    old_group = SubgroupMembership.objects.filter(person=person,department_id=old.department_id,
        valid_to__isnull=True).select_related("subgroup").first() if old else None
    age = age_at(birth,effective)
    current = version_for(principal.tenant_id,"current")
    # Never apply a configuration retrospectively before its effective date.
    target = select_department(principal.tenant_id,age) if current and effective>=current.effective_on else None
    subgroup = select_subgroup(principal.tenant_id,target,age) if target else None
    if old and target==old.department_id and old_group and old_group.subgroup.mode=="manual":
        subgroup = old_group.subgroup_id
    if target and BnMembership.objects.filter(person=person,kind="supplement",department_id=target,valid_to__isnull=True).exists():
        raise ValidationError("Ban chính dự kiến trùng Ban bổ sung; cần xử lý quan hệ trước.")
    return {"old":old.department_id if old else None,"new":target,
        "old_group":old_group.subgroup_id if old_group else None,"new_group":subgroup,
        "warning":"" if target else ("missing_birth" if age is None else "missing_configuration"),
        "version":current.pk if current else None}


def apply_allocation(principal,person,plan,effective,sequence):
    old = BnMembership.objects.filter(person=person,kind="primary",valid_to__isnull=True).first()
    group = SubgroupMembership.objects.filter(person=person,department_id=plan["old"],valid_to__isnull=True).first()
    if group and (plan["old"]!=plan["new"] or plan["old_group"]!=plan["new_group"]):
        close_period(group,effective,sequence)
    common = {"tenant_id":principal.tenant_id,"person":person,"actor_id":principal.account_id,
              "valid_from":effective,"from_sequence":sequence}
    if plan["old"]!=plan["new"]:
        if old:
            close_period(old,effective,sequence)
        if plan["new"]:
            BnMembership.objects.create(**common,department_id=plan["new"],kind="primary")
    if plan["new_group"] and (plan["old"]!=plan["new"] or plan["old_group"]!=plan["new_group"]):
        SubgroupMembership.objects.create(**common,department_id=plan["new"],subgroup_id=plan["new_group"])


def state_impact(principal, person, before, after):
    """Snapshot the relationships affected by a state transition, not a new status."""
    from .models import BaseAttendance
    if before == after:
        return None
    tid = principal.tenant_id
    def open_ids(model):
        return list(model.objects.filter(tenant_id=tid,person=person,valid_to__isnull=True)
                    .order_by("pk").values_list("pk",flat=True))
    return {"from":before,"to":after,"cp":open_ids(CpMembership),
            "bn":open_ids(BnMembership),"groups":open_ids(SubgroupMembership),
            "bases":open_ids(BaseAttendance),
            "review_leadership":after in ("inactive","deceased")}


def allocation_office_impact(principal,person,plan,day,sequence):
    if not plan or not plan["old"] or plan["old"]==plan["new"]:
        return {}
    from .unit_offices import impact_proof
    return impact_proof(principal,person.pk,plan["old"],day,sequence)


def prepare_edit(principal, person, group, data):
    data=dict(data)
    for field in ("occupation","baptism_status","family_condition"):
        if field in EDIT_FIELDS[group] and field not in data:
            data[field]=getattr(person,field)
    d=clean_fields(PersonEditForm(data,group=group,initial=edit_values(person,group),catalog_config=catalogs.load(principal)),data)
    effective=d["effective_on"]
    seq,last=next_position(person,effective)
    before=edit_values(person,group)
    if group == "contact" and person.inherit_family_address:
        head = household_contacts(principal,[person.pk],church_contact=allowed(principal,"person.view","contact"),
            contact_units=cp_scope_ids(principal,"person.view","contact")).get(person.pk)
        if head:
            before["address"] = head[1]
    after={k:d[k] for k in EDIT_FIELDS[group]}
    if before==after:
        raise ValidationError("Không có thay đổi.")
    state=current_state(person)
    if group=="state" and state.state=="deceased" and d["state"]!="deceased" and not d["correction_reason"]:
        raise ValidationError("Sửa trạng thái Qua đời cần căn cứ.")
    if group=="spiritual" and before["new_believer"] and not after["new_believer"] and after["belief_date"]!=before["belief_date"]:
        raise ValidationError("Kết thúc phân loại phải giữ ngày tin Chúa.")
    if group=="identity" and d["gender"]!="female" and BnMembership.objects.filter(person=person,kind="supplement",valid_to__isnull=True).exists():
        raise ValidationError("Cần xử lý quan hệ Ban bổ sung trước khi thay đổi giới tính.")
    if group=="identity" and d["birth_date"] and d["birth_date"]>effective:
        raise ValidationError("Ngày sinh sau ngày hiệu lực.")
    plan=None
    if group=="identity" and before["birth_date"]!=after["birth_date"] and state.state=="active":
        plan=allocation_plan(principal,person,d["birth_date"],effective)
    if group=="state" and before["state"]!="active" and d["state"]=="active":
        plan=allocation_plan(principal,person,person.birth_date,effective)
    # Contact and identity changes can introduce duplicates. Compare
    # against other rows only; never return their values or identities.
    candidates=[]
    if group in ("identity","contact"):
        identity={k:getattr(person,k) for k in ("full_name","birth_date","address","phone")}
        identity.update({k:v for k,v in after.items() if k in identity})
        from .models import FamilyMember
        identity["family_id"] = FamilyMember.objects.filter(tenant_id=principal.tenant_id,
            person=person, valid_to__isnull=True).values_list("family_id", flat=True).first()
        candidates=[c for c in duplicates(principal.tenant_id,identity) if c[0]!=person.pk]
        if candidates and group=="contact" and not can_edit_group(principal, "contact"):
            raise ValidationError("Cần người có thẩm quyền cấp Hội Thánh kiểm tra trước khi lưu.")
    impact=state_impact(principal,person,before["state"],after["state"]) if group=="state" else None
    office_impact=allocation_office_impact(principal,person,plan,effective,seq)
    digest=digest_data({"data":d,"before":before,"last":last,"seq":seq,"plan":plan,"impact":impact,
        "office_impact":office_impact},candidates)
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"person":person.pk,"group":group,"digest":digest}
    return d,before,after,seq,plan,candidates,proof


def preview_edit(raw,person_id,group,data):
    with authorized(raw,[]) as (principal,_):
        person=edit_target(principal,person_id,group)
        d,before,after,seq,plan,candidates,proof=prepare_edit(principal,person,group,data)
        changed = bool(plan and (plan["old"]!=plan["new"] or plan["old_group"]!=plan["new_group"]))
        labels = []
        if changed and allowed(principal,"org.view"):
            for label, key, model in (("Ban chính hiện tại","old",OrganizationUnit),
                ("Ban chính dự kiến","new",OrganizationUnit),("Ban con hiện tại","old_group",Subgroup),
                ("Ban con dự kiến","new_group",Subgroup)):
                name = model.objects.filter(tenant_id=principal.tenant_id,pk=plan[key]).values_list("name",flat=True).first() if plan[key] else None
                labels.append((label,name or "Chưa phân"))
        impact=state_impact(principal,person,before["state"],after["state"]) if group=="state" else None
        state_effect=None
        if impact:
            state_effect={"target":after["state"],"review_leadership":impact["review_leadership"]}
            # Counts of organizational relationships are restricted to church org view.
            if allowed(principal,"org.view"):
                state_effect["base_count"]=len(impact["bases"])
        return {"state_effect":state_effect,"token":signing.dumps(proof,salt="person-edit"),"suspected":bool(candidates),
            "allocation_changed":changed, "allocation_labels":labels,
            "allocation_warning":bool(plan and plan["warning"]),
            "review_unit_leadership":allocation_office_impact(principal,person,plan,d["effective_on"],seq).get("review",False)}


def confirm_edit(raw,person_id,group,data,token,verified_distinct=False):
    with authorized(raw,[]) as (principal,_):
        person=edit_target(principal,person_id,group)
        d,before,after,seq,plan,candidates,proof=prepare_edit(principal,person,group,data)
        try:
            submitted=signing.loads(token,salt="person-edit",max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if submitted!=proof:
            raise ValidationError("Dữ liệu hoặc cấu hình đã đổi. Cần xem trước lại.")
        if candidates and not verified_distinct:
            raise ValidationError("Cần xác minh dấu hiệu nghi trùng trước khi lưu.")
        effective=d["effective_on"]
        common={"tenant_id":principal.tenant_id,"person":person,"actor_id":principal.account_id,
                "valid_from":effective,"from_sequence":seq}
        impact=state_impact(principal,person,before["state"],after["state"]) if group=="state" else None
        if group=="state":
            close_period(current_state(person),effective,seq)
            MemberState.objects.create(**common,**after)
            # State at the church and at each base is independent except death.
            if after["state"]=="deceased":
                from .base_attendance import end_on_death
                end_on_death(principal,person,effective,seq)
                from .families import end_eligibility
                end_eligibility(principal,person,effective,seq,lost_capacity=False)
            # Office services apply their own approved effects.
        else:
            changes={k:v for k,v in after.items() if k!="new_believer"}
            if "full_name" in changes:
                changes["normalized_name"]=normalize_identity(changes["full_name"])
            if "address" in changes:
                if changes["address"] != before["address"]:
                    changes["inherit_family_address"] = False
                changes["normalized_address"]=normalize_identity(changes["address"])
            if "phone" in changes:
                changes["normalized_phone"]=phone_key(changes["phone"])
            for key,value in changes.items():
                setattr(person,key,value)
            person.save(update_fields=list(changes))
            if group=="spiritual" and before["new_believer"]!=after["new_believer"]:
                if after["new_believer"]:
                    NewBelieverPeriod.objects.create(**common)
                else:
                    close_period(NewBelieverPeriod.objects.get(person=person,valid_to__isnull=True),effective,seq)
        if plan:
            apply_allocation(principal,person,plan,effective,seq)
        history_after={k:encode(v) for k,v in after.items()}
        if plan:
            history_after["allocation"]=plan
        if impact:
            history_after["state_impact"]={"prior_cp_count":len(impact["cp"]),
                "prior_bn_count":len(impact["bn"]), "base_count":len(impact["bases"]),
                "closed_bases":len(impact["bases"]) if after["state"]=="deceased" else 0,
                "review_leadership":impact["review_leadership"]}
        if d["correction_reason"]:
            history_after["correction_reason"]=d["correction_reason"]
        event=PersonVersion.objects.create(tenant_id=principal.tenant_id,person=person,actor_id=principal.account_id,
            action="person."+group,effective_on=effective,sequence=seq,
            before={k:encode(v) for k,v in before.items()},after=history_after)
        if group=="state" and before["state"]!=after["state"] and after["state"] in ("inactive","deceased"):
            from .ministry import record_state_warnings
            record_state_warnings(event)
            from .church_leadership import record_deacon_warnings
            record_deacon_warnings(event)
        from .unit_offices import record_unit_warnings
        record_unit_warnings(event,lost_bn=plan["old"] if plan and plan["old"]!=plan["new"] else None)
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action=EDIT_ACTIONS[group],object_kind="person",object_id=str(person.pk),result="success",
            before={},after={"sequence":seq,"effective_on":effective.isoformat(),"group":group,**({"state_impact":history_after["state_impact"]} if impact else {})})
        return person.pk


def history_keys(has):
    keys = set()
    for group, fields in FIELDS.items():
        if has("person.view", group):
            keys.update(fields)
            if group == "spiritual":
                keys.add("new_believer")
    if has("person.view", "state"):
        keys.add("state")
    if has("person.view", "state_reason"):
        keys.update(("reason", "note"))
    if has("org.view", "") and has("person.view", "identity"):
        keys.add("chi_phai")
    return keys


def church_history_keys(principal):
    if not allowed(principal, "audit.view", "history"):
        return set()
    keys = history_keys(lambda action, field: allowed(principal, action, field))
    if allowed(principal,"person.view","identity"):
        keys.update(("capacity","merged_code"))
    if allowed(principal,"org.view") and allowed(principal,"person.view","identity"):
        keys.update(("ban_con","phu_nu"))
    return keys


def cp_history_keys(principal):
    # Intersect action and field grants at the SAME unit. A church field grant
    # cannot be combined with a different unit's history grant.
    ids = cp_scope_ids(principal, "audit.view", "history")
    fields = {("person.view", group): cp_scope_ids(principal, "person.view", group)
              for group in (*FIELDS, "state", "state_reason")}
    fields[("org.view", "")] = cp_scope_ids(principal, "org.view")
    return {branch: keys for branch in ids
            if (keys := history_keys(lambda action, field: branch in fields.get((action, field), set())))}


def cp_history_periods(principal, person_id, keys_by_branch=None):
    keys_by_branch = cp_history_keys(principal) if keys_by_branch is None else keys_by_branch
    return list(CpMembership.objects.filter(tenant_id=principal.tenant_id,
        person_id=person_id, branch_id__in=keys_by_branch).order_by("valid_from", "from_sequence"))


def history_branch_options(principal):
    ids = (cp_scope_ids(principal, "audit.view", "history")
           & cp_scope_ids(principal, "person.view", "identity")
           & cp_scope_ids(principal, "org.view"))
    query=OrganizationUnit.objects.filter(tenant_id=principal.tenant_id,kind="cp")
    # Closed CPs are readable only with exact church-level history rights.
    if all(allowed(principal,a,f) for a,f in (("org.view",""),("person.view","identity"),("audit.view","history"))):
        query=query.filter(Q(active=True,pk__in=ids)|Q(active=False))
    else:
        query=query.filter(active=True,pk__in=ids)
    return list(query.order_by("name","pk").values_list("pk","name"))


def cp_history_list(raw, branch_id, page):
    with authorized(raw, []) as (principal, _):
        branches = dict(history_branch_options(principal))
        if branch_id not in branches:
            raise PermissionDenied()
        # Stable member codes and recorded membership periods only, not
        # current names, contact information or current membership elsewhere.
        rows = CpMembership.objects.filter(tenant_id=principal.tenant_id, branch_id=branch_id)
        result = Paginator(rows.order_by("-valid_from", "-from_sequence", "-pk").values(
            "person_id", "person__member_code", "valid_from", "from_sequence", "valid_to", "to_sequence"), 50).get_page(page)
        result.object_list = list(result.object_list)
        return {"page": result, "branch_name": branches[branch_id]}


def history_key_filter(keys):
    return Q(before__has_any_keys=sorted(keys)) | Q(after__has_any_keys=sorted(keys))


def history_period_filter(period, keys):
    # Dates alone are insufficient when a person moves several times in a day.
    start = Q(effective_on__gt=period.valid_from) | Q(effective_on=period.valid_from,
                                                     sequence__gte=period.from_sequence)
    end = Q() if period.valid_to is None else (Q(effective_on__lt=period.valid_to) |
          Q(effective_on=period.valid_to, sequence__lt=period.to_sequence))
    normal = start & end & history_key_filter(keys - {"chi_phai"}) & ~Q(action__in=("cp.allocate", "cp.transfer"))
    if "chi_phai" not in keys:
        return normal
    # Include only relationship events at the actual entry/exit boundary.
    boundary = Q(effective_on=period.valid_from, sequence=period.from_sequence)
    if period.valid_to is not None:
        boundary |= Q(effective_on=period.valid_to, sequence=period.to_sequence)
    return normal | (boundary & Q(action__in=("cp.allocate", "cp.transfer")) & history_key_filter({"chi_phai"}))


def person_history(raw,person_id,page):
    with authorized(raw,[]) as (principal,_):
        church_keys = church_history_keys(principal)
        if church_keys and not PersonCapacity.objects.filter(tenant_id=principal.tenant_id,person_id=person_id,kind="official").exists():
            from .external_people import external_scope
            if external_scope(principal,None) is None or not PersonCapacity.objects.filter(tenant_id=principal.tenant_id,person_id=person_id,kind="external").exists():
                church_keys = set()
            else:
                if allowed(principal,"person.view","state_reason"):
                    church_keys.update(("external_church","external_note"))
        if church_keys and allowed(principal,"person.external_manage") and allowed(principal,"person.view","state_reason"):
            church_keys.update(("external_church","external_note"))
        scoped_keys = cp_history_keys(principal)
        periods = cp_history_periods(principal, person_id, scoped_keys)
        if not church_keys and not periods:
            raise PermissionDenied()
        predicate = history_key_filter(church_keys) if church_keys else Q(pk__in=[])
        for period in periods:
            predicate |= history_period_filter(period, scoped_keys[period.branch_id])
        rows = PersonVersion.objects.filter(tenant_id=principal.tenant_id, person_id=person_id).filter(predicate)
        result = Paginator(rows.order_by("-effective_on","-sequence"),50).get_page(page)
        projected = []
        for row in result.object_list:
            point = (row.effective_on, row.sequence)
            keys = set(church_keys)
            own_before = own_after = False
            for period in periods:
                start = (period.valid_from, period.from_sequence)
                end = (period.valid_to, period.to_sequence) if period.valid_to is not None else None
                scope_keys = scoped_keys[period.branch_id]
                if row.action in ("cp.allocate", "cp.transfer"):
                    if "chi_phai" in scope_keys:
                        own_before |= point == end
                        own_after |= point == start
                elif start <= point and (end is None or point < end):
                    keys.update(scope_keys - {"chi_phai"})
            # Localize only the visible projection; persisted history and
            # the authorization/filter keys remain unchanged.
            state_labels = dict(MemberState._meta.get_field("state").choices)
            def display_value(key, value):
                if key == "state" and isinstance(value, str):
                    return state_labels.get(value, value)
                return value
            fields = [(LABELS[k], display_value(k, row.before.get(k)), display_value(k, row.after.get(k)))
                      for k in sorted(keys) if k in row.before or k in row.after]
            if "chi_phai" not in church_keys and (own_before or own_after) and ("chi_phai" in row.before or "chi_phai" in row.after):
                fields.append((LABELS["chi_phai"], row.before.get("chi_phai") if own_before else "Ngoài phạm vi",
                               row.after.get("chi_phai") if own_after else "Ngoài phạm vi"))
            projected.append({"effective":row.effective_on,"recorded":row.recorded_at,"sequence":row.sequence,
                              "actor":row.actor_id,"fields":fields})
        result.object_list = projected
        current = official_query(principal).filter(pk=person_id).first()
        result.can_current = bool(current and any(person_allowed(principal,current,"person.view",group)
                                  for group in (*FIELDS,"state","state_reason")))
        result.partial_scope = not bool(church_keys)
        return result
