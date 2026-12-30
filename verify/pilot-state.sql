\set ON_ERROR_STOP on
-- Independent database clock duration for the final committed rows. The work
-- timestamp is written before commit. The client also observes committed DONE.
BEGIN READ ONLY;
SELECT json_build_object(
    'events', count(*),
    'ready_or_retry', count(*) FILTER (WHERE status IN ('READY','RETRY')),
    'negative_samples', count(*) FILTER (WHERE completed_at < received_at),
    'receipt_to_done_ms', percentile_cont(ARRAY[0.5,0.95,0.99,1.0]) WITHIN GROUP
        (ORDER BY extract(epoch FROM (completed_at-received_at))*1000),
    'first_receipt', min(received_at), 'last_done', max(completed_at))
FROM work_items JOIN source_events USING (tenant_id,event_id);
COMMIT;
