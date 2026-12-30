"""DEV-05 read-only population statistics from effective-dated source intervals.

The as-of day is end-of-day: same-day superseded intervals are excluded.
No detail, field search, or export is granted by aggregate access.
"""
from datetime import date
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.utils import timezone
from .models import Person, PersonCapacity, MemberState, CpMembership, PersonVersion, OrganizationUnit, NewBelieverPeriod, AuditEvent
from .organization import authorized
from .scope_policy import Scope, permission_tuple_exists


def effective_rows(model, tenant_id, day):
    return model.objects.filter(tenant_id=tenant_id, valid_from__lte=day).filter(
        Q(valid_to__isnull=True) | Q(valid_to__gt=day))


def care_affiliations(p, day, model, unit_field, unit_ids):
    """Find the unit at the instant immediately before the current pause."""
    tid = p.tenant_id
    states = effective_rows(MemberState, tid, day)
    ambiguous = states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    caps = effective_rows(PersonCapacity, tid, day)
    cap_conflicts = caps.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    pauses = {person: (start, seq) for person, start, seq in states.filter(state="inactive",
        person_id__in=caps.filter(kind="official").exclude(person_id__in=cap_conflicts.values("person_id")).values("person_id"))
        .exclude(person_id__in=ambiguous.values("person_id")).values_list("person_id","valid_from","from_sequence")}
    result = {unit: set() for unit in unit_ids}
    if not pauses or not result:
        return result
    rows = model.objects.filter(tenant_id=tid, person_id__in=pauses, **{unit_field+"__in":unit_ids})
    for person, unit, start, seq, end, end_seq in rows.values_list(
            "person_id", unit_field, "valid_from","from_sequence","valid_to","to_sequence"):
        pause = pauses[person]
        if (start,seq) < pause and (end is None or (end,end_seq) >= pause):
            result[unit].add(person)
    return result


def new_intake_counts(p, people, day, authority, start=None, end=None):
    """Two independent confirmed sources; never infer a transfer from intake alone."""
    start, end = start or day.replace(month=1, day=1), end or day
    prayer = None
    if permission_tuple_exists(p, authority, "person.view", "spiritual"):
        values = _field_values(p, people, day, "belief_date")
        prayer = sum(start <= value <= end for value in (_date_value(v) for v in values.values()) if value)
    arrivals = PersonVersion.objects.filter(tenant_id=p.tenant_id, person_id__in=people.values("pk"),
        action="intake", after__intake_source="arrival", effective_on__range=(start,end)).values("person_id").distinct().count()
    return {"prayer":prayer,"arrival":arrivals,"start":start.isoformat(),"end":end.isoformat()}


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
    with authorized(raw, []) as (p, _):
        return _population_summary(p, day=day, branch=branch)


def _population_summary(p, day=None, *, branch="church"):
    """Counts only; zero and unclassified history are not interchangeable."""
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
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



def _believer_sets(p, people, day):
    ids = set(people.values_list("pk", flat=True))
    periods = effective_rows(NewBelieverPeriod, p.tenant_id, day)
    yes = set(periods.filter(person_id__in=ids).values_list("person_id", flat=True))
    if day == timezone.localdate():
        return yes, ids - yes
    # An explicitly ended interval or a false snapshot establishes a
    # negative. Missing history is not a negative classification.
    ended = set(NewBelieverPeriod.objects.filter(tenant_id=p.tenant_id,
        person_id__in=ids, valid_to__lte=day).values_list("person_id", flat=True))
    snapshots = _field_values(p, people, day, "new_believer")
    no = {pk for pk in ids - yes if snapshots.get(pk) is False or
          (pk in ended and snapshots.get(pk) is not True)}
    return yes, no


def _apply_demographic_filters(p, people, day, authority, *, gender, age_min, age_max, new_believer):
    from .people import age_at
    if gender not in ("", "male", "female") or new_believer not in ("", "yes", "no"):
        raise ValidationError("Bộ lọc thống kê không hợp lệ.")
    if any(v is not None and (type(v) is not int or not 0 <= v <= 9999)
           for v in (age_min, age_max)) or (
               age_min is not None and age_max is not None and age_min > age_max):
        raise ValidationError("Khoảng tuổi không hợp lệ.")
    identity = bool(gender or age_min is not None or age_max is not None)
    if identity and not permission_tuple_exists(p, authority, "person.view", "identity"):
        raise PermissionDenied()
    if new_believer and not permission_tuple_exists(p, authority, "person.view", "spiritual"):
        raise PermissionDenied()
    if not identity and not new_believer:
        return people, 0
    ids = set(people.values_list("pk", flat=True))
    matched = set(ids)
    unknown = set()
    if gender:
        values = _field_values(p, people, day, "gender")
        unknown |= {pk for pk in ids if values.get(pk) not in ("male", "female")}
        matched &= {pk for pk, value in values.items() if value == gender}
    if age_min is not None or age_max is not None:
        values = _field_values(p, people, day, "birth_date")
        ages = {pk: age_at(_date_value(values.get(pk)), day) for pk in ids}
        unknown |= {pk for pk, age in ages.items() if age is None}
        matched &= {pk for pk, age in ages.items() if age is not None and
                    (age_min is None or age >= age_min) and (age_max is None or age <= age_max)}
    if new_believer:
        yes, no = _believer_sets(p, people, day)
        unknown |= ids - yes - no
        matched &= yes if new_believer == "yes" else no
    return people.filter(pk__in=matched), len(unknown)


def demographic_summary(raw, day=None, *, branch="church", state="active", prayer_start=None, prayer_end=None,
                        gender="", age_min=None, age_max=None, new_believer=""):
    with authorized(raw, []) as (p, _):
        return _demographic_summary(p, day=day, branch=branch, state=state, prayer_start=prayer_start, prayer_end=prayer_end, gender=gender, age_min=age_min, age_max=age_max, new_believer=new_believer)


def _demographic_summary(p, day=None, *, branch="church", state="active", prayer_start=None, prayer_end=None,
                        gender="", age_min=None, age_max=None, new_believer=""):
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
    people, unknown_outside, authority = _population(p, day, branch)
    people, filter_unknown = _apply_demographic_filters(p, people, day, authority,
        gender=gender, age_min=age_min, age_max=age_max, new_believer=new_believer)
    states = effective_rows(MemberState, p.tenant_id, day).filter(person_id__in=people.values("pk"))
    ambiguous = states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    valid_states = states.exclude(person_id__in=ambiguous.values("person_id"))
    selected = people.filter(pk__in=valid_states.filter(
        **({} if state == "all" else {"state": state})).values("person_id"))
    active = people.filter(pk__in=valid_states.filter(state="active").values("person_id"))
    out = {"as_of": day.isoformat(), "scope": branch, "state": state,
           "scope_kind": authority.kind, "partial_scope": branch != "church",
           "unknown_outside": unknown_outside, "filter_unknown": filter_unknown,
           "selected_total": selected.count(),
           "filters": {"gender": gender, "age_min": age_min, "age_max": age_max, "new_believer": new_believer},
           "missing_state": people.count() - valid_states.values("person_id").distinct().count(),
           "gender": None, "ages": None, "new_believers": None, "prayer": None,
           "new_intake": new_intake_counts(p, active, day, authority, prayer_start, prayer_end)}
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
        believers, negative = _believer_sets(p, active, day)
        out["new_believers"] = {"count": len(believers),
            "unknown_history": active.count() - len(believers) - len(negative)}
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


def cp_overview(raw, day=None):
    with authorized(raw, []) as (p, _):
        return _cp_overview(p, day=day)


def _cp_overview(p, day=None):
    """Compare active official population only when the whole scope is granted.

    Partial viewers receive permitted rows only, not a church total, outside
    count, or residual from which other units could be reconstructed.
    Historical zeroes require evidence that the unit existed then.
    """
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    church = Scope("church", p.tenant_id)
    full = all(permission_tuple_exists(p, church, action) for action in ("report.view", "org.view"))
    historical = day < timezone.localdate()
    units = OrganizationUnit.objects.filter(tenant_id=p.tenant_id, kind="cp")
    cp = effective_rows(CpMembership, p.tenant_id, day)
    if not historical:
        units = units.filter(active=True)
    elif not full:
        units = units.filter(active=True)
    permitted = []
    for unit in units.order_by("name", "pk"):
        if not full:
            scope = Scope("unit", unit.pk)
            if not all(permission_tuple_exists(p, scope, action) for action in ("report.view", "org.view")):
                continue
            if historical and not permission_tuple_exists(p, scope, "audit.view", "history"):
                continue
        permitted.append(unit)
    if not full and not permitted:
        raise PermissionDenied()
    ids = {unit.pk for unit in permitted}
    history_unknown = set()
    if historical:
        events = AuditEvent.objects.filter(tenant_id=p.tenant_id, object_kind="organization_unit",
            object_id__in=[str(pk) for pk in ids], result="success", action__in=("org.create", "org.disable"))
        created = set(events.filter(action="org.create", created_at__date__lte=day)
                      .values_list("object_id", flat=True))
        closed = set()
        for ident, effective in events.filter(action="org.disable").values_list("object_id", "after__effective_on"):
            effective = _date_value(effective)
            if effective is not None and effective <= day:
                closed.add(ident)
        linked = set(cp.filter(branch_id__in=ids).values_list("branch_id", flat=True))
        known = {pk for pk in ids if str(pk) in created or pk in linked}
        history_unknown = ids - known - {pk for pk in ids if str(pk) in closed}
        ids = {pk for pk in known if str(pk) not in closed}
    capacities = effective_rows(PersonCapacity, p.tenant_id, day)
    states = effective_rows(MemberState, p.tenant_id, day)
    def conflicts(rows):
        return rows.values("person_id").annotate(n=Count("pk")).filter(n__gt=1).values("person_id")
    official = capacities.filter(kind="official").exclude(person_id__in=conflicts(capacities))
    active = states.filter(state="active", person_id__in=official.values("person_id")).exclude(
        person_id__in=conflicts(states))
    rows = cp.filter(branch_id__in=ids, person_id__in=active.values("person_id")).exclude(
        person_id__in=conflicts(cp))
    counts = dict(rows.values("branch_id").annotate(n=Count("person_id", distinct=True))
                  .values_list("branch_id", "n"))
    care = care_affiliations(p,day,CpMembership,"branch_id",ids)
    source_counts = {}
    for unit in permitted:
        if unit.pk not in ids:
            continue
        authority = church if full else Scope("unit",unit.pk)
        unit_people = Person.objects.filter(tenant_id=p.tenant_id,pk__in=rows.filter(branch_id=unit.pk).values("person_id"))
        source_counts[unit.pk] = new_intake_counts(p,unit_people,day,authority)
    output = {"as_of": day.isoformat(), "partial_scope": not full,
              "branches": [{"id": unit.pk, "current_name": unit.name,
                            "active_count": counts.get(unit.pk, 0) if unit.pk in ids else None,
                            "inactive_care_count": len(care[unit.pk]) if unit.pk in ids and permission_tuple_exists(p,church if full else Scope("unit",unit.pk),"audit.view","history") else None,
                            "new_intake": source_counts.get(unit.pk)}
                           for unit in permitted if unit.pk in ids or unit.pk in history_unknown],
              "church_active": None, "outside_active": None, "difference": None,
              "reconciled": None, "complete": None, "warnings": []}
    if history_unknown:
        output["warnings"].append("unit_history_missing")
    if not full:
        return output
    church_people, _, _ = _population(p, day, "church")
    outside, unknown_outside, _ = _population(p, day, "outside")
    church_active = active.filter(person_id__in=church_people.values("pk")).count()
    outside_active = active.filter(person_id__in=outside.values("pk")).count()
    difference = church_active - outside_active - sum(counts.values())
    missing_state = church_people.count() - states.filter(
        person_id__in=church_people.values("pk")).exclude(person_id__in=conflicts(states)).count()
    capacity_conflict = capacities.filter(kind="official", person_id__in=conflicts(capacities)).exists()
    complete = not (missing_state or unknown_outside or history_unknown or capacity_conflict or difference)
    output.update(church_active=church_active, outside_active=outside_active,
                  difference=difference, reconciled=(difference == 0), complete=bool(complete))
    if difference:
        output["warnings"].append("population_mismatch")
    if missing_state or capacity_conflict or unknown_outside:
        output["warnings"].append("population_history_missing")
    return output


def bn_overview(raw, day=None, *, state="active", gender="", age_min=None, age_max=None, new_believer=""):
    with authorized(raw, []) as (p, _):
        return _bn_overview(p, day=day, state=state, gender=gender, age_min=age_min, age_max=age_max, new_believer=new_believer)


def _bn_overview(p, day=None, *, state="active", gender="", age_min=None, age_max=None, new_believer="", unit_id=None, _detail_sets=None):
    """Membership aggregates, never office holders or inferred age allocation.

    Historical units/groups need existence evidence; absence of a historical
    subgroup interval is exposed separately from known current nonassignment.
    Partial scope cannot expose church totals or reconciliation residuals.
    """
    from .models import BnMembership, SubgroupMembership, Subgroup
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    if state not in ("active", "inactive", "deceased", "all"):
        raise ValidationError("Trạng thái thống kê không hợp lệ.")
    if gender not in ("", "male", "female") or new_believer not in ("", "yes", "no") or (
            any(v is not None and (type(v) is not int or not 0 <= v <= 9999) for v in (age_min, age_max))) or (
            age_min is not None and age_max is not None and age_min > age_max):
        raise ValidationError("Bộ lọc thống kê Ban Ngành không hợp lệ.")
    historical = day < timezone.localdate()
    church = Scope("church", p.tenant_id)
    full = all(permission_tuple_exists(p, church, a) for a in ("report.view", "org.view"))
    units = OrganizationUnit.objects.filter(tenant_id=p.tenant_id, kind="bn")
    if unit_id is not None:
        units = units.filter(pk=unit_id)
    if not historical or not full:
        units = units.filter(active=True)
    permitted = []
    for unit in units.order_by("name", "pk"):
        scope = Scope("unit", unit.pk)
        if full or (all(permission_tuple_exists(p, scope, a) for a in ("report.view", "org.view"))
                    and (not historical or permission_tuple_exists(p, scope, "audit.view", "history"))):
            permitted.append(unit)
    if (unit_id is not None or not full) and not permitted:
        raise PermissionDenied()
    def known_at(objects, kind, create_action, linked):
        if not historical:
            return {obj.pk for obj in objects}, set()
        ids = {obj.pk for obj in objects}
        events = AuditEvent.objects.filter(tenant_id=p.tenant_id, object_kind=kind,
            object_id__in=[str(pk) for pk in ids], result="success")
        created = set(events.filter(action=create_action, created_at__date__lte=day)
                      .values_list("object_id", flat=True))
        closed = set()
        for ident, effective in events.filter(action="org.disable").values_list("object_id", "after__effective_on"):
            effective = _date_value(effective)
            if effective is not None and effective <= day:
                closed.add(ident)
        known = {pk for pk in ids if str(pk) in created or pk in linked}
        closed_ids = {pk for pk in ids if str(pk) in closed}
        return known - closed_ids, ids - known - closed_ids

    memberships = effective_rows(BnMembership, p.tenant_id, day)
    submembers = effective_rows(SubgroupMembership, p.tenant_id, day)
    permitted_ids = {u.pk for u in permitted}
    known, unknown = known_at(permitted, "organization_unit", "org.create",
        set(memberships.filter(department_id__in=permitted_ids).values_list("department_id", flat=True)))
    capacities = effective_rows(PersonCapacity, p.tenant_id, day)
    states = effective_rows(MemberState, p.tenant_id, day)
    def conflicts(rows, *fields):
        return rows.values(*fields).annotate(n=Count("pk")).filter(n__gt=1)
    official = capacities.filter(kind="official").exclude(
        person_id__in=conflicts(capacities, "person_id").values("person_id"))
    valid_states = states.filter(person_id__in=official.values("person_id")).exclude(
        person_id__in=conflicts(states, "person_id").values("person_id"))
    selected = valid_states if state == "all" else valid_states.filter(state=state)
    selected_ids = set(selected.values_list("person_id", flat=True))
    filter_unknown = 0
    def filtered(ids, authority):
        people = Person.objects.filter(tenant_id=p.tenant_id, pk__in=ids)
        matched, missing = _apply_demographic_filters(p, people, day, authority,
            gender=gender, age_min=age_min, age_max=age_max, new_believer=new_believer)
        return set(matched.values_list("pk", flat=True)), missing
    if full:
        selected_ids, filter_unknown = filtered(selected_ids, church)
    # Restrict membership counts to permitted rows. Global conflict checks
    # are only reported as unknown, never reveal the other unit.
    valid = memberships.filter(department_id__in=known, person_id__in=selected_ids)
    by_kind = {}
    for person, kind in memberships.filter(person_id__in=selected_ids).values_list("person_id", "kind"):
        key = (person, kind)
        by_kind[key] = by_kind.get(key, 0) + 1
    ambiguous = {key for key, n in by_kind.items() if n > 1}
    rows = []
    care = care_affiliations(p,day,BnMembership,"department_id",known)
    counted_primary, counted_supplement = set(), set()
    incomplete = bool(unknown)
    for unit in permitted:
        if unit.pk not in known:
            if unit.pk in unknown:
                rows.append({"id": unit.pk, "current_name": unit.name, "members": None,
                    "primary": None, "supplement": None, "groups": [], "unassigned": None,
                    "unknown_group": None, "complete": False})
            continue
        primary, supplement = set(), set()
        invalid = False
        for person, kind in valid.filter(department_id=unit.pk).values_list("person_id", "kind"):
            if (person, kind) in ambiguous or (kind == "supplement" and not unit.women_supplement):
                invalid = True
                continue
            (primary if kind == "primary" else supplement).add(person)
        local_unknown = 0
        if not full:
            matches, local_unknown = filtered(primary | supplement, Scope("unit", unit.pk))
            primary &= matches
            supplement &= matches
        people = primary | supplement
        counted_primary |= primary
        counted_supplement |= supplement
        groups = list(Subgroup.objects.filter(tenant_id=p.tenant_id, department=unit)
                      .filter(**({} if historical else {"active": True})).order_by("name", "pk"))
        grouped = submembers.filter(department=unit, person_id__in=people)
        group_known, group_unknown = known_at(groups, "subgroup", "org.subgroup_create",
            set(grouped.values_list("subgroup_id", flat=True)))
        assignments = {}
        for person, group in grouped.values_list("person_id", "subgroup_id"):
            assignments.setdefault(person, []).append(group)
        counts = {pk: 0 for pk in group_known}
        detail_groups = {pk:set() for pk in group_known} if _detail_sets is not None else None
        unassigned_ids = set()
        unassigned = uncertain = 0
        for person in people:
            ids = assignments.get(person, [])
            if len(ids) == 1 and ids[0] in group_known:
                counts[ids[0]] += 1
                if detail_groups is not None:
                    detail_groups[ids[0]].add(person)
            elif not ids and not historical:
                unassigned += 1
                if _detail_sets is not None:
                    unassigned_ids.add(person)
            else:
                uncertain += 1
        if _detail_sets is not None:
            _detail_sets[unit.pk] = {"members":people,"primary":primary,"supplement":supplement,
                "unassigned":unassigned_ids,"groups":detail_groups}
        # Do not report complete if source membership or state is missing.
        missing_state = memberships.filter(department_id=unit.pk,
            person_id__in=official.values("person_id")).exclude(
            person_id__in=valid_states.values("person_id")).exists()
        complete = not (invalid or uncertain or group_unknown or missing_state or local_unknown or (full and filter_unknown))
        incomplete |= not complete
        rows.append({"id": unit.pk, "current_name": unit.name, "members": len(people),
            "primary": len(primary), "supplement": len(supplement),
            "inactive_care_count": len(care[unit.pk]) if permission_tuple_exists(p,church if full else Scope("unit",unit.pk),"audit.view","history") else None,
            "groups": [{"id": g.pk, "current_name": g.name,
                        "members": counts.get(g.pk) if g.pk in group_known else None}
                       for g in groups if g.pk in group_known or g.pk in group_unknown],
            "unassigned": unassigned, "unknown_group": uncertain,
            "filter_unknown": local_unknown if not full else None, "complete": complete})
    output = {"as_of": day.isoformat(), "state": state, "partial_scope": not full or unit_id is not None,
              "departments": rows, "filters": {"gender": gender, "age_min": age_min, "age_max": age_max,
                "new_believer": new_believer}, "filter_unknown": filter_unknown if full else None,
              "church_total": None, "primary_total": None,
              "supplement_total": None, "unclassified": None, "complete": None}
    if full and unit_id is None:
        # Only age-based primary departments participate in the HT partition.
        age_ids = {u.pk for u in permitted if u.pk in known and u.department_mode == "age"}
        age_primary = {person for person, dept in valid.filter(kind="primary",
            department_id__in=age_ids).values_list("person_id", "department_id")
            if (person, "primary") not in ambiguous}
        unmatched = selected_ids - age_primary
        missing = official.exclude(person_id__in=valid_states.values("person_id")).exists()
        capacity_conflict = capacities.filter(kind="official", person_id__in=
            conflicts(capacities, "person_id").values("person_id")).exists()
        # Historical unmatched cannot be asserted as an actual unassigned
        # classification without explicit historical proof.
        complete = not (incomplete or missing or capacity_conflict or ambiguous or filter_unknown or
                        (historical and unmatched))
        output.update(church_total=len(selected_ids), primary_total=len(age_primary),
            supplement_total=len(counted_supplement),
            unclassified=None if historical and unmatched else len(unmatched),
            complete=bool(complete))
    return output


def age_cycle_statistics(raw, cycle_id, *, unit_id=None):
    with authorized(raw, []) as (p, _):
        return _age_cycle_statistics(p, cycle_id=cycle_id, unit_id=unit_id)


def _age_cycle_statistics(p, cycle_id, *, unit_id=None):
    """Read-only live cutoff projection or durable outcome counts, never both.

    A scoped result contains only directional counts for the permitted BN,
    not other BN names, IDs, people or church totals. A missing projection
    is not a zero. Actual success uses the recorded age.move event.
    """
    from datetime import timedelta
    from .models import AgeCycle, AgeCandidate
    from .departments import impact_rows, version_for
    if type(cycle_id) is not int or cycle_id <= 0 or (
            unit_id is not None and (type(unit_id) is not int or unit_id <= 0)):
        raise ValidationError("Phạm vi Tiễn–Đón không hợp lệ.")
    tid = p.tenant_id
    church = Scope("church", tid)
    required = (("report.view", ""), ("org.view", ""),
                ("person.view", "identity"), ("person.view", "state"))
    def allowed(scope, actions):
        return all(permission_tuple_exists(p, scope, a, f) for a, f in actions)
    full = allowed(church, required)
    unit = None
    scope = church
    if unit_id is None:
        if not full:
            raise PermissionDenied()
    else:
        unit = OrganizationUnit.objects.filter(tenant_id=tid, pk=unit_id, kind="bn").first()
        if unit is None:
            raise PermissionDenied()
        if not full:
            scope = Scope("unit", unit_id)
            if not unit.active or not allowed(scope, required):
                raise PermissionDenied()
    cycle = AgeCycle.objects.filter(tenant_id=tid, pk=cycle_id).first()
    if cycle is None:
        raise PermissionDenied()
    today = timezone.localdate()
    scheduled = cycle.state == "scheduled"
    if scheduled and unit is not None and not unit.active:
        raise PermissionDenied()
    if not scheduled and not allowed(scope, (*required, ("audit.view", "history"))):
        raise PermissionDenied()
    # A scoped viewer cannot enumerate past cycles unrelated to the BN.
    candidates = AgeCandidate.objects.filter(tenant_id=tid, cycle=cycle)
    if unit is not None:
        candidates = candidates.filter(Q(source_department=unit) | Q(target_department=unit))
        if not scheduled and not candidates.exists():
            raise PermissionDenied()
    out = {"cycle_id": cycle.pk, "cutoff": cycle.cutoff_date.isoformat(),
           "effective": (cycle.cutoff_date + timedelta(days=1)).isoformat(),
           "state": cycle.state, "partial_scope": unit is not None,
           "projection": None, "actual": None, "warning": None}
    def counts():
        return {"primary_moves": 0, "primary_out": 0, "primary_in": 0,
                "primary_group_moves": 0, "supplement_group_moves": 0}
    def add_change(bucket, kind, before, after, old_group, new_group):
        if kind == "primary" and before != after:
            bucket["primary_moves"] += 1
            if before is not None and (unit_id is None or before == unit_id):
                bucket["primary_out"] += 1
            if after is not None and (unit_id is None or after == unit_id):
                bucket["primary_in"] += 1
        elif before == after and old_group != new_group:
            key = "primary_group_moves" if kind == "primary" else "supplement_group_moves"
            bucket[key] += 1
    if scheduled:
        if not cycle.notice_date <= today <= cycle.cutoff_date:
            out["warning"] = "outside_notice_window"
            return out
        version = version_for(tid, "draft") or version_for(tid, "current")
        try:
            rows, _ = impact_rows(tid, version, cycle.cutoff_date, unit=unit, include_unchanged=True)
        except ValidationError:
            out["warning"] = "invalid_projection_configuration"
            return out
        bucket = counts()
        affected, warnings = set(), set()
        for row in rows:
            before, after = row["source_department_id"], row["target_department_id"]
            og, ng = row["source_subgroup_id"], row["target_subgroup_id"]
            if (before, og) != (after, ng):
                add_change(bucket, row["relation_kind"], before, after, og, ng)
                affected.add(row["person_id"])
            if row["warning"]:
                warnings.add(row["person_id"])
        out["projection"] = {**bucket, "affected_people": len(affected),
                             "warning_people": len(warnings), "assumed": True}
        return out

    bucket = counts()
    results = dict.fromkeys(("success", "unchanged", "exception", "error", "pending", "invalid_history"), 0)
    successful_people = set()
    for candidate in candidates.select_related("agemove", "agemove__event").iterator(chunk_size=1000):
        move = getattr(candidate, "agemove", None)
        if move is None:
            results["pending"] += 1
            continue
        if move.result != "success":
            results[move.result] += 1
            continue
        event = move.event
        key = "ban_con" if candidate.kind == "primary" else "phu_nu"
        before = event.before.get(key) if event else None
        after = event.after.get(key) if event else None
        if (not event or event.tenant_id != tid or event.person_id != candidate.person_id or
                event.action != "age.move" or event.effective_on != cycle.cutoff_date + timedelta(days=1) or
                not isinstance(before, dict) or not isinstance(after, dict) or
                not all(k in side for side in (before, after) for k in ("department_id", "subgroup_id")) or
                (before["department_id"], before["subgroup_id"], after["department_id"], after["subgroup_id"]) !=
                (candidate.source_department_id, candidate.source_subgroup_id,
                 candidate.target_department_id, candidate.target_subgroup_id) or
                before == after):
            results["invalid_history"] += 1
            continue
        results["success"] += 1
        successful_people.add(candidate.person_id)
        add_change(bucket, candidate.kind, before["department_id"], after["department_id"],
                   before["subgroup_id"], after["subgroup_id"])
    out["actual"] = {**bucket, **results, "successful_people": len(successful_people),
                     "unprojected_pending_people": None}
    if unit is None and cycle.state == "running":
        # The cutoff roster can contain people not yet materialized in
        # AgeCandidate. Do not call an incomplete ledger a complete run.
        from .age_cycles import pending_cycle_people
        existing = set(candidates.values_list("person_id", flat=True))
        out["actual"]["unprojected_pending_people"] = len(set(pending_cycle_people(tid, cycle)) - existing)
    if results["invalid_history"]:
        out["warning"] = "invalid_outcome_history"
    return out


def base_overview(raw, day=None, *, unit_id=None, state="active", capacity="", gender="",
                  age_min=None, age_max=None):
    with authorized(raw, []) as (p, _):
        return _base_overview(p, day=day, unit_id=unit_id, state=state, capacity=capacity, gender=gender, age_min=age_min, age_max=age_max)


def _base_overview(p, day=None, *, unit_id=None, state="active", capacity="", gender="",
                  age_min=None, age_max=None, _detail_sets=None):
    """As-of attendance, not church membership; no detail or export grant."""
    from .models import BaseAttendance
    from .people import age_at
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    if (unit_id is not None and (type(unit_id) is not int or unit_id <= 0)) or (
            state not in ("active", "inactive") or capacity not in ("", "official", "external") or
            gender not in ("", "male", "female") or
            any(v is not None and (type(v) is not int or not 0 <= v <= 9999) for v in (age_min, age_max)) or
            (age_min is not None and age_max is not None and age_min > age_max)):
        raise ValidationError("Bộ lọc thống kê cơ sở không hợp lệ.")
    historical = day < timezone.localdate()
    use_identity = bool(gender or age_min is not None or age_max is not None)
    tid = p.tenant_id
    church = Scope("church", tid)
    required = [("report.view", ""), ("org.view", "")]
    if historical or state == "inactive":
        required.append(("audit.view", "history"))
    def allowed(scope, rights):
        return all(permission_tuple_exists(p, scope, a, field) for a, field in rights)
    full = allowed(church, required)
    units = OrganizationUnit.objects.filter(tenant_id=tid, kind__in=("hn", "dn"))
    if unit_id is not None:
        units = units.filter(pk=unit_id)
    if not historical or not full:
        units = units.filter(active=True)
    permitted = []
    for unit in units.order_by("kind", "name", "pk"):
        scope = church if full else Scope("unit", unit.pk)
        if not full and not allowed(scope, required):
            continue
        identity = allowed(scope, [("person.view", "identity")])
        if use_identity and not identity:
            raise PermissionDenied()
        permitted.append((unit, identity))
    if not permitted and (unit_id is not None or not full):
        raise PermissionDenied()
    ids = {u.pk for u, _ in permitted}
    all_relations = BaseAttendance.objects.filter(tenant_id=tid, unit_id__in=ids, valid_from__lte=day)
    known = ids
    unknown_units = set()
    if historical:
        events = AuditEvent.objects.filter(tenant_id=tid, object_kind="organization_unit",
            object_id__in=[str(pk) for pk in ids], result="success")
        created = set(events.filter(action="org.create", created_at__date__lte=day).values_list("object_id", flat=True))
        linked = set(all_relations.values_list("unit_id", flat=True))
        closed = set()
        for ident, value in events.filter(action="org.disable").values_list("object_id", "after__effective_on"):
            effective = _date_value(value)
            if effective is not None and effective <= day:
                closed.add(ident)
        known = {pk for pk in ids if (str(pk) in created or pk in linked) and str(pk) not in closed}
        unknown_units = ids - known - {pk for pk in ids if str(pk) in closed}
    active_relations = all_relations.filter(Q(valid_to__isnull=True) | Q(valid_to__gt=day))
    relation_counts = {}
    for unit, person in active_relations.values_list("unit_id", "person_id"):
        key = (unit, person)
        relation_counts[key] = relation_counts.get(key, 0) + 1
    if state == "active":
        chosen = set(relation_counts)
    else:
        chosen = set(all_relations.filter(valid_to__lte=day).values_list("unit_id", "person_id")) - set(relation_counts)
    people_ids = {person for unit, person in chosen if unit in known}
    capacities = {}
    for person, kind in effective_rows(PersonCapacity, tid, day).filter(
            person_id__in=people_ids).values_list("person_id", "kind"):
        capacities.setdefault(person, []).append(kind)
    states = {}
    for person, value in effective_rows(MemberState, tid, day).filter(
            person_id__in=people_ids).values_list("person_id", "state"):
        states.setdefault(person, []).append(value)
    rows, visible_official, visible_external = [], set(), set()
    total_relations = 0
    complete = not unknown_units
    for unit, identity in permitted:
        if unit.pk not in known:
            if unit.pk in unknown_units:
                rows.append({"id": unit.pk, "kind": unit.kind, "current_name": unit.name,
                    "total": None, "official": None, "external": None, "unknown": None,
                    "gender": None, "ages": None, "complete": False})
            continue
        official, external = set(), set()
        unknown = 0
        for u, person in chosen:
            if u != unit.pk:
                continue
            kinds = capacities.get(person, [])
            member_states = states.get(person, [])
            if relation_counts.get((u, person), 0) > 1 or len(kinds) != 1 or len(member_states) > 1:
                unknown += 1
                continue
            kind = kinds[0]
            if state == "active":
                if member_states == ["deceased"]:
                    continue
                if kind == "official" and not member_states:
                    unknown += 1
                    continue
            if capacity and kind != capacity:
                continue
            (official if kind == "official" else external).add(person)
        demographic = {"male": 0, "female": 0, "missing": 0, "unknown_history": 0} if identity else None
        ages = {"distribution": {}, "missing": 0, "unknown_history": 0} if identity else None
        if identity:
            people = Person.objects.filter(tenant_id=tid, pk__in=official | external)
            genders = _field_values(p, people, day, "gender")
            births = _field_values(p, people, day, "birth_date")
            for person in official | external:
                value = genders.get(person)
                age = age_at(_date_value(births.get(person)), day)
                if (gender and value not in ("male", "female")) or (
                        (age_min is not None or age_max is not None) and age is None):
                    unknown += 1
                    official.discard(person)
                    external.discard(person)
                    continue
                if (gender and value != gender) or (age_min is not None and age < age_min) or (
                        age_max is not None and age > age_max):
                    official.discard(person)
                    external.discard(person)
                    continue
                demographic["unknown_history" if person not in genders else
                            value if value in ("male", "female") else "missing"] += 1
                if person not in births:
                    ages["unknown_history"] += 1
                elif age is None:
                    ages["missing"] += 1
                else:
                    ages["distribution"][age] = ages["distribution"].get(age, 0) + 1
        count = len(official) + len(external)
        if _detail_sets is not None:
            _detail_sets[unit.pk] = {"total":official | external,"official":official,"external":external}
        rows.append({"id": unit.pk, "kind": unit.kind, "current_name": unit.name,
                     "total": count, "official": len(official), "external": len(external),
                     "unknown": unknown, "gender": demographic, "ages": ages, "complete": unknown == 0})
        total_relations += count
        visible_official |= official
        visible_external |= external
        complete &= unknown == 0
    return {"as_of": day.isoformat(), "state": state, "capacity": capacity,
            "filters": {"gender": gender, "age_min": age_min, "age_max": age_max},
            "partial_scope": not full or unit_id is not None, "units": rows,
            "visible_unit_count": len(known), "visible_relations": total_relations,
            "visible_unique": len(visible_official | visible_external),
            "visible_official": len(visible_official), "visible_external": len(visible_external),
            "complete": bool(complete)}


def base_detail_allowed(p, day, unit_id, state):
    if type(unit_id) is not int or not 0<unit_id<=9223372036854775807:
        return False
    unit=OrganizationUnit.objects.filter(tenant_id=p.tenant_id,pk=unit_id,kind__in=("hn","dn")).first()
    if unit is None:
        return False
    church=Scope("church",p.tenant_id)
    required=[("report.view",""),("org.view","")]
    historical=day<timezone.localdate()
    if historical or state=="inactive":
        required.append(("audit.view","history"))
    full=all(permission_tuple_exists(p,church,a,f) for a,f in required)
    if not unit.active and (not historical or not full):
        return False
    authority=church if full else Scope("unit",unit.pk)
    rights=required+[("report.detail",""),("report.detail","identity"),("report.detail","state"),
        ("person.view","identity"),("person.view","state")]
    return all(permission_tuple_exists(p,authority,a,f) for a,f in rights)


def base_detail(p, day, *, unit_id, state="active", capacity="", gender="", age_min=None, age_max=None, page=None):
    """Exact per-base membership, including external attendees; no church roster inference."""
    from django.core.paginator import Paginator
    if type(day) is not date or day>timezone.localdate() or state not in ("active","inactive"):
        raise ValidationError("Ngày hoặc trạng thái cơ sở không hợp lệ.")
    if not base_detail_allowed(p,day,unit_id,state):
        raise PermissionDenied()
    sets={}
    data=_base_overview(p,day,unit_id=unit_id,state=state,capacity=capacity,gender=gender,
        age_min=age_min,age_max=age_max,_detail_sets=sets)
    row=next((row for row in data["units"] if row["id"]==unit_id),None)
    if row is None or row["total"] is None or unit_id not in sets:
        raise PermissionDenied()
    source=sets[unit_id]
    people=Person.objects.filter(tenant_id=p.tenant_id,pk__in=source["total"])
    pager=Paginator(people.order_by("pk"),50)
    if pager.count!=row["total"]:
        raise ValidationError("Nguồn chi tiết chưa khớp tổng, cần đối chiếu.")
    result=pager.get_page(page)
    batch=Person.objects.filter(tenant_id=p.tenant_id,pk__in=[person.pk for person in result.object_list])
    names=_field_values(p,batch,day,"full_name")
    # External attendees must not be given a church member code; do not use
    # today's code for someone who was external on the selected day.
    codes=_field_values(p,batch.filter(pk__in=source["official"]),day,"member_code")
    result.object_list=[{"name":names.get(person.pk) or "Không đủ dữ liệu",
        "code":(codes.get(person.pk) or "Không đủ dữ liệu") if person.pk in source["official"] else "—",
        "capacity":"official" if person.pk in source["official"] else "external"}
        for person in result.object_list]
    return {"page":result,"label":row["current_name"],"unit_id":unit_id,"as_of":day.isoformat(),
        "state":state,"capacity":capacity,"gender":gender,"age_min":age_min,"age_max":age_max,
        "unknown":row["unknown"]}


def leadership_summary(raw, day=None, *, unit_id=None, service_form=None, role_kind=None):
    with authorized(raw, []) as (p, _):
        return _leadership_summary(p, day=day, unit_id=unit_id, service_form=service_form, role_kind=role_kind)


def _leadership_summary(p, day=None, *, unit_id=None, service_form=None, role_kind=None, warning_status=None, _detail_sets=None):
    """Effective assignments; BCS membership is not an extra concurrent office.

    Aggregate permissions do not grant person-level detail. Pending warnings
    have separate review/state permission; their existence never ends an office.
    """
    from .models import (MinistryAssignment, MinistryWarning, DeaconMembership, DeaconWarning,
        BtsAssignment, BtsRole, UnitOfficeAssignment, UnitOfficeRole, UnitOfficeWarning)
    day = timezone.localdate() if day is None else day
    if type(day) is not date or day > timezone.localdate() or (
            unit_id is not None and (type(unit_id) is not int or unit_id <= 0)):
        raise ValidationError("Ngày hoặc phạm vi điều hành không hợp lệ.")
    if service_form not in (None, "", "full_time", "part_time", "volunteer") or role_kind not in (
            None, "pastor", "assistant", "staff", "secretary", "treasurer", "head", "additional"):
        raise ValidationError("Bộ lọc điều hành không hợp lệ.")
    if warning_status not in (None,"pending","resolved") or (warning_status and (service_form is not None or role_kind is not None)):
        raise ValidationError("Lọc cảnh báo riêng, không kết hợp chức vụ hoặc hình thức phục vụ.")
    historical = day < timezone.localdate()
    tid = p.tenant_id
    church = Scope("church", tid)
    required = [("report.view", ""), ("org.view", ""), ("person.view", "identity")]
    if historical:
        required.append(("audit.view", "history"))
    def allowed(scope, rights):
        return all(permission_tuple_exists(p, scope, action, field) for action, field in rights)
    full = allowed(church, required)
    units = OrganizationUnit.objects.filter(tenant_id=tid)
    if unit_id is not None:
        units = units.filter(pk=unit_id)
    if not historical or not full:
        units = units.filter(active=True)
    include_church = full and unit_id is None
    permitted = [(u, church if full else Scope("unit", u.pk)) for u in units.order_by("kind","name","pk")
        if full or allowed(Scope("unit", u.pk), required)]
    if not permitted and not include_church:
        raise PermissionDenied()
    if service_form is not None and not include_church:
        raise PermissionDenied()
    # Service form applies only to ministry assignments, not other roles.
    if service_form is not None:
        permitted = []
    warnings_rights = [("leadership.review", ""), ("person.view", "state")]
    if warning_status:
        # Do not let the filter reveal warning presence in unauthorized scopes.
        permitted = [(u,scope) for u,scope in permitted if allowed(scope,warnings_rights)]
        include_church = include_church and allowed(church,warnings_rights)
        if not permitted and not include_church:
            raise PermissionDenied()
    unique, assignments = set(), {}
    def collect(people):
        for person in people:
            unique.add(person)
            assignments[person] = assignments.get(person, 0) + 1
    def pending(model, **filters):
        rows = model.objects.filter(tenant_id=tid, cause_event__effective_on__lte=day, **filters)
        if warning_status=="resolved":
            return rows.filter(resolved_at__date__lte=day)
        return rows.filter(Q(resolved_at__isnull=True) | Q(resolved_at__date__gt=day))
    def warning_counts(rows, person_field):
        ids = list(rows.values_list(person_field, flat=True))
        return {"cases": len(ids), "people": len(set(ids))}
    church_result = None
    if include_church:
        ministry = effective_rows(MinistryAssignment, tid, day)
        if service_form is not None:
            ministry = ministry.filter(service_form=service_form)
        if role_kind is not None:
            ministry = ministry.filter(kind=role_kind)
        ministry_people = list(ministry.values_list("person_id", flat=True))
        collect(ministry_people)
        bcs = effective_rows(DeaconMembership, tid, day)
        bts = effective_rows(BtsAssignment, tid, day).filter(deacon_id__in=bcs.values("pk"))
        if role_kind is not None:
            bts = bts.filter(kind=role_kind)
        if service_form is not None:
            bts = bts.none()
        bcs_people = set(bcs.values_list("person_id", flat=True)) if role_kind is None and service_form is None else set()
        bts_people = list(bts.values_list("deacon__person_id", flat=True))
        collect(bts_people)
        # A deacon with no BTS office remains a person in BCS, but a
        # membership alone is not an additional concurrent assignment.
        unique.update(bcs_people)
        if _detail_sets is not None:
            _detail_sets.update(ministry=set(ministry_people), bcs=bcs_people, bts=set(bts_people))
        vacant = None
        if role_kind is None and service_form is None:
            vacant = []
            if not ministry.filter(kind="pastor").exists():
                vacant.append("pastor")
            for kind in ("secretary","treasurer"):
                if not bts.filter(kind=kind).exists():
                    vacant.append(kind)
            titles = BtsRole.objects.filter(tenant_id=tid)
            if historical:
                titles = titles.filter(recorded_at__date__lte=day)
            occupied = set(bts.filter(kind="additional").values_list("title",flat=True))
            vacant.extend("additional:"+name for name in titles.values_list("name",flat=True) if name not in occupied)
        church_result = {"ministry_people":len(set(ministry_people)), "ministry_assignments":len(ministry_people),
            "bcs_people":len(bcs_people) if role_kind is None and service_form is None else None,
            "bts_people":len(set(bts_people)), "bts_assignments":len(bts_people),
            "ministry_by_form":dict(ministry.values("service_form").annotate(n=Count("pk")).values_list("service_form","n")),
            "vacant_roles":vacant, "warnings":None}
        if allowed(church, warnings_rights) and role_kind is None and service_form is None:
            mw = pending(MinistryWarning)
            dw = pending(DeaconWarning)
            overdue = bcs.filter(term__expected_end__isnull=False).filter(
                Q(term__expected_end__lte=day)|Q(term__notice_on__lte=day))
            ids = list(mw.values_list("assignment__person_id",flat=True)) + list(dw.values_list("deacon__person_id",flat=True))
            due_ids = list(overdue.values_list("person_id",flat=True))
            church_result["warnings"] = {"cases":len(ids), "people":len(set(ids)),
                "term_due_people":len(set(due_ids))}
    unit_rows = []
    for unit, scope in permitted:
        offices = effective_rows(UnitOfficeAssignment, tid, day).filter(unit=unit)
        roles = UnitOfficeRole.objects.filter(tenant_id=tid, unit=unit)
        if historical:
            roles = roles.filter(recorded_at__date__lte=day)
            if not offices.exists() and not roles.exists():
                # No evidence of the unit's role catalog at this date.
                unit_rows.append({"id":unit.pk,"kind":unit.kind,"current_name":unit.name,
                    "people":None,"assignments":None,"vacant_roles":None,"warnings":None})
                continue
        if role_kind is not None:
            offices = offices.filter(kind=role_kind)
        ids = list(offices.values_list("person_id",flat=True))
        collect(ids)
        if _detail_sets is not None:
            _detail_sets[unit.pk] = set(ids)
        occupied = set(offices.values_list("role_id",flat=True))
        vacancies = [v for v in roles.values_list("pk",flat=True) if v not in occupied] if role_kind is None else None
        row = {"id":unit.pk,"kind":unit.kind,"current_name":unit.name,"people":len(set(ids)),
            "assignments":len(ids),"subgroup_assignments":offices.filter(role__subgroup__isnull=False).count(),
            "vacant_roles":vacancies,"warnings":None}
        if allowed(scope,warnings_rights) and role_kind is None:
            row["warnings"] = warning_counts(pending(UnitOfficeWarning,assignment__unit=unit),
                "assignment__person_id")
        unit_rows.append(row)
    return {"as_of":day.isoformat(),"partial_scope":not include_church,"service_form":service_form,
        "role_kind":role_kind,"warning_status":warning_status,"church":church_result,"units":unit_rows,
        "visible_people":len(unique),"visible_assignments":sum(assignments.values()),
        "visible_multi_assignment_people":sum(n>=2 for n in assignments.values()),
        "complete":not any(row["people"] is None for row in unit_rows)}


def membership_detail_allowed(p, day, kind, selection, *, new_believer=""):
    church=Scope("church",p.tenant_id)
    full=all(permission_tuple_exists(p,church,a) for a in ("report.view","org.view"))
    if kind=="cp" and selection=="outside":
        if not full:
            return False
        authority=church
    else:
        if kind not in ("cp","bn") or not isinstance(selection,str) or not selection.isascii() or not selection.isdigit() or len(selection)>19:
            return False
        unit=OrganizationUnit.objects.filter(tenant_id=p.tenant_id,pk=int(selection),kind=kind).first()
        if not unit or (not unit.active and (day==timezone.localdate() or not full)):
            return False
        authority=church if full else Scope("unit",unit.pk)
    rights=[("report.view",""),("org.view",""),("report.detail",""),
        ("report.detail","identity"),("report.detail","state"),("person.view","identity"),("person.view","state")]
    if day<timezone.localdate():
        rights.append(("audit.view","history"))
    if new_believer:
        rights.extend([("person.view","spiritual"),("report.detail","spiritual")])
    return all(permission_tuple_exists(p,authority,a,f) for a,f in rights)


def membership_detail(p, day, *, kind, selection, state="active", metric="members",
                      subgroup=None, gender="", age_min=None, age_max=None, new_believer="", page=None):
    """Use the exact counted membership set; never infer missing historical assignments."""
    from django.core.paginator import Paginator
    if type(day) is not date or day>timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    if not membership_detail_allowed(p,day,kind,selection,new_believer=new_believer):
        raise PermissionDenied()
    filters=dict(gender=gender,age_min=age_min,age_max=age_max,new_believer=new_believer)
    if metric=="care":
        if kind not in ("cp","bn") or selection=="outside" or state!="inactive" or subgroup is not None or gender or age_min is not None or age_max is not None or new_believer:
            raise ValidationError("Danh sách chăm sóc chỉ gồm hồ sơ ngưng sinh hoạt.")
        from .models import BnMembership
        unit_id=int(selection)
        church=Scope("church",p.tenant_id)
        full=all(permission_tuple_exists(p,church,a) for a in ("report.view","org.view"))
        authority=church if full else Scope("unit",unit_id)
        if not permission_tuple_exists(p,authority,"audit.view","history"):
            raise PermissionDenied()
        unit=OrganizationUnit.objects.get(pk=unit_id,tenant_id=p.tenant_id,kind=kind)
        model,field=(CpMembership,"branch_id") if kind=="cp" else (BnMembership,"department_id")
        ids=care_affiliations(p,day,model,field,{unit_id})[unit_id]
        people=Person.objects.filter(tenant_id=p.tenant_id,pk__in=ids)
        count=len(ids)
        label=unit.name+" — Ngưng sinh hoạt (chăm sóc)"
    elif kind=="cp":
        if metric!="members" or subgroup is not None or state!="active" or gender or age_min is not None or age_max is not None or new_believer:
            raise ValidationError("Chi tiết Chi Phái dùng số đang sinh hoạt.")
        data=_cp_overview(p,day)
        branch="outside" if selection=="outside" else int(selection)
        if branch=="outside":
            count=data["outside_active"]
            label="Ngoài Chi Phái"
        else:
            row=next((row for row in data["branches"] if row["id"]==branch),None)
            if not row:
                raise PermissionDenied()
            count=row["active_count"]
            label=row["current_name"]
        if count is None:
            raise PermissionDenied()
        people,_,_=_population(p,day,branch)
        states=effective_rows(MemberState,p.tenant_id,day)
        ambiguous=states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
        people=people.filter(pk__in=states.filter(state="active").exclude(person_id__in=ambiguous.values("person_id")).values("person_id"))
    elif kind=="bn":
        if metric not in ("members","primary","supplement","unassigned","subgroup") or (metric=="subgroup")!=(subgroup is not None):
            raise ValidationError("Chỉ tiêu Ban Ngành không hợp lệ.")
        unit_id=int(selection)
        sets={}
        data=_bn_overview(p,day,state=state,unit_id=unit_id,_detail_sets=sets,**filters)
        row=next((row for row in data["departments"] if row["id"]==unit_id),None)
        if not row or row["members"] is None or unit_id not in sets:
            raise PermissionDenied()
        source=sets[unit_id]
        label=row["current_name"]
        if metric=="subgroup":
            child=next((g for g in row["groups"] if g["id"]==subgroup and g["members"] is not None),None)
            if child is None or subgroup not in source["groups"]:
                raise PermissionDenied()
            ids=source["groups"][subgroup]
            count=child["members"]
            label+=" / "+child["current_name"]
        else:
            if metric=="unassigned" and day<timezone.localdate():
                raise PermissionDenied()
            ids=source[metric]
            count=row[metric]
            label+=" — "+{"members":"Ban viên","primary":"Ban chính","supplement":"Bổ sung","unassigned":"Chưa phân Ban con"}[metric]
        people=Person.objects.filter(tenant_id=p.tenant_id,pk__in=ids)
    else:
        raise PermissionDenied()
    pager=Paginator(people.order_by("pk"),50)
    if pager.count!=count:
        raise ValidationError("Nguồn chi tiết chưa khớp tổng, cần đối chiếu.")
    result=pager.get_page(page)
    batch=Person.objects.filter(tenant_id=p.tenant_id,pk__in=[person.pk for person in result.object_list])
    names=_field_values(p,batch,day,"full_name")
    codes=_field_values(p,batch,day,"member_code")
    statuses=dict(effective_rows(MemberState,p.tenant_id,day).filter(person_id__in=batch.values("pk")).values_list("person_id","state"))
    result.object_list=[{"name":names.get(person.pk) or "Không đủ dữ liệu","code":codes.get(person.pk) or "Không đủ dữ liệu",
        "state":statuses.get(person.pk)} for person in result.object_list]
    return {"page":result,"label":label,"as_of":day.isoformat(),"kind":kind,"selection":selection,
        "state":state,"metric":metric,"subgroup":subgroup,"filters":filters}


def dashboard_choices(p):
    """Only choices with an effective report or exact-fund read grant."""
    from finance.models import Fund
    from finance.reports import can_report
    church = Scope("church", p.tenant_id)
    church_report = permission_tuple_exists(p, church, "report.view")
    church_org = permission_tuple_exists(p, church, "org.view")
    funds = [f for f in Fund.objects.filter(tenant_id=p.tenant_id) if can_report(p, f)]
    fund_units = {f.unit_id for f in funds if f.unit_id}
    choices = []
    for unit in OrganizationUnit.objects.filter(tenant_id=p.tenant_id, active=True).order_by("kind","name","pk"):
        scope = Scope("unit", unit.pk)
        if unit.pk in fund_units or (church_report and church_org) or all(
                permission_tuple_exists(p, scope, a) for a in ("report.view","org.view")):
            choices.append((str(unit.pk), unit.name))
    if church_report and church_org:
        choices.insert(0,("outside","Ngoài Chi Phái"))
    return ([("all","Toàn bộ phạm vi được phép")] + choices) if church_report or funds or choices else []


def report_dashboard(p, day, *, selection="all", group="all", state="active", gender="",
                     age_min=None, age_max=None, new_believer="", prayer_start=None, prayer_end=None, capacity="",
                     finance_period="", finance_start=None, finance_end=None,
                     leadership_role="", leadership_form="", leadership_warning="", leadership_start=None):
    """U10 projections under the caller's authenticated tenant transaction.

    Never invoke the public session wrappers inside this transaction.
    Every section uses its own source permission and omits unauthorized data.
    """
    from .families import _family_summary, family_report_detail_allowed
    from .models import AgeCycle
    from finance.reports import _finance_dashboard as finance_projection
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày báo cáo không hợp lệ.")
    groups = {"all","Tín Hữu","Nhân khẩu và mới tin Chúa","Chi Phái","Ban Ngành và Ban con",
              "Tiễn–Đón","Hội Nhánh và Điểm Nhóm","Nhân sự điều hành","Gia đình","Tài chính"}
    if group not in groups or state not in ("active","inactive","deceased","all"):
        raise ValidationError("Nhóm hoặc trạng thái báo cáo không hợp lệ.")
    filtered = state != "active" or gender or age_min is not None or age_max is not None or new_believer
    if filtered and group not in ("Nhân khẩu và mới tin Chúa","Ban Ngành và Ban con","Gia đình","Hội Nhánh và Điểm Nhóm"):
        raise ValidationError("Chọn nhóm thống kê phù hợp với bộ lọc.")
    if group=="Hội Nhánh và Điểm Nhóm" and (state not in ("active","inactive") or new_believer):
        raise ValidationError("Bộ lọc cơ sở không hợp lệ.")
    if (prayer_start is not None or prayer_end is not None) and group!="Nhân khẩu và mới tin Chúa":
        raise ValidationError("Khoảng cầu nguyện chỉ dùng cho báo cáo nhân khẩu.")
    if capacity not in ("","official","external") or (capacity and group!="Hội Nhánh và Điểm Nhóm"):
        raise ValidationError("Tư cách chỉ lọc cho thống kê cơ sở.")
    if finance_period not in ("","month","quarter","year","range") or ((finance_period or finance_start is not None or finance_end is not None) and group!="Tài chính"):
        raise ValidationError("Kỳ tài chính chỉ dùng cho báo cáo tài chính.")
    if finance_period=="range":
        if type(finance_start) is not date or type(finance_end) is not date or not finance_start<=finance_end<=day:
            raise ValidationError("Khoảng ngày tài chính phải hợp lệ và không sau ngày thống kê.")
        period_start,period_end=finance_start,finance_end
    else:
        if finance_start is not None or finance_end is not None:
            raise ValidationError("Chọn khoảng tùy chỉnh khi nhập ngày bắt đầu và kết thúc.")
        first_month=1 if finance_period=="year" else ((day.month-1)//3)*3+1 if finance_period=="quarter" else day.month
        period_start,period_end=day.replace(month=first_month,day=1),day
    if (leadership_role or leadership_form or leadership_warning or leadership_start is not None) and group!="Nhân sự điều hành":
        raise ValidationError("Bộ lọc điều hành chỉ dùng cho báo cáo nhân sự điều hành.")
    if leadership_form not in ("","unknown","full_time","part_time","volunteer") or leadership_role not in ("","pastor","assistant","staff","secretary","treasurer","head","additional") or leadership_warning not in ("","pending","resolved"):
        raise ValidationError("Bộ lọc điều hành không hợp lệ.")
    if leadership_start is not None and (type(leadership_start) is not date or leadership_start>=day):
        raise ValidationError("Ngày đầu kỳ điều hành phải trước ngày thống kê.")
    service_form = "" if leadership_form=="unknown" else leadership_form or None
    role_kind = leadership_role or None
    warning_status = leadership_warning or None
    filters=dict(gender=gender,age_min=age_min,age_max=age_max,new_believer=new_believer)
    choices = dict(dashboard_choices(p))
    if selection not in choices:
        raise PermissionDenied()
    outside = selection=="outside"
    if outside and group not in ("all","Tín Hữu","Nhân khẩu và mới tin Chúa","Gia đình"):
        raise ValidationError("Ngoài Chi Phái chỉ có báo cáo Tín Hữu, nhân khẩu và gia đình.")
    unit = None if selection in ("all","outside") else OrganizationUnit.objects.get(tenant_id=p.tenant_id, pk=int(selection), active=True)
    uid = unit.pk if unit else None
    if group=="Gia đình" and unit and unit.kind in ("hn","dn") and state!="active":
        raise ValidationError("Gia đình tại cơ sở dùng trạng thái đang sinh hoạt tại cơ sở.")
    church = Scope("church", p.tenant_id)
    historical = day < timezone.localdate()
    church_history = not historical or permission_tuple_exists(p, church, "audit.view", "history")
    unit_history = not historical or (unit is not None and (
        (church_history and all(permission_tuple_exists(p,church,a) for a in ("report.view","org.view"))) or
        (not all(permission_tuple_exists(p,church,a) for a in ("report.view","org.view")) and
         permission_tuple_exists(p,Scope("unit",uid),"audit.view","history"))))
    sections = []
    def metric(label, value):
        return {"label":label,"value":value if value is not None else "Không đủ dữ liệu"}
    def metrics(obj, pairs):
        return [metric(label,obj.get(key)) for key,label in pairs]
    def add(title, data, rows, *, note=""):
        if group not in ("all",title):
            return
        sections.append({"title":title,"rows":rows,"note":note,
            "partial":data.get("partial_scope",False),"incomplete":data.get("complete") is False})
    def membership_link(kind, selection, title, value, **extra):
        from urllib.parse import urlencode
        from django.urls import reverse
        if value is None or not membership_detail_allowed(p,day,kind,str(selection),
                new_believer=extra.get("new_believer","")):
            return None
        params={"kind":kind,"scope":selection,"day":day.isoformat(),**extra}
        return {"title":title,"value":value,"url":reverse("reports_membership_detail")+"?"+
            urlencode({k:v for k,v in params.items() if v is not None and v!=""})}
    def _finance_dashboard(principal, start, end, *, unit_id=None):
        return finance_projection(principal,period_start,period_end,unit_id=unit_id)
    def permitted(fn):
        try:
            return fn()
        except PermissionDenied:
            return None
    if (unit is None or unit.kind == "cp") and group in ("all","Tín Hữu","Nhân khẩu và mới tin Chúa"):
        branch = "outside" if outside else uid if unit else "church"
        if (unit and unit_history) or (unit is None and church_history):
            d = permitted(lambda:_population_summary(p,day,branch=branch))
            if d is not None:
                rows = metrics(d,[("total","Tổng hồ sơ Tín Hữu (lưu trữ)"),("missing_state","Thiếu trạng thái")])
                rows += metrics(d["states"],[("active","Đang sinh hoạt"),("inactive","Ngưng sinh hoạt"),("deceased","Qua đời")])
                add("Tín Hữu",d,rows)
                if group in ("all","Tín Hữu") and population_detail_allowed(p,selection,day):
                    for row,key in zip(rows,("all","missing","active","inactive","deceased")):
                        row["detail_state"]=key
            d = permitted(lambda:_demographic_summary(p,day,branch=branch,state=state,prayer_start=prayer_start,prayer_end=prayer_end,**filters)) if group in ("all","Nhân khẩu và mới tin Chúa") else None
            if d is not None:
                rows = metrics(d,[("selected_total","Tín Hữu theo bộ lọc"),("filter_unknown","Thiếu dữ liệu bộ lọc")])
                if d["gender"] is not None:
                    rows += metrics(d["gender"],[("male","Nam"),("female","Nữ"),("missing","Chưa khai giới tính"),("unknown_history","Thiếu lịch sử giới tính")])
                if d["ages"] is not None:
                    rows += metrics(d["ages"],[("missing","Thiếu ngày sinh"),("unknown_history","Thiếu lịch sử ngày sinh")])
                    rows += [metric(str(age)+" tuổi",n) for age,n in sorted(d["ages"]["distribution"].items())]
                if d["new_believers"] is not None:
                    rows += metrics(d["new_believers"],[("count","Tín Hữu mới tin Chúa"),("unknown_history","Thiếu lịch sử phân loại")])
                if d["prayer"] is not None:
                    rows += metrics(d["prayer"],[("count","Cầu nguyện tin Chúa trong kỳ"),("unknown_history","Thiếu lịch sử ngày cầu nguyện")])
                new = d["new_intake"]
                rows += metrics(new,[("prayer","Mới cầu nguyện tin Chúa — đang sinh hoạt"),("arrival","Mới chuyển đến — đã ghi nhận nguồn, đang sinh hoạt")])
                add("Nhân khẩu và mới tin Chúa",d,rows,note="Kỳ tín hữu mới: "+new["start"]+" – "+new["end"]+".")
    if not outside and unit is None and group in ("all","Chi Phái"):
        # A church viewer needs the separate history grant for old totals.
        d = permitted(lambda:_cp_overview(p,day)) if church_history else None
        if d is not None:
            rows = []
            for row in d["branches"]:
                label=row["current_name"]
                rows += [metric(label+" — Đang sinh hoạt",row["active_count"]),metric(label+" — Ngưng sinh hoạt (chăm sóc)",row["inactive_care_count"])]
                if row["new_intake"] is not None:
                    rows += [metric(label+" — "+title,row["new_intake"][key]) for key,title in (("prayer","Mới cầu nguyện tin Chúa"),("arrival","Mới chuyển đến (đã ghi nhận nguồn)"))]
            if not d["partial_scope"]:
                rows += metrics(d,[("church_active","Đang sinh hoạt HT"),("outside_active","Ngoài Chi Phái"),("difference","Chênh lệch đối chiếu")])
            add("Chi Phái",d,rows,note="Danh bạ chỉ đang sinh hoạt. Tín hữu mới từ đầu năm tới ngày thống kê; số ngưng sinh hoạt dùng lịch sử riêng.")
            links=[membership_link("cp",row["id"],row["current_name"],row["active_count"]) for row in d["branches"]]
            links += [membership_link("cp",row["id"],row["current_name"]+" — Ngưng sinh hoạt (chăm sóc)",row.get("inactive_care_count"),metric="care",state="inactive") for row in d["branches"]]
            if not d["partial_scope"]:
                links.append(membership_link("cp","outside","Ngoài Chi Phái",d["outside_active"]))
            sections[-1]["membership_links"]=[link for link in links if link]
    if not outside and group in ("all","Ban Ngành và Ban con","Tiễn–Đón") and ((unit is None and church_history) or (unit and unit.kind=="bn" and unit_history)):
        d = permitted(lambda:_bn_overview(p,day,unit_id=uid,state=state,**filters)) if group!="Tiễn–Đón" else None
        if d is not None:
            rows=[]
            for row in d["departments"]:
                label=row["current_name"]
                rows += [metric(label+" — "+title,row.get(key)) for key,title in (
                    ("members","Ban viên theo bộ lọc"),("primary","Ban chính"),("supplement","Bổ sung"),("unassigned","Chưa phân Ban con"),("unknown_group","Thiếu lịch sử Ban con"),("inactive_care_count","Ngưng sinh hoạt (chăm sóc)"))]
                rows += [metric(label+" / "+g["current_name"],g["members"]) for g in row["groups"]]
            if not d["partial_scope"]:
                rows += metrics(d,[("church_total","Tín Hữu HT đang sinh hoạt"),("primary_total","Ban chính theo tuổi"),("supplement_total","Phụ Nữ bổ sung"),("unclassified","Chưa phân Ban chính")])
            add("Ban Ngành và Ban con",d,rows)
            links=[]
            for row in d["departments"]:
                links.append(membership_link("bn",row["id"],row["current_name"]+" — Ngưng sinh hoạt (chăm sóc)",row.get("inactive_care_count"),metric="care",state="inactive"))
                for key,title in (("members","Ban viên"),("primary","Ban chính"),("supplement","Bổ sung"),("unassigned","Chưa phân Ban con")):
                    if key=="unassigned" and historical:
                        continue
                    links.append(membership_link("bn",row["id"],row["current_name"]+" — "+title,
                        row.get(key),metric=key,state=state,**filters))
                for g in row["groups"]:
                    links.append(membership_link("bn",row["id"],row["current_name"]+" / "+g["current_name"],
                        g["members"],metric="subgroup",subgroup=g["id"],state=state,**filters))
            sections[-1]["membership_links"]=[link for link in links if link]
        if not historical and group in ("all","Tiễn–Đón"):
            cycle=AgeCycle.objects.filter(tenant_id=p.tenant_id).order_by("-cutoff_date","-pk").first()
            if cycle:
                d=permitted(lambda:_age_cycle_statistics(p,cycle.pk,unit_id=uid))
                if d is not None:
                    data=d["projection"] or d["actual"]
                    rows=[metric("Ngày giới hạn",d["cutoff"])]
                    if data is not None:
                        rows += metrics(data,[("primary_moves","Chuyển Ban chính"),("primary_out","Tiễn"),("primary_in","Đón"),("primary_group_moves","Chuyển Ban con"),("supplement_group_moves","Chuyển nhóm Phụ Nữ")])
                        if d["actual"] is not None:
                            rows+=metrics(data,[("success","Thành công"),("error","Lỗi"),("exception","Ngoại lệ"),("pending","Chưa xử lý")])
                    else:
                        rows.append(metric("Kết quả",None))
                    add("Tiễn–Đón",d,rows,note="Dự kiến, không đổi hiện hành" if d["projection"] is not None else "Kết quả ghi nhận hoặc chưa có dữ liệu.")
    if not outside and group in ("all","Hội Nhánh và Điểm Nhóm") and (unit is None or unit.kind in ("hn","dn")):
        d=permitted(lambda:_base_overview(p,day,unit_id=uid,state=state,capacity=capacity,gender=gender,age_min=age_min,age_max=age_max))
        if d is not None:
            rows=metrics(d,[("visible_unique","Người duy nhất"),("visible_relations","Lượt sinh hoạt cơ sở"),("visible_official","Chính thức"),("visible_external","Bên ngoài")])
            for row in d["units"]:
                rows += [metric(row["current_name"]+" — "+label,row[key]) for key,label in (("total","Tổng"),("official","Chính thức"),("external","Bên ngoài"))]
            add("Hội Nhánh và Điểm Nhóm",d,rows,note="Không cộng vào tổng Tín Hữu HT.")
            from urllib.parse import urlencode
            from django.urls import reverse
            links=[]
            for row in d["units"]:
                if row["total"] is None or not base_detail_allowed(p,day,row["id"],state):
                    continue
                for metric,label,kind in (("total","Tổng",capacity),("official","Chính thức","official"),("external","Bên ngoài","external")):
                    if capacity and kind!=capacity:
                        continue
                    params={"unit_id":row["id"],"day":day.isoformat(),"state":state,"capacity":kind,
                            "gender":gender,"age_min":age_min,"age_max":age_max}
                    links.append({"title":row["current_name"]+" — "+label,"value":row[metric],
                        "url":reverse("reports_base_detail")+"?"+urlencode({k:v for k,v in params.items() if v not in ("",None)})})
            sections[-1]["base_links"]=links
    d=permitted(lambda:_leadership_summary(p,day,unit_id=uid,service_form=service_form,role_kind=role_kind,warning_status=warning_status)) if not outside and group in ("all","Nhân sự điều hành") else None
    def leadership_rows(d):
        rows=metrics(d,[("visible_people","Người duy nhất"),("visible_assignments","Lượt chức vụ"),("visible_multi_assignment_people","Người kiêm nhiệm")])
        if d["church"] is not None:
            rows+=metrics(d["church"],[(key,label) for key,label in (("ministry_people","Mục vụ"),("bcs_people","Ban Chấp Sự"),("bts_people","Ban Trị Sự")) if d["church"][key] is not None])
            if d["church"]["warnings"] is not None:
                rows+=metrics(d["church"]["warnings"],[("cases","Cảnh báo đã xử lý" if warning_status=="resolved" else "Cảnh báo chưa xử lý"),("people","Người có cảnh báo"),("term_due_people","Người đến hạn nhiệm kỳ")])
        for row in d["units"]:
            rows+=[metric(row["current_name"]+" — "+label,row[key]) for key,label in (("people","Người"),("assignments","Chức vụ"))]
            if row["warnings"] is not None:
                rows.append(metric(row["current_name"]+" — "+("Cảnh báo đã xử lý" if warning_status=="resolved" else "Cảnh báo chưa xử lý"),row["warnings"]["cases"]))
                rows.append(metric(row["current_name"]+" — Người có cảnh báo",row["warnings"]["people"]))
        return rows
    if d is not None:
        rows=leadership_rows(d)
        note="Lọc tình trạng cảnh báo chỉ áp dụng số cảnh báo, không thay đổi phân công hiệu lực." if warning_status else ""
        previous=None
        if leadership_start is not None:
            previous=_leadership_summary(p,leadership_start,unit_id=uid,service_form=service_form,role_kind=role_kind,warning_status=warning_status)
            rows=[metric("Cuối kỳ "+day.isoformat()+" — "+row["label"],row["value"]) for row in rows]
            rows += [metric("Đầu kỳ "+leadership_start.isoformat()+" — "+row["label"],row["value"]) for row in leadership_rows(previous)]
            note += " Kỳ "+leadership_start.isoformat()+" đến "+day.isoformat()+"; hai ảnh chụp theo hiệu lực, không cộng thành số phát sinh."
            if previous["partial_scope"] or d["partial_scope"]:
                note += " Một hoặc cả hai mốc chỉ có phạm vi được phép."
        add("Nhân sự điều hành",{**d,"partial_scope":d["partial_scope"] or bool(previous and previous["partial_scope"]), "complete":d["complete"] and (previous is None or previous["complete"])},rows,note=note.strip())
        from urllib.parse import urlencode
        from django.urls import reverse
        links = []
        if d["church"] is not None:
            for kind, label in (("ministry","Mục vụ"),("bcs","Ban Chấp Sự"),("bts","Ban Trị Sự")):
                if d["church"][kind+"_people"] is not None and not warning_status and leadership_detail_allowed(p,day,kind):
                    links.append({"title":label,"value":d["church"][kind+"_people"],"url":reverse("reports_leadership_detail")+"?"+urlencode({"day":day.isoformat(),"kind":kind,"leadership_role":leadership_role,"leadership_form":leadership_form})})
        for row in d["units"]:
            if row["people"] is not None and not warning_status and leadership_detail_allowed(p,day,"unit",row["id"]):
                links.append({"title":row["current_name"],"value":row["people"],"url":reverse("reports_leadership_detail")+"?"+urlencode({"day":day.isoformat(),"kind":"unit","unit_id":row["id"],"leadership_role":leadership_role,"leadership_form":leadership_form})})
        if previous is not None:
            # Detail links remain explicitly as-of; never represent a sum across the period.
            for link in links:
                link["title"]="Cuối kỳ "+day.isoformat()+" — "+link["title"]
            if previous["church"] is not None:
                for kind,label in (("ministry","Mục vụ"),("bcs","Ban Chấp Sự"),("bts","Ban Trị Sự")):
                    value=previous["church"][kind+"_people"]
                    if value is not None and not warning_status and leadership_detail_allowed(p,leadership_start,kind):
                        links.append({"title":"Đầu kỳ "+leadership_start.isoformat()+" — "+label,"value":value,"url":reverse("reports_leadership_detail")+"?"+urlencode({"day":leadership_start.isoformat(),"kind":kind,"leadership_role":leadership_role,"leadership_form":leadership_form})})
            for row in previous["units"]:
                if row["people"] is not None and not warning_status and leadership_detail_allowed(p,leadership_start,"unit",row["id"]):
                    links.append({"title":"Đầu kỳ "+leadership_start.isoformat()+" — "+row["current_name"],"value":row["people"],"url":reverse("reports_leadership_detail")+"?"+urlencode({"day":leadership_start.isoformat(),"kind":"unit","unit_id":row["id"],"leadership_role":leadership_role,"leadership_form":leadership_form})})
        sections[-1]["leadership_links"] = links
    d=permitted(lambda:_family_summary(p,day,scope="outside" if outside else uid if unit else "church",state="base" if unit and unit.kind in ("hn","dn") else state,**filters)) if group in ("all","Gia đình") else None
    if d is not None:
        rows=metrics(d,[("total","Gia đình"),("linked_people","Tín Hữu liên kết"),("unlinked_people","Tín Hữu chưa liên kết")])
        if d["stats"] is not None:
            rows+=metrics(d["stats"],[("yes","Có người chưa tin Chúa"),("no","Không"),("unknown","Chưa khai báo"),("missing","Có nhưng chưa rõ số"),("declared","Số người đã khai báo"),("rate","Tỷ lệ có (%)")])
        add("Gia đình",d,rows)
        if d["total"] is not None and family_report_detail_allowed(p,day,d["scope"],new_believer=new_believer):
            from urllib.parse import urlencode
            from django.urls import reverse
            query = {"scope":d["scope"],"day":day.isoformat(),"state":d["state"],**filters}
            sections[-1]["family_link"] = reverse("reports_family_detail")+"?"+urlencode({k:v for k,v in query.items() if v is not None and v!=""})
            if d["stats"] is not None and family_report_detail_allowed(p,day,d["scope"],metric="yes",new_believer=new_believer):
                sections[-1]["family_metric_links"]=[
                    {"title":label,"value":d["stats"][key],"url":reverse("reports_family_detail")+"?"+
                        urlencode({**{k:v for k,v in query.items() if v is not None and v!=""},"metric":key})}
                    for key,label in (("yes","Có người chưa tin Chúa"),("no","Không"),("unknown","Chưa khai báo"),
                                      ("missing","Có nhưng chưa rõ số"),("declared","Số người đã khai báo"))]
    d=permitted(lambda:_finance_dashboard(p,day.replace(day=1),day,unit_id=uid)) if not outside and group in ("all","Tài chính") else None
    if d is not None:
        rows=[]
        money=(("carry_forward","Tồn đầu"),("opening_in_period","Khởi tạo"),("income","Thu"),("expense","Chi"),("transfer_in","Kết chuyển vào"),("transfer_out","Kết chuyển ra"),("adjustment","Điều chỉnh"),("closing","Tồn cuối"))
        if d["church"] and d["church"]["totals"] is not None:
            prefix="Hội Thánh" if d["church"]["complete"] else "Hội Thánh (phạm vi một phần)"
            rows += [metric(prefix+" — "+label+" (VNĐ)",d["church"]["totals"].get(key)) for key,label in money]
        for row in (d["church"]["funds"] if d["church"] else [])+d["units"]:
            rows += [metric(row["fund_name"]+" — "+label+" (VNĐ)",(row["totals"] or {}).get(key)) for key,label in money]
            rows.append(metric(row["fund_name"]+" — Trạng thái kỳ",{"locked":"Đã khóa","mixed":"Khóa một phần","open":"Đang mở","not_applicable":"Không áp dụng"}[row["period"]["status"]]))
            rows.append(metric(row["fund_name"]+" — Cảnh báo hiện tại",len(row["alerts"])))
        add("Tài chính",{"partial_scope":not d["church"] or not d["church"]["complete"]},rows,
            note="Kỳ "+d["start"]+" đến "+d["end"]+"; cảnh báo ngày "+d["alerts_as_of"]+". Không cộng tiền các đơn vị.")
    if not sections:
        raise PermissionDenied()
    return {"as_of":day.isoformat(),"selection":selection,"scope_label":choices[selection],"sections":sections,
            "group":group,"filters":{**filters,"state":state,"prayer_start":prayer_start,"prayer_end":prayer_end,"capacity":capacity,
                "finance_period":finance_period,"finance_start":finance_start,"finance_end":finance_end,
                "leadership_role":leadership_role,"leadership_form":leadership_form,"leadership_warning":leadership_warning,"leadership_start":leadership_start}}


def dashboard_export_allowed(p, dashboard):
    """One explicit non-finance group; exact authority, no mixed-scope export.

    Require field export rights for all field-based metrics included in the
    projection. Finance continues through its existing per-fund export.
    """
    group = dashboard["group"]
    if group in ("all","Tài chính") or len(dashboard["sections"]) != 1:
        return False
    church = Scope("church",p.tenant_id)
    selected = dashboard["selection"]
    scope = church if selected in ("all","outside") else Scope("unit",int(selected))
    if selected=="all" and (dashboard["sections"][0]["partial"] or
            not permission_tuple_exists(p,church,"report.view")):
        return False
    required = [""]
    if group in ("Tín Hữu","Nhân khẩu và mới tin Chúa","Chi Phái","Ban Ngành và Ban con",
                 "Tiễn–Đón","Hội Nhánh và Điểm Nhóm","Nhân sự điều hành","Gia đình"):
        required += ["identity","state"]
    if group=="Nhân khẩu và mới tin Chúa" or dashboard["filters"]["new_believer"]:
        required += ["spiritual"]
    if group=="Gia đình":
        required += ["family"]
    # Match the source's authority selector, not merely report.view/org.view.
    # A church report grant without family/leadership rights must never
    # authorize export of a projection read using a separate unit grant.
    day = _date_value(dashboard["as_of"])
    if day is None:
        return False
    historical = day < timezone.localdate()
    source_rights = [("report.view","")]
    if selected!="all" or group in ("Chi Phái","Ban Ngành và Ban con","Tiễn–Đón","Hội Nhánh và Điểm Nhóm","Nhân sự điều hành"):
        source_rights.append(("org.view",""))
    if group=="Gia đình":
        from .families import LIST_RIGHTS
        source_rights.extend(LIST_RIGHTS)
    if group in ("Nhân sự điều hành","Tiễn–Đón"):
        source_rights.append(("person.view","identity"))
    if group=="Tiễn–Đón":
        source_rights.append(("person.view","state"))
    selector_rights = list(source_rights)
    if historical and group in ("Gia đình","Nhân sự điều hành","Hội Nhánh và Điểm Nhóm") or group=="Hội Nhánh và Điểm Nhóm" and dashboard["filters"]["state"]=="inactive":
        selector_rights.append(("audit.view","history"))
    def allows(authority, rights):
        return all(permission_tuple_exists(p,authority,a,f) for a,f in rights)
    authority = church if scope.kind=="church" or allows(church,selector_rights) else scope
    view_rights = list(selector_rights)
    if historical or dashboard["filters"].get("leadership_start") is not None:
        view_rights.append(("audit.view","history"))
    filters=dashboard["filters"]
    if filters["gender"] or filters["age_min"] is not None or filters["age_max"] is not None:
        view_rights.append(("person.view","identity"))
    if filters["new_believer"]:
        view_rights.append(("person.view","spiritual"))
    # Re-evaluate source projection before delivery in export_dashboard;
    # all existing field export requirements remain mandatory.
    return allows(authority,view_rights) and allows(authority,[("report.export",field) for field in required])


def export_dashboard(p, dashboard):
    from .access import effective_grants
    from .member_xlsx import member_workbook
    from .models import Tenant
    if not dashboard_export_allowed(p,dashboard):
        raise PermissionDenied()
    from .context import admit_excel_work
    admit_excel_work()
    grants=set(effective_grants(p.tenant_id,p.member_id,timezone.now()).values_list("pk",flat=True))
    section=dashboard["sections"][0]
    rows=section["rows"]
    if len(rows)>20000:
        raise ValidationError("Báo cáo vượt 20.000 dòng.")
    metadata=[("Hội Thánh",Tenant.objects.get(pk=p.tenant_id).name),
        ("Phạm vi",dashboard["scope_label"]),("Nhóm",section["title"]),
        ("Ngày thống kê",dashboard["as_of"]),("Thời điểm xuất",timezone.localtime().isoformat()),
        ("Phạm vi một phần","Có" if section["partial"] else "Không"),
        ("Thiếu dữ liệu","Có" if section["incomplete"] else "Không"),("Ghi chú",section["note"])]
    metadata += [(key,value if value not in ("",None) else "Không chọn")
                 for key,value in dashboard["filters"].items()]
    payload=member_workbook([("label","Chỉ tiêu"),("value","Giá trị")],rows,metadata,sheet_name="Báo cáo")
    if len(payload)>20*1024*1024:
        raise ValidationError("File vượt 20 MiB.")
    if not grants.issubset(set(effective_grants(p.tenant_id,p.member_id,timezone.now()).values_list("pk",flat=True))) or not dashboard_export_allowed(p,dashboard):
        raise PermissionDenied()
    # Recompute the authorized projection at delivery time, so a change
    # to optional field permissions (even within an unchanged grant)
    # cannot leave stale sensitive metrics in the workbook.
    latest=report_dashboard(p,_date_value(dashboard["as_of"]),selection=dashboard["selection"],
        group=dashboard["group"],**dashboard["filters"])
    if latest["sections"] != dashboard["sections"] or not dashboard_export_allowed(p,latest):
        raise PermissionDenied()

    AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="report.export",
        object_kind="statistics_report",object_id=str(p.tenant_id),result="success",
        after={"scope":dashboard["selection"],"group":dashboard["group"],"as_of":dashboard["as_of"],
               "filters":{key:str(value) if value is not None else None for key,value in dashboard["filters"].items()},
               "format":"xlsx","rows":len(rows)})
    return payload


def population_detail_allowed(p, selection, day):
    """A report summary is never a grant to enumerate its source people."""
    church=Scope("church",p.tenant_id)
    if selection in ("all","outside"):
        authority=church
        if selection=="outside" and not permission_tuple_exists(p,church,"org.view"):
            return False
    else:
        if not isinstance(selection,str) or not selection.isdigit():
            return False
        unit=OrganizationUnit.objects.filter(tenant_id=p.tenant_id,pk=int(selection),
            kind="cp",active=True).first()
        if not unit:
            return False
        authority=church if all(permission_tuple_exists(p,church,a) for a in ("report.view","org.view")) else Scope("unit",unit.pk)
    rights=[("report.view",""),("report.detail",""),("report.detail","identity"),
        ("report.detail","state"),("person.view","identity"),("person.view","state")]
    if authority.kind=="unit":
        rights.append(("org.view",""))
    if day<timezone.localdate():
        rights.append(("audit.view","history"))
    return all(permission_tuple_exists(p,authority,a,f) for a,f in rights)


def population_detail(p, day, *, selection="all", state="all", page=None):
    """Exact same official population and effective states as summary counts."""
    from django.core.paginator import Paginator
    if type(day) is not date or day>timezone.localdate() or state not in ("all","active","inactive","deceased","missing"):
        raise ValidationError("Bộ lọc chi tiết không hợp lệ.")
    if selection not in dict(dashboard_choices(p)) or not population_detail_allowed(p,selection,day):
        raise PermissionDenied()
    branch="church" if selection=="all" else "outside" if selection=="outside" else int(selection)
    people,_,authority=_population(p,day,branch)
    states=effective_rows(MemberState,p.tenant_id,day).filter(person_id__in=people.values("pk"))
    ambiguous=states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    valid=states.exclude(person_id__in=ambiguous.values("person_id"))
    if state=="missing":
        people=people.exclude(pk__in=valid.values("person_id"))
    elif state!="all":
        people=people.filter(pk__in=valid.filter(state=state).values("person_id"))
    pager=Paginator(people.order_by("pk"),50)
    result=pager.get_page(page)
    batch=Person.objects.filter(tenant_id=p.tenant_id,pk__in=[person.pk for person in result.object_list])
    names=_field_values(p,batch,day,"full_name")
    codes=_field_values(p,batch,day,"member_code")
    status=dict(valid.filter(person_id__in=batch.values("pk")).values_list("person_id","state"))
    result.object_list=[{"name":names.get(person.pk) or "Không đủ dữ liệu",
        "code":codes.get(person.pk) or "Không đủ dữ liệu","state":status.get(person.pk,"missing")}
        for person in result.object_list]
    return {"page":result,"as_of":day.isoformat(),"selection":selection,
            "scope_label":dict(dashboard_choices(p))[selection],"state":state}


def leadership_detail_allowed(p, day, kind, unit_id=None):
    """Require report-detail rights at the same authority as the aggregate."""
    church = Scope("church", p.tenant_id)
    required = [("report.view", ""), ("org.view", ""), ("person.view", "identity")]
    if day < timezone.localdate():
        required.append(("audit.view", "history"))
    def allowed(scope, rights):
        return all(permission_tuple_exists(p, scope, action, field) for action, field in rights)
    full = allowed(church, required)
    if kind in ("ministry", "bcs", "bts") and unit_id is None:
        if not full:
            return False
        authority = church
    elif kind == "unit" and type(unit_id) is int and 0 < unit_id <= 9223372036854775807:
        unit = OrganizationUnit.objects.filter(tenant_id=p.tenant_id, pk=unit_id).first()
        if unit is None or (not unit.active and (not full or day == timezone.localdate())):
            return False
        authority = church if full else Scope("unit", unit.pk)
    else:
        return False
    return allowed(authority, required + [("report.detail", ""), ("report.detail", "identity")])


def leadership_detail(p, day, *, kind, unit_id=None, page=None, leadership_role="", leadership_form=""):
    """Enumerate only the exact distinct person set of one authorized metric."""
    from django.core.paginator import Paginator
    if type(day) is not date or day > timezone.localdate():
        raise ValidationError("Ngày thống kê không hợp lệ.")
    if not leadership_detail_allowed(p, day, kind, unit_id):
        raise PermissionDenied()
    sets = {}
    if leadership_form not in ("","unknown","full_time","part_time","volunteer") or leadership_role not in ("","pastor","assistant","staff","secretary","treasurer","head","additional"):
        raise ValidationError("Bộ lọc điều hành không hợp lệ.")
    service_form = "" if leadership_form=="unknown" else leadership_form or None
    data = _leadership_summary(p, day, unit_id=unit_id, service_form=service_form, role_kind=leadership_role or None, _detail_sets=sets)
    if kind == "unit":
        row = next((r for r in data["units"] if r["id"] == unit_id), None)
        if row is None or row["people"] is None or unit_id not in sets:
            raise PermissionDenied()
        ids, count, label = sets[unit_id], row["people"], row["current_name"]
    else:
        if kind not in sets or data["church"] is None:
            raise PermissionDenied()
        ids, count = sets[kind], data["church"][kind + "_people"]
        if count is None:
            raise PermissionDenied()
        label = {"ministry": "Mục vụ", "bcs": "Ban Chấp Sự", "bts": "Ban Trị Sự"}[kind]
    people = Person.objects.filter(tenant_id=p.tenant_id, pk__in=ids)
    pager = Paginator(people.order_by("pk"), 50)
    if pager.count != count:
        raise ValidationError("Nguồn chi tiết chưa khớp tổng.")
    result = pager.get_page(page)
    batch = people.filter(pk__in=[person.pk for person in result.object_list])
    names = _field_values(p, batch, day, "full_name")
    result.object_list = [{"name": names.get(person.pk) or "Không đủ dữ liệu"} for person in result.object_list]
    return {"page": result, "label": label, "as_of": day.isoformat(), "kind": kind, "unit_id": unit_id,
        "leadership_role":leadership_role,"leadership_form":leadership_form}
