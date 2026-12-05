"""Explicit FR-USR-01 identity linkage; no grant, capacity, or automatic matching.

Initial linkage only; correction/revocation requires a separate verified
workflow so a pastor cannot remove the finance restriction by unlinking.
"""
from django import forms
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone

from .access import tenant_access
from .grants import recheck_admin
from .models import AccountPersonLink, AuditEvent, Person, PersonCapacity, PersonMerge, TenantAccount
from .organization import clean_fields
from .people import allowed, digest_data
from .external_people import check_token

SALT = "account-person-link"


class LinkForm(forms.Form):
    member_id = forms.IntegerField(min_value=1)
    person_id = forms.IntegerField(min_value=1)
    reason = forms.CharField(max_length=500)
    confirmed = forms.BooleanField()


def canonical_id(tenant_id, person_id):
    return PersonMerge.objects.filter(tenant_id=tenant_id, duplicate_id=person_id).values_list(
        "canonical_id", flat=True).first() or person_id


def links_for_person(tenant_id, person_id):
    aliases = PersonMerge.objects.filter(tenant_id=tenant_id, canonical_id=person_id).values("duplicate_id")
    return AccountPersonLink.objects.filter(tenant_id=tenant_id).filter(
        Q(person_id=person_id) | Q(person_id__in=aliases))


def prepare(p, data):
    require_link_manager(p)
    d = clean_fields(LinkForm(data), data)
    member = verified_member(p,d["member_id"])
    person = Person.objects.filter(tenant_id=p.tenant_id, pk=d["person_id"]).first()
    if person is None:
        raise PermissionDenied()
    account = member.account
    if canonical_id(p.tenant_id,person.pk) != person.pk or not PersonCapacity.objects.filter(
        tenant_id=p.tenant_id, person=person, valid_to__isnull=True).exists():
        raise ValidationError("Chọn hồ sơ nguồn hiện hành.")
    if AccountPersonLink.objects.filter(tenant_id=p.tenant_id, member=member).exists() or links_for_person(p.tenant_id,person.pk).exists():
        raise ValidationError("Tài khoản hoặc hồ sơ đã có liên kết; không tự thay đổi liên kết.")
    proof = {"tenant":p.tenant_id,"actor":p.account_id,"digest":digest_data({
        "input":d,"account":account.pk,"email":account.verified_email,"name":person.full_name,
        "capacity":list(PersonCapacity.objects.filter(person=person,valid_to__isnull=True).values_list("pk",flat=True)),
        "aliases":list(PersonMerge.objects.filter(canonical=person).order_by("pk").values_list("pk",flat=True))},[])}
    return member,person,d,proof


def preview(raw,data):
    with tenant_access(raw,"access.edit") as p:
        member,person,d,proof = prepare(p,data)
        return {"token":signing.dumps(proof,salt=SALT),"account":member.account.verified_email,
                "name":person.full_name,"reason":d["reason"]}


def confirm(raw,data,token):
    with tenant_access(raw,"access.edit") as p:
        member,person,d,proof = prepare(p,data)
        check_token(token,SALT,proof)
        link = AccountPersonLink.objects.create(tenant_id=p.tenant_id,member=member,person=person,
            actor_id=p.account_id,reason=d["reason"])
        AuditEvent.objects.create(tenant_id=p.tenant_id,actor_id=p.account_id,action="access.person_link",
            object_kind="account_person_link",object_id=str(link.pk),result="success",reason=d["reason"],
            after={"member_id":member.pk,"person_id":person.pk})
        return link.pk


def require_link_manager(p):
    recheck_admin(p, "access.edit", timezone.now())
    if not all(allowed(p, a, f) for a, f in (("person.view","identity"),("person.search","identity"))):
        raise PermissionDenied()


def can_manage_links(p):
    try:
        require_link_manager(p)
        return True
    except PermissionDenied:
        return False


def verified_member(p, member_id):
    member = TenantAccount.objects.filter(tenant_id=p.tenant_id, pk=member_id, active=True).select_related("account").first()
    if member is None:
        raise PermissionDenied()
    account = member.account
    if not account.can_use_account or account.active_tenant_id != p.tenant_id or not account.email_is_verified:
        raise PermissionDenied()
    return member


def link_context(raw, member_id, query=None):
    """Minimum identity projection for a selected, verified account."""
    from accounts.security import normalize_identity
    from .models import MinistryAssignment
    with tenant_access(raw, "access.edit") as p:
        require_link_manager(p)
        member = verified_member(p, member_id)
        link = AccountPersonLink.objects.filter(tenant_id=p.tenant_id, member=member).first()
        person = None
        if link:
            person = Person.objects.filter(tenant_id=p.tenant_id,
                pk=canonical_id(p.tenant_id,link.person_id)).values("pk","full_name","member_code").first()
        pastor = MinistryAssignment.objects.filter(tenant_id=p.tenant_id,kind="pastor",
            valid_to__isnull=True).values_list("person_id",flat=True).first()
        result = {"member_id":member.pk, "account":member.account.verified_email,
            "linked":bool(link), "person":person, "pastor_unverified":bool(pastor and not
                links_for_person(p.tenant_id,pastor).exists()), "searched":query is not None,
            "matches":[]}
        if query is None or link:
            return result
        q = query.strip()
        if not q or len(q)>250:
            raise ValidationError("Nhập họ tên đầy đủ hoặc mã Tín Hữu.")
        capacity = PersonCapacity.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True)
        linked_ids = AccountPersonLink.objects.filter(tenant_id=p.tenant_id).values("person_id")
        aliases = PersonMerge.objects.filter(tenant_id=p.tenant_id)
        people = Person.objects.filter(tenant_id=p.tenant_id,pk__in=capacity.values("person_id")).exclude(
            pk__in=aliases.values("duplicate_id")).exclude(pk__in=linked_ids).exclude(
            pk__in=aliases.filter(duplicate_id__in=linked_ids).values("canonical_id")).filter(
            Q(normalized_name=normalize_identity(q)) | Q(member_code__iexact=q))
        matches = list(people.order_by("pk").values("pk","full_name","member_code","birth_date")[:51])
        if len(matches)>50:
            raise ValidationError("Có quá nhiều kết quả; dùng mã Tín Hữu hoặc xác minh thêm.")
        kinds = dict(capacity.filter(person_id__in=[row["pk"] for row in matches]).values_list("person_id","kind"))
        for row in matches:
            row["capacity"] = "Tín Hữu" if kinds[row["pk"]]=="official" else "Hồ sơ bổ sung"
        result["matches"] = matches
        return result
