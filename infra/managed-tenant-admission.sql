-- Managed sites only. Dormant on raw/benchmark databases. Existing rows
-- (including missing, disabled and paused policies) are never backfilled.
BEGIN;
SET LOCAL ROLE verity_owner;
SET LOCAL lock_timeout = '2s';
CREATE OR REPLACE FUNCTION public.verity_site_new_tenant_limit() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    INSERT INTO public.queue_admission_limits (tenant_id, stop_at, resume_at, paused)
        VALUES (NEW.tenant_id, 64, 32, false)
        ON CONFLICT (tenant_id) DO NOTHING;
    RETURN NEW;
END
$$;
REVOKE EXECUTE ON FUNCTION public.verity_site_new_tenant_limit() FROM PUBLIC;
CREATE OR REPLACE TRIGGER verity_site_new_tenant_limit AFTER INSERT ON public.tenants
    FOR EACH ROW EXECUTE FUNCTION public.verity_site_new_tenant_limit();
COMMIT;
