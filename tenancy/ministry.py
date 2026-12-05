"""Mục vụ: tenant-locked preview/confirm on existing source profiles.

No endpoint or permission grant is enabled here. External profiles can be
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
            PersonVersion.objects.create(tenant_id=p.tenant_id, person=obj, actor_id=p.account_id,
                action=action, effective_on=day, sequence=seq,
                before={"ministry_assignment": before.get("id")} if old and obj.pk == old.person_id else {},
                after={"ministry_assignment": new.pk if new and obj.pk == person.pk else None})
        AuditEvent.objects.create(tenant_id=p.tenant_id, actor_id=p.account_id,
            action=action, object_kind="ministry_assignment", object_id=str((new or old).pk),
            result="success", before=before, after=after)
        return (new or old).pk
