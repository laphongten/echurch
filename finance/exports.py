"""D-070/D-080 synchronous private report delivery with live authorization.

No persisted or public export URL: each invocation regenerates under the
tenant lock and rechecks grants before returning bytes. PDF via browser print
is not a server PDF renderer.
"""
from html import escape

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from tenancy.access import effective_grants
from tenancy.member_xlsx import member_workbook
from tenancy.models import AuditEvent, Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access

from .reports import _entry_report, _fund_report, can_report, dates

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
        if format not in ("xlsx", "print") or type(detail) is not bool:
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
        projected = [{key: _cell(row.get(key)) for key, _ in columns} for row in rows]
        metadata = [(key, _cell(value)) for key, value in metadata]
        payload = (member_workbook(columns, projected, metadata, sheet_name="Tài chính")
                   if format == "xlsx" else _print_html(columns, projected, metadata))
        if len(payload) > MAX_BYTES:
            raise ValidationError("File vượt 20 MiB; hãy thu hẹp kỳ.")
        final_grants = set(effective_grants(principal.tenant_id, principal.member_id,
                                           timezone.now()).values_list("pk", flat=True))
        if not grants.issubset(final_grants):
            raise PermissionDenied()
        AuditEvent.objects.create(tenant_id=principal.tenant_id, actor_id=principal.account_id,
            action="report.export", object_kind="finance_report", object_id=str(fund.pk),
            result="success", after={"format": format, "scope": "fund", "fund_id": fund.pk,
                "start": start.isoformat(), "end": end.isoformat(), "detail": detail,
                "rows": len(rows), "fields": [key for key, _ in columns],
                "category_id": category_id, "kind": kind, "method": method,
                "has_keyword": keyword is not None})
        return payload
