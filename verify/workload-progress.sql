\set ON_ERROR_STOP on
SELECT status,count(*) FROM source_events e JOIN work_items w USING (tenant_id,event_id)
WHERE e.tenant_id='demo-merchant-01' AND starts_with(e.source_event_id,:'prefix')
GROUP BY status;
