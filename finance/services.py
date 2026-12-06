"""DEV-04 pre-ledger fund and category setup. No posting or settlement.

Existing fund permissions are exact, not inherited from church/unit/admin.
Creation of a new seasonal fund needs a separately defined authorization
scope (there is no fund id to grant on before creation).
"""
from django import forms
from django.apps import apps
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max

from tenancy.external_people import check_token
from tenancy.models import AuditEvent, OrganizationUnit
from tenancy.organization import clean_fields
from tenancy.scope_policy import Scope, scoped_access

from .models import FinCategory, Fund, FundVersion

SALT = "finance-fund-setup"
MAX_VND = 2**63 - 1


class OpeningForm(forms.Form):
    start_date = forms.DateField()
    opening_amount = forms.IntegerField(min_value=0, max_value=MAX_VND, required=False)
    opening_note = forms.CharField(required=False, max_length=10000)


class CategoryForm(forms.Form):
    name = forms.CharField(max_length=250)
    position = forms.IntegerField(min_value=0, max_value=2**31-1, required=False)
    active = forms.BooleanField(required=False)


class NewCategoryForm(CategoryForm):
    kind = forms.ChoiceField(choices=FinCategory.Kind.choices)


def fund_state(fund):
    return {
        "id": fund.pk, "kind": fund.kind, "name": fund.name,
        "unit_id": fund.unit_id, "state": fund.state,
        "start_date": fund.start_date.isoformat() if fund.start_date else None,
        "opening_amount": fund.opening_amount, "opening_note": fund.opening_note,
        "expected_end": fund.expected_end.isoformat() if fund.expected_end else None,
        "close_date": fund.close_date.isoformat() if fund.close_date else None,
    }


def category_state(category):
    return {"id": category.pk, "kind": category.kind, "name": category.name,
            "position": category.position, "active": category.active}


def writable(fund):
    return fund.state == Fund.State.ACTIVE and (
        fund.kind != Fund.Kind.UNIT or OrganizationUnit.objects.filter(
            pk=fund.unit_id, tenant_id=fund.tenant_id, active=True).exists()
    )


def require_preledger():
    # These operations are safe before ledger/period models exist. Fail
    # closed when they are introduced, until their reference/period checks
    # are wired here. Never treat missing reference evidence as zero usage.
    if set(apps.get_app_config("finance").get_models()) != {Fund, FundVersion, FinCategory}:
        raise ValidationError("Cần kiểm tra giao dịch và kỳ sổ trước khi thực hiện.")


def fund_detail(raw, fund_id):
    with scoped_access(raw, Scope("fund", fund_id), "finance.view",
                       business_guard=lambda fund: True) as (_, fund):
        result = fund_state(fund)
        result["categories"] = [
            category_state(row) for row in FinCategory.objects.filter(
                tenant_id=fund.tenant_id, fund=fund).order_by("kind", "position", "pk")
        ]
        return result


def prepare(principal, fund, operation, data, category_id):
    before = {}
    category = None
    if operation == "opening":
        require_preledger()
        if category_id is not None:
            raise ValidationError("Không chọn danh mục khi khai báo tồn.")
        cleaned = clean_fields(OpeningForm(data), data)
        start = cleaned["start_date"]
        if fund.expected_end and start > fund.expected_end:
            raise ValidationError("Ngày quản lý không được sau ngày kết thúc dự kiến.")
        before = fund_state(fund)
        after = dict(before, start_date=start.isoformat(),
                     opening_amount=cleaned["opening_amount"] or 0,
                     opening_note=cleaned["opening_note"])
    elif operation in ("category_create", "category_update", "category_delete"):
        if operation == "category_create":
            if category_id is not None:
                raise ValidationError("Không chọn danh mục có sẵn khi tạo mới.")
            cleaned = clean_fields(NewCategoryForm(data), data)
            after = {"kind": cleaned["kind"], "name": cleaned["name"],
                     "position": cleaned["position"] or 0, "active": True}
        else:
            if type(category_id) is not int or category_id <= 0:
                raise PermissionDenied()
            category = FinCategory.objects.select_for_update().filter(
                pk=category_id, fund=fund, tenant_id=principal.tenant_id).first()
            if category is None:
                raise PermissionDenied()
            before = category_state(category)
            if operation == "category_delete":
                require_preledger()
                if data:
                    raise ValidationError("Không có trường cập nhật khi xóa.")
                after = {}
            else:
                cleaned = clean_fields(CategoryForm(data), data)
                after = dict(before, name=cleaned["name"],
                             position=cleaned["position"] or 0, active=cleaned["active"])
    else:
        raise PermissionDenied()
    # The tenant lock serializes grants and all service mutations.
    # Include the last audit ID so even identical creates cannot replay.
    marker = AuditEvent.objects.filter(tenant_id=principal.tenant_id).aggregate(
        last=Max("pk"))["last"]
    proof = {"tenant": principal.tenant_id, "actor": principal.account_id,
             "fund": fund_state(fund), "operation": operation,
             "category_id": category_id, "before": before, "after": after,
             "audit_marker": marker}
    return category, before, after, proof


def action_for(operation):
    if operation == "opening":
        return "finance.opening_adjust"
    if operation in ("category_create", "category_update", "category_delete"):
        return "finance.category"
    raise PermissionDenied()


def preview(raw, fund_id, operation, data, *, category_id=None):
    with scoped_access(raw, Scope("fund", fund_id), action_for(operation),
                       business_guard=writable) as (principal, fund):
        _, before, after, proof = prepare(principal, fund, operation, data, category_id)
        return {"before": before, "after": after, "token": signing.dumps(proof, salt=SALT)}


def confirm(raw, fund_id, operation, data, token, *, category_id=None):
    with scoped_access(raw, Scope("fund", fund_id), action_for(operation),
                       business_guard=writable) as (principal, fund):
        fund = Fund.objects.select_for_update().get(pk=fund.pk, tenant_id=principal.tenant_id)
        category, before, after, proof = prepare(principal, fund, operation, data, category_id)
        check_token(token, SALT, proof)
        if operation == "opening":
            fund.start_date = forms.DateField().clean(after["start_date"])
            fund.opening_amount = after["opening_amount"]
            fund.opening_note = after["opening_note"]
            fund.save(update_fields=["start_date", "opening_amount", "opening_note"])
            sequence = (FundVersion.objects.filter(tenant_id=principal.tenant_id, fund=fund)
                        .aggregate(last=Max("sequence"))["last"] or 0) + 1
            FundVersion.objects.create(tenant_id=principal.tenant_id, fund=fund,
                sequence=sequence, action="opening", before=before, after=after,
                actor_id=principal.account_id)
            object_id = fund.pk
        elif operation == "category_create":
            category = FinCategory.objects.create(tenant_id=principal.tenant_id, fund=fund, **after)
            object_id = category.pk
            after = category_state(category)
        elif operation == "category_update":
            category.name, category.position, category.active = (
                after["name"], after["position"], after["active"])
            category.save(update_fields=["name", "position", "active"])
            object_id = category.pk
        else:
            object_id = category.pk
            category.delete()
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="finance."+operation, object_kind="fund" if operation == "opening" else "fin_category",
            object_id=str(object_id), result="success", before=before,
            after=after)
        return object_id
