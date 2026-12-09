"""DEV-02 organization services; explicit live church/unit permission tuples."""
from contextlib import contextmanager

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.utils import timezone

from accounts.models import SecurityEvent
from accounts.security import normalize_identity
from finance.models import Fund
from .access import resolved_session, effective_grants
from .models import AuditEvent, GroupPermission, OrganizationUnit, Registration, Tenant
from .registration import lock_identity_pairs
from .scope_policy import Scope, permission_tuple_exists

PROFILE_FIELDS = ("name", "address", "short_name", "denomination", "phone", "email",
                  "website", "founded_on", "introduction")
BASE_FIELDS = ("name", "founded_on", "introduction", "address", "contact")
CREATABLE = (OrganizationUnit.Kind.CP, OrganizationUnit.Kind.HN, OrganizationUnit.Kind.DN)


class ChurchProfileForm(forms.Form):
    name = forms.CharField(label="Tên Hội Thánh", max_length=250)
    address = forms.CharField(label="Địa chỉ Hội Thánh", max_length=500)
    short_name = forms.CharField(label="Tên viết tắt", required=False, max_length=100)
    denomination = forms.CharField(label="Hệ phái / giáo hội", required=False, max_length=250)
    phone = forms.CharField(label="Điện thoại", required=False, max_length=50)
    email = forms.EmailField(label="Email", required=False)
    website = forms.URLField(label="Website", required=False, assume_scheme="https")
    founded_on = forms.DateField(label="Ngày thành lập", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    introduction = forms.CharField(label="Giới thiệu", required=False, max_length=10000, widget=forms.Textarea)


class UnitForm(forms.Form):
    name = forms.CharField(label="Tên đơn vị", max_length=250)
    founded_on = forms.DateField(label="Ngày thành lập", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    introduction = forms.CharField(label="Giới thiệu", required=False, max_length=10000, widget=forms.Textarea)
    address = forms.CharField(label="Địa chỉ sinh hoạt", required=False, max_length=500)
    contact = forms.CharField(label="Thông tin liên hệ", required=False, max_length=500)

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        if kind not in (OrganizationUnit.Kind.HN, OrganizationUnit.Kind.DN):
            for field in BASE_FIELDS[1:]:
                self.fields.pop(field)


def clean_fields(form, data):
    if set(data) - set(form.fields):
        raise ValidationError("Có trường không thuộc phạm vi cập nhật.")
    if not form.is_valid():
        raise ValidationError("Thông tin chưa hợp lệ.")
    return form.cleaned_data


def values(obj, fields):
    result = {}
    for field in fields:
        value = getattr(obj, field)
        result[field] = value.isoformat() if field == "founded_on" and value else value
    return result


def can(principal, action, unit=None):
    church = Scope("church", principal.tenant_id)
    if permission_tuple_exists(principal, church, action):
        return True
    return bool(unit and permission_tuple_exists(principal, Scope("unit", unit.pk), action))


@contextmanager
def authorized(raw, actions, *, unit_id=None, include_inactive=False):
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            unit = None
            if unit_id is not None:
                units=OrganizationUnit.objects.filter(pk=unit_id,tenant_id=principal.tenant_id)
                if not (include_inactive and actions==["org.view"] and can(principal,"org.view")):
                    units=units.filter(active=True)
                unit=units.first()
                if unit is None:
                    raise PermissionDenied()
            if not all(can(principal, action, unit) for action in actions):
                raise PermissionDenied()
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            yield principal, unit
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def audit(principal, action, obj, before, after):
    AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
        action=action, object_kind="tenant" if isinstance(obj, Tenant) else "organization_unit",
        object_id=str(obj.pk), before=before, after=after, result="success")


def profile(raw, data=None):
    actions = ["org.view"] if data is None else ["org.view", "org.update"]
    with authorized(raw, actions) as (principal, _):
        tenant = Tenant.objects.get(pk=principal.tenant_id)
        if data is not None:
            cleaned = clean_fields(ChurchProfileForm(data), data)
            before = values(tenant, PROFILE_FIELDS)
            pair = (normalize_identity(cleaned["name"]), normalize_identity(cleaned["address"]))
            old_pair = (normalize_identity(tenant.name), normalize_identity(tenant.address))
            if pair != old_pair:
                lock_identity_pairs(old_pair, pair)
                # Update only trusted global identity metadata, not application
                # snapshot, evidence, or a different tenant's information.
                changed = Registration.objects.filter(activated_tenant_id=tenant.pk,
                    state=Registration.State.ACTIVATED).update(
                        current_normalized_name=pair[0], current_normalized_address=pair[1])
                if changed != 1:
                    raise ValidationError("Không tìm thấy nguồn đăng ký Hội Thánh hợp lệ.")
            for field, value in cleaned.items():
                setattr(tenant, field, value)
            tenant.save(update_fields=list(cleaned))
            audit(principal, "org.profile_update", tenant, before, values(tenant, PROFILE_FIELDS))
        from .private_files import image_meta,quota
        from .people import allowed
        personnel=None
        if allowed(principal,"person.view","identity"):
            from .models import MinistryAssignment,DeaconMembership,BtsAssignment
            common={"tenant_id":principal.tenant_id,"valid_to__isnull":True}
            ministry=MinistryAssignment.objects.filter(**common).select_related("person").order_by("kind","person__normalized_name","pk")
            deacons=DeaconMembership.objects.filter(**common).select_related("person").order_by("person__normalized_name","pk")
            offices=BtsAssignment.objects.filter(**common,deacon__valid_to__isnull=True).select_related("deacon__person").order_by("kind","deacon__person__normalized_name","pk")
            personnel={"ministry":[{"name":row.person.full_name,"title":row.title or row.get_kind_display()} for row in ministry],
                "deacons":[row.person.full_name for row in deacons],
                "offices":[{"name":row.deacon.person.full_name,"title":row.title or row.get_kind_display()} for row in offices]}
        return {"personnel":personnel,"fields": values(tenant, PROFILE_FIELDS), "can_edit": can(principal, "org.update"),
                "images":[image_meta(principal,k) for k in ("church_logo","church_image")],
                "quota":quota(principal) if can(principal,"org.update") else None}


def create_unit(raw, kind, data):
    if kind not in CREATABLE:
        raise ValidationError("Loại đơn vị chưa có luồng tạo hợp lệ.")
    with authorized(raw, ["org.create"]) as (principal, _):
        cleaned = clean_fields(UnitForm(data, kind=kind), data)
        unit = OrganizationUnit.objects.create(tenant_id=principal.tenant_id, kind=kind, **cleaned)
        Fund.objects.create(tenant_id=principal.tenant_id, unit=unit, kind=Fund.Kind.UNIT,
                            name="Quỹ " + unit.name)
        audit(principal, "org.create", unit, {}, {"kind": kind, **values(unit, BASE_FIELDS)})
        return unit.pk


def update_unit(raw, unit_id, data):
    with authorized(raw, ["org.view", "org.update"], unit_id=unit_id) as (principal, unit):
        cleaned = clean_fields(UnitForm(data, kind=unit.kind), data)
        before = values(unit, BASE_FIELDS)
        for field, value in cleaned.items():
            setattr(unit, field, value)
        unit.save(update_fields=list(cleaned))
        audit(principal, "org.update", unit, before, values(unit, BASE_FIELDS))
        return unit.pk


def closure_blockers(principal, unit, subgroup=None):
    """Read-only lifecycle preflight; no permission to modify dependencies.

    Financial readiness is a boolean derived from verified settlement and
    lock evidence; no fund detail or new grant is disclosed.
    """
    from django.db.models import Q
    from .models import (AccessGrant, AgeRule, BaseAttendance, BnMembership,
        CpMembership, Invitation, Subgroup, SubgroupMembership, UnitOfficeAssignment)
    if not can(principal,"org.view") or not can(principal,"org.update"):
        raise PermissionDenied()
    if unit.tenant_id!=principal.tenant_id or not unit.active:
        raise PermissionDenied()
    common={"tenant_id":principal.tenant_id,"valid_to__isnull":True}
    blocks=[]
    if subgroup is not None:
        if subgroup.tenant_id!=principal.tenant_id or subgroup.department_id!=unit.pk or not subgroup.active or unit.kind!="bn":
            raise PermissionDenied()
        if SubgroupMembership.objects.filter(subgroup=subgroup,**common).exists():
            blocks.append("Còn quan hệ thành viên Ban con cần xử lý.")
        if UnitOfficeAssignment.objects.filter(unit=unit,role__subgroup=subgroup,**common).exists():
            blocks.append("Còn người phụ trách Ban con đang đảm nhiệm.")
        if AgeRule.objects.filter(tenant_id=principal.tenant_id,subgroup=subgroup,version__state__in=("current","draft")).exists():
            blocks.append("Cần xử lý cấu hình tuổi Ban con và phân bổ theo kỳ.")
        return blocks
    if unit.kind=="cp" and CpMembership.objects.filter(branch=unit,**common).exists():
        blocks.append("Còn Tín Hữu thuộc Chi Phái, kể cả người ngưng sinh hoạt hoặc qua đời.")
    if unit.kind in ("hn","dn") and BaseAttendance.objects.filter(unit=unit,**common).exists():
        blocks.append("Còn quan hệ sinh hoạt tại cơ sở cần xử lý.")
    if unit.kind=="bn":
        if BnMembership.objects.filter(department=unit,**common).exists():
            blocks.append("Còn quan hệ Ban viên cần xử lý theo quy tắc của Ban.")
        if SubgroupMembership.objects.filter(department=unit,**common).exists():
            blocks.append("Còn quan hệ thành viên Ban con cần xử lý.")
        if Subgroup.objects.filter(tenant_id=principal.tenant_id,department=unit,active=True).exists():
            blocks.append("Còn Ban con đang hoạt động cần rà soát.")
        if AgeRule.objects.filter(tenant_id=principal.tenant_id,department=unit,version__state__in=("current","draft")).exists():
            blocks.append("Cần kiểm tra cấu hình tuổi, Ban tiếp nhận và kỳ Tiễn–Đón.")
    if UnitOfficeAssignment.objects.filter(unit=unit,**common).exists():
        blocks.append("Còn chức vụ hoặc người phụ trách đang đảm nhiệm.")
    now=timezone.now()
    # Include future grants not expired/revoked: they must not activate
    # unexpectedly after closure. No identity or permission details exposed.
    grants=AccessGrant.objects.filter(tenant_id=principal.tenant_id,revoked_at__isnull=True).filter(
        Q(expires_at__isnull=True)|Q(expires_at__gt=now)).filter(
        Q(scope_type="unit",scope_unit=unit)|Q(scope_type="fund",scope_fund__unit=unit))
    read_only={"finance.view","finance.detail","finance.monitor","report.export","file.download","audit.view"}
    # Only explicitly read-only fund grants may survive closure. Empty or
    # unclassified permission groups fail closed, including future grants.
    fund_grants=grants.filter(scope_type="fund")
    fund_permissions=GroupPermission.objects.filter(
        tenant_id=principal.tenant_id,group_id__in=fund_grants.values("group_id"))
    if (grants.filter(scope_type="unit").exists()
            or fund_grants.exclude(group_id__in=fund_permissions.values("group_id")).exists()
            or fund_permissions.exclude(action_code__in=read_only).exists()):
        blocks.append("Còn quyền theo đơn vị hoặc quỹ cần xử lý.")
    if Invitation.objects.filter(tenant_id=principal.tenant_id,revoked_at__isnull=True,consumed_at__isnull=True,expires_at__gt=now).filter(
            Q(scope_type="unit",scope_unit=unit)|Q(scope_type="fund",scope_fund__unit=unit)).exists():
        blocks.append("Còn lời mời chưa sử dụng theo đơn vị hoặc quỹ cần xử lý.")
    from finance.unit_settlement import financial_closure_ready
    fund=Fund.objects.filter(tenant_id=principal.tenant_id,unit=unit,kind=Fund.Kind.UNIT).first()
    if fund is None:
        blocks.append("Chưa xác định được quỹ độc lập của đơn vị.")
    if fund is None or not financial_closure_ready(fund):
        blocks.append("Chưa xác minh quyết toán, tồn quỹ bằng 0 và khóa sổ (DEV-04).")
    return blocks


def unit_detail(raw, unit_id):
    with authorized(raw, ["org.view"], unit_id=unit_id,include_inactive=True) as (principal, unit):
        if not unit.active:
            from .base_attendance import attendance_scope
            from .people import allowed
            return {"can_cp_history":unit.kind=="cp" and all(allowed(principal,a,f) for a,f in
                        (("org.view",""),("person.view","identity"),("audit.view","history"))),
                    "can_base_history":attendance_scope(principal,unit,history=True) is not None,
                    "id":unit.pk,"kind":unit.kind,"kind_label":unit.get_kind_display(),
                    "active":False,"fields":values(unit,BASE_FIELDS),"can_edit":False,
                    "can_leadership":False,"can_attendance":False,"closure_blockers":None}
        from .base_attendance import attendance_scope
        from .unit_offices import field_allowed
        return {"can_leadership":unit.kind in ("cp","bn","hn","dn") and field_allowed(principal,unit,"person.view","identity"),
                "id": unit.pk, "kind": unit.kind, "kind_label": unit.get_kind_display(), "active":True,
                "fields": values(unit, BASE_FIELDS), "can_edit": can(principal, "org.update", unit),
                "can_attendance": attendance_scope(principal,unit) is not None,
                "can_disable":all(can(principal,a) for a in ("org.view","org.update","org.disable")),
                "can_delete":unit.kind in ("cp","bn") and can(principal,"org.view") and can(principal,"org.delete"),
                "closure_blockers": closure_blockers(principal,unit) if can(principal,"org.view") and can(principal,"org.update") else None}


def visible_units(principal):
    """Filter before count, pagination and rendering; never include other scopes."""
    query = OrganizationUnit.objects.filter(tenant_id=principal.tenant_id)
    if can(principal, "org.view"):
        return query
    groups = GroupPermission.objects.filter(tenant_id=principal.tenant_id,
        action_code="org.view", field_group="").values("group_id")
    ids = effective_grants(principal.tenant_id, principal.member_id, timezone.now()).filter(
        scope_type="unit", group__scope_types__contains=["unit"], group_id__in=groups
    ).values("scope_unit_id")
    return query.filter(active=True, pk__in=ids)


def unit_list(raw, page_number, kind=""):
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            church_view = can(principal, "org.view")
            query = visible_units(principal)
            if not church_view and not query.exists():
                raise PermissionDenied()
            # Display filter only; authorization and scope are established above.
            if kind in ("cp", "bn", "hn", "dn"):
                query = query.filter(kind=kind)
            elif kind == "bases":
                query = query.filter(kind__in=("hn", "dn"))
            page = Paginator(query.order_by("kind", "name", "pk"), 50).get_page(page_number)
            page.object_list = list(page.object_list)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return page, church_view and can(principal, "org.create")
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


class DisableUnitForm(forms.Form):
    effective_on=forms.DateField()
    reason=forms.CharField(max_length=10000)


def prepare_disable(principal,unit,data):
    from django.db.models import Max
    from finance.ledger import digest
    from finance.models import FundVersion
    from .models import AgeCycle
    from .departments import coverage,version_for
    if not all(can(principal,a) for a in ("org.view","org.update","org.disable")):
        raise PermissionDenied()
    cleaned=clean_fields(DisableUnitForm(data),data)
    # Current active flag is not a scheduled or retroactive interval.
    if cleaned["effective_on"]!=timezone.localdate():
        raise ValidationError("Chỉ xác nhận ngừng tại ngày thực hiện.")
    unit=OrganizationUnit.objects.select_for_update().get(tenant_id=principal.tenant_id,pk=unit.pk,active=True)
    blocks=closure_blockers(principal,unit)
    if unit.kind=="bn" and unit.department_mode=="age":
        current=version_for(principal.tenant_id,"current")
        if not coverage(principal.tenant_id,current) or AgeCycle.objects.filter(
                tenant_id=principal.tenant_id,state="running").exists():
            blocks.append("Cần xác minh bao phủ tuổi và hoàn thành kỳ Tiễn–Đón đang chạy.")
    if blocks:
        return unit,cleaned,blocks,None
    fund=Fund.objects.select_for_update().get(tenant_id=principal.tenant_id,unit=unit,kind=Fund.Kind.UNIT)
    latest=FundVersion.objects.filter(tenant_id=principal.tenant_id,fund=fund).order_by("-sequence").first()
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk,
           "fund":fund.pk,"settlement_sequence":latest.sequence,
           "effective_on":cleaned["effective_on"].isoformat(),"reason_digest":digest(cleaned["reason"]),
           "unit_digest":digest(values(unit,BASE_FIELDS)),
           "audit_marker":AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]}
    return unit,cleaned,[],proof


def preview_disable_unit(raw,unit_id,data):
    from django.core import signing
    with authorized(raw,["org.view","org.update","org.disable"],unit_id=unit_id) as (principal,unit):
        _,_,blocks,proof=prepare_disable(principal,unit,data)
        return {"blockers":blocks,"token":signing.dumps(proof,salt="org-unit-disable") if proof else None}


def confirm_disable_unit(raw,unit_id,data,token):
    from .external_people import check_token
    with authorized(raw,["org.view","org.update","org.disable"],unit_id=unit_id) as (principal,unit):
        unit,cleaned,blocks,proof=prepare_disable(principal,unit,data)
        if blocks:
            raise ValidationError("Đơn vị chưa đủ điều kiện ngừng.")
        check_token(token,"org-unit-disable",proof)
        unit.active=False
        unit.save(update_fields=["active"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="org.disable",object_kind="organization_unit",object_id=str(unit.pk),
            result="success",reason=cleaned["reason"],before={"active":True},
            after={"active":False,"effective_on":proof["effective_on"],"fund_id":proof["fund"],
                   "settlement_sequence":proof["settlement_sequence"]})
        return unit.pk


def prepare_disable_subgroup(principal,unit,subgroup_id,data):
    from django.db.models import Max
    from finance.ledger import digest
    from .models import Subgroup, AgeCycle
    if not all(can(principal,a) for a in ("org.view","org.update","org.disable")):
        raise PermissionDenied()
    cleaned=clean_fields(DisableUnitForm(data),data)
    if cleaned["effective_on"]!=timezone.localdate():
        raise ValidationError("Chỉ xác nhận ngừng tại ngày thực hiện.")
    unit=OrganizationUnit.objects.select_for_update().filter(pk=unit.pk,tenant_id=principal.tenant_id,
        kind="bn",active=True).first()
    if not unit:
        raise PermissionDenied()
    subgroup=Subgroup.objects.select_for_update().filter(pk=subgroup_id,tenant_id=principal.tenant_id,
        department=unit,active=True).first()
    if not subgroup:
        raise PermissionDenied()
    blocks=closure_blockers(principal,unit,subgroup)
    if subgroup.mode=="age" and AgeCycle.objects.filter(tenant_id=principal.tenant_id,state="running").exists():
        blocks.append("Cần hoàn thành kỳ Tiễn–Đón đang chạy.")
    if blocks:
        return subgroup,cleaned,blocks,None
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk,"subgroup":subgroup.pk,
           "name":subgroup.name,"mode":subgroup.mode,"effective_on":cleaned["effective_on"].isoformat(),
           "reason_digest":digest(cleaned["reason"]),
           "audit_marker":AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]}
    return subgroup,cleaned,[],proof


def preview_disable_subgroup(raw,unit_id,subgroup_id,data):
    from django.core import signing
    with authorized(raw,["org.view","org.update","org.disable"],unit_id=unit_id) as (principal,unit):
        _,_,blocks,proof=prepare_disable_subgroup(principal,unit,subgroup_id,data)
        return {"blockers":blocks,"token":signing.dumps(proof,salt="org-subgroup-disable") if proof else None}


def confirm_disable_subgroup(raw,unit_id,subgroup_id,data,token):
    from .external_people import check_token
    with authorized(raw,["org.view","org.update","org.disable"],unit_id=unit_id) as (principal,unit):
        subgroup,cleaned,blocks,proof=prepare_disable_subgroup(principal,unit,subgroup_id,data)
        if blocks:
            raise ValidationError("Ban con chưa đủ điều kiện ngừng.")
        check_token(token,"org-subgroup-disable",proof)
        subgroup.active=False
        subgroup.save(update_fields=["active"])
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="org.disable",object_kind="subgroup",object_id=str(subgroup.pk),
            result="success",reason=cleaned["reason"],before={"active":True},
            after={"active":False,"department_id":unit.pk,"effective_on":proof["effective_on"]})
        return subgroup.pk


class DeleteUnusedUnitForm(forms.Form):
    reason=forms.CharField(label="Lý do tạo nhầm",max_length=10000,widget=forms.Textarea)


def has_dependent_rows(obj, *, excluding=()):
    """Inspect all direct reverse FKs (including hidden related names).

    The approved empty fund and draft-only age rules are handled explicitly.
    Any other reference, including expired grants and closed intervals, blocks.
    """
    for rel in obj._meta.get_fields(include_hidden=True):
        if not rel.auto_created or rel.concrete or not (rel.one_to_many or rel.one_to_one):
            continue
        if rel.related_model in excluding:
            continue
        if rel.related_model._base_manager.filter(**{rel.field.attname:obj.pk}).exists():
            return True
    return False


def prepare_delete_unused(principal,unit,data):
    from django.db.models import Max
    from finance.ledger import digest
    from .models import AgeRule,AgeRuleVersion,AgeCycle
    from .departments import coverage,version_for
    from .age_cycles import guard_age_edit
    if unit.kind not in ("cp","bn") or not all(can(principal,a) for a in ("org.view","org.delete")):
        raise PermissionDenied()
    reason=clean_fields(DeleteUnusedUnitForm(data),data)["reason"]
    unit=OrganizationUnit.objects.select_for_update().get(pk=unit.pk,tenant_id=principal.tenant_id,active=True)
    blocks=[]
    if has_dependent_rows(unit,excluding=(Fund,AgeRule)):
        blocks.append("Đã có dữ liệu hoặc quan hệ phụ thuộc; không thể xóa.")
    if AuditEvent.objects.filter(tenant_id=principal.tenant_id,object_kind="organization_unit",
            object_id=str(unit.pk)).exclude(action="org.create").exists():
        blocks.append("Đã có lịch sử thay đổi đơn vị; cần bảo toàn lịch sử.")
    fund=Fund.objects.select_for_update().filter(tenant_id=principal.tenant_id,unit=unit,kind=Fund.Kind.UNIT).first()
    if (not fund or fund.start_date is not None or fund.opening_amount!=0 or fund.state!=Fund.State.ACTIVE
            or fund.opening_note or fund.close_date or fund.expected_end or has_dependent_rows(fund)):
        blocks.append("Quỹ không còn ở trạng thái trống khi tạo hoặc có dữ liệu phụ thuộc.")
    elif AuditEvent.objects.filter(tenant_id=principal.tenant_id,object_kind="fund",object_id=str(fund.pk)).exists():
        blocks.append("Đã có lịch sử nghiệp vụ quỹ.")
    rules=AgeRule.objects.filter(tenant_id=principal.tenant_id,department=unit)
    draft=version_for(principal.tenant_id,"draft")
    current=version_for(principal.tenant_id,"current")
    if rules.exclude(version__state="draft").exists() or AgeRuleVersion.objects.filter(
            tenant_id=principal.tenant_id,retiring_department_ids__contains=[unit.pk]).exists():
        blocks.append("Đã có cấu hình tuổi hiện hành hoặc lịch sử; không thể xóa.")
    if rules.exists() or (unit.kind=="bn" and unit.department_mode=="age"):
        if not can(principal,"age.configure"):
            raise PermissionDenied()
        guard_age_edit(principal.tenant_id)
        if AgeCycle.objects.filter(tenant_id=principal.tenant_id,state="running").exists():
            blocks.append("Cần hoàn thành kỳ Tiễn–Đón đang chạy.")
        if (current and not coverage(principal.tenant_id,current)) or (
                draft and not coverage(principal.tenant_id,draft,removing_department=unit.pk)) or not (draft or current):
            blocks.append("Xóa sẽ làm cấu hình tuổi không hợp lệ.")
    if blocks:
        return unit,fund,rules,reason,blocks,None
    proof={"tenant":principal.tenant_id,"actor":principal.account_id,"unit":unit.pk,"fund":fund.pk,
           "unit_digest":digest(values(unit,BASE_FIELDS)),
           "reason_digest":digest(reason),"draft":draft.pk if draft else None,
           "draft_rules":list(rules.order_by("pk").values("pk","version_id","min_age","max_age","subgroup_id")),
           "audit_marker":AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(last=Max("pk"))["last"]}
    return unit,fund,rules,reason,[],proof


def preview_delete_unused_unit(raw,unit_id,data):
    from django.core import signing
    with authorized(raw,["org.view","org.delete"],unit_id=unit_id) as (principal,unit):
        *_,blocks,proof=prepare_delete_unused(principal,unit,data)
        return {"blockers":blocks,"token":signing.dumps(proof,salt="org-delete-unused") if proof else None}


def confirm_delete_unused_unit(raw,unit_id,data,token):
    from django.db import transaction,IntegrityError
    from .external_people import check_token
    from .departments import coverage,version_for
    with authorized(raw,["org.view","org.delete"],unit_id=unit_id) as (principal,unit):
        unit,fund,rules,reason,blocks,proof=prepare_delete_unused(principal,unit,data)
        if blocks:
            raise ValidationError("Đơn vị có dữ liệu/phụ thuộc hoặc không đủ điều kiện xóa.")
        check_token(token,"org-delete-unused",proof)
        ident=unit.pk
        before={"kind":unit.kind,"mode":unit.department_mode,"name":unit.name,"fund_id":fund.pk,
                "draft_rules":proof["draft_rules"]}
        try:
            with transaction.atomic():
                # No cascade into history. DB constraints remain the final barrier.
                rules.delete()
                fund.delete()
                unit.delete()
                if before["mode"]=="age":
                    for state in ("current","draft"):
                        version=version_for(principal.tenant_id,state)
                        if version and not coverage(principal.tenant_id,version):
                            raise ValidationError("Cấu hình tuổi không còn hợp lệ.")
                AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
                    action="org.delete",object_kind="organization_unit",object_id=str(ident),
                    result="success",reason=reason,before=before,after={"deleted":True})
        except IntegrityError as exc:
            raise ValidationError("Không thể xóa vì còn dữ liệu phụ thuộc.") from exc
        return ident
