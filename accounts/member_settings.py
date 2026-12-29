from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from tenancy.access import account_access
from tenancy.models import Tenant, AuditEvent
from tenancy import member_catalogs as catalogs
from .views import raw_session

@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def member_settings(request):
    with account_access(raw_session(request)) as p:
        if not catalogs.can_manage(p):
            raise PermissionDenied()
        tenant = Tenant.objects.get(pk=p.tenant_id)  # resolved_session locks tenant
        error = None
        if request.method == "POST":
            try:
                if set(request.POST)-{"csrfmiddlewaretoken","catalog","action","id","label","value"} or any(len(request.POST.getlist(k))!=1 for k in request.POST):
                    raise ValidationError("Thông tin gửi không hợp lệ.")
                config,before,after = catalogs.change(tenant.member_catalogs,request.POST)
                tenant.member_catalogs=config
                tenant.save(update_fields=["member_catalogs"])
                AuditEvent.objects.create(tenant_id=p.tenant_id, actor_id=p.account_id, action="org.member_catalog_update",
                    object_kind="member_catalog",object_id=request.POST["catalog"],result="success",
                    before={"options":before},after={"options":after})
                return redirect("member_settings")
            except ValidationError as exc:
                error=exc.messages[0]
        groups=catalogs.groups(tenant.member_catalogs)
    return render(request,"people/settings.html",{"catalog_groups":groups,"error":error},status=400 if error else 200)
