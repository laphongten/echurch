from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from .models import Tenant, OrganizationUnit
from .organization import (CHURCH_FIELDS, BASE_FIELDS, CREATE_KINDS, ChurchProfileForm, UnitForm,
    organization_access, permitted, require, values, update_church, get_unit, create_unit, update_unit)


def payload(request):
    return {key: request.POST.get(key) for key in request.POST if key != "csrfmiddlewaretoken"}


@never_cache
@require_http_methods(["GET", "POST"])
def church_profile(request):
    with organization_access(raw_session(request)) as principal:
        can_edit = permitted(principal, "org.update")
        if not can_edit:
            require(principal, "org.view")
        church = Tenant.objects.get(pk=principal.tenant_id)
        form = ChurchProfileForm(initial=values(church, CHURCH_FIELDS))
        if request.method == "POST":
            require(principal, "org.update")
            form = ChurchProfileForm(request.POST)
            if form.is_valid():
                update_church(principal, payload(request))
                return redirect("church_profile")
        if not can_edit:
            for field in form.fields.values():
                field.disabled = True
        return render(request, "organization/profile.html", {"church": church.name, "form": form, "can_edit": can_edit})


@never_cache
@require_http_methods(["GET"])
def units(request):
    with organization_access(raw_session(request)) as principal:
        if not any(permitted(principal, action) for action in ("org.view", "org.create", "org.update")):
            # Unit-scoped users navigate only to their own permitted units.
            candidates = OrganizationUnit.objects.filter(active=True).order_by("kind", "name", "pk")
            ids = [unit.pk for unit in candidates if any(permitted(principal, a, unit) for a in ("org.view", "org.update"))]
            if not ids:
                raise PermissionDenied()
            query = candidates.filter(pk__in=ids)
        else:
            query = OrganizationUnit.objects.filter(active=True).order_by("kind", "name", "pk")
        page = Paginator(query, 50).get_page(request.GET.get("page"))
        rows = [(unit, permitted(principal, "org.update", unit), permitted(principal, "org.view", unit)) for unit in page.object_list]
        page.object_list = [row[0] for row in rows]
        return render(request, "organization/units.html", {"rows": rows, "page": page,
            "can_create": permitted(principal, "org.create"), "church": Tenant.objects.get(pk=principal.tenant_id).name})


@never_cache
@require_http_methods(["GET", "POST"])
def unit_create(request, kind):
    with organization_access(raw_session(request)) as principal:
        require(principal, "org.create")
        if kind not in CREATE_KINDS:
            raise PermissionDenied()
        form = UnitForm(request.POST or None, kind=kind)
        if request.method == "POST" and form.is_valid():
            create_unit(principal, kind, payload(request))
            return redirect("org_units")
        return render(request, "organization/unit_form.html", {"heading": "Thành lập " + OrganizationUnit.Kind(kind).label,
            "form": form, "can_edit": True})


@never_cache
@require_http_methods(["GET", "POST"])
def unit_detail(request, unit_id):
    with organization_access(raw_session(request)) as principal:
        unit = get_unit(principal, unit_id)
        can_edit = permitted(principal, "org.update", unit)
        if not can_edit:
            require(principal, "org.view", unit)
        if unit.kind not in CREATE_KINDS:
            raise PermissionDenied()
        fields = ("name",) if unit.kind == "cp" else BASE_FIELDS
        form = UnitForm(initial=values(unit, fields), kind=unit.kind)
        if request.method == "POST":
            require(principal, "org.update", unit)
            form = UnitForm(request.POST, kind=unit.kind)
            if form.is_valid():
                update_unit(principal, unit, payload(request))
                return redirect("org_unit_detail", unit_id=unit.pk)
        if not can_edit:
            for field in form.fields.values():
                field.disabled = True
        return render(request, "organization/unit_form.html", {"heading": unit.get_kind_display() + " — " + unit.name,
            "form": form, "can_edit": can_edit})
