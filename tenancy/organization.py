"""FR-HT-04/05/06 profile and unit operations under live tenant access.

No member allocation, age configuration, file upload, fund posting or
unit termination is exposed by this slice. Creation of age-based and
other Ban Ngành waits for the approved age configuration service.
"""
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import SecurityEvent
from finance.models import Fund
from .access import resolved_session, effective_grants
from .models import AuditEvent, GroupPermission, OrganizationUnit, Tenant
from .scope_policy import Scope, permission_tuple_exists
from contextlib import contextmanager

CHURCH_FIELDS = ("name", "address", "abbreviation", "denomination", "phone",
                 "email", "website", "founding_date", "introduction")
BASE_FIELDS = ("name", "founding_date", "introduction", "meeting_address", "contact")
CREATE_KINDS = ("cp", "hn", "dn")


class ChurchProfileForm(forms.Form):
    name = forms.CharField(label="Tên Hội Thánh", max_length=300)
    address = forms.CharField(label="Địa chỉ Hội Thánh", max_length=1000)
    abbreviation = forms.CharField(label="Tên viết tắt", max_length=100, required=False)
    denomination = forms.CharField(label="Hệ phái / giáo hội trực thuộc", max_length=200, required=False)
    phone = forms.CharField(label="Điện thoại", max_length=50, required=False)
    email = forms.EmailField(label="Email", required=False)
    website = forms.URLField(label="Website", max_length=500, required=False, assume_scheme="https")
    founding_date = forms.DateField(label="Ngày thành lập", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    introduction = forms.CharField(label="Giới thiệu", max_length=5000, required=False, widget=forms.Textarea)

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        if value and (not any(c.isdigit() for c in value) or any(c not in "0123456789+(). -/" for c in value)):
            raise forms.ValidationError("Số điện thoại không hợp lệ.")
        return value


class UnitForm(forms.Form):
    name = forms.CharField(label="Tên đơn vị", max_length=300)
    founding_date = forms.DateField(label="Ngày thành lập", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    introduction = forms.CharField(label="Giới thiệu", max_length=5000, required=False, widget=forms.Textarea)
    meeting_address = forms.CharField(label="Địa chỉ sinh hoạt", max_length=1000, required=False)
    contact = forms.CharField(label="Thông tin liên hệ", max_length=500, required=False)

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        if kind not in CREATE_KINDS:
            raise PermissionDenied()
        if kind == "cp":
            for field in BASE_FIELDS[1:]:
                self.fields.pop(field)


def values(obj, fields):
    return {field: getattr(obj, field) for field in fields}


def audit_values(obj, fields):
    return {key: value.isoformat() if hasattr(value, "isoformat") else value
            for key, value in values(obj, fields).items()}


@contextmanager
def organization_access(raw):
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            yield principal
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def permitted(principal, action, unit=None):
    church = Scope("church", principal.tenant_id)
    if permission_tuple_exists(principal, church, action):
        return True
    return bool(unit and unit.active and unit.tenant_id == principal.tenant_id
                and permission_tuple_exists(principal, Scope("unit", unit.pk), action))


def visible_units(principal):
    query = OrganizationUnit.objects.filter(tenant_id=principal.tenant_id, active=True)
    if any(permitted(principal, action) for action in ("org.view", "org.update")):
        return query
    groups = GroupPermission.objects.filter(tenant_id=principal.tenant_id,
        action_code__in=["org.view", "org.update"], field_group="").values("group_id")
    grants = effective_grants(principal.tenant_id, principal.member_id, timezone.now()).filter(
        scope_type="unit", group__scope_types__contains=["unit"], group_id__in=groups)
    return query.filter(pk__in=grants.values("scope_unit_id"))


def require(principal, action, unit=None):
    if not permitted(principal, action, unit):
        raise PermissionDenied()


def record(principal, action, obj, before, after):
    AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
        action=action, object_kind="tenant" if isinstance(obj, Tenant) else "organization_unit",
        object_id=str(obj.pk), result="success", before=before, after=after)


def check_payload(data, fields):
    # Never accept tenant, counts, state, fund or derived properties from client.
    if set(data) - set(fields):
        raise PermissionDenied()


def clean_data(form):
    if not form.is_valid():
        raise ValidationError(form.errors.as_text())
    return form.cleaned_data


def update_church(principal, data):
    require(principal, "org.update")
    check_payload(data, CHURCH_FIELDS)
    cleaned = clean_data(ChurchProfileForm(data))
    church = Tenant.objects.get(pk=principal.tenant_id)
    before = audit_values(church, CHURCH_FIELDS)
    for field, value in cleaned.items():
        setattr(church, field, value)
    church.save(update_fields=CHURCH_FIELDS)
    after = audit_values(church, CHURCH_FIELDS)
    if before != after:
        record(principal, "org.update", church, before, after)
    return church


def create_unit(principal, kind, data):
    require(principal, "org.create")
    if kind not in CREATE_KINDS:
        raise PermissionDenied()
    fields = ("name",) if kind == "cp" else BASE_FIELDS
    check_payload(data, fields)
    cleaned = clean_data(UnitForm(data, kind=kind))
    unit = OrganizationUnit.objects.create(tenant_id=principal.tenant_id, kind=kind, **cleaned)
    # Same tenant transaction as creation, no separate tenant or grant.
    fund = Fund.objects.create(tenant_id=principal.tenant_id, unit=unit,
        kind=Fund.Kind.UNIT, name="Quỹ đơn vị")
    record(principal, "org.create", unit, {}, {**audit_values(unit, fields), "kind": kind, "fund_id": fund.pk})
    return unit


def get_unit(principal, unit_id):
    unit = OrganizationUnit.objects.filter(pk=unit_id, tenant_id=principal.tenant_id, active=True).first()
    if not unit:
        raise PermissionDenied()
    return unit


def update_unit(principal, unit, data):
    require(principal, "org.update", unit)
    if unit.kind not in CREATE_KINDS:
        raise PermissionDenied()
    fields = ("name",) if unit.kind == "cp" else BASE_FIELDS
    check_payload(data, fields)
    cleaned = clean_data(UnitForm(data, kind=unit.kind))
    before = audit_values(unit, fields)
    for field, value in cleaned.items():
        setattr(unit, field, value)
    unit.save(update_fields=fields)
    after = audit_values(unit, fields)
    if before != after:
        record(principal, "org.update", unit, before, after)
    return unit
