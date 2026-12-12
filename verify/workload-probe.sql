\set ON_ERROR_STOP on
-- This hint may defer the full count. It cannot report successful completion.
SELECT EXISTS (
    SELECT 1 FROM work_items w JOIN source_events e USING (tenant_id,event_id)
    WHERE w.status='QUARANTINED' AND w.tenant_id=:'tenant'
      AND starts_with(e.source_event_id,:'prefix')
) AS quarantined, EXISTS (
    SELECT 1 FROM work_items w JOIN source_events e USING (tenant_id,event_id)
    WHERE w.status IN ('READY','RETRY','WAITING') AND w.tenant_id=:'tenant'
      AND starts_with(e.source_event_id,:'prefix')
) AS unfinished
\gset
\if :quarantined
\echo QUARANTINED,1
\elif :unfinished
\echo PENDING,1
\else
