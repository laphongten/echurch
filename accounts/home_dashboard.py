"""Home v5 server projections. No fixture data, raw audit payload or client-supplied tenant."""
from dataclasses import dataclass
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac

from tenancy import people, organization, church_leadership
from tenancy.models import (
    BnMembership, BtsAssignment, CpMembership, DeaconWarning, LeadershipTerm,
    MinistryAssignment, MinistryWarning, NewBelieverPeriod, PersonVersion,
)
from tenancy.families import LIST_RIGHTS, scope_choices, scope_has
from tenancy.scope_policy import Scope


PAGE_SIZE = 25
# Explicit, source-backed rules only. No inferred deadlines or automatic state changes.
MODULES = (
    ("members", "Tín hữu"), ("cp", "Chi phái"), ("department", "Ban ngành"),
    ("care", "Chăm sóc"), ("ministry", "Mục vụ"), ("deacons", "Ban Chấp sự"),
)


def route(name, *, query=None, args=None, fragment=""):
    return reverse(name, args=args) + ("?" + urlencode(query) if query else "") + ("#" + fragment if fragment else "")


def church_list(p):
    return all(people.allowed(p, "person.view", field) for field in ("identity", "state"))


def care_allowed(p):
    return church_list(p) and all(people.allowed(p, action, "spiritual") for action in ("person.view", "person.search"))


def activity_keys(p):
    # Church-level history and identity/state required. Do not combine grants
    # from separate units or disclose presence of other subjects' history.
    if not church_list(p):
        return set()
    return people.church_history_keys(p)


def activity_rows(p):
    keys = activity_keys(p)
    if not keys:
        return None
    # Same history key predicate used by person_history. Limit to current
    # official people; never read security or account access AuditEvent rows.
    return PersonVersion.objects.filter(
        tenant_id=p.tenant_id, person_id__in=people.official_query(p).values("pk"),
        recorded_at__lte=timezone.now(),
    ).filter(people.history_key_filter(keys)).select_related("person").order_by("-recorded_at", "-pk")


def activity_item(row):
    return {
        "title": "Cập nhật lịch sử tín hữu", "name": row.person.full_name,
        "actor": f"Tài khoản #{row.actor_id}", "recorded": row.recorded_at,
        "effective": row.effective_on, "url": route("person_history", args=[row.person_id]),
        "detail_url": route("home_activity_detail", args=[row.pk]),
        "profile_url": route("person_detail", args=[row.person_id]),
    }


@dataclass
class WorkGroup:
    key: str
    module: str
    title: str
    description: str
    query: object
    kind: str = "person"


def work_groups(p):
    # The stricter church permission gates intentionally omit partial-unit
    # projections until an exact server-side source policy exists for each.
    groups = []
    org = people.allowed(p, "org.view")
    if church_list(p):
        active = people.current_official_query(p, "active").order_by("normalized_name", "pk")
        groups.append(WorkGroup("missing-birth", "members", "Hồ sơ thiếu ngày sinh",
            "Hồ sơ đang sinh hoạt chưa khai ngày sinh.", active.filter(birth_date__isnull=True)))
        if org:
            bn = BnMembership.objects.filter(tenant_id=p.tenant_id, kind="primary", valid_to__isnull=True)
            cp = CpMembership.objects.filter(tenant_id=p.tenant_id, valid_to__isnull=True)
            groups += [
                WorkGroup("missing-department", "department", "Tín hữu chưa được phân Ban chính",
                          "Hồ sơ đang sinh hoạt chưa có Ban chính.", active.exclude(pk__in=bn.values("person_id"))),
                WorkGroup("outside-cp", "cp", "Tín hữu chưa được phân bổ Chi phái",
                          "Danh sách Ngoài Chi Phái; phân bổ Chi Phái không bắt buộc.", active.exclude(pk__in=cp.values("person_id"))),
            ]
        if care_allowed(p):
            periods = NewBelieverPeriod.objects.filter(tenant_id=p.tenant_id, valid_to__isnull=True)
            groups.append(WorkGroup("care-new", "care", "Theo dõi chăm sóc tân tín hữu",
                "Đang sinh hoạt, còn phân loại mới tin Chúa; không phải cảnh báo quá hạn.",
                active.filter(pk__in=periods.values("person_id"))))
    if church_leadership.can_view(p):
        offices = BtsAssignment.objects.filter(tenant_id=p.tenant_id, valid_to__isnull=True)
        occupied = set(offices.values_list("kind", flat=True))
        # Exact fixed-position vacancy rule used by leadership_roster.
        vacant = [label for kind, label in BtsAssignment._meta.get_field("kind").choices
                  if kind in church_leadership.FIXED and kind not in occupied]
        groups.append(WorkGroup("deacon-vacant", "deacons", "Vị trí Ban Trị sự còn trống",
            "Vị trí cố định chưa có người đảm nhiệm.", vacant, "vacant"))
    if (org and people.allowed(p, "person.view", "identity") and people.allowed(p, "person.view", "state")
            and people.allowed(p, "leadership.review")):
        groups += [
            WorkGroup("ministry-warning", "ministry", "Cảnh báo chức vụ Mục vụ",
                      "Cảnh báo nguồn chưa được rà soát.",
                      MinistryWarning.objects.filter(tenant_id=p.tenant_id, resolved_at__isnull=True)
                      .select_related("assignment__person", "cause_event").order_by("cause_event__effective_on", "pk"), "ministry"),
            WorkGroup("deacon-warning", "deacons", "Cảnh báo nhân sự Ban Chấp sự",
                      "Cảnh báo nguồn chưa được rà soát.",
                      DeaconWarning.objects.filter(tenant_id=p.tenant_id, resolved_at__isnull=True)
                      .select_related("deacon__person", "cause_event").order_by("cause_event__effective_on", "pk"), "deacon"),
            WorkGroup("deacon-term", "deacons", "Nhiệm kỳ cần rà soát",
                      "Đã tới ngày nhắc hoặc hạn dự kiến theo nghiệp vụ Ban Chấp sự.",
                      LeadershipTerm.objects.filter(tenant_id=p.tenant_id, expected_end__isnull=False,
                          deaconmembership__valid_to__isnull=True, deaconmembership__isnull=False)
                      .filter(Q(expected_end__lte=timezone.localdate()) | Q(notice_on__lte=timezone.localdate()))
                      .distinct().order_by("-starts_on", "-pk"), "term"),
        ]
    return groups


def group_summary(group, count=None):
    return dict(key=group.key, module=group.module, module_label=dict(MODULES)[group.module],
                title=group.title, description=group.description, count=(len(group.query) if isinstance(group.query, list) else group.query.count()) if count is None else count,
                timed=group.kind == "term",
                url=route("home_work_detail", args=[group.key]))


def work_summary(p, groups=None):
    summaries = [group_summary(group) for group in (work_groups(p) if groups is None else groups)]
    order = {"ministry-warning": 0, "deacon-warning": 1, "deacon-term": 2}
    return sorted((group for group in summaries if group["count"]), key=lambda group: order.get(group["key"], 3))


def work_detail(p, key, page_number):
    group = next((g for g in work_groups(p) if g.key == key), None)
    if group is None:
        raise PermissionDenied()
    page = Paginator(group.query, PAGE_SIZE).get_page(page_number)
    records = []
    for row in page:
        if group.kind == "person":
            item = dict(name=row.full_name, code=row.member_code or "", reason=group.description,
                        url=route("person_detail", args=[row.pk]))
        elif group.kind == "vacant":
            item = dict(name=row, code="", reason=group.description,
                        url=route("leadership", fragment="home-vacancies"))
        elif group.kind in ("ministry", "deacon"):
            person = row.assignment.person if group.kind == "ministry" else row.deacon.person
            target = "ministry" if group.kind == "ministry" else "leadership"
            item = dict(name=person.full_name, code="", reason=row.get_kind_display(),
                        url=route(target, query={"warning_page": page.number}, fragment=f"home-warning-{row.pk}"))
        else:
            # The actual term screen orders *all* terms by these same columns.
            # Calculate exact page only for the bounded detail page, never on Home.
            prior = LeadershipTerm.objects.filter(tenant_id=p.tenant_id).filter(
                Q(starts_on__gt=row.starts_on) | Q(starts_on=row.starts_on, pk__gt=row.pk)).count()
            item = dict(name=row.name, code="", reason=group.description, due=row.expected_end,
                        priority="Quá hạn dự kiến" if row.expected_end < timezone.localdate() else "Đã đến ngày nhắc / hạn",
                        url=route("leadership", query={"term_page": prior // PAGE_SIZE + 1}, fragment=f"home-term-{row.pk}"))
        records.append(item)
    return {**group_summary(group, page.paginator.count), "records": records,
            "previous": page.previous_page_number() if page.has_previous() else None,
            "next": page.next_page_number() if page.has_next() else None, "page": page.number,
            "pages": page.paginator.num_pages}


def metric_projection(p, org, reports, families):
    metrics = []
    day = timezone.localdate()
    from tenancy.statistics import report_dashboard

    def metric(group, label, caption, url, icon):
        try:
            data = report_dashboard(p, day, group=group)
        except PermissionDenied:
            return
        for section in data["sections"]:
            if section["title"] != group or section["partial"] or section["incomplete"]:
                continue
            for row in section["rows"]:
                if row["label"] == label and isinstance(row["value"], int):
                    metrics.append(dict(label=caption, value=row["value"], url=url, icon=icon))

    if reports and people.allowed(p, "report.view"):
        metric("Tín Hữu", "Tín Hữu chính thức", "Tín hữu", route("reports", query={"group": "Tín Hữu"}), "people")
        if families:
            metric("Gia đình", "Gia đình", "Gia đình", route("families"), "family")

    # Do not count organization objects the current scope cannot see.
    units = dict(organization.visible_units(p).filter(active=True).values_list("kind").annotate(n=Count("pk")).values_list("kind", "n"))
    for kind, label, icon in (("cp", "Chi phái", "org"), ("bn", "Ban ngành", "people"),
                              ("dn", "Điểm nhóm", "pin"), ("hn", "Hội Nhánh", "home")):
        if kind in units or (org and kind in ("cp", "bn")):
            metrics.append(dict(label=label, value=units.get(kind, 0), icon=icon,
                                scope="" if org else "Trong phạm vi", url=route("organization_units", query={"kind": kind})))
    return metrics, units


ICONS = {
    "people": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8",
    "family": "M3 10 12 3l9 7v10H3z M9 20v-7h6v7",
    "home": "M3 10 12 3l9 7v10H3z M9 20v-7h6v7",
    "org": "M9 3h6v5H9z M3 17h6v4H3z M15 17h6v4h-6z M12 8v5 M6 17v-4h12v4",
    "movement": "M3 7h17l-4-4M20 7l-4 4M21 17H4l4-4M4 17l4 4",
    "calendar": "M4 5h16v16H4z M8 3v4 M16 3v4 M4 10h16",
    "care": "M12 18 4 10a4 4 0 0 1 6-5l2 2 2-2a4 4 0 0 1 6 5l-8 8zM3 21h18",
    "cross": "M10 3h4v6h6v4h-6v8h-4v-8H4V9h6z",
    "board": "M4 20v-4a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v4 M9 20v-4m6 4v-4 M12 2a4 4 0 1 0 0 8 4 4 0 0 0 0-8",
    "wallet": "M4 4h14v4 M4 4a2 2 0 0 0 0 4h17v12H4a2 2 0 0 1-2-2V6 M17 12h4v4h-4a2 2 0 0 1 0-4",
    "list": "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
    "pin": "M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 0 1 16 0z M12 8a2 2 0 1 0 0 4 2 2 0 0 0 0-4",
}


def build_home(p, tenant, permissions, profile_form=None):
    org = permissions["can_org"]
    church = Scope("church", p.tenant_id)
    families = scope_has(p, church, LIST_RIGHTS) or bool(scope_choices(p))
    metrics, units = metric_projection(p, org, permissions["can_reports"], families)
    for metric in metrics:
        metric["icon"] = ICONS[metric["icon"]]
    finance_routes = (("can_finance_reports", "finance_overview"), ("can_finance_entries", "finance_entry_funds"),
                      ("can_finance_periods", "finance_period_funds"), ("can_finance_adjustments", "finance_adjustment_funds"),
                      ("can_finance_transfers", "finance_transfer_funds"), ("can_finance_settings", "finance_settings"))
    finance = next((target for key, target in finance_routes if permissions[key]), None)
    changes = bool(activity_keys(p))
    # A fixed ten-slot catalogue; missing rights yield blank slots, never a link
    # to an unauthorized module. Calendar is deliberately marked unavailable.
    catalog = [
        ("members", "Tín hữu", "people", route("people_list") if permissions["can_people"] else ""),
        ("movement", "Biến động", "movement", route("home_changes") if changes else ""),
        ("cp", "Chi phái", "org", route("organization_units", query={"kind":"cp"}) if org or "cp" in units else ""),
        ("bn", "Ban ngành", "people", route("organization_units", query={"kind":"bn"}) if org or "bn" in units else ""),
        ("calendar", "Lịch", "calendar", "#home-events"),
        ("care", "Chăm sóc", "care", route("people_list", query={"new_believer":"yes"}) if care_allowed(p) else ""),
        ("ministry", "Mục vụ", "cross", route("ministry") if permissions["can_ministry"] else ""),
        ("leadership", "Ban Chấp sự", "board", route("leadership") if permissions["can_leadership"] else ""),
        ("finance", "Tài chính", "wallet", route(finance) if finance else ""),
        ("work", "Công việc", "list", route("home_work")),
    ]
    slots = [dict(key=k, label=label, icon=ICONS[icon], url=url,
                  title="Ban Chấp Sự / Ban Trị Sự" if k=="leadership" else label) if url else None
             for k,label,icon,url in catalog]
    profile = None
    if org:
        profile = organization.values(tenant, organization.PROFILE_FIELDS)
        pastor = None
        if permissions["can_ministry"]:
            pastor = MinistryAssignment.objects.filter(tenant_id=p.tenant_id, kind="pastor", valid_to__isnull=True).select_related("person").first()
        profile["pastor"] = pastor.person.full_name if pastor else ""
        if people.allowed(p, "org.update") and profile_form is None:
            profile_form = organization.ChurchProfileForm(initial=organization.values(tenant, organization.PROFILE_FIELDS))
    rows = activity_rows(p)
    groups = work_groups(p)
    return {"slots": slots, "metrics": metrics, "profile": profile, "form": profile_form if org and people.allowed(p,"org.update") else None,
            "work": work_summary(p, groups)[:5], "has_work_sources": bool(groups), "activities": [activity_item(row) for row in rows[:5]] if rows is not None else [],
            "activity_available": rows is not None, "as_of": timezone.localdate(),
            # This key is just a browser-local layout namespace; not a grant or authentication token.
            "preference_key": salted_hmac("echurch.home.shortcuts", f"{p.account_id}:{p.tenant_id}").hexdigest()}
