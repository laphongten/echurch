"""Dedicated Home v5 views; all permissions and mutations use existing services."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.debug import sensitive_post_parameters
from tenancy.access import account_access, tenant_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, permission_tuple_exists
from .models import User
from .views import raw_session


@never_cache
@require_http_methods(["GET"])
def home(request):
    return _render_home(request)


def _render_home(request, profile_form=None):
    raw = raw_session(request)
    if not raw:
        return redirect("login")
    with account_access(raw) as principal:
        tenant = Tenant.objects.get(pk=principal.tenant_id)
        name = tenant.name
        account = User.objects.get(pk=principal.account_id).display_name
        can_audit = permission_tuple_exists(principal, Scope("church", principal.tenant_id), "audit.view", "access")
        can_org = permission_tuple_exists(principal, Scope("church", principal.tenant_id), "org.view")
        from tenancy.organization import visible_units
        can_units = can_org or visible_units(principal).exists()
        from tenancy.people import can_list_people, history_branch_options
        can_people = can_list_people(principal)
        from tenancy.ministry import can_view as can_view_ministry
        can_ministry = can_view_ministry(principal)
        from tenancy.church_leadership import can_view as can_view_leadership
        can_leadership = can_view_leadership(principal)
        cp_history_units = history_branch_options(principal)
        from tenancy.departments import can_view_age_results
        can_age_history = can_view_age_results(principal)
        from tenancy.chi_phai import scoped_branch_options
        cp_move_units = scoped_branch_options(principal)
        from finance.views import settings_rows, season_allowed
        can_finance_settings = bool(settings_rows(principal)) or season_allowed(principal)
        from finance.report_views import can_open_reports
        can_finance_reports = can_open_reports(principal)
        from tenancy.statistics import dashboard_choices
        can_reports = bool(dashboard_choices(principal))
        from finance.entry_views import can_open_entries
        can_finance_entries = can_open_entries(principal)
        from finance.period_views import period_choices
        can_finance_periods = bool(period_choices(principal))
        from finance.adjustment_views import adjustment_choices
        can_finance_adjustments = bool(adjustment_choices(principal))
        from finance.transfer_views import transfer_choices
        can_finance_transfers = bool(transfer_choices(principal))
        from .home_dashboard import build_home
        home_v5 = build_home(principal, tenant, {
            "can_org": can_org, "can_units": can_units, "can_people": can_people,
            "can_ministry": can_ministry, "can_leadership": can_leadership,
            "can_reports": can_reports, "can_finance_reports": can_finance_reports,
            "can_finance_entries": can_finance_entries, "can_finance_periods": can_finance_periods,
            "can_finance_adjustments": can_finance_adjustments, "can_finance_transfers": can_finance_transfers,
            "can_finance_settings": can_finance_settings,
        }, profile_form=profile_form)
    try:
        with tenant_access(raw, "access.view"):
            can_manage = True
    except PermissionDenied:
        can_manage = False
    return render(request, "accounts/home.html", {"home_v5": home_v5, "church": name, "account": account, "can_manage": can_manage, "can_audit": can_audit, "can_org": can_org, "can_units": can_units, "can_people": can_people, "can_ministry": can_ministry, "can_leadership": can_leadership, "cp_move_units": cp_move_units, "cp_history_units": cp_history_units, "can_age_history": can_age_history, "can_finance_settings": can_finance_settings, "can_finance_reports": can_finance_reports, "can_finance_entries": can_finance_entries, "can_finance_periods": can_finance_periods, "can_finance_adjustments": can_finance_adjustments, "can_finance_transfers": can_finance_transfers, "can_reports": can_reports}, status=400 if profile_form is not None else 200)


@never_cache
@require_POST
@sensitive_post_parameters()
def home_profile(request):
    """Home edit reuses the complete existing organization profile form/service."""
    from tenancy.organization import ChurchProfileForm, profile
    raw = raw_session(request)
    # Check both permissions before validation, and profile() checks them again
    # before writing. CSRF is enforced by the existing middleware.
    with account_access(raw) as p:
        scope = Scope("church", p.tenant_id)
        if not all(permission_tuple_exists(p, scope, action) for action in ("org.view","org.update")):
            raise PermissionDenied()
    form = ChurchProfileForm(request.POST)
    if set(request.POST) - set(form.fields) - {"csrfmiddlewaretoken"} or any(
            len(request.POST.getlist(key)) != 1 for key in request.POST):
        form.add_error(None, "Có trường ngoài phạm vi cập nhật hoặc bị lặp.")
    elif form.is_valid():
        try:
            profile(raw, form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, " ".join(exc.messages))
        else:
            return redirect("home")
    return _render_home(request, form)


@never_cache
@require_http_methods(["GET"])
def home_work(request):
    from .home_dashboard import MODULES, work_summary
    with account_access(raw_session(request)) as p:
        rows = work_summary(p)
        module = request.GET.get("module", "")
        timing = request.GET.get("timing", "")
        if (module and module not in dict(MODULES)) or timing not in ("", "timed", "untimed"):
            return HttpResponse("Bộ lọc không hợp lệ.", status=400)
        result = {"groups": [row for row in rows if (not module or row["module"] == module) and
                             (not timing or row["timed"] == (timing == "timed"))],
                  "modules": MODULES, "selected": module, "timing": timing, "has_groups": bool(rows)}
    return render(request, "accounts/home_work.html", result)


@never_cache
@require_http_methods(["GET"])
def home_work_detail(request, key):
    from django.http import JsonResponse
    from .home_dashboard import work_detail
    try:
        with account_access(raw_session(request)) as p:
            detail = work_detail(p, key, request.GET.get("page"))
    except PermissionDenied:
        # Same unavailable response for unknown, forbidden and other-tenant keys.
        return HttpResponse("Không có dữ liệu chi tiết.", status=404)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse(detail)
    return render(request, "accounts/home_detail.html", {"detail": detail})


@never_cache
@require_http_methods(["GET"])
def home_changes(request):
    from .home_dashboard import activity_rows, activity_item, activity_keys
    from tenancy import member_catalogs as catalogs
    from django.db.models import F, Q
    from django.utils.dateparse import parse_date
    from .member_movements import enabled_events, may_record, EVENTS
    from tenancy.models import MemberMovement
    from datetime import date
    event_sources = {
        "prayer": ("belief_date", Q(after__has_key="belief_date") & ~Q(after__belief_date=None) & ~Q(after__belief_date="")),
        "baptism": ("baptism_date", Q(after__has_key="baptism_date") & ~Q(after__baptism_date=None) & ~Q(after__baptism_date="")),
        "pause": ("state", Q(after__state="inactive")),
        "deceased": ("state", Q(after__state="deceased")),
    }
    with account_access(raw_session(request)) as p:
        rows = activity_rows(p)
        if rows is None:
            raise PermissionDenied()
        config = catalogs.load(p)
        keys = activity_keys(p)
        record_options=enabled_events(p,config)
        visible_kinds={code for code in EVENTS if may_record(p,code)}
        available=[(value,label) for value,label in catalogs.choices(config,"event")
                   if value in visible_kinds or (value in event_sources and event_sources[value][0] in keys)]
        records=MemberMovement.objects.filter(tenant_id=p.tenant_id,event__in=visible_kinds).select_related("person").order_by("-occurred_on","-pk")
        predicates = {value: pred & (~Q(before__has_key=field) | ~Q(**{"before__"+field:F("after__"+field)}))
                      for value,(field,pred) in event_sources.items() if field in keys}
        event = request.GET.get("event","")
        if event and event not in dict(available):
            return HttpResponse("Loại biến động không khả dụng.", status=400)
        if event:
            rows = rows.filter(predicates[event]) if event in predicates else rows.none()
            records=records.filter(event=event)
        try:
            start = parse_date(request.GET["start"]) if request.GET.get("start") else None
            end = parse_date(request.GET["end"]) if request.GET.get("end") else None
            if (request.GET.get("start") and start is None) or (request.GET.get("end") and end is None) or (start and end and start>end):
                raise ValueError
        except ValueError:
            return HttpResponse("Khoảng ngày không hợp lệ.", status=400)
        periods=catalogs.choices(config,"period")
        period=request.GET.get("period","")
        if period:
            if period not in dict(periods): return HttpResponse("Khoảng thời gian không khả dụng.",status=400)
            today=timezone.localdate()
            if period=="year": start,end=date(today.year,1,1),today
            elif period=="month": start,end=today.replace(day=1),today
            elif period=="previous": start,end=date(today.year-1,1,1),date(today.year-1,12,31)
            elif period=="all": start=end=None
            elif ":" in period:
                try: start,end=map(date.fromisoformat,period.split(":"))
                except ValueError: return HttpResponse("Khoảng ngày không hợp lệ.",status=400)
        if start:
            rows=rows.filter(effective_on__gte=start)
            records=records.filter(occurred_on__gte=start)
        if end:
            rows=rows.filter(effective_on__lte=end)
            records=records.filter(occurred_on__lte=end)
        name = request.GET.get("q","").strip()
        if name:
            from tenancy.people import allowed
            from accounts.security import normalize_identity
            if not allowed(p,"person.search","identity"):
                raise PermissionDenied()
            if len(name)>250:
                return HttpResponse("Tên tìm kiếm quá dài.",status=400)
            match=Q(person__normalized_name__contains=normalize_identity(name)) | Q(person__member_code__icontains=name)
            rows=rows.filter(match)
            records=records.filter(match)
        from tenancy.people import allowed, can_edit_group
        can_search=allowed(p,"person.search","identity")
        can_baptism=can_search and can_edit_group(p,"spiritual")
        record_page=Paginator(records,25).get_page(request.GET.get("record_page"))
        record_items=[{"id":r.pk,"label":dict(catalogs.choices(config,"event",retain=r.event)).get(r.event,r.event),
                       "name":r.person.full_name if r.person else f"{len(r.payload.get('participants',[]))} người",
                       "date":r.occurred_on,"status":r.status} for r in record_page]
        page=Paginator(rows,25).get_page(request.GET.get("page"))
        activities=[activity_item(row) for row in page]
        from urllib.parse import urlencode
        filter_query=urlencode({"event":event,"start":start or "","end":end or "","q":name,"period":period})
    return render(request,"accounts/home_changes.html",{"activities":activities,"page":page,"event":event,
        "events":available,"start":start,"end":end,"q":name,"can_search":can_search,
        "can_baptism":can_baptism,"filter_query":filter_query,"record_options":record_options,"record_items":record_items,"record_page":record_page,"periods":periods,"period":period})


@never_cache
@require_http_methods(["GET"])
def home_activity_detail(request, event_id):
    from django.http import JsonResponse
    from .home_dashboard import activity_rows, activity_item, activity_keys
    from tenancy.people import LABELS
    try:
        with account_access(raw_session(request)) as p:
            rows = activity_rows(p)
            row = rows.filter(pk=event_id).first() if rows is not None else None
            if row is None:
                raise PermissionDenied()
            item = activity_item(row)
            # Reuse the source field whitelist; don't send arbitrary before/after.
            safe_keys = activity_keys(p) & {"state", "chi_phai", "capacity", "ban_con", "phu_nu", "new_believer", "belief_date", "baptism_date"}
            changes = []
            for key in sorted(safe_keys):
                if key in row.before or key in row.after:
                    def scalar(value):
                        if isinstance(value, (str, int, bool)) or value is None:
                            if key == "state" and isinstance(value,str):
                                from tenancy.models import MemberState
                                return dict(MemberState._meta.get_field("state").choices).get(value, value)
                            return value
                        return None
                    changes.append({"label": LABELS.get(key, key), "before": scalar(row.before.get(key)),
                                    "after": scalar(row.after.get(key))})
            detail = dict(title=item["title"], description=item["name"], count=1,
                records=[dict(name=item["name"], code="", reason="Tín hữu · "+item["actor"],
                              recorded=timezone.localtime(item["recorded"]).isoformat(), effective=item["effective"],
                              url=item["url"], profile_url=item["profile_url"], changes=changes)],
                previous=None, next=None, page=1, pages=1)
    except PermissionDenied:
        return HttpResponse("Không có dữ liệu chi tiết.", status=404)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse(detail)
    return render(request, "accounts/home_detail.html", {"detail": detail})
