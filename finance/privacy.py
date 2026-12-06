"""Explicit finance read projections. Never return raw revision JSON to callers.

Until text has a reliable redaction policy, free text is withheld from users
without donor-field access. Raw receipt downloads need both receipt and donor
read access plus an independent download grant; this is a policy gate only,
not a file endpoint or storage implementation.
"""
from django.core.exceptions import PermissionDenied

from tenancy.scope_policy import Scope, permission_tuple_exists, scoped_access

from .ledger import entry_state
from .models import FinEntry, FinEntryRevision

BASIC_FIELDS=frozenset({"id","fund_id","category_id","code","kind","event_date",
                        "amount","method","status","creator_id","created_at","version"})
TEXT_FIELDS=frozenset({"content","note","donor_kind","donor_person_id","donor_name"})


def project_entry(values, *, allow_donor):
    fields=BASIC_FIELDS | (TEXT_FIELDS if allow_donor else frozenset())
    return {key:value for key,value in values.items() if key in fields}


def scoped_entry(principal,fund,entry_id):
    if type(entry_id) is not int or entry_id<=0:
        raise PermissionDenied()
    row=FinEntry.objects.filter(tenant_id=principal.tenant_id,fund=fund,pk=entry_id).first()
    if row is None:
        raise PermissionDenied()
    return row


def donor_read(principal,scope):
    return permission_tuple_exists(principal,scope,"finance.detail","") and permission_tuple_exists(
        principal,scope,"finance.detail","donor")


def receipt_read_allowed(principal,scope):
    """Internal policy only: caller must additionally resolve exact receipt/entry."""
    return (scope.kind=="fund" and donor_read(principal,scope)
            and permission_tuple_exists(principal,scope,"finance.detail","receipt")
            and permission_tuple_exists(principal,scope,"file.download","receipt"))


def entry_detail(raw,fund_id,entry_id):
    scope=Scope("fund",fund_id)
    with scoped_access(raw,scope,"finance.detail",business_guard=lambda fund:True) as (principal,fund):
        entry=scoped_entry(principal,fund,entry_id)
        return project_entry(entry_state(entry),allow_donor=donor_read(principal,scope))


def entry_history(raw,fund_id,entry_id):
    scope=Scope("fund",fund_id)
    with scoped_access(raw,scope,"audit.view","history",business_guard=lambda fund:True) as (principal,fund):
        if not permission_tuple_exists(principal,scope,"finance.detail",""):
            raise PermissionDenied()
        entry=scoped_entry(principal,fund,entry_id)
        allowed=donor_read(principal,scope) and permission_tuple_exists(principal,scope,"audit.view","donor")
        result=[]
        for row in FinEntryRevision.objects.filter(tenant_id=principal.tenant_id,fund=fund,
                entry=entry).order_by("sequence"):
            item={"sequence":row.sequence,"action":row.action,"actor_id":row.actor_id,
                  "recorded_at":row.recorded_at.isoformat(),
                  "before":project_entry(row.before,allow_donor=allowed),
                  "after":project_entry(row.after,allow_donor=allowed)}
            if allowed:
                item["reason"]=row.reason
            result.append(item)
        return result
