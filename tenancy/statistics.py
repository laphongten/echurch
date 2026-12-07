"""DEV-05 read-only population statistics from effective-dated source intervals.

The as-of day is end-of-day: same-day superseded intervals are excluded.
No detail, field search, or export is granted by aggregate access.
"""
from datetime import date
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.utils import timezone
from .models import Person, PersonCapacity, MemberState, CpMembership, PersonVersion, OrganizationUnit, NewBelieverPeriod
from .organization import authorized
from .scope_policy import Scope, permission_tuple_exists


def effective_rows(model, tenant_id, day):
    return model.objects.filter(tenant_id=tenant_id, valid_from__lte=day).filter(
        Q(valid_to__isnull=True) | Q(valid_to__gt=day))


def _population(p, day, branch):
    church = Scope("church", p.tenant_id)
    full = permission_tuple_exists(p, church, "report.view")
    if branch == "church":
        if not full:
            raise PermissionDenied()
    elif branch == "outside":
        if not full or not permission_tuple_exists(p, church, "org.view"):
            raise PermissionDenied()
    elif type(branch) is int and branch > 0:
        unit = OrganizationUnit.objects.filter(tenant_id=p.tenant_id, pk=branch, kind="cp").first()
        if unit is None or (not unit.active and day == timezone.localdate()):
            raise PermissionDenied()
        church_ok = full and permission_tuple_exists(p, church, "org.view")
        if not church_ok:
            if not unit.active:
                raise PermissionDenied()
            scope = Scope("unit", branch)
            if not all(permission_tuple_exists(p, scope, action) for action in ("report.view", "org.view")):
                raise PermissionDenied()
            if day < timezone.localdate() and not permission_tuple_exists(p, scope, "audit.view", "history"):
                raise PermissionDenied()
    else:
        raise ValidationError("Phạm vi thống kê không hợp lệ.")
    authority = church if branch in ("church", "outside") or church_ok else scope
    capacities = effective_rows(PersonCapacity, p.tenant_id, day)
    official = capacities.filter(kind="official")
    ambiguous = capacities.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    people = Person.objects.filter(tenant_id=p.tenant_id, pk__in=official.values("person_id")).exclude(
        pk__in=ambiguous.values("person_id"))
    cp = effective_rows(CpMembership, p.tenant_id, day)
    cp_ambiguous = cp.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    outside_unknown = None
    if branch == "outside":
        people = people.exclude(pk__in=cp.values("person_id"))
        if day < timezone.localdate():
            # Absence of a CP interval alone cannot establish a historical
            # outside classification. Require a source intake/official
            # conversion or a recorded CP interval ending during that
            # official period. Use exact effective dates, not current values.
            from django.db.models import Exists, OuterRef
            known_start = PersonVersion.objects.filter(tenant_id=p.tenant_id,
                person_id=OuterRef("person_id"), effective_on=OuterRef("valid_from")).filter(
                    Q(action="intake") | Q(action="person.change_capacity", after__capacity="Tín Hữu chính thức"))
            known_end = CpMembership.objects.filter(tenant_id=p.tenant_id,
                person_id=OuterRef("person_id"), valid_to__gte=OuterRef("valid_from"), valid_to__lte=day)
            proven = official.annotate(known_start=Exists(known_start), known_end=Exists(known_end)).filter(
                Q(known_start=True) | Q(known_end=True)).values("person_id")
            outside_unknown = people.exclude(pk__in=proven).count()
            people = people.filter(pk__in=proven)
    elif type(branch) is int:
        people = people.filter(pk__in=cp.filter(branch_id=branch).values("person_id")).exclude(
            pk__in=cp_ambiguous.values("person_id"))
    return people, outside_unknown, authority


def population_summary(raw, day=None, *, branch="church"):
    """Counts only; zero and unclassified history are not interchangeable."""
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    with authorized(raw, []) as (p, _):
        people, outside_unknown, _ = _population(p, day, branch)
        states = effective_rows(MemberState, p.tenant_id, day).filter(person_id__in=people.values("pk"))
        ambiguous = states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
        counts = dict(states.exclude(person_id__in=ambiguous.values("person_id")).values("state")
                      .annotate(n=Count("person_id", distinct=True)).values_list("state", "n"))
        total = people.count()
        result = {key: counts.get(key, 0) for key in ("active", "inactive", "deceased")}
        missing = total - sum(result.values())
        return {"as_of": day.isoformat(), "scope": branch, "total": total,
                "states": result, "missing_state": missing, "unknown_outside": outside_unknown,
                "complete": missing == 0 and outside_unknown in (None, 0)}


def _field_values(p, people, day, field):
    """Latest explicit source value (including null), not a current fallback."""
    if day == timezone.localdate():
        return dict(people.values_list("pk", field))
    history = PersonVersion.objects.filter(tenant_id=p.tenant_id,
        person_id__in=people.values("pk"), effective_on__lte=day,
        after__has_key=field).order_by("person_id", "-effective_on", "-sequence")
    values = {}
    for pk, value in history.values_list("person_id", "after__" + field).iterator(chunk_size=1000):
        values.setdefault(pk, value)
    return values


def _date_value(value):
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return None


def demographic_summary(raw, day=None, *, branch="church", state="active", prayer_start=None, prayer_end=None):
    """Aggregate only; demographic and spiritual field grants remain separate."""
    from .people import age_at
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    if state not in ("active", "inactive", "deceased", "all"):
        raise ValidationError("Trạng thái thống kê không hợp lệ.")
    if (prayer_start is None) != (prayer_end is None) or (prayer_start is not None and
            (type(prayer_start) is not date or type(prayer_end) is not date or
             not prayer_start <= prayer_end <= day)):
        raise ValidationError("Khoảng ngày cầu nguyện không hợp lệ.")
    with authorized(raw, []) as (p, _):
        people, unknown_outside, authority = _population(p, day, branch)
        states = effective_rows(MemberState, p.tenant_id, day).filter(person_id__in=people.values("pk"))
        ambiguous = states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
        valid_states = states.exclude(person_id__in=ambiguous.values("person_id"))
        selected = people.filter(pk__in=valid_states.filter(
            **({} if state == "all" else {"state": state})).values("person_id"))
        active = people.filter(pk__in=valid_states.filter(state="active").values("person_id"))
        out = {"as_of": day.isoformat(), "scope": branch, "state": state,
               "scope_kind": authority.kind, "partial_scope": branch != "church",
               "unknown_outside": unknown_outside,
               "missing_state": people.count() - valid_states.values("person_id").distinct().count(),
               "gender": None, "ages": None, "new_believers": None, "prayer": None}
        if permission_tuple_exists(p, authority, "person.view", "identity"):
            ids = set(selected.values_list("pk", flat=True))
            genders = _field_values(p, selected, day, "gender")
            births = _field_values(p, selected, day, "birth_date")
            gender = {"male": 0, "female": 0, "missing": 0, "unknown_history": 0}
            ages = {"distribution": {}, "missing": 0, "unknown_history": 0}
            for pk in ids:
                if pk not in genders:
                    gender["unknown_history"] += 1
                else:
                    value = genders[pk]
                    gender[value if value in ("male", "female") else "missing"] += 1
                if pk not in births:
                    ages["unknown_history"] += 1
                else:
                    age = age_at(_date_value(births[pk]), day)
                    if age is None:
                        ages["missing"] += 1
                    else:
                        ages["distribution"][age] = ages["distribution"].get(age, 0) + 1
            out.update(gender=gender, ages=ages)
        if permission_tuple_exists(p, authority, "person.view", "spiritual"):
            periods = effective_rows(NewBelieverPeriod, p.tenant_id, day)
            active_ids = set(active.values_list("pk", flat=True))
            believers = set(periods.filter(person_id__in=active_ids).values_list("person_id", flat=True))
            unknown = 0
            if day < timezone.localdate():
                known = set(_field_values(p, active, day, "new_believer"))
                unknown = len(active_ids - believers - known)
            out["new_believers"] = {"count": len(believers), "unknown_history": unknown}
            if prayer_start is not None:
                dates = _field_values(p, people, day, "belief_date")
                recorded = [_date_value(v) for v in dates.values()]
                out["prayer"] = {"start": prayer_start.isoformat(), "end": prayer_end.isoformat(),
                    "count": sum(v is not None and prayer_start <= v <= prayer_end for v in recorded),
                    "missing": sum(v is None for v in recorded),
                    "unknown_history": people.count() - len(dates)}
        elif prayer_start is not None:
            raise PermissionDenied()
        return out
