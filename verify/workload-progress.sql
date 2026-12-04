\set ON_ERROR_STOP on
\if :{?tenant}
\else
\set tenant demo-merchant-01
\endif
SELECT status,count(*) FROM source_events e JOIN work_items w USING (tenant_id,event_id)
WHERE e.tenant_id=:'tenant' AND starts_with(e.source_event_id,:'prefix')
GROUP BY status;
