CREATE TABLE operator_grants (
    operator_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    issuer text NOT NULL CHECK (length(issuer) BETWEEN 1 AND 512),
    subject text NOT NULL CHECK (length(subject) BETWEEN 1 AND 255),
    tenant_id text NOT NULL REFERENCES tenants,
    role text NOT NULL CHECK (role IN ('ANALYST','REVIEWER','AUDITOR','ADMIN')),
    granted_by text NOT NULL,
    granted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (issuer, subject)
);

CREATE TABLE operator_revocations (
    operator_id uuid PRIMARY KEY REFERENCES operator_grants,
    revoked_by text NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

GRANT SELECT ON operator_grants, operator_revocations TO verity_runtime;
