\set ON_ERROR_STOP on
WITH completed AS (
    SELECT w.completed_at FROM work_items w JOIN source_events e USING(tenant_id,event_id)
    WHERE e.tenant_id='demo-merchant-01' AND starts_with(e.source_event_id,:'prefix') AND w.status='DONE'
)
SELECT jsonb_build_object(
    'completed_events',count(*),
    'first_completed',min(completed_at), 'last_completed',max(completed_at),
    'completion_span_seconds',extract(epoch FROM max(completed_at)-min(completed_at)),
    'events_per_second',count(*)/nullif(extract(epoch FROM max(completed_at)-min(completed_at)),0)
) FROM completed;
