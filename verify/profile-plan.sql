\set ON_ERROR_STOP on
BEGIN;
UPDATE work_items SET status='READY',completed_at=NULL
WHERE work_id IN (SELECT work_id FROM work_items WHERE status='DONE' ORDER BY work_id DESC LIMIT 100);
EXPLAIN (ANALYZE,BUFFERS)
SELECT w.attempt_count,w.retry_cycle,e.* FROM work_items w JOIN source_events e USING (tenant_id,event_id)
WHERE w.status IN ('READY','RETRY','WAITING')
  AND (w.status='READY' OR (w.status='RETRY' AND w.available_at<=clock_timestamp()) OR
      (w.status='WAITING' AND EXISTS (
          SELECT 1 FROM economic_facts f WHERE f.tenant_id=e.tenant_id AND f.source=e.source
          AND f.event_type=w.reason AND f.source_record_id=e.related_record_ref)))
ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED;
EXPLAIN (ANALYZE,BUFFERS)
SELECT e.event_id,e.source,e.event_type,e.source_record_id,e.order_ref,e.related_record_ref,e.amount_minor,
       e.occurred_at,w.status,w.reason
FROM source_events e JOIN work_items w USING (tenant_id,event_id)
WHERE e.tenant_id='demo-merchant-01' AND e.payout_ref='bench-52-1000'
ORDER BY e.source,e.event_type,e.source_record_id,e.source_event_id;
ROLLBACK;
