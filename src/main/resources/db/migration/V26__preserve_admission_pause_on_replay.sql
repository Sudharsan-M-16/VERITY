-- Repeating a successful owner command after a lost acknowledgement is a
-- no-op. Only a different policy should re-evaluate the high mark. Retain
-- the existing function's owner and grants and keep V25 fixtures upgradeable.
CREATE OR REPLACE FUNCTION configure_queue_limit(merchant text, high_mark integer, low_mark integer) RETURNS void
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    depth bigint;
BEGIN
    LOCK TABLE public.work_items IN SHARE ROW EXCLUSIVE MODE;
    IF EXISTS (SELECT FROM public.queue_admission_limits
               WHERE tenant_id IS NOT DISTINCT FROM merchant
                 AND stop_at=high_mark AND resume_at=low_mark) THEN
        RETURN;
    END IF;
    SELECT count(*) INTO depth FROM public.work_items w WHERE w.status IN ('READY','RETRY')
        AND (merchant IS NULL OR w.tenant_id=merchant);
    INSERT INTO public.queue_admission_limits (tenant_id,stop_at,resume_at,paused)
        VALUES (merchant, high_mark, low_mark, high_mark>0 AND depth>=high_mark)
        ON CONFLICT (tenant_id) DO UPDATE SET stop_at=excluded.stop_at, resume_at=excluded.resume_at,
            paused=excluded.paused;
END
$$;
REVOKE EXECUTE ON FUNCTION configure_queue_limit(text,integer,integer) FROM PUBLIC;
