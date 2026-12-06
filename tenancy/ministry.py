"""Mục vụ: tenant-locked preview/confirm on existing source profiles.

No permission grant is enabled here. External profiles can be
created with the existing church-only external_people service.
"""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone

from .models import AuditEvent, MinistryAssignment, Person, PersonCapacity, PersonMerge, PersonVersion
from .organization import authorized, clean_fields
from .people import allowed, close_period, digest_data, next_position
from .external_people import check_token

SALT = "ministry-assignment"
FIELDS = ("kind", "title", "duty", "service_form")


class AssignmentForm(forms.Form):
    person_id = forms.IntegerField(min_value=1)
    kind = forms.ChoiceField(choices=MinistryAssignment._meta.get_field("kind").choices)
    title = forms.CharField(required=False, max_length=250)
    duty = forms.CharField(required=False)
    service_form = forms.ChoiceField(required=False, choices=MinistryAssignment._meta.get_field("service_form").choices)
    effective_on = forms.DateField()


class EndForm(forms.Form):
    effective_on = forms.DateField()


def snapshot(row):
    return {"id": row.pk, "person_id": row.person_id,
            **{key: getattr(row, key) for key in FIELDS},
            "valid_from": row.valid_from.isoformat(), "from_sequence": row.from_sequence,
            "valid_to": row.valid_to.isoformat() if row.valid_to else None,
            "to_sequence": row.to_sequence}


def require_identity(p):
    if not allowed(p, "person.view", "identity"):
        raise PermissionDenied()


def source(p, person_id, day):
    if not allowed(p, "person.search", "identity"):
        raise PermissionDenied()
    person = Person.objects.filter(tenant_id=p.tenant_id, pk=person_id).exclude(
        pk__in=PersonMerge.objects.filter(tenant_id=p.tenant_id).values("duplicate_id")
    ).first()
    if person is None:
        raise PermissionDenied()
    capacity = PersonCapacity.objects.filter(tenant_id=p.tenant_id, person=person,
        valid_to__isnull=True).first()
    if capacity is None or capacity.valid_from > day:
        raise ValidationError("Hồ sơ nguồn không có tư cách phù hợp tại ngày hiệu lực.")
    return person, capacity


def prepare(p, operation, assignment_id, data):
    require_identity(p)
    if operation not in ("assign", "change", "replace", "end"):
        raise ValidationError("Thao tác không hợp lệ.")
    if operation == "assign":
        if assignment_id is not None:
            raise ValidationError("Thao tác thêm không nhận chức vụ cũ.")
    actions = ("leadership.assign",) if operation == "assign" else (
        ("leadership.end",) if operation == "end" else ("leadership.assign", "leadership.end"))
    if not all(allowed(p, a) for a in actions):
        raise PermissionDenied()
    rows = MinistryAssignment.objects.filter(tenant_id=p.tenant_id)
    old = None
    if operation != "assign":
        old = rows.filter(pk=assignment_id, valid_to__isnull=True).select_related("person").first()
        if old is None:
            raise PermissionDenied()
    d = clean_fields(EndForm(data) if operation == "end" else AssignmentForm(data), data)
    day = d.pop("effective_on")
    if day > timezone.localdate():
        raise ValidationError("Ngày hiệu lực không hợp lệ.")
    person, capacity = (old.person, None) if operation == "end" else source(p, d.pop("person_id"), day)
    if operation == "change" and person.pk != old.person_id:
        raise ValidationError("Thay đổi chức danh phải giữ hồ sơ nguồn.")
    if operation == "replace" and (old.kind != "pastor" or d["kind"] != "pastor" or person.pk == old.person_id):
        raise ValidationError("Thay Quản nhiệm phải chọn một người khác.")
    involved = {person.pk: person}
    if old:
        involved[old.person_id] = old.person
    relevant = rows.filter(Q(person_id__in=involved) | Q(kind="pastor")).order_by("pk")
    history = list(relevant)
    seq = 1
    heads = {}
    for pk, obj in involved.items():
        position, head = next_position(obj, day)
        seq = max(seq, position)
        heads[str(pk)] = head
    # Append only in all affected intervals, including the tenant-wide pastor
    # timeline. One sequence makes replacement atomic on the same day.
    for row in history:
        for event_day, event_seq in ((row.valid_from, row.from_sequence), (row.valid_to, row.to_sequence)):
            if event_day is None:
                continue
            if event_day > day:
                raise ValidationError("Ngày hiệu lực trước lịch sử Mục vụ gần nhất.")
            if event_day == day:
                seq = max(seq, event_seq + 1)
    if operation != "end" and d["kind"] == "pastor" and any(
        row.kind == "pastor" and row.valid_to is None and (old is None or row.pk != old.pk)
        for row in history
    ):
        raise ValidationError("Hội Thánh đã có Quản nhiệm đang đảm nhiệm.")
    if operation == "change" and all(getattr(old, k) == d[k] for k in FIELDS):
        raise ValidationError("Không có thay đổi.")
    proof = {"tenant": p.tenant_id, "actor": p.account_id, "operation": operation,
        "digest": digest_data({"assignment": assignment_id, "person": person.pk,
            "name": person.full_name, "capacity": capacity.pk if capacity else None,
            "day": day, "seq": seq, "data": d, "heads": heads,
            "history": [snapshot(row) for row in history]}, [])}
    return old, person, d, day, seq, proof


def preview(raw, operation, assignment_id, data):
    with authorized(raw, ["org.view"]) as (p, _):
        old, person, d, day, seq, proof = prepare(p, operation, assignment_id, data)
        return {"token": signing.dumps(proof, salt=SALT), "person": person.full_name,
                "old": snapshot(old) if old else None, "effective_on": day.isoformat(),
                "old_name": old.person.full_name if old else None,
                "old_kind_label": old.get_kind_display() if old else None,
                "new_kind_label": dict(MinistryAssignment._meta.get_field("kind").choices).get(d.get("kind")),
                "new_form_label": dict(MinistryAssignment._meta.get_field("service_form").choices).get(d.get("service_form")),
                "new": d, "rights_change": False}


def confirm(raw, operation, assignment_id, data, token):
    with authorized(raw, ["org.view"]) as (p, _):
        old, person, d, day, seq, proof = prepare(p, operation, assignment_id, data)
        check_token(token, SALT, proof)
        before = snapshot(old) if old else {}
        if old:
            close_period(old, day, seq)
        new = None
        if operation != "end":
            new = MinistryAssignment.objects.create(tenant_id=p.tenant_id, person=person,
                actor_id=p.account_id, valid_from=day, from_sequence=seq, **d)
        after = snapshot(new) if new else snapshot(old)
        action = "leadership.end" if operation == "end" else "leadership.assign"
        # Record a shared-source event without cloning personal data.
        for obj in {person.pk: person, **({old.person_id: old.person} if old else {})}.values():
            event=PersonVersion.objects.create(tenant_id=p.tenant_id, person=obj, actor_id=p.account_id,
                action=action, effective_on=day, sequence=seq,
                before={"ministry_assignment": before.get("id")} if old and obj.pk == old.person_id else {},
                after={"ministry_assignment": new.pk if new and obj.pk == person.pk else None})
            if old and old.person_id==obj.pk and (new is None or new.person_id!=obj.pk):
                from .unit_offices import record_unit_warnings
                record_unit_warnings(event,service_ended=True)
        AuditEvent.objects.create(tenant_id=p.tenant_id, actor_id=p.account_id,
            action=action, object_kind="ministry_assignment", object_id=str((new or old).pk),
            result="success", before=before, after=after)
        return (new or old).pk


def can_view(p):
    return allowed(p, "org.view") and allowed(p, "person.view", "identity")


def roster(raw, *, history=False, page=None, warning_page=None):
    from django.core.paginator import Paginator
    from .models import MemberState
    from .private_files import image_meta
    from .external_people import external_scope
    with authorized(raw, ["org.view"]) as (p, _):
        require_identity(p)
        if history and not allowed(p, "audit.view", "history"):
            raise PermissionDenied()
        rows = MinistryAssignment.objects.filter(tenant_id=p.tenant_id)
        current_pastor = rows.filter(kind="pastor", valid_to__isnull=True).first()
        rows = rows.filter(valid_to__isnull=not history).select_related("person").order_by(
            "-valid_from", "-from_sequence", "-pk")
        page_obj = Paginator(rows, 25).get_page(page)
        contact = allowed(p, "person.view", "contact")
        state_visible = allowed(p, "person.view", "state")
        assign = allowed(p, "leadership.assign") and allowed(p, "person.search", "identity")
        end = allowed(p, "leadership.end")
        projected = []
        for row in page_obj:
            person = row.person
            item = {**snapshot(row), "name": person.full_name,
                    "kind_label": row.get_kind_display(), "form_label": row.get_service_form_display()}
            if contact:
                item["contact"] = [v for v in (person.phone, person.email, person.address) if v]
            if allowed(p, "file.download"):
                item["photo"] = image_meta(p, "person_photo", person.pk)["key"]
            if state_visible and not history:
                state = MemberState.objects.filter(person=person, valid_to__isnull=True).first()
                if state and state.state in ("inactive", "deceased"):
                    item["warning"] = state.get_state_display()
            projected.append(item)
        warnings = []
        warning_navigation = {}
        if not history and state_visible and allowed(p,"leadership.review"):
            from .models import MinistryWarning
            pending = MinistryWarning.objects.filter(tenant_id=p.tenant_id,resolved_at__isnull=True).select_related(
                "assignment__person","cause_event").order_by("cause_event__effective_on","pk")
            warning_page = Paginator(pending,25).get_page(warning_page)
            warning_navigation = {"number":warning_page.number,
                "previous":warning_page.previous_page_number() if warning_page.has_previous() else None,
                "next":warning_page.next_page_number() if warning_page.has_next() else None}
            for warning in warning_page:
                warnings.append({"id":warning.pk,"name":warning.assignment.person.full_name,
                    "kind":warning.get_kind_display(),"role":warning.assignment.get_kind_display(),
                    "day":warning.cause_event.effective_on,"ended":warning.assignment.valid_to is not None})
        return {"warnings":warnings,"warning_navigation":warning_navigation,"rows": projected, "page_obj": {"number": page_obj.number,
                    "previous": page_obj.previous_page_number() if page_obj.has_previous() else None,
                    "next": page_obj.next_page_number() if page_obj.has_next() else None},
                "history": history, "can_history": allowed(p, "audit.view", "history"),
                "can_assign": assign, "can_end": end, "can_change": assign and end,
                "can_external": assign and external_scope(p, None) is not None,
                "pastor_id": current_pastor.pk if current_pastor else None,
                "today": timezone.localdate().isoformat(),
                "kinds": MinistryAssignment._meta.get_field("kind").choices,
                "forms": MinistryAssignment._meta.get_field("service_form").choices}


def pick_source(raw, query):
    from accounts.security import normalize_identity
    with authorized(raw, ["org.view", "leadership.assign"]) as (p, _):
        require_identity(p)
        if not allowed(p, "person.search", "identity"):
            raise PermissionDenied()
        q = query.strip()
        if not q or len(q) > 250:
            raise ValidationError("Nhập họ tên đầy đủ hoặc mã Tín Hữu.")
        capacities = PersonCapacity.objects.filter(tenant_id=p.tenant_id, valid_to__isnull=True)
        rows = Person.objects.filter(tenant_id=p.tenant_id, pk__in=capacities.values("person_id")).exclude(
            pk__in=PersonMerge.objects.filter(tenant_id=p.tenant_id).values("duplicate_id")
        ).filter(Q(normalized_name=normalize_identity(q)) | Q(member_code__iexact=q))
        matches = list(rows.order_by("pk").values("pk", "full_name", "member_code")[:51])
        if len(matches) > 50:
            raise ValidationError("Dùng mã Tín Hữu để xác định hồ sơ.")
        kinds = dict(capacities.filter(person_id__in=[row["pk"] for row in matches]).values_list("person_id", "kind"))
        for row in matches:
            row["capacity"] = "Tín Hữu" if kinds[row["pk"]] == "official" else "Hồ sơ bổ sung"
        return matches


def record_state_warnings(event):
    """Called inside the source mutation's tenant transaction; idempotent."""
    from .models import MinistryWarning
    kind=event.after.get("state")
    if event.action!="person.state" or kind not in ("inactive","deceased") or event.before.get("state")==kind:
        return
    for row in MinistryAssignment.objects.filter(tenant_id=event.tenant_id,
            person_id=event.person_id,valid_to__isnull=True):
        MinistryWarning.objects.get_or_create(tenant_id=event.tenant_id,
            assignment=row,cause_event=event,kind=kind)


class WarningForm(forms.Form):
    resolution=forms.CharField(max_length=500)


def prepare_warning(p,warning_id,data):
    from .models import MinistryWarning, MemberState
    require_identity(p)
    if not allowed(p,"person.view","state") or not allowed(p,"leadership.review"):
        raise PermissionDenied()
    row=MinistryWarning.objects.filter(tenant_id=p.tenant_id,pk=warning_id,
        resolved_at__isnull=True).select_related("assignment__person","cause_event").first()
    if not row:
        raise PermissionDenied()
    d=clean_fields(WarningForm(data),data)
    state=MemberState.objects.filter(tenant_id=p.tenant_id,person_id=row.assignment.person_id,
        valid_to__isnull=True).first()
    if row.assignment.valid_to is None and (row.kind=="deceased" or (state and state.state=="deceased")):
        raise ValidationError("Cần xác nhận kết thúc chức vụ liên quan trước khi đóng cảnh báo Qua đời.")
    proof={"tenant":p.tenant_id,"actor":p.account_id,"digest":digest_data({
        "warning":row.pk,"event":row.cause_event_id,"assignment":snapshot(row.assignment),
        "state":state.pk if state else None,"resolution":d["resolution"]},[])}
    return row,d,proof


def preview_warning(raw,warning_id,data):
    with authorized(raw,["org.view"]) as (p,_):
        row,d,proof=prepare_warning(p,warning_id,data)
        return {"token":signing.dumps(proof,salt="ministry-warning"),"name":row.assignment.person.full_name,
                "cause":row.get_kind_display(),"resolution":d["resolution"]}


def confirm_warning(raw,warning_id,data,token):
    with authorized(raw,["org.view"]) as (p,_):
        row,d,proof=prepare_warning(p,warning_id,data)
        check_token(token,"ministry-warning",proof)
        row.resolved_by_id=p.account_id
        row.resolved_at=timezone.now()
        row.resolution=d["resolution"]
        row.save(update_fields=["resolved_by","resolved_at","resolution"])
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,
            action="leadership.review",object_kind="ministry_warning",object_id=str(row.pk),
            result="success",reason=row.resolution,
            after={"assignment_id":row.assignment_id,"cause_event_id":row.cause_event_id})
        return row.pk
