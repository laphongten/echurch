from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from tenancy import people
from tenancy.access import account_access
from accounts.security import normalize_identity
from django.db.models import Q
from .views import raw_session

def authorize(p):
    if not (people.allowed(p,"person.view","identity") and people.allowed(p,"person.search","identity")
            and people.can_edit_group(p,"spiritual")):
        raise PermissionDenied()

@never_cache
@require_http_methods(["GET"])
def member_lookup(request):
    query=request.GET.get("q","").strip()
    with account_access(raw_session(request)) as p:
        authorize(p)
        if len(query)<2 or len(query)>100:
            return JsonResponse({"people":[]})
        rows=people.official_query(p).filter(Q(normalized_name__contains=normalize_identity(query)) |
             Q(member_code__icontains=query)).order_by("normalized_name","pk")[:15]
        data=[{"id":row.pk,"name":row.full_name,"code":row.member_code} for row in rows]
    return JsonResponse({"people":data})

class BaptismForm(forms.Form):
    person=forms.IntegerField(min_value=1,widget=forms.HiddenInput)
    baptism_date=forms.DateField(label="Ngày Báp-têm",widget=forms.DateInput(attrs={"type":"date"}))
    preview=forms.CharField(required=False,widget=forms.HiddenInput)
    def clean_baptism_date(self):
        value=self.cleaned_data["baptism_date"]
        if value>timezone.localdate():
            raise ValidationError("Ngày Báp-têm không được ở tương lai.")
        return value

@never_cache
@require_http_methods(["GET","POST"])
@sensitive_post_parameters()
def member_baptism(request):
    raw=raw_session(request)
    with account_access(raw) as p:
        authorize(p)
    form=BaptismForm(request.POST if request.method=="POST" else None)
    selected=None
    token=None
    if request.method=="POST" and form.is_valid():
        try:
            if set(request.POST)-{"csrfmiddlewaretoken","person","baptism_date","preview"} or any(len(request.POST.getlist(k))!=1 for k in request.POST):
                raise ValidationError("Thông tin gửi không hợp lệ.")
            pid=form.cleaned_data["person"]
            with account_access(raw) as p:
                authorize(p)
                person=people.edit_target(p,pid,"spiritual")
                selected={"name":person.full_name,"code":person.member_code}
                if person.birth_date and form.cleaned_data["baptism_date"]<person.birth_date:
                    raise ValidationError("Ngày Báp-têm trước ngày sinh.")
                data=people.edit_values(person,"spiritual")
                data.update(baptism_date=form.cleaned_data["baptism_date"],effective_on=timezone.localdate(),correction_reason="")
                # Use canonical server snapshot, never client-supplied spiritual fields.
                data={key:people.encode(value) if value is not None else "" for key,value in data.items()}
            if form.cleaned_data["preview"]:
                people.confirm_edit(raw,pid,"spiritual",data,form.cleaned_data["preview"])
                return redirect("home_changes")
            token=people.preview_edit(raw,pid,"spiritual",data)["token"]
        except ValidationError as exc:
            form.add_error(None,exc)
    return render(request,"people/baptism.html",{"form":form,"selected":selected,"preview":token})
