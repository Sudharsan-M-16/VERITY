-- A receipt and a review of the same payment must have a single commit order.
-- Use a distinct namespace from tenant (923732) and payout (108731) locks.
CREATE FUNCTION lock_payment_receipts(tenant text, payment text) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, public AS $$
    SELECT pg_advisory_xact_lock(hashtextextended(tenant || ':' || payment, 108732));
$$;
CREATE FUNCTION serialize_payment_receipt() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    PERFORM public.lock_payment_receipts(NEW.tenant_id,NEW.payment_ref);
    RETURN NEW;
END
$$;
REVOKE EXECUTE ON FUNCTION lock_payment_receipts(text,text), serialize_payment_receipt() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lock_payment_receipts(text,text) TO verity_runtime;
CREATE TRIGGER serialize_payment_receipt BEFORE INSERT ON source_events
    FOR EACH ROW WHEN (NEW.payment_ref IS NOT NULL) EXECUTE FUNCTION serialize_payment_receipt();

-- Recompute only payments with posted movements in both families. Preserve
-- the old decisions and never enqueue a second financial posting.
INSERT INTO projection_refreshes (tenant_id,event_id)
SELECT DISTINCT ON (e.tenant_id,e.payment_ref) e.tenant_id,e.event_id
FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
WHERE f.event_type='REFUND' AND EXISTS (
    SELECT FROM source_events c JOIN economic_facts g USING (tenant_id,event_id)
    WHERE c.tenant_id=e.tenant_id AND c.payment_ref=e.payment_ref AND g.event_type='CHARGEBACK_DEBIT'
)
ORDER BY e.tenant_id,e.payment_ref,e.event_id
ON CONFLICT (tenant_id,event_id) DO UPDATE SET pending=true;
