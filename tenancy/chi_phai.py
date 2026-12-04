"""Explicit single-member Chi Phái moves; Ngoài Chi Phái is a derived list."""
import hashlib
import json

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from .models import AuditEvent, CpMembership, OrganizationUnit, PersonVersion
from .organization import authorized, clean_fields
from .people import allowed, close_period, next_position, official_query

SALT = "person-chi-phai-move"
BULK_SALT = "person-chi-phai-bulk"
BATCH_LIMIT = 50
OUTSIDE = "Ngoài Chi Phái"
ACTIONS = ("cp.allocate", "cp.transfer")


class BranchMoveForm(forms.Form):
    branch = forms.ChoiceField(label="Chi Phái đích", required=False)
    effective_on = forms.DateField(label="Ngày hiệu lực", initial=timezone.localdate,
                                   widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, branches, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["branch"].choices = [("", OUTSIDE), *((str(pk), name) for pk, name in branches)]

    def clean_effective_on(self):
        value = self.cleaned_data["effective_on"]
        if value > timezone.localdate():
            raise ValidationError("Ngày hiệu lực không được ở tương lai.")
        return value


def active_branches(principal):
    return OrganizationUnit.objects.filter(tenant_id=principal.tenant_id, kind="cp", active=True)


def move_target(principal, person_id):
    if not (allowed(principal, "person.view", "identity") and allowed(principal, "org.view")
            and any(allowed(principal, action) for action in ACTIONS)):
        raise PermissionDenied()
    person = official_query(principal).filter(pk=person_id).first()
    if not person:
        raise PermissionDenied()
    current = CpMembership.objects.filter(person=person, valid_to__isnull=True).select_related("branch").first()
    required = "cp.transfer" if current else "cp.allocate"
    if not allowed(principal, required):
        raise PermissionDenied()
    return person, current, required


def move_form_data(raw, person_id):
    with authorized(raw, []) as (principal, _):
        person, current, _required = move_target(principal, person_id)
        return {"full_name": person.full_name, "current": current.branch.name if current else OUTSIDE,
                "branches": list(active_branches(principal).order_by("name", "pk").values_list("pk", "name")),
                "initial": {"branch": str(current.branch_id) if current else ""}}


def move_selection(principal, data):
    branches = dict(active_branches(principal).order_by("pk").values_list("pk", "name"))
    cleaned = clean_fields(BranchMoveForm(data, branches=branches.items()), data)
    return branches, int(cleaned["branch"]) if cleaned["branch"] else None, cleaned["effective_on"]


def prepare(principal, person_id, data, *, shared=None):
    person, current, action = move_target(principal, person_id)
    branches, target, effective = shared if shared is not None else move_selection(principal, data)
    seq, head = next_position(person, effective)
    old_id = current.branch_id if current else None
    old_name = current.branch.name if current else OUTSIDE
    new_name = branches[target] if target else OUTSIDE
    proof = {"tenant": principal.tenant_id, "actor": principal.account_id, "person": person.pk,
             "old": old_id, "new": target, "old_name": old_name, "new_name": new_name,
             "interval": current.pk if current else None, "head": head, "date": effective.isoformat()}
    return person, current, target, effective, seq, action, proof


def preview_move(raw, person_id, data):
    with authorized(raw, []) as (principal, _):
        *_, proof = prepare(principal, person_id, data)
        return {"token": signing.dumps(proof, salt=SALT), "old": proof["old_name"], "new": proof["new_name"],
                "moving": proof["old"] is not None and proof["new"] != proof["old"],
                "changed": proof["old"] != proof["new"]}


def confirm_move(raw, person_id, data, token, confirmed=False):
    with authorized(raw, []) as (principal, _):
        person, current, target, effective, seq, action, proof = prepare(principal, person_id, data)
        try:
            signed = signing.loads(token, salt=SALT, max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.") from exc
        if signed != proof:
            raise ValidationError("Thông tin đã thay đổi. Cần xem trước lại.")
        if current and proof["new"] != proof["old"] and not confirmed:
            raise ValidationError("Cần xác nhận chuyển khỏi Chi Phái hiện tại.")
        return persist_move(principal, person, current, target, effective, seq, action, proof)


def persist_move(principal, person, current, target, effective, seq, action, proof):
    if proof["old"] == proof["new"]:
        return False
    if current:
        close_period(current, effective, seq)
    if target is not None:
        CpMembership.objects.create(tenant_id=principal.tenant_id, person=person, branch_id=target,
                                    valid_from=effective, from_sequence=seq, actor_id=principal.account_id)
    before, after = {"chi_phai": proof["old_name"]}, {"chi_phai": proof["new_name"]}
    PersonVersion.objects.create(tenant_id=principal.tenant_id, person=person, actor_id=principal.account_id,
                                 action=action, effective_on=effective, sequence=seq, before=before, after=after)
    AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id, action=action,
                              object_kind="person", object_id=str(person.pk), result="success",
                              before={"branch_id": proof["old"]},
                              after={"branch_id": target, "effective_on": effective.isoformat()})
    return True


def prepare_bulk(principal, member_ids, data):
    if not (allowed(principal, "person.view", "identity") and allowed(principal, "person.view", "state")
            and allowed(principal, "org.view") and any(allowed(principal, action) for action in ACTIONS)):
        raise PermissionDenied()
    if not 1 <= len(member_ids) <= BATCH_LIMIT:
        raise ValidationError(f"Chọn từ 1 đến {BATCH_LIMIT} Tín Hữu.")
    if any(not isinstance(pk, str) or not pk.isascii() or not pk.isdecimal() or len(pk) > 19
           or not 0 < int(pk) < 2**63 for pk in member_ids):
        raise ValidationError("Danh sách hồ sơ không hợp lệ.")
    ids = sorted(set(map(int, member_ids)))
    if len(ids) != len(member_ids):
        raise ValidationError("Danh sách có hồ sơ trùng.")
    selection = move_selection(principal, data)
    plans, rows = [], []
    for pk in ids:
        try:
            plan = prepare(principal, pk, data, shared=selection)
        except PermissionDenied:
            rows.append({"id": pk, "error": "Hồ sơ không khả dụng hoặc không có quyền thao tác.", "moving": False})
            continue
        except ValidationError as exc:
            rows.append({"id": pk, "error": exc.messages[0], "moving": False})
            continue
        person, _, _, _, _, _, proof = plan
        plans.append(plan)
        rows.append({"id": pk, "name": person.full_name, "error": "", "old": proof["old_name"],
                     "new": proof["new_name"], "changed": proof["old"] != proof["new"],
                     "moving": proof["old"] is not None and proof["old"] != proof["new"]})
    digest = hashlib.sha256(json.dumps([item[-1] for item in plans], sort_keys=True).encode()).hexdigest()
    return plans, rows, {"tenant": principal.tenant_id, "actor": principal.account_id, "ids": ids, "digest": digest}


def preview_bulk(raw, member_ids, data):
    """Return each selected member's outcome; do not mutate relations."""
    with authorized(raw, []) as (principal, _):
        plans, rows, proof = prepare_bulk(principal, member_ids, data)
        token = signing.dumps(proof, salt=BULK_SALT) if plans and not any(r["error"] for r in rows) else None
        return {"token": token, "rows": rows, "moving": any(row["moving"] for row in rows)}


def confirm_bulk(raw, member_ids, data, token, confirmed=False):
    """Revalidate all rows under the same tenant lock; reject stale batches atomically."""
    with authorized(raw, []) as (principal, _):
        plans, rows, proof = prepare_bulk(principal, member_ids, data)
        try:
            signed = signing.loads(token, salt=BULK_SALT, max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc đã hết hạn.") from exc
        if any(row["error"] for row in rows) or signed != proof:
            raise ValidationError("Có hồ sơ hoặc quyền đã thay đổi. Chưa lưu thay đổi nào; cần xem trước lại.")
        if not confirmed and any(row["moving"] for row in rows):
            raise ValidationError("Cần xác nhận các trường hợp chuyển khỏi Chi Phái hiện tại.")
        for plan, row in zip(plans, rows):
            row["saved"] = persist_move(principal, *plan)
        return rows
