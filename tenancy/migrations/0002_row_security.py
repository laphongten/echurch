"""D-099: fail closed even without a queryset filter."""
from django.db import migrations

FORWARD = """
ALTER TABLE tenancy_tenant ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_tenant FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_tenant
USING (id::text = current_setting('echurch.tenant_id', true))
WITH CHECK (id::text = current_setting('echurch.tenant_id', true));
ALTER TABLE tenancy_tenantaccount ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_tenantaccount FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_context ON tenancy_tenantaccount
USING (tenant_id::text = current_setting('echurch.tenant_id', true))
WITH CHECK (tenant_id::text = current_setting('echurch.tenant_id', true));
"""
REVERSE = """
DROP POLICY tenant_context ON tenancy_tenantaccount;
ALTER TABLE tenancy_tenantaccount NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_tenantaccount DISABLE ROW LEVEL SECURITY;
DROP POLICY tenant_context ON tenancy_tenant;
ALTER TABLE tenancy_tenant NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_tenant DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
