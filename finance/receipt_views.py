"""Private receipt HTTP endpoints; no public media path or raw file metadata."""
import json

from django.conf import settings
from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from accounts.views import raw_session
from tenancy.access import account_access
from tenancy.scope_policy import Scope, permission_tuple_exists, require_scoped_permission
from .entry_views import base_context
from .models import EntryReceipt
from .privacy import receipt_read_allowed, scoped_entry
from .receipts import list_receipts, download_receipt, preview_attach, confirm_attach, MAX_FILES
from .views import write_allowed


def history_allowed(principal, scope):
    return all(permission_tuple_exists(principal,scope,"audit.view",field)
               for field in ("history","receipt","donor"))


def receipt_context(principal,fund,entry):
    scope=Scope("fund",fund.pk)
    return dict(base_context(principal,fund),entry_id=entry.pk,entry_code=entry.code,
                can_history=history_allowed(principal,scope),
                receipt_upload_enabled=settings.ECHURCH_FINANCE_RECEIPT_UPLOAD,
                can_attach=entry.status=="effective" and write_allowed(principal,fund,"finance.edit")
                           and permission_tuple_exists(principal,scope,"finance.edit","receipt"))


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("raw","context")
def receipts_view(request,fund_id,entry_id):
    raw=raw_session(request)
    scope=Scope("fund",fund_id)
    if set(request.GET)-{"history"} or request.GET.get("history","0") not in ("0","1"):
        raise PermissionDenied()
    history=request.GET.get("history")=="1"
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,scope,"finance.detail",business_guard=lambda f:True)
        if not receipt_read_allowed(principal,scope) or (history and not history_allowed(principal,scope)):
            raise PermissionDenied()
        entry=scoped_entry(principal,fund,entry_id)
        context=receipt_context(principal,fund,entry)
    context.update(receipts=list_receipts(raw,fund_id,entry_id,history=history),history=history)
    return render(request,"finance/receipts.html",context)


@never_cache
@require_http_methods(["GET"])
@sensitive_variables("raw","result")
def receipt_file_view(request,fund_id,entry_id,receipt_id):
    if set(request.GET)-{"history","download"} or any(
            request.GET.get(k,"0") not in ("0","1") for k in ("history","download")):
        raise PermissionDenied()
    raw=raw_session(request)
    result=download_receipt(raw,fund_id,entry_id,receipt_id,history=request.GET.get("history")=="1")
    if result["media_type"] not in ("image/png","application/pdf"):
        raise PermissionDenied()
    response=HttpResponse(result["content"],content_type=result["media_type"])
    disposition="attachment" if result["media_type"]=="application/pdf" or request.GET.get("download")=="1" else "inline"
    response["Content-Disposition"]=disposition+'; filename="'+result["filename"]+'"'
    response["X-Content-Type-Options"]="nosniff"
    response["Content-Security-Policy"]="default-src 'none'; sandbox; frame-ancestors 'none'"
    response["Referrer-Policy"]="no-referrer"
    return response


class ReceiptChangeForm(forms.Form):
    expected_version=forms.IntegerField(min_value=1,max_value=2**31-2,widget=forms.HiddenInput)
    reason=forms.CharField(label="Lý do thay đổi",max_length=10000,widget=forms.Textarea(attrs={"rows":3}))
    remove=forms.MultipleChoiceField(label="Ngừng sử dụng chứng từ",required=False,widget=forms.CheckboxSelectMultiple)
    def __init__(self,*args,choices,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["remove"].choices=choices


@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
@sensitive_variables("raw","context","uploads","data","form")
def receipt_change_view(request,fund_id,entry_id):
    raw=raw_session(request)
    scope=Scope("fund",fund_id)
    with account_access(raw) as principal:
        fund=require_scoped_permission(principal,scope,"finance.edit",
                                        business_guard=lambda f:write_allowed(principal,f,"finance.edit"))
        if not permission_tuple_exists(principal,scope,"finance.edit","receipt") or not permission_tuple_exists(principal,scope,"finance.detail"):
            raise PermissionDenied()
        entry=scoped_entry(principal,fund,entry_id)
        if entry.status!="effective":
            raise PermissionDenied()
        context=receipt_context(principal,fund,entry)
        choices=[]
        if receipt_read_allowed(principal,scope):
            choices=[(str(row.pk),"Chứng từ "+str(row.pk)+" ("+str(row.size)+" byte)") for row in
                     EntryReceipt.objects.filter(tenant_id=principal.tenant_id,fund=fund,entry=entry,retired_at__isnull=True).order_by("pk")]
        context["can_read"]=receipt_read_allowed(principal,scope)
        initial={"expected_version":entry.version}
    if request.method=="POST":
        if set(request.POST)-{"csrfmiddlewaretoken","expected_version","reason","remove","preview"} or set(request.FILES)-({"receipts"} if settings.ECHURCH_FINANCE_RECEIPT_UPLOAD else set()) or any(
                len(request.POST.getlist(k))!=1 for k in request.POST if k!="remove"):
            raise PermissionDenied()
    form=ReceiptChangeForm(request.POST if request.method=="POST" else None,choices=choices,initial=initial)
    if request.method=="POST" and form.is_valid():
        uploads=request.FILES.getlist("receipts")
        data={"expected_version":form.cleaned_data["expected_version"],"reason":form.cleaned_data["reason"],
              "remove_ids":json.dumps([int(i) for i in form.cleaned_data["remove"]])}
        try:
            if len(uploads)>MAX_FILES:
                raise ValidationError("Tối đa 5 chứng từ.")
            if request.POST.get("preview"):
                confirm_attach(raw,fund_id,entry_id,data,uploads,request.POST["preview"])
                return redirect("finance_entry_detail",fund_id=fund_id,entry_id=entry_id)
            context["preview"]=preview_attach(raw,fund_id,entry_id,data,uploads)
            context["remove_count"]=len(form.cleaned_data["remove"])
        except ValidationError as exc:
            form.add_error(None,exc)
    context["form"]=form
    return render(request,"finance/receipt_change.html",context,
                  status=400 if request.method=="POST" and form.errors else 200)
