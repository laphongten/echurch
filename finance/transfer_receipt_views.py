"""Private transfer receipt HTTP views; explicit paired grants, no public URLs."""
import json

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.models import Tenant
from tenancy.scope_policy import Scope, require_scoped_permission
from .models import TransferReceipt
from .receipt_views import ReceiptChangeForm
from .transfer_receipts import (resolve_transfer, can_read, initial_allowed, list_receipts,
                                download_receipt, preview_attach, confirm_attach)


def can_attach(p, row):
    return row.status == "effective" and all(initial_allowed(p, f) for f in (row.source,row.target))


def context_for(p, row):
    return {"church":Tenant.objects.get(pk=p.tenant_id).name, "fund_id":row.source_id,
            "transfer_id":row.pk, "can_read":can_read(p,row), "can_history":can_read(p,row,history=True),
            "can_attach":can_attach(p,row), "receipt_upload_enabled":settings.ECHURCH_FINANCE_RECEIPT_UPLOAD}


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("raw","context")
def list_view(request,fund_id,transfer_id):
    if set(request.GET)-{"history"} or request.GET.get("history","0") not in ("0","1"):
        raise PermissionDenied()
    raw=raw_session(request)
    history=request.GET.get("history")=="1"
    with account_access(raw) as p:
        fund=require_scoped_permission(p,Scope("fund",fund_id),"finance.detail",business_guard=lambda f:True)
        row=resolve_transfer(p,fund,transfer_id)
        if not can_read(p,row,history=history):
            raise PermissionDenied()
        context=context_for(p,row)
    context.update(receipts=list_receipts(raw,fund_id,transfer_id,history=history),history=history)
    return render(request,"finance/transfer_receipts.html",context)


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("raw","result")
def file_view(request,fund_id,transfer_id,receipt_id):
    if set(request.GET)-{"history","download"} or any(request.GET.get(k,"0") not in ("0","1") for k in ("history","download")):
        raise PermissionDenied()
    raw=raw_session(request)
    result=download_receipt(raw,fund_id,transfer_id,receipt_id,history=request.GET.get("history")=="1")
    if result["media_type"] not in ("image/png","application/pdf"):
        raise PermissionDenied()
    response=HttpResponse(result["content"],content_type=result["media_type"])
    disposition="attachment" if result["media_type"]=="application/pdf" or request.GET.get("download")=="1" else "inline"
    response["Content-Disposition"]=disposition+'; filename="'+result["filename"]+'"'
    response["X-Content-Type-Options"]="nosniff"
    response["Content-Security-Policy"]="default-src 'none'; sandbox; frame-ancestors 'none'"
    response["Referrer-Policy"]="no-referrer"
    return response


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","context","uploads","data","form")
def change_view(request,fund_id,transfer_id):
    raw=raw_session(request)
    with account_access(raw) as p:
        fund=require_scoped_permission(p,Scope("fund",fund_id),"finance.edit",business_guard=lambda f:initial_allowed(p,f))
        row=resolve_transfer(p,fund,transfer_id)
        if not can_attach(p,row):
            raise PermissionDenied()
        context=context_for(p,row)
        choices=[]
        if context["can_read"]:
            choices=[(str(r.pk),"Chứng từ "+str(r.pk)+" ("+str(r.size)+" byte)") for r in
                TransferReceipt.objects.filter(tenant_id=p.tenant_id,transfer=row,retired_at__isnull=True).order_by("pk")]
        initial={"expected_version":row.version}
    if request.method=="POST" and (set(request.POST)-{"csrfmiddlewaretoken","expected_version","reason","remove","preview"}
        or set(request.FILES)-({"receipts"} if settings.ECHURCH_FINANCE_RECEIPT_UPLOAD else set()) or any(len(request.POST.getlist(k))!=1 for k in request.POST if k!="remove")):
        raise PermissionDenied()
    form=ReceiptChangeForm(request.POST if request.method=="POST" else None,choices=choices,initial=initial)
    if request.method=="POST" and form.is_valid():
        uploads=request.FILES.getlist("receipts")
        data={"expected_version":form.cleaned_data["expected_version"],"reason":form.cleaned_data["reason"],
              "remove_ids":json.dumps([int(i) for i in form.cleaned_data["remove"]])}
        try:
            if request.POST.get("preview"):
                confirm_attach(raw,fund_id,transfer_id,data,uploads,request.POST["preview"])
                return redirect("finance_transfer_receipts",fund_id=fund_id,transfer_id=transfer_id) if context["can_read"] else redirect("home")
            context["preview"]=preview_attach(raw,fund_id,transfer_id,data,uploads)
            context["remove_count"]=len(form.cleaned_data["remove"])
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/transfer_receipt_change.html",context,status=400 if request.method=="POST" and form.errors else 200)
