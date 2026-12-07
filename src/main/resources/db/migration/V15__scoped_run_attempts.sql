ALTER TABLE reconciliation_run_outcomes DROP CONSTRAINT reconciliation_run_outcomes_status_check;
ALTER TABLE reconciliation_run_outcomes ADD CHECK (status IN ('COMPLETED','CANCELLED','FAILED'));
ALTER TABLE reconciliation_runs ADD COLUMN recovered_from uuid;
ALTER TABLE reconciliation_runs ADD FOREIGN KEY (tenant_id,recovered_from) REFERENCES reconciliation_runs;
ALTER TABLE reconciliation_runs ADD UNIQUE (tenant_id,recovered_from);
ALTER TABLE reconciliation_runs ADD CHECK (recovered_from IS DISTINCT FROM run_id);

CREATE TABLE reconciliation_run_attempts (
    tenant_id text NOT NULL,
    run_id uuid NOT NULL,
    attempt integer NOT NULL CHECK (attempt BETWEEN 1 AND 3),
    disposition text NOT NULL CHECK (disposition IN ('COMPLETED','RETRY','FAILED')),
    sqlstate text CHECK (sqlstate ~ '^[0-9A-Z]{5}$'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    available_at timestamptz,
    PRIMARY KEY (tenant_id,run_id,attempt),
    FOREIGN KEY (tenant_id,run_id) REFERENCES reconciliation_runs,
    CHECK ((disposition='COMPLETED')=(sqlstate IS NULL)),
    CHECK ((disposition='RETRY')=(available_at IS NOT NULL))
);
GRANT SELECT ON reconciliation_run_attempts TO verity_runtime;

CREATE OR REPLACE FUNCTION claim_reconciliation_run() RETURNS TABLE(tenant_id text,run_id uuid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
    SELECT r.tenant_id,r.run_id FROM public.reconciliation_runs r
    WHERE NOT EXISTS (SELECT 1 FROM public.reconciliation_run_outcomes o
                      WHERE (o.tenant_id,o.run_id)=(r.tenant_id,r.run_id))
      AND NOT EXISTS (SELECT 1 FROM public.reconciliation_run_attempts a
                      WHERE (a.tenant_id,a.run_id)=(r.tenant_id,r.run_id)
                        AND a.available_at>clock_timestamp())
    ORDER BY r.accepted_at,r.tenant_id,r.run_id LIMIT 1 FOR UPDATE OF r SKIP LOCKED
$$;

CREATE FUNCTION execute_reconciliation_run() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE
    work record;
    attempt_number integer;
    failure_code text;
    retry_at timestamptz;
BEGIN
    SELECT * INTO work FROM public.claim_reconciliation_run();
    IF NOT FOUND THEN RETURN false; END IF;
    -- Recheck after locking. A cancellation can commit between statement snapshot and row lock.
    IF EXISTS (SELECT 1 FROM public.reconciliation_run_outcomes o
               WHERE (o.tenant_id,o.run_id)=(work.tenant_id,work.run_id)) THEN RETURN false; END IF;
    SELECT coalesce(max(a.attempt),0)+1 INTO attempt_number FROM public.reconciliation_run_attempts a
    WHERE (a.tenant_id,a.run_id)=(work.tenant_id,work.run_id);
    BEGIN
        INSERT INTO public.reconciliation_run_outcomes (tenant_id,run_id,status,summary)
        SELECT r.tenant_id,r.run_id,'COMPLETED',jsonb_build_object('resultCount',jsonb_array_length(snapshot),
            'statuses',coalesce((SELECT jsonb_object_agg(status,count) FROM (
                SELECT item->>'status' AS status,count(*) FROM jsonb_array_elements(snapshot) AS s(item)
                GROUP BY 1
            ) counts),'{}'::jsonb))
        FROM public.reconciliation_runs r WHERE (r.tenant_id,r.run_id)=(work.tenant_id,work.run_id);
    EXCEPTION WHEN serialization_failure OR deadlock_detected OR lock_not_available
                   OR data_exception OR integrity_constraint_violation THEN
        failure_code := SQLSTATE;
        IF failure_code IN ('40001','40P01','55P03') AND attempt_number<3 THEN
            retry_at := clock_timestamp() + make_interval(secs => power(2,attempt_number-1));
        ELSE
            INSERT INTO public.reconciliation_run_outcomes (tenant_id,run_id,status,summary)
            VALUES (work.tenant_id,work.run_id,'FAILED',jsonb_build_object('sqlstate',failure_code));
        END IF;
    END;
    INSERT INTO public.reconciliation_run_attempts (tenant_id,run_id,attempt,disposition,sqlstate,available_at)
    VALUES (work.tenant_id,work.run_id,attempt_number,
            CASE WHEN failure_code IS NULL THEN 'COMPLETED' WHEN retry_at IS NULL THEN 'FAILED' ELSE 'RETRY' END,
            failure_code,retry_at);
    RETURN true;
END
$$;
REVOKE ALL ON FUNCTION execute_reconciliation_run() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION execute_reconciliation_run() TO verity_runtime;
