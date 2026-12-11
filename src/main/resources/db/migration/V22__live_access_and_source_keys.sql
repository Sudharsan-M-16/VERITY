GRANT INSERT ON operator_grants, operator_revocations TO verity_runtime;

CREATE TABLE provisioned_source_keys (
    key_id text PRIMARY KEY CHECK (key_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'),
    tenant_id text NOT NULL REFERENCES tenants,
    source text NOT NULL CHECK (source IN ('MERCHANT','PROCESSOR','BANK')),
    wrapped_secret bytea NOT NULL CHECK (octet_length(wrapped_secret) = 60),
    replaces_key_id text UNIQUE REFERENCES provisioned_source_keys,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    created_by text NOT NULL
);
CREATE INDEX provisioned_source_keys_tenant ON provisioned_source_keys(tenant_id,key_id);
GRANT SELECT, INSERT ON provisioned_source_keys TO verity_runtime;
