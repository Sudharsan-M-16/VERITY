CREATE TABLE reconciliation_runs (
    tenant_id text NOT NULL REFERENCES tenants,
    run_id uuid NOT NULL,
    scope jsonb NOT NULL,
    snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot)='array' AND jsonb_array_length(snapshot)<=200),
    requested_by text NOT NULL,
    accepted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,run_id)
);
CREATE INDEX reconciliation_run_queue ON reconciliation_runs (accepted_at,tenant_id,run_id);

CREATE TABLE reconciliation_run_outcomes (
    tenant_id text NOT NULL,
    run_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('COMPLETED','CANCELLED')),
    summary jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,run_id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES reconciliation_runs
);

-- Row locking via a narrowly scoped function avoids granting UPDATE on immutable requests.
CREATE FUNCTION lock_reconciliation_run(t text, id uuid) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    SELECT EXISTS (SELECT 1 FROM public.reconciliation_runs r
        WHERE (r.tenant_id,r.run_id)=(t,id) FOR UPDATE)
$$;

CREATE FUNCTION claim_reconciliation_run() RETURNS TABLE(tenant_id text,run_id uuid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    SELECT r.tenant_id,r.run_id FROM public.reconciliation_runs r
    WHERE NOT EXISTS (SELECT 1 FROM public.reconciliation_run_outcomes o
                      WHERE (o.tenant_id,o.run_id)=(r.tenant_id,r.run_id))
    ORDER BY r.accepted_at,r.tenant_id,r.run_id LIMIT 1 FOR UPDATE OF r SKIP LOCKED
$$;

REVOKE ALL ON FUNCTION claim_reconciliation_run(), lock_reconciliation_run(text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION claim_reconciliation_run(), lock_reconciliation_run(text,uuid) TO verity_runtime;
GRANT SELECT, INSERT ON reconciliation_runs,reconciliation_run_outcomes TO verity_runtime;
