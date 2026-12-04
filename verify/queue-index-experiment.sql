\set ON_ERROR_STOP on
BEGIN;
-- Apply only to the disposable benchmark database. All candidate states and DDL roll back.
UPDATE work_items SET status='READY',completed_at=NULL
WHERE work_id IN (SELECT work_id FROM work_items WHERE status='DONE' ORDER BY work_id DESC LIMIT 100);
ANALYZE work_items;
PREPARE eligible_work AS
SELECT w.work_id FROM work_items w JOIN source_events e USING (tenant_id,event_id)
WHERE w.status IN ('READY','RETRY','WAITING')
  AND (w.status='READY' OR (w.status='RETRY' AND w.available_at<=clock_timestamp()) OR
      (w.status='WAITING' AND EXISTS (
          SELECT 1 FROM economic_facts f WHERE f.tenant_id=e.tenant_id AND f.source=e.source
          AND f.event_type=w.reason AND f.source_record_id=e.related_record_ref)))
ORDER BY w.work_id LIMIT 1 FOR UPDATE OF w SKIP LOCKED;
\echo Baseline, existing indexes
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
CREATE INDEX experiment_unfinished_work ON work_items(work_id) WHERE status IN ('READY','RETRY','WAITING');
\echo Candidate, partial unfinished-work index
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
EXPLAIN (ANALYZE,BUFFERS) EXECUTE eligible_work;
ROLLBACK;
