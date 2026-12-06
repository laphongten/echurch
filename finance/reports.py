"""Read-only finance reporting from effective ledger sources (D-070/D-071).

No donor, free text, receipt, actor, or raw audit data is projected here.
Every exposed fund requires its own current finance.view/monitor grant.
"""
from datetime import date
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Sum, Count
from django.utils import timezone

from accounts.models import SecurityEvent
from tenancy.access import resolved_session
from tenancy.scope_policy import Scope, permission_tuple_exists
from .models import FinEntry, Fund, FundAdjustment, FundPeriod, FundTransfer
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


def _fund_report(fund, start, end):
    """Internal only; callers must authorize the exact fund first."""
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
    if any(rows.filter(event_date__lt=fund.start_date).exists()
           for rows in (entries, adjustments, incoming, outgoing)):
        raise ValidationError("Cần đối chiếu dữ liệu trước ngày quản lý quỹ.")
    if fund.close_date and any(rows.filter(event_date__gt=fund.close_date).exists()
           for rows in (entries, adjustments, incoming, outgoing)):
        raise ValidationError("Cần đối chiếu dữ liệu sau ngày quyết toán.")
    prior = entries.filter(event_date__lt=start)
    current = entries.filter(event_date__range=(start, end))
    carry = None
    if start > fund.start_date:
        carry = (fund.opening_amount + total(prior.filter(kind="income"))
                 - total(prior.filter(kind="expense"))
                 + total(adjustments.filter(event_date__lt=start))
                 + total(incoming.filter(event_date__lt=start))
                 - total(outgoing.filter(event_date__lt=start)))
    opening = fund.opening_amount if start <= fund.start_date <= end else 0
    income = total(current.filter(kind="income"))
    expense = total(current.filter(kind="expense"))
    adjust = total(adjustments.filter(event_date__range=(start, end)))
    transfer_in = total(incoming.filter(event_date__range=(start, end)))
    transfer_out = total(outgoing.filter(event_date__range=(start, end)))
    result["totals"] = {
        "carry_forward": carry, "opening_in_period": opening,
        "income": income, "expense": expense, "net_income": income - expense,
        "adjustment": adjust, "transfer_in": transfer_in, "transfer_out": transfer_out,
        "closing": (carry if carry is not None else 0) + opening + income - expense
                   + adjust + transfer_in - transfer_out,
    }
    result["data_status"] = "starts_in_period" if carry is None else "available"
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
    return any(permission_tuple_exists(principal, scope, action)
               for action in ("finance.view", "finance.monitor"))


def fund_report(raw, fund_id, start=None, end=None):
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            if type(fund_id) is not int or fund_id <= 0:
                raise PermissionDenied()
            fund = Fund.objects.filter(tenant_id=principal.tenant_id, pk=fund_id).first()
            if fund is None or not can_report(principal, fund):
                raise PermissionDenied()
            start, end = dates(start, end)
            result = _fund_report(fund, start, end)
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return result
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise


def finance_overview(raw, start=None, end=None):
    """Church-only totals and separate unit rows; no unit grand total."""
    actor = None
    try:
        with resolved_session(raw) as (principal, session, _, _):
            actor = principal.account_id
            start, end = dates(start, end)
            funds = Fund.objects.filter(tenant_id=principal.tenant_id).filter(
                Q(start_date__lte=end) | Q(start_date__isnull=True)).order_by("pk")
            church, units = [], []
            church_complete = True
            for fund in funds:
                if not can_report(principal, fund):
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
            session.last_seen = timezone.now()
            session.save(update_fields=["last_seen"])
            return {"start": start.isoformat(), "end": end.isoformat(), "currency": "VND",
                    "church": {"complete": bool(church and church_complete),
                               "funds": church, "totals": totals},
                    "units": units}
    except PermissionDenied:
        SecurityEvent.objects.create(account_id=actor, action="access.denied", result="denied")
        raise
