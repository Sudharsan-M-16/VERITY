CREATE TABLE tenants (
    tenant_id text PRIMARY KEY CHECK (tenant_id ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$')
);
INSERT INTO tenants (tenant_id) VALUES ('demo-merchant-01'), ('demo-merchant-02');
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO verity_runtime;
GRANT SELECT ON tenants TO verity_runtime;
