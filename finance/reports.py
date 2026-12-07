"""Read-only finance reporting from effective ledger sources (D-070/D-071).

Summary projections omit donor, free text, receipt, actor and raw audit data.
Detail projections additionally require exact finance.detail and donor permissions.
"""
from calendar import monthrange
from datetime import date, timedelta
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Count
from django.utils import timezone

from accounts.models import SecurityEvent
from tenancy.access import resolved_session
from tenancy.scope_policy import Scope, permission_any_action_exists, permission_tuple_exists, scoped_access
from .models import FinCategory, FinEntry, Fund, FundAdjustment, FundPeriod, FundTransfer, FundVersion
from .ledger import entry_state
from .privacy import donor_read, project_entry
from .services import require_known_ledger

MONEY_KEYS = ("carry_forward", "opening_in_period", "income", "expense",
              "adjustment", "transfer_in", "transfer_out", "closing")


def dates(start=None, end=None):
    today = timezone.localdate()
    if start is None and end is None:
        return today.replace(day=1), today
    if type(start) is not date or type(end) is not date or start > end:
        raise ValidationError("Khoảng ngày báo cáo không hợp lệ.")
    return start, end


def total(rows):
    return rows.aggregate(value=Sum("amount"))["value"] or 0


def sources(fund):
    common = {"tenant_id": fund.tenant_id}
    entries = FinEntry.objects.filter(**common, fund=fund, status="effective")
    adjustments = FundAdjustment.objects.filter(**common, fund=fund)
    incoming = FundTransfer.objects.filter(**common, target=fund, status="effective")
    outgoing = FundTransfer.objects.filter(**common, source=fund, status="effective")
    return entries, adjustments, incoming, outgoing


def lock_status(fund, start, end):
    first_day = max(start, fund.start_date)
    last_day = min(end, fund.close_date or end)
    if last_day < first_day:
        return {"status": "not_applicable", "months": []}
    first = first_day.replace(day=1)
    last = last_day.replace(day=1)
    periods = list(FundPeriod.objects.filter(tenant_id=fund.tenant_id, fund=fund,
        month__range=(first, last)).order_by("month").values("month", "locked", "version"))
    count = (last.year - first.year) * 12 + last.month - first.month + 1
    locked = sum(p["locked"] for p in periods)
    status = "locked" if locked == count else ("mixed" if locked else "open")
    return {"status": status, "managed_months": count,
            "locked_months": locked, "months": [
                {"month": p["month"].isoformat(), "locked": p["locked"],
                 "reopened": not p["locked"] and p["version"] > 1}
                for p in periods]}


def _validate_management_dates(fund, ledger_sources):
    """Keep the same fail-closed date checks for summaries and alerts."""
    if any(rows.filter(event_date__lt=fund.start_date).exists()
           for rows in ledger_sources):
        raise ValidationError("Cần đối chiếu dữ liệu trước ngày quản lý quỹ.")
    if fund.close_date and any(rows.filter(event_date__gt=fund.close_date).exists()
           for rows in ledger_sources):
        raise ValidationError("Cần đối chiếu dữ liệu sau ngày quyết toán.")


def _fund_report(fund, start, end, *, include_categories=True):
    """Internal only; callers must authorize the exact fund first.

    Internal totals-only consumers may omit the unused category breakdown.
    Keep all ledger validation and balance/period calculations unchanged.
    """
    require_known_ledger()
    result = {"fund_id": fund.pk, "fund_name": fund.name, "kind": fund.kind,
              "unit_id": fund.unit_id, "state": fund.state,
              "start": start.isoformat(), "end": end.isoformat(), "currency": "VND",
              "managed_from": fund.start_date.isoformat() if fund.start_date else None,
              "managed_to": fund.close_date.isoformat() if fund.close_date else None,
              "totals": None, "categories": [],
              "period": {"status": "not_applicable", "months": []}}
    if not fund.start_date or end < fund.start_date:
        result["data_status"] = "no_data"
        return result
    entries, adjustments, incoming, outgoing = sources(fund)
    _validate_management_dates(fund, (entries, adjustments, incoming, outgoing))
    current = entries.filter(event_date__range=(start, end))
    in_period = Q(event_date__range=(start, end))
    before_period = Q(event_date__lt=start)
    has_carry = start > fund.start_date

    # Aggregate each independent ledger source once. Keep tenant/fund/status
    # predicates and the pre/post management-date validation above intact.
    def window_totals(rows, **expressions):
        window = rows.filter(event_date__lte=end) if has_carry else rows.filter(in_period)
        return {key: value or 0 for key, value in window.aggregate(**expressions).items()}

    entry_sums = {
        "income": Sum("amount", filter=in_period & Q(kind="income")),
        "expense": Sum("amount", filter=in_period & Q(kind="expense")),
    }
    if has_carry:
        entry_sums.update(
            prior_income=Sum("amount", filter=before_period & Q(kind="income")),
            prior_expense=Sum("amount", filter=before_period & Q(kind="expense")),
        )
    entry_values = window_totals(entries, **entry_sums)

    def movement_totals(rows):
        expressions = {"current": Sum("amount", filter=in_period)}
        if has_carry:
            expressions["prior"] = Sum("amount", filter=before_period)
        return window_totals(rows, **expressions)

    adjustment_values = movement_totals(adjustments)
    incoming_values = movement_totals(incoming)
    outgoing_values = movement_totals(outgoing)
    carry = None
    if has_carry:
        carry = (fund.opening_amount + entry_values["prior_income"]
                 - entry_values["prior_expense"] + adjustment_values["prior"]
                 + incoming_values["prior"] - outgoing_values["prior"])
    opening = fund.opening_amount if start <= fund.start_date <= end else 0
    income, expense = entry_values["income"], entry_values["expense"]
    adjust = adjustment_values["current"]
    transfer_in = incoming_values["current"]
    transfer_out = outgoing_values["current"]
    result["totals"] = {
        "carry_forward": carry, "opening_in_period": opening,
        "income": income, "expense": expense, "net_income": income - expense,
        "adjustment": adjust, "transfer_in": transfer_in, "transfer_out": transfer_out,
        "closing": (carry if carry is not None else 0) + opening + income - expense
                   + adjust + transfer_in - transfer_out,
    }
    result["data_status"] = "starts_in_period" if carry is None else "available"
    if include_categories:
        result["categories"] = [
            {"category_id": row["category_id"], "name": row["category__name"],
             "kind": row["kind"], "amount": row["amount"], "count": row["count"]}
            for row in current.values("category_id", "category__name", "kind")
            .annotate(amount=Sum("amount"), count=Count("pk"))
            .order_by("kind", "category__name", "category_id")
        ]
    result["period"] = lock_status(fund, start, end)
    return result


def can_report(principal, fund):
    scope = Scope("fund", fund.pk)
    return permission_any_action_exists(principal, scope, ("finance.view", "finance.monitor"))


def selected_dates(fund, period, year=None, number=None, start=None, end=None):
    """Calendar selectors and an exact custom range; never infer dates from IDs."""
    if period == "range":
        if year is not None or number is not None or start is None or end is None:
            raise ValidationError("Chọn đúng khoảng ngày báo cáo.")
        return dates(start, end)
    if start is not None or end is not None:
        raise ValidationError("Không kết hợp nhiều loại kỳ báo cáo.")
    if period == "program":
        if year is not None or number is not None or fund.kind != Fund.Kind.SEASON or not fund.start_date:
            raise ValidationError("Chỉ quỹ phát sinh có ngày quản lý mới có kỳ toàn chương trình.")
        return dates(fund.start_date, fund.close_date or max(fund.start_date, timezone.localdate()))
    if type(year) is not int or not 1 <= year <= 9999:
        raise ValidationError("Năm báo cáo không hợp lệ.")
    if period == "year" and number is None:
        return date(year, 1, 1), date(year, 12, 31)
    if period == "quarter" and type(number) is int and 1 <= number <= 4:
        first, last = (number - 1) * 3 + 1, number * 3
    elif period == "month" and type(number) is int and 1 <= number <= 12:
        first = last = number
    else:
        raise ValidationError("Kỳ báo cáo không hợp lệ.")
    return date(year, first, 1), date(year, last, monthrange(year, last)[1])


def _monthly_comparison(fund, start, end):
    months = (end.year - start.year) * 12 + end.month - start.month + 1
    if months > 120:
        raise ValidationError("So sánh tối đa 120 tháng mỗi lần; chọn khoảng ngắn hơn.")
    rows = []
    month = start.replace(day=1)
    for index in range(months):
        first = max(start, month)
        last = min(end, month.replace(day=monthrange(month.year, month.month)[1]))
        report = _fund_report(fund, first, last, include_categories=False)
        rows.append({"month": month.isoformat(), "start": first.isoformat(),
                     "end": last.isoformat(), "data_status": report["data_status"],
                     "totals": report["totals"], "period": report["period"]})
        if index + 1 < months:
            month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
    return rows


def fund_report(raw, fund_id, start=None, end=None, *, period=None, year=None,
                number=None, compare_months=False):
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            if type(fund_id) is not int or fund_id <= 0:
                raise PermissionDenied()
            fund = Fund.objects.filter(tenant_id=principal.tenant_id, pk=fund_id).first()
            if fund is None or not can_report(principal, fund):
                raise PermissionDenied()
            if type(compare_months) is not bool:
                raise ValidationError("Tùy chọn so sánh không hợp lệ.")
            if period is None:
                if year is not None or number is not None:
                    raise ValidationError("Chọn kỳ báo cáo.")
                start, end = dates(start, end)
            else:
                start, end = selected_dates(fund, period, year, number, start, end)
            result = _fund_report(fund, start, end)
            if compare_months:
                result["monthly"] = _monthly_comparison(fund, start, end)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return result
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def _finance_overview(principal, start, end, *, export=False, unit_id=None):
    """Filter each exact fund before any totals; export can narrow scope."""
    funds = Fund.objects.filter(tenant_id=principal.tenant_id).filter(
        Q(start_date__lte=end) | Q(start_date__isnull=True)).order_by("pk")
    if unit_id is not None:
        if type(unit_id) is not int or unit_id <= 0:
            raise PermissionDenied()
        # Restrict before any aggregation, not after computing church totals.
        funds = funds.filter(kind=Fund.Kind.UNIT, unit_id=unit_id)
    church, units = [], []
    church_complete = True
    for fund in funds:
        if not can_report(principal, fund) or (export and not permission_tuple_exists(
                principal, Scope("fund", fund.pk), "report.export")):
            if fund.kind != Fund.Kind.UNIT:
                church_complete = False
            continue
        report = _fund_report(fund, start, end)
        if fund.kind == Fund.Kind.UNIT:
            units.append(report)
        else:
            church.append(report)
            if report["totals"] is None:
                church_complete = False
    if not church and not units:
        raise PermissionDenied()
    known = [row for row in church if row["totals"] is not None]
    totals = None
    if known:
        totals = {key: sum(row["totals"][key] or 0 for row in known) for key in MONEY_KEYS}
        if all(row["totals"]["carry_forward"] is None for row in known):
            totals["carry_forward"] = None
        # Remove transfers with BOTH sides in the visible, known church
        # set; keep boundary movements for a partial-scope report.
        ids = [row["fund_id"] for row in known]
        internal = total(FundTransfer.objects.filter(
            tenant_id=principal.tenant_id, status="effective",
            source_id__in=ids, target_id__in=ids, event_date__range=(start, end)))
        totals["transfer_in"] -= internal
        totals["transfer_out"] -= internal
        totals["net_income"] = totals["income"] - totals["expense"]
    return {"start": start.isoformat(), "end": end.isoformat(), "currency": "VND",
            "church": {"complete": bool(church and church_complete),
                       "funds": church, "totals": totals},
            "units": units}


def finance_overview(raw, start=None, end=None):
    """Church-only totals and separate unit rows; no unit grand total."""
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            start, end = dates(start, end)
            result = _finance_overview(principal, start, end)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return result
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def entry_report(raw, fund_id, start=None, end=None, *, category_id=None,
                 kind=None, method=None, keyword=None, page=1):
    """Ordinary effective-entry list; filtered totals are not fund balances."""
    with scoped_access(raw, Scope("fund", fund_id), "finance.detail",
                       business_guard=lambda fund: True) as (principal, fund):
        return _entry_report(principal, fund, start, end, category_id=category_id,
                             kind=kind, method=method, keyword=keyword, page=page)


def _entry_report(principal, fund, start=None, end=None, *, category_id=None,
                  kind=None, method=None, keyword=None, page=1, export=False):
    """Internal projection shared by list and export; caller authorizes detail."""
    scope = Scope("fund", fund.pk)
    if not can_report(principal, fund):
        raise PermissionDenied()
    allowed = donor_read(principal, scope)
    if export:
        allowed = allowed and permission_tuple_exists(principal, scope, "report.export", "donor")
    if keyword is not None and not allowed:
        raise PermissionDenied()
    if (keyword is not None and (not isinstance(keyword, str)
                                or not keyword.strip() or len(keyword) > 250)):
        raise ValidationError("Từ khóa không hợp lệ.")
    if kind is not None and kind not in ("income", "expense"):
        raise ValidationError("Loại giao dịch không hợp lệ.")
    if method is not None and method not in ("cash", "bank"):
        raise ValidationError("Hình thức thanh toán không hợp lệ.")
    if type(page) is not int or page < 1:
        raise ValidationError("Trang không hợp lệ.")
    start, end = dates(start, end)
    base = _fund_report(fund, start, end, include_categories=False)
    rows = FinEntry.objects.filter(tenant_id=principal.tenant_id, fund=fund,
        status="effective", event_date__range=(start, end))
    if category_id is not None:
        if type(category_id) is not int or category_id <= 0 or not FinCategory.objects.filter(
                tenant_id=principal.tenant_id, fund=fund, pk=category_id).exists():
            raise PermissionDenied()
        rows = rows.filter(category_id=category_id)
    if kind is not None:
        rows = rows.filter(kind=kind)
    if method is not None:
        rows = rows.filter(method=method)
    if keyword is not None:
        rows = rows.filter(content__icontains=keyword.strip())
    ordered = rows.select_related("category").order_by("event_date", "pk")
    if export:
        count = ordered.count()
        if count > 20000:
            raise ValidationError("Báo cáo vượt 20.000 dòng; hãy thu hẹp bộ lọc.")
        current = ordered
        pages = 1
    else:
        pager = Paginator(ordered, 50)
        if page > pager.num_pages:
            raise ValidationError("Trang không tồn tại.")
        current = pager.page(page)
        count, pages = pager.count, pager.num_pages
    income = total(rows.filter(kind="income"))
    expense = total(rows.filter(kind="expense"))
    return {"fund_id": fund.pk, "fund_name": fund.name, "unit_id": fund.unit_id,
            "start": start.isoformat(), "end": end.isoformat(), "currency": "VND",
            "data_status": base["data_status"], "period": base["period"],
            "scope": "filtered_ordinary_entries", "filters": {
                "category_id": category_id, "kind": kind, "method": method,
                "keyword": keyword.strip() if keyword is not None else None},
            "filtered_totals": {"income": income, "expense": expense,
                                "net_income": income - expense} if base["totals"] is not None else None,
            "page": page, "pages": pages, "count": count,
            "rows": [dict(project_entry(entry_state(row), allow_donor=allowed),
                          category_name=row.category.name) for row in current]}


def _authorized_report_fund(principal, fund_id):
    if type(fund_id) is not int or fund_id <= 0:
        raise PermissionDenied()
    fund = Fund.objects.filter(tenant_id=principal.tenant_id, pk=fund_id).first()
    if fund is None or not can_report(principal, fund):
        raise PermissionDenied()
    return fund


def _fund_alerts(principal, fund, *, closure_check=False):
    """Authorized internal projection; explicit closure preflight only."""
    if not can_report(principal,fund):
        raise PermissionDenied()
    if type(closure_check) is not bool or (closure_check and fund.kind != Fund.Kind.UNIT):
        raise ValidationError("Phạm vi kiểm tra ngừng đơn vị không hợp lệ.")
    today = timezone.localdate()
    warnings = []
    if fund.start_date and fund.start_date <= today:
        active_season = fund.kind == Fund.Kind.SEASON and fund.state == Fund.State.ACTIVE
        if active_season or closure_check:
            report = _fund_report(fund, fund.start_date, today, include_categories=False)
            balance = report["totals"]["closing"]
        else:
            # Ordinary alerts do not expose a balance. Avoid re-aggregating
            # the entire ledger and categories after the selected-period report.
            # Still fail closed on unfamiliar ledger models or invalid dates.
            require_known_ledger()
            _validate_management_dates(fund, sources(fund))
            balance = None
        if active_season:
            if balance < 0:
                warnings.append({"code": "season_deficit", "balance": balance})
            if fund.expected_end and today > fund.expected_end:
                warnings.append({"code": "season_overdue", "expected_end": fund.expected_end.isoformat()})
        if today.replace(day=1) > date.min:
            previous = today.replace(day=1) - timedelta(days=1)
            month = previous.replace(day=1)
            if fund.start_date <= previous and (not fund.close_date or fund.close_date >= month):
                if not FundPeriod.objects.filter(tenant_id=fund.tenant_id, fund=fund,
                                                 month=month, locked=True).exists():
                    warnings.append({"code": "previous_month_unlocked", "month": month.isoformat()})
        duplicates = FinEntry.objects.filter(tenant_id=fund.tenant_id, fund=fund,
            status="effective", event_date__range=(fund.start_date, today)).values(
                "event_date", "kind", "amount", "category_id", "method"
            ).annotate(n=Count("pk")).filter(n__gt=1).count()
        if duplicates:
            warnings.append({"code": "possible_duplicates", "group_count": duplicates})
        reopened = list(FundPeriod.objects.filter(tenant_id=fund.tenant_id, fund=fund,
            locked=False, version__gt=1, month__lte=today.replace(day=1),
            month__gte=fund.start_date.replace(day=1)).order_by("month").values_list("month", flat=True))
        if reopened:
            warnings.append({"code": "period_reopened", "months": [m.isoformat() for m in reopened]})
        if closure_check and balance != 0:
            warnings.append({"code": "unit_closure_balance", "balance": balance})
    elif closure_check:
        warnings.append({"code": "unit_closure_no_data"})
    return {"fund_id": fund.pk, "as_of": today.isoformat(), "warnings": warnings}


def fund_alerts(raw, fund_id, *, closure_check=False):
    """Current, read-only warnings, never a command or a scheduled notification.

    No closure intent is persisted in the MVP: the caller may request a
    closure preflight for an exact unit fund, not infer intent from its balance.
    """
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            fund = _authorized_report_fund(principal, fund_id)
            if type(closure_check) is not bool or (closure_check and fund.kind != Fund.Kind.UNIT):
                raise ValidationError("Phạm vi kiểm tra ngừng đơn vị không hợp lệ.")
            result = _fund_alerts(principal,fund,closure_check=closure_check)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return result
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def movement_report(raw, fund_id, start=None, end=None, *, movement, page=1):
    """Separate detail ledgers; no counterpart identity without both scopes."""
    scope = Scope("fund", fund_id)
    with scoped_access(raw, scope, "finance.detail",
                       business_guard=lambda fund: True) as (principal, fund):
        return _movement_report(principal, fund, start, end, movement=movement, page=page)


def _movement_report(principal, fund, start=None, end=None, *, movement, page=1, export=False):
    if not can_report(principal, fund):
        raise PermissionDenied()
    if movement not in ("adjustment", "transfer") or type(page) is not int or page < 1:
        raise ValidationError("Loại biến động hoặc trang không hợp lệ.")
    start, end = dates(start, end)
    base = _fund_report(fund, start, end, include_categories=False)
    common = {"tenant_id": principal.tenant_id, "event_date__range": (start, end)}
    if movement == "adjustment":
        rows = FundAdjustment.objects.filter(**common, fund=fund)
    else:
        rows = FundTransfer.objects.filter(**common, status="effective").filter(
            Q(source=fund) | Q(target=fund)).select_related("source", "target")
    ordered = rows.order_by("event_date", "pk")
    if export:
        count = ordered.count()
        if count > 20000:
            raise ValidationError("Báo cáo vượt 20.000 dòng; hãy thu hẹp kỳ.")
        current, pages = ordered, 1
    else:
        pager = Paginator(ordered, 50)
        if page > pager.num_pages:
            raise ValidationError("Trang không tồn tại.")
        current, pages, count = pager.page(page), pager.num_pages, pager.count
    output = []
    for row in current:
        item = {"id": row.pk, "event_date": row.event_date.isoformat(), "amount": row.amount}
        if movement == "transfer":
            incoming = row.target_id == fund.pk
            other = row.source if incoming else row.target
            item["direction"] = "in" if incoming else "out"
            # A transfer amount is already visible in the current fund.
            # Counterparty ID/name and any free text are not.
            if can_report(principal, other) and permission_tuple_exists(
                    principal, Scope("fund", other.pk), "finance.detail") and (
                    not export or permission_tuple_exists(principal, Scope("fund", other.pk), "report.export")):
                item["counterpart"] = {"fund_id": other.pk, "name": other.name}
        output.append(item)
    keys = ("adjustment",) if movement == "adjustment" else ("transfer_in", "transfer_out")
    return {"fund_id": fund.pk, "fund_name": fund.name, "unit_id": fund.unit_id,
            "start": start.isoformat(), "end": end.isoformat(), "currency": "VND",
            "data_status": base["data_status"], "period": base["period"],
            "movement": movement, "page": page, "pages": pages, "count": count,
            "totals": {key: base["totals"][key] for key in keys} if base["totals"] is not None else None,
            "rows": output}


def _settlement_report(principal, fund):
    from .unit_settlement import financial_closure_ready
    if fund.kind not in (Fund.Kind.SEASON, Fund.Kind.UNIT) or not fund.start_date:
        raise ValidationError("Quỹ chưa có kỳ quyết toán phù hợp.")
    today = timezone.localdate()
    end = fund.close_date or max(today, fund.start_date)
    report = _fund_report(fund, fund.start_date, end)
    latest = FundVersion.objects.filter(tenant_id=principal.tenant_id, fund=fund).order_by("-sequence").first()
    status = "open"
    movement = None
    if latest and latest.action in ("reprocess", "unit_reprocess"):
        status = "reprocessing"
    elif fund.state == Fund.State.CLOSED:
        status = "unverified"
        if fund.kind == Fund.Kind.UNIT:
            if financial_closure_ready(fund):
                status = "settled"
        elif (latest and latest.action == "settle"
              and latest.after.get("close_date") == fund.close_date.isoformat()
              and report["totals"]["closing"] == 0):
            transfer_id = latest.after.get("transfer_id")
            if transfer_id is None and "transfer_id" in latest.after:
                status = "settled"
                movement = {"amount": 0, "direction": "none"}
            elif type(transfer_id) is int:
                transfer = FundTransfer.objects.filter(tenant_id=fund.tenant_id,
                    pk=transfer_id, status="effective", event_date=fund.close_date).filter(
                        Q(source=fund) | Q(target=fund)).first()
                if transfer:
                    status = "settled"
                    movement = {"amount": transfer.amount,
                                "direction": "in" if transfer.target_id == fund.pk else "out"}
    report["settlement"] = {"status": status, "movement": movement}
    return report


def settlement_report(raw, fund_id):
    """Lifecycle summary from the ledger and latest settlement evidence.

    Do not expose raw FundVersion JSON, actor, reason or a hidden fund ID.
    A closed flag alone is not proof of a completed settlement.
    """
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            fund = _authorized_report_fund(principal, fund_id)
            report = _settlement_report(principal, fund)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return report
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def _finance_dashboard(principal, start, end, *, unit_id=None):
    """Shared read-only U10/U08 finance projection; exact fund authorization.

    Selected-period amounts use the same ledger projection as detail/export.
    Alerts are explicitly current, not a claim about the historical period.
    A unit dashboard never computes or returns church or other-unit totals.
    """
    data = _finance_overview(principal, start, end, unit_id=unit_id)
    data["unit_id"] = unit_id
    data["alerts_as_of"] = timezone.localdate().isoformat()
    visible = data["church"]["funds"] + data["units"]
    funds = Fund.objects.filter(tenant_id=principal.tenant_id,
        pk__in=[row["fund_id"] for row in visible]).in_bulk()
    for row in visible:
        fund = funds.get(row["fund_id"])
        if fund is None:
            raise PermissionDenied()
        # _fund_alerts performs the live exact-fund authorization itself.
        row["alerts"] = _fund_alerts(principal, fund)["warnings"]
    if unit_id is not None:
        data["church"] = None
    return data


def finance_dashboard(raw, start=None, end=None, *, unit_id=None, period=None,
                      year=None, number=None):
    """Authorized dashboard summaries and current warnings, no detail/export."""
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            if period is None:
                if year is not None or number is not None:
                    raise ValidationError("Chọn kỳ báo cáo.")
                start, end = dates(start, end)
            else:
                # Full-program reports remain exact-fund reports.
                if period == "program":
                    raise ValidationError("Chọn quỹ phát sinh để xem toàn chương trình.")
                start, end = selected_dates(None, period, year, number, start, end)
            data = _finance_dashboard(principal, start, end, unit_id=unit_id)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return data
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise
