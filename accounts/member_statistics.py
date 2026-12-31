"""Member statistics workspace, based on Sites v37 without demo projections."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists
from tenancy.statistics import report_dashboard, dashboard_export_allowed


# Titles and order from the approved Site. An unsupported source is shown
# explicitly as unavailable, rather than copying a demo-derived result.
GROUPS = (
    ("Quy mô và sự phát triển", (("growth", "Tăng trưởng và biến động", None), ("status", "Tình trạng sinh hoạt", "Tín Hữu"))),
    ("Đời sống thuộc linh và biến động", (("baptism", "Cơ cấu tín hữu", "Nhân khẩu và mới tin Chúa"), ("events", "Biến động", None), ("new", "Tín hữu mới tin Chúa", "Nhân khẩu và mới tin Chúa"))),
    ("Nhân khẩu", (("age", "Cơ cấu tín hữu", "Nhân khẩu và mới tin Chúa"), ("area", "Cư trú", None), ("jobs", "Nghề nghiệp", None), ("marital", "Cơ cấu hôn nhân", "Nhân khẩu và mới tin Chúa"), ("venues", "Nơi làm lễ thành hôn", None), ("single", "Thống kê độc thân (18–55)", "Nhân khẩu và mới tin Chúa"), ("single_age", "Độc thân theo độ tuổi", "Nhân khẩu và mới tin Chúa"))),
    ("Chi Phái và Ban Ngành", (("branches", "Chi Phái", "Chi Phái"), ("departments", "Ban Ngành", "Ban Ngành và Ban con"))),
    ("Gia cảnh", (("families", "Tình trạng gia đình", "Gia đình"), ("special", "Hoàn cảnh đặc biệt", None))),
)
BLOCK_KEYS = {key for _, blocks in GROUPS for key, _, _ in blocks}


@dataclass(frozen=True)
class Period:
    year: int
    quarter: int
    month: int
    start: date
    end: date


def period_from(data, today, prefix="", default=None):
    """A period ends at today, never at an invented future snapshot."""
    def read(key, fallback):
        key = prefix + key
        values = data.getlist(key)
        if not values:
            return fallback
        if len(values) != 1 or not values[0].isascii() or not values[0].isdecimal():
            raise ValidationError("Kỳ thống kê không hợp lệ.")
        return int(values[0])
    fallback = default or Period(today.year, 0, 0, date(today.year, 1, 1), today)
    year = read("year", fallback.year)
    quarter = read("quarter", fallback.quarter)
    month = read("month", fallback.month)
    if not 1 <= year <= today.year or not 0 <= quarter <= 4 or not 0 <= month <= 12:
        raise ValidationError("Kỳ thống kê không hợp lệ.")
    if month and quarter and (month - 1) // 3 + 1 != quarter:
        raise ValidationError("Tháng phải thuộc quý đã chọn.")
    start_month = month or ((quarter - 1) * 3 + 1 if quarter else 1)
    end_month = month or (quarter * 3 if quarter else 12)
    start = date(year, start_month, 1)
    end = min(date(year, end_month, monthrange(year, end_month)[1]), today)
    if start > end:
        raise ValidationError("Không chọn kỳ ở tương lai.")
    return Period(year, quarter, month, start, end)


def period_controls(period, today, prefix=""):
    first = min(period.year, today.year - 4)
    # Include an explicitly requested older period without creating a huge DOM.
    years = sorted(set(range(max(1, today.year - 4), today.year + 1)) | {first, period.year}, reverse=True)
    return {"period": period, "prefix": prefix, "years": years, "quarters": range(1, 5), "months": range(1, 13)}


def _int_rows(rows):
    return {r["label"]: r["value"] for r in rows}


@never_cache
@require_GET
def member_statistics(request):
    today = timezone.localdate()
    with account_access(request.COOKIES.get("echurch_auth")) as principal:
        church_scope = Scope("church", principal.tenant_id)
        if not permission_tuple_exists(principal, church_scope, "report.view"):
            raise PermissionDenied()
        context = {"church": Tenant.objects.get(pk=principal.tenant_id).name, "today": today}
        try:
            valid_keys = {"year", "quarter", "month"} | {f"{key}_{part}" for key in BLOCK_KEYS for part in ("year", "quarter", "month")}
            if set(request.GET) - valid_keys:
                raise ValidationError("Bộ lọc thống kê không hợp lệ.")
            global_period = period_from(request.GET, today)
            overrides = {key: period_from(request.GET, today, key + "_", global_period)
                         for key in BLOCK_KEYS if any(key + "_" + part in request.GET for part in ("year", "quarter", "month"))}
        except ValidationError as exc:
            context["period_error"] = exc.messages[0]
            return render(request, "people/statistics.html", context, status=400)
        cache = {}
        def source(group, period, prayer=False):
            key = (group, period, prayer)
            if key not in cache:
                args = {"prayer_start": period.start, "prayer_end": period.end} if prayer else {}
                try:
                    cache[key] = report_dashboard(principal, period.end, group=group, **args)
                except PermissionDenied:
                    cache[key] = None
            return cache[key]
        def card_data(key, group, period):
            dash = source(group, period, key == "new") if group else None
            if key == "new" and dash is None:
                dash = source(group, period)
            if not dash:
                return None, [], []
            section = dash["sections"][0]
            rows = [dict(r) for r in section["rows"]]
            links = section.get("membership_links", []) + section.get("family_metric_links", [])
            if section.get("family_link"):
                links = [{"title": "Xem danh sách gia đình", "url": section["family_link"]}, *links]
            for row in rows:
                if row.get("detail_state"):
                    row["url"] = reverse("reports_population_detail") + "?" + urlencode({"scope": dash["selection"], "day": dash["as_of"], "state": row["detail_state"]})
            if key in ("baptism", "marital", "single", "single_age"):
                values = section.get({"baptism": "baptism_record", "marital": "marital_record", "single": "single_age", "single_age": "single_age"}[key])
                if values is None:
                    rows = []
                elif key == "single":
                    rows = [{"label": "Độc thân hoặc ly hôn từ 18–55 tuổi đã xác định", "value": sum(values.values())}]
                else:
                    rows = [{"label": k, "value": v} for k, v in values.items()]
                links = []
            elif key == "new":
                rows = [r for r in rows if r["label"] in ("Tín Hữu mới tin Chúa", "Thiếu lịch sử phân loại", "Cầu nguyện tin Chúa trong kỳ", "Thiếu lịch sử ngày cầu nguyện")]
            elif key == "age":
                rows = [r for r in rows if r["label"] not in ("Tín Hữu mới tin Chúa", "Thiếu lịch sử phân loại", "Cầu nguyện tin Chúa trong kỳ", "Thiếu lịch sử ngày cầu nguyện")]
            return dash, rows, links
        global_population = source("Tín Hữu", global_period)
        global_demography = source("Nhân khẩu và mới tin Chúa", global_period)
        pop = _int_rows(global_population["sections"][0]["rows"]) if global_population else {}
        demo = _int_rows(global_demography["sections"][0]["rows"]) if global_demography else {}
        groups = []
        for title, blocks in GROUPS:
            cards = []
            for key, name, group in blocks:
                period = overrides.get(key, global_period)
                dash, rows, links = card_data(key, group, period)
                from .member_catalog_statistics import card as catalog_card, SUPPORTED
                extra=catalog_card(principal,key,period)
                if extra is not None:
                    rows,note=extra
                    links=[]
                else:
                    note=None
                section = dash["sections"][0] if dash else {}
                other_fields = [(k, v) for k, v in request.GET.items() if not k.startswith(key + "_")]
                # Always retain the global period when overriding a single block.
                for field in ("year", "quarter", "month"):
                    if field not in request.GET:
                        other_fields.append((field, getattr(global_period, field)))
                cards.append({"key": key, "name": name, "controls": period_controls(period, today, key + "_"),
                              "fields": other_fields, "rows": rows, "links": links, "partial": section.get("partial"),
                              "incomplete": section.get("incomplete"), "note": note or section.get("note"),
                              "supported": bool(group or key in SUPPORTED), "export": bool(extra is None and dash and rows and dashboard_export_allowed(principal, dash)),
                              "age_gender": section.get("age_gender") if key == "age" else None,
                              "age_scale": max((v for row in (section.get("age_gender") or {}).values() for v in row.values()), default=1) or 1,
                              "export_fields": {"scope": "all", "day": period.end.isoformat(), "group": group,
                                  "prayer_start": period.start.isoformat() if key == "new" and dash and dash["filters"]["prayer_start"] else "",
                                  "prayer_end": period.end.isoformat() if key == "new" and dash and dash["filters"]["prayer_end"] else ""}})
            groups.append({"title": title, "cards": cards})
        growth_metrics=catalog_card(principal,"growth",global_period)
        growth_values=_int_rows(growth_metrics[0]) if growth_metrics else {}
        before,after=growth_values.get("Đầu kỳ"),growth_values.get("Cuối kỳ")
        growth=after-before if isinstance(after,int) and isinstance(before,int) else "—"
        context.update(controls=period_controls(global_period,today), groups=groups,
            metrics=[("Tín hữu đang sinh hoạt", pop.get("Đang sinh hoạt", "—")),
                     ("Tăng trưởng tín hữu", growth), ("Mới tin Chúa hiện tại", demo.get("Tín Hữu mới tin Chúa", "—")),
                     ("Có ngày Báp-têm", (global_demography["sections"][0].get("baptism_record") or {}).get("Có ngày Báp-têm", "—") if global_demography else "—")])
    return render(request, "people/statistics.html", context)
