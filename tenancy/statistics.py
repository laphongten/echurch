"""DEV-05 read-only population statistics from effective-dated source intervals.

The as-of day is end-of-day: same-day superseded intervals are excluded.
No detail, field search, or export is granted by aggregate access.
"""
from datetime import date
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.utils import timezone
from .models import Person, PersonCapacity, MemberState, CpMembership, PersonVersion, OrganizationUnit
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
    return people, outside_unknown


def population_summary(raw, day=None, *, branch="church"):
    """Counts only; zero and unclassified history are not interchangeable."""
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    with authorized(raw, []) as (p, _):
        people, outside_unknown = _population(p, day, branch)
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
