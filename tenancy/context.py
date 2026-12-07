"""Trusted server-side tenant transaction; NOT authentication or authorization.

Only call after resolving authorized tenant on the server or in a separately
authorized bootstrap service. Never take tenant_id from raw client input.
"""
from contextlib import contextmanager

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction

TENANT_TABLES = (
    "tenancy_tenant", "tenancy_tenantaccount", "tenancy_permissiongroup",
    "tenancy_grouppermission", "tenancy_accessgrant", "finance_fund", "finance_fundversion", "finance_fincategory", "finance_finentry", "finance_finentryrevision", "finance_fundperiod", "finance_fundadjustment", "finance_entryreceipt", "finance_fundtransfer", "finance_transferreceipt", "tenancy_auditevent",
    "tenancy_invitation", "tenancy_groupchangepreview",
    "tenancy_organizationunit", "tenancy_churchstructure",
    "tenancy_subgroup", "tenancy_ageruleversion", "tenancy_agerule", "tenancy_agecycle", "tenancy_agecandidate", "tenancy_agemove",
    "tenancy_person", "tenancy_personcapacity", "tenancy_memberstate", "tenancy_personversion", "tenancy_newbelieverperiod", "tenancy_bnmembership", "tenancy_subgroupmembership", "tenancy_cpmembership",
    "tenancy_baseattendance", "tenancy_family", "tenancy_familymember",
    "tenancy_familyrepresentative", "tenancy_familyversion", "tenancy_privatefile",
    "tenancy_personmerge", "tenancy_ministryassignment", "tenancy_accountpersonlink", "tenancy_ministrywarning", "tenancy_leadershipterm", "tenancy_deaconmembership", "tenancy_btsassignment", "tenancy_btsrole", "tenancy_deaconwarning", "tenancy_unitofficerole", "tenancy_unitofficeassignment", "tenancy_unitofficewarning",
)


def require_runtime_role():
    if connection.vendor != "postgresql":
        raise PermissionDenied("PostgreSQL runtime required")
    with connection.cursor() as cursor:
        cursor.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        role = cursor.fetchone()
        if not role or any(role):
            raise PermissionDenied("Elevated database role")
        placeholders = ", ".join(["to_regclass(%s)"] * len(TENANT_TABLES))
        cursor.execute(
            """SELECT count(*), coalesce(bool_or(pg_has_role(current_user, relowner, 'MEMBER')
                       OR NOT relrowsecurity OR NOT relforcerowsecurity), true)
               FROM pg_class WHERE oid IN (""" + placeholders + ")",
            TENANT_TABLES,
        )
        count, unsafe = cursor.fetchone()
        if count != len(TENANT_TABLES) or unsafe:
            raise PermissionDenied("Unsafe tenant table or role")


@contextmanager
def tenant_transaction(tenant_id):
    if type(tenant_id) is not int or not 0 < tenant_id < 2**63:
        raise PermissionDenied("Invalid tenant context")
    if connection.in_atomic_block or not connection.get_autocommit():
        raise PermissionDenied("Tenant transaction must own its boundary")
    with transaction.atomic():
        require_runtime_role()
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('echurch.tenant_id', true)")
            if cursor.fetchone()[0]:
                raise PermissionDenied("Unexpected ambient tenant context")
            cursor.execute("SELECT set_config('echurch.tenant_id', %s, true)", [str(tenant_id)])
        yield
