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
    if route not in {"home", "home_work", "home_work_detail", "home_activity_detail", "home_profile", "profile", "change_password", "optional_factor"} and not path.startswith(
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
            if route in ("home", "home_profile"):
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
            metrics, distribution, finance_preview = [], [], []
            metric_total = None
            day = timezone.localdate()

            def section_for(group):
                # Reuse the report projection's own scope/field permission checks.
                try:
                    summary = report_dashboard(p, day, group=group)
                except PermissionDenied:
                    return None
                return next((section for section in summary["sections"]
                             if section["title"] == group and not section["partial"]), None)

            if route == "home" and not context.get("home_v5") and reports and permission_tuple_exists(p, church, "report.view"):
                population = section_for("Tín Hữu")
                if population:
                    counts = {row["label"]: row["value"] for row in population["rows"]}
                    metric_total = counts.get("Tín Hữu chính thức")
                    status_labels = ("Đang sinh hoạt", "Ngưng sinh hoạt", "Qua đời", "Thiếu trạng thái")
                    if (not population["incomplete"] and isinstance(metric_total, int) and metric_total > 0
                            and all(isinstance(counts.get(label), int) for label in status_labels)):
                        distribution = [dict(label=label, value=counts[label]) for label in status_labels]
                    metrics = [dict(label=label, value=counts[label], caption=caption) for label, caption in (
                        ("Tín Hữu chính thức", "Tất cả trạng thái"), ("Đang sinh hoạt", "Hồ sơ chính thức"))]
                    # Match the Site's KPI layout when the real, unfiltered Church
                    # projection permits it; never infer missing/unauthorized values.
                    if families:
                        family = section_for("Gia đình")
                        if family and not family["incomplete"]:
                            count = next((row["value"] for row in family["rows"] if row["label"] == "Gia đình"), None)
                            if isinstance(count, int):
                                metrics.append(dict(label="Gia đình", value=count, caption="Gia đình có tín hữu đang sinh hoạt"))
                    spiritual = section_for("Nhân khẩu và mới tin Chúa")
                    if spiritual and not spiritual["incomplete"]:
                        count = next((row["value"] for row in spiritual["rows"] if row["label"] == "Tín Hữu mới tin Chúa"), None)
                        if isinstance(count, int):
                            metrics.append(dict(label="Mới tin Chúa", value=count, caption="Đang sinh hoạt, còn phân loại"))
                    for label in ("Ngưng sinh hoạt", "Qua đời"):
                        if len(metrics) < 4:
                            metrics.append(dict(label=label, value=counts[label], caption="Hồ sơ chính thức"))
            if route == "home" and not context.get("home_v5") and finance:
                finance_section = section_for("Tài chính")
                if finance_section:
                    amounts = {row["label"]: row["value"] for row in finance_section["rows"]}
                    # Never combine independent unit funds or partial church totals.
                    for label in ("Tồn đầu", "Thu", "Chi", "Tồn cuối"):
                        key = "Hội Thánh — " + label + " (VNĐ)"
                        if key in amounts:
                            finance_preview.append(dict(label=label, value=amounts[key]))
            # Presentation groups mirror the design prototype; every destination
            # still uses the existing Django authorization and tenant-scoped routes.
            from urllib.parse import urlencode
            cp = org or "cp" in kinds
            bn = org or "bn" in kinds
            bases = org or bool(kinds.intersection({"hn", "dn"}))
            stats = reports and (people or families) and permission_tuple_exists(p, church, "report.view")
            stats_page = stats and (route == "member_statistics" or (route == "reports" and request.GET.get("group") == "Tín Hữu"))
            people_page = path.startswith("/people/") or stats_page
            family_page = path.startswith("/people/families/")
            organization_page = path.startswith("/units/")
            ministry_page = path.startswith(("/ministry/", "/leadership/"))
            finance_page = path.startswith("/finance/")
            # Only resolve additional finance choices on finance screens. The home
            # view has already computed these from the same permission helpers.
            periods = adjustments = transfers = False
            if route in ("home", "home_profile"):
                periods, adjustments, transfers = (context.get(key, False) for key in (
                    "can_finance_periods", "can_finance_adjustments", "can_finance_transfers"))
            elif finance_page:
                from finance.period_views import period_choices
                from finance.adjustment_views import adjustment_choices
                from finance.transfer_views import transfer_choices
                periods, adjustments, transfers = map(bool, (
                    period_choices(p), adjustment_choices(p), transfer_choices(p)))

            icons = {
                "home": "M3 10 12 3l9 7v10H3z M9 20v-7h6v7",
                "people": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8",
                "org": "M9 3h6v5H9z M3 17h6v4H3z M15 17h6v4h-6z M12 8v5 M6 17v-4h12v4",
                "heart": "M20.8 8.6c0 4-3.4 7-8.8 11.4C6.6 15.6 3.2 12.6 3.2 8.6a5 5 0 0 1 8.8-3.2 5 5 0 0 1 8.8 3.2Z",
                "wallet": "M4 4h14v4 M4 4a2 2 0 0 0 0 4h17v12H4a2 2 0 0 1-2-2V6 M17 12h4v4h-4a2 2 0 0 1 0-4",
                "chart": "M3 3v18h18 M7 16v-4 M12 16V6 M17 16V9",
                "settings": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 M5 19l2-2 M17 7l2-2",
            }
            links, module_tabs, sub_tabs = [], [], []

            def item(label, target, active=False, query="", icon=""):
                return dict(label=label, url=reverse(target) + query, active=active, icon=icon)

            def add(label, target, icon, active=False, query=""):
                links.append(item(label, target, active, query, icons[icon]))

            add("Tổng quan", "home", "home", route in ("home", "home_work", "home_work_detail", "home_activity_detail", "home_profile"))
            if people or families:
                add("Tín hữu", "member_statistics" if stats else "people_list" if people else "families", "people", people_page)
            if cp or bn or bases:
                add("Tổ chức", "organization_units", "org", organization_page)
            if ministry or leadership:
                add("Mục vụ và Điều hành", "ministry" if ministry else "leadership", "heart", ministry_page)
            finance_destinations = [
                (finance, "Tổng hợp", "finance_overview"),
                (entries, "Ghi thu–chi", "finance_entry_funds"),
                (periods, "Kỳ tài chính", "finance_period_funds"),
                (adjustments, "Điều chỉnh số dư", "finance_adjustment_funds"),
                (transfers, "Chuyển quỹ / quyết toán", "finance_transfer_funds"),
            ]
            if any(enabled for enabled, _, _ in finance_destinations):
                add("Tài chính", next(target for enabled, _, target in finance_destinations if enabled), "wallet", finance_page)
            if reports:
                add("Báo cáo", "reports", "chart", path.startswith("/reports/") and not stats_page)
            if settings:
                add("Thiết lập", "church_profile", "settings", path.startswith("/settings/") or path.startswith("/age/"))

            if people_page and (people or families):
                if stats:
                    module_tabs.append(item("Thống kê", "member_statistics", stats_page))
                changes = route in ("home_changes", "member_baptism", "movement_form", "movement_detail", "movement_edit")
                catalog_page = route == "member_settings"
                from tenancy.member_catalogs import can_manage
                catalog_access = can_manage(p, checker=permission_tuple_exists)
                module_tabs.append(item("Danh bạ", "people_list" if people else "families", not stats_page and not changes and not catalog_page))
                if people and all(permission_tuple_exists(p, church, action, field) for action, field in (
                        ("audit.view", "history"), ("person.view", "identity"), ("person.view", "state"))):
                    module_tabs.append(item("Biến động", "home_changes", changes))
                if catalog_access:
                    module_tabs.append(item("Thiết lập", "member_settings", catalog_page))
                if not stats_page and not changes and not catalog_page and people and families:
                    sub_tabs = [item("Cá nhân", "people_list", not family_page),
                                item("Gia đình", "families", family_page)]
            elif organization_page and route != "organization_units":
                # The list already renders its permission-aware organization tabs.
                for allowed, label, kind in ((cp, "Chi Phái", "cp"), (bn, "Ban Ngành", "bn"),
                                             (bases, "Hội Nhánh / Điểm Nhóm", "bases")):
                    if allowed:
                        module_tabs.append(item(label, "organization_units", query="?kind=" + kind))
            elif ministry_page:
                if ministry:
                    module_tabs.append(item("Mục vụ", "ministry", path.startswith("/ministry/")))
                if leadership:
                    module_tabs.append(item("Ban Chấp Sự / Ban Trị Sự", "leadership", path.startswith("/leadership/")))
            elif finance_page:
                # A tab is shown only if the target's own existing permission
                # predicate allows opening its page. Fund-level access stays server-side.
                current = ("finance_entry_funds" if route.startswith("finance_entry") or route in {"finance_receipts", "finance_receipt_change"}
                           else "finance_period_funds" if "period" in route
                           else "finance_adjustment_funds" if "adjustment" in route
                           else "finance_transfer_funds" if any(term in route for term in ("transfer", "settlement", "reprocess"))
                           else "finance_overview")
                module_tabs = [item(label, target, target == current) for enabled, label, target in finance_destinations if enabled]

            active_label = next((link["label"] for link in links if link["active"]), "Tài khoản")
            return {"church": name, "account": account, "account_initial": account.strip()[:1].upper(),
                    "links": links, "active_label": active_label, "module_tabs": module_tabs, "sub_tabs": sub_tabs,
                    "families": families, "entries": entries, "finance": finance, "metrics": metrics,
                    "cp": cp, "bn": bn, "bases": bases, "as_of": day,
                    "metric_total": metric_total, "distribution": distribution, "finance_preview": finance_preview}
    except PermissionDenied:
        # A stale session must not render a tenant menu.
        return {}
