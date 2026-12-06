"""Explicit single-member Chi Phái moves; Ngoài Chi Phái is a derived list."""
import hashlib
import json

from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from .models import AuditEvent, CpMembership, OrganizationUnit, PersonVersion
from .organization import authorized, clean_fields
from .people import allowed, close_period, cp_scope_ids, next_position, official_query
from accounts.security import normalize_identity
from django.db.models import Q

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
    if current and old_id!=target:
        from .unit_offices import impact_proof
        proof["office_impact"]=impact_proof(principal,person.pk,old_id,effective,seq)
    return person, current, target, effective, seq, action, proof


def preview_move(raw, person_id, data):
    with authorized(raw, []) as (principal, _):
        *_, proof = prepare(principal, person_id, data)
        return {"token": signing.dumps(proof, salt=SALT), "old": proof["old_name"], "new": proof["new_name"],
                "moving": proof["old"] is not None and proof["new"] != proof["old"],
                "changed": proof["old"] != proof["new"],
                "review_unit_leadership":proof.get("office_impact",{}).get("review",False)}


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
    event=PersonVersion.objects.create(tenant_id=principal.tenant_id, person=person, actor_id=principal.account_id,
                                 action=action, effective_on=effective, sequence=seq, before=before, after=after)
    if current:
        from .unit_offices import record_unit_warnings
        record_unit_warnings(event,lost_cp=current.branch_id)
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
                     "moving": proof["old"] is not None and proof["old"] != proof["new"],
                     "review_unit_leadership":proof.get("office_impact",{}).get("review",False)})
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


# A separate, purpose-limited picker never grants general person access.
PICK_SALT = "cp-scoped-picker"
SCOPED_SALT = "cp-scoped-batch"


def scoped_branch_options(principal):
    ids = cp_scope_ids(principal, "org.view") & (
        cp_scope_ids(principal, "cp.allocate") | cp_scope_ids(principal, "cp.transfer"))
    return list(active_branches(principal).filter(pk__in=ids).order_by("name", "pk").values_list("pk", "name"))


def scoped_branch(principal, branch_id):
    choices = dict(scoped_branch_options(principal))
    if branch_id not in choices:
        raise PermissionDenied()
    return choices[branch_id]


def scoped_meta(raw, branch_id):
    with authorized(raw, []) as (principal, _):
        return {"branch_name": scoped_branch(principal, branch_id),
                "can_outbound": branch_id in cp_scope_ids(principal, "cp.transfer")}


def scoped_eligible(principal, branch_id, current, direction):
    old_id = current.branch_id if current else None
    if direction == "out":
        return old_id == branch_id and branch_id in cp_scope_ids(principal, "cp.transfer")
    if direction != "in" or old_id == branch_id:
        return False
    action = "cp.transfer" if current else "cp.allocate"
    return branch_id in cp_scope_ids(principal, action)


def pick_members(raw, branch_id, query):
    with authorized(raw, []) as (principal, _):
        scoped_branch(principal, branch_id)
        terms = [term.strip() for term in query.splitlines() if term.strip()]
        if not 1 <= len(terms) <= BATCH_LIMIT or any(len(term) > 250 for term in terms):
            raise ValidationError("Nhập từ 1 đến 50 họ tên đầy đủ hoặc mã Tín Hữu, mỗi dòng một mục.")
        # Exact lookup only; never enumerate the church directory, count
        # unreturned matches, or expose contact/spiritual/state data.
        predicates = Q(pk__in=[])
        for term in terms:
            predicates |= Q(normalized_name=normalize_identity(term)) | Q(member_code__iexact=term)
        rows = official_query(principal).filter(predicates)
        current = CpMembership.objects.filter(tenant_id=principal.tenant_id, valid_to__isnull=True)
        eligible = Q(pk__in=[])
        if branch_id in cp_scope_ids(principal, "cp.allocate"):
            eligible |= ~Q(pk__in=current.values("person_id"))
        if branch_id in cp_scope_ids(principal, "cp.transfer"):
            eligible |= Q(pk__in=current.values("person_id"))
        rows = list(rows.filter(eligible).order_by("pk").values("pk", "full_name", "member_code")[:BATCH_LIMIT+1])
        if len(rows) > BATCH_LIMIT:
            raise ValidationError("Vui lòng dùng mã Tín Hữu để xác định hồ sơ.")
        return [{"name": row["full_name"], "code": row["member_code"],
                 "selection": signing.dumps({"tenant": principal.tenant_id, "actor": principal.account_id,
                     "branch": branch_id, "person": row["pk"]}, salt=PICK_SALT)} for row in rows]


def scoped_plans(principal, branch_id, selections, data):
    branch_name = scoped_branch(principal, branch_id)
    direction = data.get("direction")
    if direction not in ("in", "out"):
        raise ValidationError("Chọn thao tác hợp lệ.")
    selection_data = {"branch": str(branch_id) if direction == "in" else "",
                      "effective_on": data.get("effective_on", "")}
    _, target, effective = move_selection(principal, selection_data)
    if not 1 <= len(selections) <= BATCH_LIMIT:
        raise ValidationError(f"Chọn từ 1 đến {BATCH_LIMIT} Tín Hữu.")
    ids = []
    for token in selections:
        try:
            signed = signing.loads(token, salt=PICK_SALT, max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Lựa chọn không hợp lệ hoặc hết hạn.") from exc
        if not isinstance(signed, dict) or signed.get("tenant") != principal.tenant_id or signed.get("actor") != principal.account_id or signed.get("branch") != branch_id or type(signed.get("person")) is not int:
            raise PermissionDenied()
        ids.append(signed["person"])
    if len(set(ids)) != len(ids):
        raise ValidationError("Danh sách có hồ sơ trùng.")
    plans, rows = [], []
    for pk in sorted(ids):
        person = official_query(principal).filter(pk=pk).first()
        if not person:
            raise PermissionDenied()
        current = CpMembership.objects.filter(tenant_id=principal.tenant_id, person=person,
                    valid_to__isnull=True).select_related("branch").first()
        if not scoped_eligible(principal, branch_id, current, direction):
            raise PermissionDenied()
        seq, head = next_position(person, effective)
        action = "cp.transfer" if current else "cp.allocate"
        proof = {"tenant": principal.tenant_id, "actor": principal.account_id, "person": pk,
                 "old": current.branch_id if current else None, "new": target,
                 "old_name": current.branch.name if current else OUTSIDE,
                 "new_name": branch_name if target else OUTSIDE,
                 "interval": current.pk if current else None, "head": head, "date": effective.isoformat()}
        if current and current.branch_id!=target:
            from .unit_offices import impact_proof
            proof["office_impact"]=impact_proof(principal,person.pk,current.branch_id,effective,seq)
        plans.append((person, current, target, effective, seq, action, proof))
        rows.append({"name": person.full_name, "code": person.member_code, "old": proof["old_name"],
                     "new": proof["new_name"], "moving": current is not None,
                     "review_unit_leadership":proof.get("office_impact",{}).get("review",False)})
    digest = hashlib.sha256(json.dumps([plan[-1] for plan in plans], sort_keys=True).encode()).hexdigest()
    proof = {"tenant": principal.tenant_id, "actor": principal.account_id,
             "branch": branch_id, "direction": direction, "digest": digest}
    return plans, rows, proof


def preview_scoped(raw, branch_id, selections, data):
    with authorized(raw, []) as (principal, _):
        _, rows, proof = scoped_plans(principal, branch_id, selections, data)
        return {"rows": rows, "moving": any(row["moving"] for row in rows),
                "token": signing.dumps(proof, salt=SCOPED_SALT)}


def confirm_scoped(raw, branch_id, selections, data, token, confirmed=False):
    with authorized(raw, []) as (principal, _):
        plans, rows, proof = scoped_plans(principal, branch_id, selections, data)
        try:
            signed = signing.loads(token, salt=SCOPED_SALT, max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if signed != proof:
            raise ValidationError("Dữ liệu đã thay đổi; cần xem trước lại.")
        if any(row["moving"] for row in rows) and not confirmed:
            raise ValidationError("Cần xác nhận chuyển khỏi Chi Phái hiện tại.")
        for plan, row in zip(plans, rows):
            row["saved"] = persist_move(principal, *plan)
        return rows
