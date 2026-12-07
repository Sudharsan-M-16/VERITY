CREATE TABLE signed_ingest_revocations (
    key_id text PRIMARY KEY CHECK (key_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'),
    tenant_id text NOT NULL REFERENCES tenants,
    revoked_by text NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE signed_ingest_nonces (
    key_id text NOT NULL CHECK (key_id ~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$'),
    nonce uuid NOT NULL,
    tenant_id text NOT NULL REFERENCES tenants,
    source text NOT NULL CHECK (source IN ('MERCHANT','PROCESSOR','BANK')),
    request_time timestamptz NOT NULL,
    accepted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (key_id,nonce)
);
GRANT SELECT,INSERT ON signed_ingest_revocations,signed_ingest_nonces TO verity_runtime;
