-- Raw source and Compose migrations have owner visibility. The runtime
-- role must not need access to policy rows to warn about missing limits.
DO $$
BEGIN
    IF to_regclass('public.queue_admission_limits') IS NOT NULL THEN
        IF NOT EXISTS (SELECT FROM public.queue_admission_limits WHERE tenant_id IS NULL AND stop_at > 0)
           AND EXISTS (SELECT FROM public.tenants t WHERE NOT EXISTS (
               SELECT FROM public.queue_admission_limits q WHERE q.tenant_id=t.tenant_id AND q.stop_at > 0))
        THEN
            RAISE WARNING 'Queue admission is unbounded for at least one tenant. Review shared and tenant limits before ingestion.';
        END IF;
    END IF;
END
$$;
