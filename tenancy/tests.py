"""PostgreSQL integration tests; run only in an isolated Django test DB."""
import uuid
from contextlib import contextmanager

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.test import TransactionTestCase

from .context import tenant_transaction
from .models import Tenant, TenantAccount


class TenantRLSTests(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.role = connection.ops.quote_name("echurch_rls_test_" + uuid.uuid4().hex)
        self.account = get_user_model().objects.create_user(username="fixture-a")
        self.account_b = get_user_model().objects.create_user(username="fixture-b")
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE ROLE {self.role} NOLOGIN NOSUPERUSER NOBYPASSRLS")
        self.addCleanup(self.drop_role)
        with connection.cursor() as cursor:
            cursor.execute(f"GRANT USAGE ON SCHEMA public TO {self.role}")
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON tenancy_tenant, tenancy_tenantaccount TO {self.role}")
            cursor.execute(f"GRANT USAGE, SELECT ON SEQUENCE tenancy_tenant_id_seq, tenancy_tenantaccount_id_seq TO {self.role}")
        with self.runtime():
            for pk, account in [(101, self.account), (102, self.account_b)]:
                with tenant_transaction(pk):
                    Tenant.objects.create(id=pk, name=f"Fixture {pk}", address="Fixture address")
                    TenantAccount.objects.create(tenant_id=pk, account=account, active=True)

    def drop_role(self):
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
            cursor.execute(f"DROP OWNED BY {self.role}")
            cursor.execute(f"DROP ROLE {self.role}")

    @contextmanager
    def runtime(self):
        with connection.cursor() as cursor:
            cursor.execute(f"SET ROLE {self.role}")
        try:
            yield
        finally:
            with connection.cursor() as cursor:
                cursor.execute("RESET ROLE")

    def test_scope_reads_and_reused_connection(self):
        with self.runtime():
            self.assertEqual(Tenant.objects.count(), 0)
            with tenant_transaction(101):
                self.assertEqual(list(Tenant.objects.values_list("id", flat=True)), [101])
                self.assertEqual(list(TenantAccount.objects.values_list("account_id", flat=True)), [self.account.pk])
                self.assertFalse(Tenant.objects.filter(pk=102).exists())
                with connection.cursor() as cursor:
                    cursor.execute("SELECT id FROM tenancy_tenant")
                    self.assertEqual(cursor.fetchall(), [(101,)])
            self.assertEqual(Tenant.objects.count(), 0)
            with tenant_transaction(102):
                self.assertEqual(list(Tenant.objects.values_list("id", flat=True)), [102])
            self.assertEqual(TenantAccount.objects.count(), 0)

    def test_invalid_context_denies_raw_reads(self):
        with self.runtime(), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('echurch.tenant_id', 'invalid', true)")
                cursor.execute("SELECT count(*) FROM tenancy_tenant")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_cross_tenant_write_is_denied(self):
        with self.runtime():
            with tenant_transaction(101):
                self.assertEqual(Tenant.objects.filter(pk=102).update(name="Denied"), 0)
            with self.assertRaises(DatabaseError):
                with tenant_transaction(101):
                    TenantAccount.objects.create(tenant_id=102, account=self.account)
            with tenant_transaction(102):
                self.assertEqual(Tenant.objects.get().name, "Fixture 102")

    def test_nested_scope_and_invalid_id_denied(self):
        with self.runtime():
            for value in (None, True, "101", -1, 0):
                with self.assertRaises(PermissionDenied):
                    with tenant_transaction(value):
                        pass
            with tenant_transaction(101):
                with self.assertRaises(PermissionDenied):
                    with tenant_transaction(102):
                        pass
                self.assertEqual(Tenant.objects.get().pk, 101)

    def test_context_reset_on_error(self):
        with self.runtime():
            with self.assertRaises(RuntimeError):
                with tenant_transaction(101):
                    raise RuntimeError("rollback")
            self.assertEqual(Tenant.objects.count(), 0)

    def test_privileged_role_rejected(self):
        with self.assertRaises(PermissionDenied):
            with tenant_transaction(101):
                pass
