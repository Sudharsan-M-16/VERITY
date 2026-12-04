\set ON_ERROR_STOP on
\pset pager off
BEGIN;
SET LOCAL statement_timeout='6s';

\echo Original staged claim
EXPLAIN (ANALYZE, BUFFERS, WAL)
WITH claimed AS MATERIALIZED (
    SELECT w.tenant_id,w.event_id,w.attempt_count,w.retry_cycle
    FROM work_items w
    WHERE w.status IN ('READY','RETRY','WAITING')
      AND CASE w.status
        WHEN 'READY' THEN true
        WHEN 'RETRY' THEN w.available_at <= clock_timestamp()
        WHEN 'WAITING' THEN EXISTS (
            SELECT 1 FROM source_events e JOIN economic_facts f
              ON f.tenant_id=e.tenant_id AND f.source=e.source
             AND f.event_type=w.reason AND f.source_record_id=e.related_record_ref
            WHERE e.tenant_id=w.tenant_id AND e.event_id=w.event_id)
        ELSE false
      END
      AND w.tenant_id='demo-merchant-01'
    ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED
)
SELECT e.event_id,e.tenant_id,e.source,e.event_type,e.source_record_id,e.payment_ref,e.order_ref,
       e.payout_ref,e.related_record_ref,e.currency,e.amount_minor,e.occurred_at,c.attempt_count,c.retry_cycle
FROM claimed c JOIN source_events e USING (tenant_id,event_id);

\echo Keyed staged claim
EXPLAIN (ANALYZE, BUFFERS, WAL)
WITH claimed AS MATERIALIZED (
    SELECT w.tenant_id,w.event_id,w.attempt_count,w.retry_cycle
    FROM work_items w
    WHERE w.status IN ('READY','RETRY','WAITING')
      AND CASE w.status
        WHEN 'READY' THEN true
        WHEN 'RETRY' THEN w.available_at <= clock_timestamp()
        WHEN 'WAITING' THEN EXISTS (
            SELECT 1 FROM economic_facts f
            WHERE f.tenant_id=w.tenant_id AND f.event_type=w.reason
              AND (f.source,f.source_record_id) = (
                  SELECT e.source,e.related_record_ref FROM source_events e
                  WHERE e.tenant_id=w.tenant_id AND e.event_id=w.event_id))
        ELSE false
      END
      AND w.tenant_id='demo-merchant-01'
    ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED
)
SELECT e.event_id,e.tenant_id,e.source,e.event_type,e.source_record_id,e.payment_ref,e.order_ref,
       e.payout_ref,e.related_record_ref,e.currency,e.amount_minor,e.occurred_at,c.attempt_count,c.retry_cycle
FROM claimed c JOIN source_events e USING (tenant_id,event_id);

\echo Current refund-cap aggregate
EXPLAIN (ANALYZE, BUFFERS, WAL)
SELECT coalesce(sum(abs(e.amount_minor::numeric)),0)
FROM economic_facts f JOIN source_events e USING (tenant_id,event_id)
WHERE f.tenant_id='demo-merchant-01' AND f.source='PROCESSOR' AND f.event_type='REFUND'
  AND e.related_record_ref='bench-52-0-p0-cap';

\echo Source-first refund-cap candidate
EXPLAIN (ANALYZE, BUFFERS, WAL)
WITH related AS MATERIALIZED (
    SELECT tenant_id,event_id,amount_minor
    FROM source_events
    WHERE tenant_id='demo-merchant-01' AND source='PROCESSOR' AND event_type='REFUND'
      AND related_record_ref='bench-52-0-p0-cap'
)
SELECT coalesce(sum(abs(e.amount_minor::numeric)),0)
FROM related e JOIN economic_facts f USING (tenant_id,event_id)
WHERE f.source='PROCESSOR' AND f.event_type='REFUND';
ROLLBACK;
