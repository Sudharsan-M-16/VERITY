-- Empty by default. The database is the single source of policy and hysteresis
-- for every admission path, including simultaneous API instances.
CREATE TABLE queue_admission_limits (
    tenant_id text REFERENCES tenants,
    stop_at integer NOT NULL CHECK (stop_at BETWEEN 0 AND 1000000),
    resume_at integer NOT NULL CHECK (resume_at >= 0),
    paused boolean NOT NULL,
    CHECK ((stop_at = 0 AND resume_at = 0 AND NOT paused) OR resume_at < stop_at),
    UNIQUE NULLS NOT DISTINCT (tenant_id)
);
CREATE INDEX work_admission_depth ON work_items (tenant_id) WHERE status IN ('READY','RETRY');

-- Owner-only configuration. NULL selects the shared limit. Reconfiguration
-- briefly fences enqueues and worker changes so a live queue is measured once.
CREATE FUNCTION configure_queue_limit(merchant text, high_mark integer, low_mark integer) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    depth bigint;
BEGIN
    LOCK TABLE public.work_items IN SHARE ROW EXCLUSIVE MODE;
    SELECT count(*) INTO depth FROM public.work_items w WHERE w.status IN ('READY','RETRY')
        AND (merchant IS NULL OR w.tenant_id=merchant);
    INSERT INTO public.queue_admission_limits (tenant_id,stop_at,resume_at,paused)
        VALUES (merchant, high_mark, low_mark, high_mark>0 AND depth>=high_mark)
        ON CONFLICT (tenant_id) DO UPDATE SET stop_at=excluded.stop_at, resume_at=excluded.resume_at,
            paused=excluded.paused;
END
$$;
REVOKE EXECUTE ON FUNCTION configure_queue_limit(text,integer,integer) FROM PUBLIC;

-- A VOLATILE AFTER trigger sees the new work item. Lock the shared gate
-- before the merchant gate, then count under a fresh READ COMMITTED snapshot.
-- Never silently cancel a work insert. An exception rolls back its receipt,
-- audit and any signed nonce even for an older application.
CREATE FUNCTION enforce_queue_limit() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE
    gate public.queue_admission_limits%ROWTYPE;
    depth integer;
    bound integer;
BEGIN
    FOR gate IN SELECT * FROM public.queue_admission_limits
                WHERE stop_at>0 AND (tenant_id IS NULL OR tenant_id=NEW.tenant_id)
                ORDER BY tenant_id NULLS FIRST FOR UPDATE
    LOOP
        IF current_setting('transaction_isolation') <> 'read committed' THEN
            RAISE EXCEPTION 'queue admission requires read committed isolation';
        END IF;
        bound := CASE WHEN gate.paused THEN gate.resume_at+1 ELSE gate.stop_at END;
        IF gate.tenant_id IS NULL THEN
            SELECT count(*) INTO depth FROM (SELECT FROM public.work_items
                WHERE status IN ('READY','RETRY') LIMIT bound+1) q;
        ELSE
            SELECT count(*) INTO depth FROM (SELECT FROM public.work_items
                WHERE status IN ('READY','RETRY') AND tenant_id=gate.tenant_id LIMIT bound+1) q;
        END IF;
        IF depth>bound THEN
            RAISE EXCEPTION 'admission paused' USING ERRCODE='PV429';
        END IF;
        IF gate.paused IS DISTINCT FROM (depth>=gate.stop_at) THEN
            UPDATE public.queue_admission_limits SET paused=(depth>=gate.stop_at)
            WHERE tenant_id IS NOT DISTINCT FROM gate.tenant_id;
        END IF;
    END LOOP;
    RETURN NEW;
END
$$;
REVOKE EXECUTE ON FUNCTION enforce_queue_limit() FROM PUBLIC;
CREATE TRIGGER enforce_queue_limit AFTER INSERT ON work_items
    FOR EACH ROW WHEN (NEW.status IN ('READY','RETRY')) EXECUTE FUNCTION enforce_queue_limit();
