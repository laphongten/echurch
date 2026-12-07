"""D-070/D-080 synchronous private report delivery with live authorization.

No persisted or public export URL: each invocation regenerates under the
tenant lock and rechecks grants before returning bytes. PDF and browser print share the same authorized projection.
"""
from html import escape

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import SecurityEvent
from tenancy.access import effective_grants, resolved_session
from tenancy.member_xlsx import member_workbook
from tenancy.models import AuditEvent, Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access

from .reports import (_entry_report, _fund_report, _finance_overview, _monthly_comparison,
                      _movement_report, _settlement_report, can_report, dates)

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 20000
LABELS = {
    "carry_forward": "Tồn đầu kỳ / mang sang", "opening_in_period": "Tồn khởi tạo",
    "income": "Thu", "expense": "Chi", "net_income": "Chênh lệch thu chi",
    "adjustment": "Điều chỉnh", "transfer_in": "Chuyển vào",
    "transfer_out": "Chuyển ra", "closing": "Tồn cuối kỳ",
}
LOCK_LABELS = {"open": "Chưa khóa", "mixed": "Khóa một phần", "locked": "Đã khóa",
               "not_applicable": "Không áp dụng"}
DATA_LABELS = {"no_data": "Chưa có dữ liệu", "starts_in_period": "Bắt đầu quản lý trong kỳ",
               "available": "Có dữ liệu"}
DETAIL_COLUMNS = [
    ("code", "Mã giao dịch"), ("event_date", "Ngày phát sinh"),
    ("kind", "Loại"), ("category_name", "Danh mục"), ("method", "Hình thức"),
    ("amount", "Số tiền (VNĐ)"),
]


def _cell(value):
    if value is None:
        return "—"
    # Excel numeric cells have only 15 significant decimal digits. Preserve
    # the exact VND amount as text rather than round a valid bigint.
    if type(value) is int and abs(value) >= 10**15:
        return str(value)
    return value


def _print_html(columns, rows, metadata):
    def td(value):
        return "<td>" + escape(str(_cell(value))) + "</td>"
    head = "".join("<th>" + escape(label) + "</th>" for _, label in columns)
    body = "".join("<tr>" + "".join(td(row.get(key)) for key, _ in columns) + "</tr>" for row in rows)
    info = "".join("<tr>" + td(key) + td(value) + "</tr>" for key, value in metadata)
    return ('<!doctype html><html lang="vi"><head><meta charset="utf-8">'
            '<meta name="referrer" content="no-referrer"><title>Báo cáo tài chính</title>'
            '<style>body{font:14px Arial,sans-serif;margin:24px;color:#222;background:#fff}'
            'table{border-collapse:collapse;width:100%;margin:12px 0}'
            'td,th{border:1px solid #bbb;padding:6px;text-align:left;overflow-wrap:anywhere}'
            'th{background:#eee}thead{display:table-header-group}tr{break-inside:avoid}'
            '@page{size:A4 landscape;margin:12mm}@media print{body{margin:0}}</style></head>'
            '<body><h1>Báo cáo tài chính</h1><table>' + info + '</table><table><thead><tr>'
            + head + '</tr></thead><tbody>' + body + '</tbody></table></body></html>').encode("utf-8")


def export_finance(raw, fund_id, start=None, end=None, *, format="xlsx",
                   detail=False, category_id=None, kind=None, method=None, keyword=None):
    """Return bytes only for a currently authorized, bounded exact fund report."""
    scope = Scope("fund", fund_id)
    with scoped_access(raw, scope, "report.export",
                       business_guard=lambda fund: True) as (principal, fund):
        if not can_report(principal, fund):
            raise PermissionDenied()
        if format not in ("xlsx", "pdf", "print") or type(detail) is not bool:
            raise ValidationError("Định dạng báo cáo không hợp lệ.")
        if not detail and any(v is not None for v in (category_id, kind, method, keyword)):
            raise ValidationError("Bộ lọc giao dịch chỉ dùng với sổ chi tiết.")
        grants = set(effective_grants(principal.tenant_id, principal.member_id,
                                     timezone.now()).values_list("pk", flat=True))
        start, end = dates(start, end)
        if detail:
            if not permission_tuple_exists(principal, scope, "finance.detail"):
                raise PermissionDenied()
            report = _entry_report(principal, fund, start, end, category_id=category_id,
                                   kind=kind, method=method, keyword=keyword, export=True)
            columns = list(DETAIL_COLUMNS)
            if (permission_tuple_exists(principal, scope, "finance.detail", "donor")
                    and permission_tuple_exists(principal, scope, "report.export", "donor")):
                columns += [("content", "Nội dung"), ("note", "Ghi chú"),
                            ("donor_name", "Người dâng/nhận")]
            rows = report["rows"]
            totals = report["filtered_totals"]
        else:
            report = _fund_report(fund, start, end)
            columns = [("section", "Nhóm"), ("label", "Chỉ tiêu"), ("value", "Số tiền (VNĐ)")]
            totals = report["totals"]
            rows = [{"section": "Tổng hợp", "label": LABELS[key], "value": value}
                    for key, value in (totals or {}).items()]
            rows += [{"section": "Danh mục thu" if item["kind"] == "income" else "Danh mục chi",
                      "label": item["name"], "value": item["amount"]} for item in report["categories"]]
        if len(rows) > MAX_ROWS:
            raise ValidationError("Báo cáo vượt 20.000 dòng; hãy thu hẹp kỳ.")
        metadata = [
            ("Hội Thánh", Tenant.objects.get(pk=principal.tenant_id).name),
            ("Quỹ", fund.name), ("Mã quỹ", fund.pk),
            ("Đơn vị", fund.unit.name if fund.unit_id else "Hội Thánh"),
            ("Phạm vi", "Giao dịch thường theo bộ lọc" if detail else "Một quỹ"),
            ("Từ ngày", start.isoformat()), ("Đến ngày", end.isoformat()),
            ("Thời điểm xuất", timezone.localtime().isoformat()), ("Tiền tệ", "VNĐ"),
            ("Trạng thái kỳ", LOCK_LABELS[report["period"]["status"]]),
            ("Dữ liệu", DATA_LABELS[report["data_status"]]), ("Số dòng", len(rows)),
        ]
        if detail:
            metadata.extend((LABELS[key] + " (đã lọc)", value) for key, value in (totals or {}).items())
            metadata.extend((label, value if value is not None else "Tất cả")
                            for label, value in (("Danh mục", category_id), ("Loại", kind),
                                ("Hình thức", method), ("Từ khóa", keyword)))
        payload = _deliver(principal, grants, format, columns, rows, metadata)
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="report.export", object_kind="finance_report", object_id=str(fund.pk),
            result="success", after={"format": format, "scope": "fund", "fund_id": fund.pk,
                "start": start.isoformat(), "end": end.isoformat(), "detail": detail,
                "rows": len(rows), "fields": [key for key, _ in columns],
                "category_id": category_id, "kind": kind, "method": method,
                "has_keyword": keyword is not None})
        return payload


def _deliver(principal, grants, format, columns, rows, metadata):
    if format not in ("xlsx", "pdf", "print"):
        raise ValidationError("Định dạng báo cáo không hợp lệ.")
    if len(rows) > MAX_ROWS:
        raise ValidationError("Báo cáo vượt 20.000 dòng; hãy thu hẹp kỳ.")
    projected = [{key: _cell(row.get(key)) for key, _ in columns} for row in rows]
    metadata = [(key, _cell(value)) for key, value in metadata]
    if format == "pdf":
        from .pdf_export import render_pdf
        payload = render_pdf(columns, projected, metadata)
    elif format == "xlsx":
        payload = member_workbook(columns, projected, metadata, sheet_name="Tài chính")
    else:
        payload = _print_html(columns, projected, metadata)
    if len(payload) > MAX_BYTES:
        raise ValidationError("File vượt 20 MiB; hãy thu hẹp kỳ.")
    final_grants = set(effective_grants(principal.tenant_id, principal.member_id,
                                       timezone.now()).values_list("pk", flat=True))
    if not grants.issubset(final_grants):
        raise PermissionDenied()
    return payload


def _grant_snapshot(principal):
    return set(effective_grants(principal.tenant_id, principal.member_id,
                                timezone.now()).values_list("pk", flat=True))


def _report_meta(principal, start, end, scope_label):
    return [("Hội Thánh", Tenant.objects.get(pk=principal.tenant_id).name),
            ("Phạm vi", scope_label), ("Từ ngày", start), ("Đến ngày", end),
            ("Thời điểm xuất", timezone.localtime().isoformat()), ("Tiền tệ", "VNĐ")]


BALANCE_COLUMNS = [(key, label + " (VNĐ)") for key, label in LABELS.items()]
SETTLEMENT_LABELS = {"open": "Chưa quyết toán", "reprocessing": "Đang xử lý lại",
                     "settled": "Đã quyết toán", "unverified": "Chưa đủ bằng chứng quyết toán"}


def export_overview(raw, start=None, end=None, *, format="xlsx"):
    """Recalculate totals using only funds that may both be viewed and exported."""
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            grants = _grant_snapshot(principal)
            start, end = dates(start, end)
            report = _finance_overview(principal, start, end, export=True)
            church = report["church"]
            label = "Tổng Hội Thánh" if church["complete"] else "Hội Thánh — phạm vi một phần"
            rows = []
            if church["funds"]:
                rows.append(dict(church["totals"] or {}, section=label, name=label,
                                 status="Có dữ liệu" if church["totals"] is not None else "Chưa có dữ liệu"))
            for section, items in (("Quỹ Hội Thánh", church["funds"]), ("Đơn vị độc lập", report["units"])):
                for item in items:
                    rows.append(dict(item["totals"] or {}, section=section, name=item["fund_name"],
                        fund_id=item["fund_id"], unit_id=item["unit_id"],
                        status=DATA_LABELS[item["data_status"]], lock=LOCK_LABELS[item["period"]["status"]]))
            columns = [("section", "Nhóm"), ("name", "Quỹ"), ("fund_id", "Mã quỹ"),
                       ("unit_id", "Mã đơn vị"), ("status", "Dữ liệu"), ("lock", "Trạng thái kỳ")] + BALANCE_COLUMNS
            metadata = _report_meta(principal, start.isoformat(), end.isoformat(),
                "Các quỹ được quyền xem và xuất; đơn vị độc lập không cộng chung")
            metadata += [("Tổng Hội Thánh", label if church["funds"] else "Không có quỹ được phép xuất"),
                         ("Số dòng", len(rows))]
            payload = _deliver(principal, grants, format, columns, rows, metadata)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
                action="report.export", object_kind="finance_overview", object_id=str(principal.tenant_id),
                result="success", after={"format": format, "complete": church["complete"],
                    "fund_ids": [item["fund_id"] for item in church["funds"] + report["units"]],
                    "start": start.isoformat(), "end": end.isoformat(), "rows": len(rows)})
            return payload
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def export_special_report(raw, fund_id, start=None, end=None, *, report_type, format="xlsx"):
    """Monthly comparison, movement detail and evidence-based settlement exports."""
    scope = Scope("fund", fund_id)
    with scoped_access(raw, scope, "report.export",
                       business_guard=lambda fund: True) as (principal, fund):
        if not can_report(principal, fund):
            raise PermissionDenied()
        grants = _grant_snapshot(principal)
        extra = []
        if report_type == "settlement":
            if start is not None or end is not None:
                raise ValidationError("Quyết toán dùng toàn kỳ quản lý quỹ.")
            report = _settlement_report(principal, fund)
            start_text, end_text = report["start"], report["end"]
            columns = [("label", "Chỉ tiêu"), ("value", "Giá trị")]
            rows = [{"label": label, "value": report["totals"][key]} for key, label in LABELS.items()]
            evidence = report["settlement"]
            extra.append(("Quyết toán", SETTLEMENT_LABELS[evidence["status"]]))
            if evidence["movement"] is not None:
                extra.extend((("Kết chuyển quyết toán (VNĐ)", evidence["movement"]["amount"]),
                              ("Hướng kết chuyển", {"in":"Vào","out":"Ra","none":"Không chuyển"}[evidence["movement"]["direction"]])))
        else:
            start, end = dates(start, end)
            start_text, end_text = start.isoformat(), end.isoformat()
            if report_type == "monthly":
                report = _fund_report(fund, start, end)
                comparison = _monthly_comparison(fund, start, end)
                columns = [("month", "Tháng"), ("start", "Từ ngày"), ("end", "Đến ngày"),
                           ("status", "Dữ liệu"), ("lock", "Trạng thái kỳ")] + BALANCE_COLUMNS
                rows = [dict(item["totals"] or {}, month=item["month"], start=item["start"],
                             end=item["end"], status=DATA_LABELS[item["data_status"]],
                             lock=LOCK_LABELS[item["period"]["status"]]) for item in comparison]
                extra.append(("Lưu ý", "Không cộng tồn cuối các tháng thành tồn cuối kỳ"))
                extra.extend((LABELS[key] + " cả kỳ", value) for key, value in (report["totals"] or {}).items())
            elif report_type in ("transfer", "adjustment"):
                if not permission_tuple_exists(principal, scope, "finance.detail"):
                    raise PermissionDenied()
                report = _movement_report(principal, fund, start, end, movement=report_type, export=True)
                columns = [("id", "Mã biến động"), ("event_date", "Ngày phát sinh"), ("amount", "Số tiền (VNĐ)")]
                rows = report["rows"]
                if report_type == "transfer":
                    columns += [("direction", "Hướng"), ("other", "Quỹ đối ứng")]
                    rows = [dict(item, other=item.get("counterpart", {}).get("name")) for item in rows]
                extra.extend((LABELS[key], value) for key, value in (report["totals"] or {}).items())
            else:
                raise ValidationError("Loại báo cáo không hợp lệ.")
        metadata = _report_meta(principal, start_text, end_text, "Một quỹ — " + report_type)
        metadata += [("Quỹ", fund.name), ("Mã quỹ", fund.pk),
                     ("Đơn vị", fund.unit.name if fund.unit_id else "Hội Thánh"),
                     ("Trạng thái kỳ", LOCK_LABELS[report["period"]["status"]]),
                     ("Dữ liệu", DATA_LABELS[report["data_status"]]), ("Số dòng", len(rows))] + extra
        payload = _deliver(principal, grants, format, columns, rows, metadata)
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="report.export", object_kind="finance_report", object_id=str(fund.pk),
            result="success", after={"format": format, "scope": "fund", "fund_id": fund.pk,
                "report_type": report_type, "start": start_text, "end": end_text, "rows": len(rows)})
        return payload
