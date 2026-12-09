"""Presentation-only navigation; endpoint authorization remains authoritative."""
from django import template
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.urls import reverse

from tenancy.access import resolved_session
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists

register = template.Library()


@register.simple_tag(takes_context=True)
def workspace(context):
    request = context.get("request")
    if request is None or request.resolver_match is None:
        return {}
    path = request.path
    route = request.resolver_match.url_name
    if route not in {"home", "profile", "change_password", "optional_factor"} and not path.startswith(
        ("/people/", "/units/", "/settings/", "/finance/", "/reports/", "/age/", "/ministry/", "/leadership/", "/files/images/")
    ):
        return {}
    raw = request.COOKIES.get("echurch_auth")
    if not raw or connection.in_atomic_block:
        return {}
    from accounts.models import User
    from tenancy.organization import visible_units
    from tenancy.people import can_list_people
    from tenancy.families import scope_choices, scope_has, LIST_RIGHTS
    from tenancy.ministry import can_view as can_ministry
    from tenancy.church_leadership import can_view as can_leadership
    from tenancy.grants import actor_actions
    from tenancy.statistics import dashboard_choices, report_dashboard
    from finance.report_views import can_open_reports
    from finance.entry_views import can_open_entries
    from finance.views import settings_rows, season_allowed
    from django.utils import timezone

    try:
        with resolved_session(raw) as (p, _, _, _):
            church = Scope("church", p.tenant_id)
            name = Tenant.objects.get(pk=p.tenant_id).name
            account = User.objects.get(pk=p.account_id).display_name
            org = permission_tuple_exists(p, church, "org.view")
            units = visible_units(p)
            kinds = set(units.values_list("kind", flat=True).distinct())
            if route == "home":
                people = context.get("can_people", False)
                ministry = context.get("can_ministry", False)
                leadership = context.get("can_leadership", False)
                reports = context.get("can_reports", False)
                finance = context.get("can_finance_reports", False)
                entries = context.get("can_finance_entries", False)
                settings = any(context.get(k) for k in ("can_manage", "can_org", "can_units", "can_finance_settings"))
            else:
                people = can_list_people(p)
                ministry = can_ministry(p)
                leadership = can_leadership(p)
                reports = permission_tuple_exists(p, church, "report.view") or bool(dashboard_choices(p))
                finance = can_open_reports(p)
                entries = can_open_entries(p)
                settings = org or bool(kinds) or "access.view" in actor_actions(p, timezone.now()) or bool(settings_rows(p)) or season_allowed(p)
            families = scope_has(p, church, LIST_RIGHTS) or bool(scope_choices(p))
            metrics = []
            if route == "home" and reports and permission_tuple_exists(p, church, "report.view"):
                try:
                    summary = report_dashboard(p, timezone.localdate(), group="Tín Hữu")
                except PermissionDenied:
                    summary = {"sections": []}
                for section in summary["sections"]:
                    if section["title"] == "Tín Hữu" and not section["partial"]:
                        metrics = [row for row in section["rows"] if row["label"] in (
                            "Tín Hữu chính thức", "Đang sinh hoạt", "Ngưng sinh hoạt", "Qua đời")]
                        break
            links = []

            def add(label, url, icon, active=False, query=""):
                links.append(dict(label=label, url=reverse(url) + query, icon=icon, active=active))

            add("Tổng quan", "home", "⌂", route == "home")
            if people:
                add("Tín Hữu", "people_list", "◎", path.startswith("/people/") and not path.startswith("/people/families/"))
            if families:
                add("Gia đình", "families", "◇", path.startswith("/people/families/"))
            selected = request.GET.get("kind", "") if route == "organization_units" else ""
            if org or "cp" in kinds:
                add("Chi Phái", "organization_units", "▤", route == "organization_units" and selected == "cp", "?kind=cp")
            if org or "bn" in kinds:
                add("Ban Ngành", "organization_units", "▦", (route == "organization_units" and selected == "bn") or path.startswith("/units/departments/"), "?kind=bn")
            if org or kinds.intersection({"hn", "dn"}):
                add("Hội Nhánh / Điểm Nhóm", "organization_units", "⌂", route == "organization_units" and selected == "bases", "?kind=bases")
            if finance or entries:
                add("Tài chính", "finance_overview" if finance else "finance_entry_funds", "₫", path.startswith("/finance/"))
            if reports:
                add("Báo cáo", "reports", "▥", path.startswith("/reports/"))
            if ministry:
                add("Mục vụ", "ministry", "✚", path.startswith("/ministry/"))
            if leadership:
                add("Ban Chấp Sự / Ban Trị Sự", "leadership", "≡", path.startswith("/leadership/"))
            if settings:
                add("Thiết lập", "church_profile", "⚙", path.startswith("/settings/"))
            return {"church": name, "account": account, "links": links, "families": families, "entries": entries, "finance": finance, "metrics": metrics,
                    "cp": org or "cp" in kinds, "bn": org or "bn" in kinds,
                    "bases": org or bool(kinds.intersection({"hn", "dn"}))}
    except PermissionDenied:
        # A stale session must not render a tenant menu.
        return {}
