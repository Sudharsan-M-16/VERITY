SELECT jsonb_build_object(
    'at',clock_timestamp(),
    'queue',(SELECT jsonb_object_agg(status,n) FROM (SELECT status,count(*) AS n FROM work_items GROUP BY status) q),
    'oldest_pending_seconds',(SELECT coalesce(extract(epoch FROM clock_timestamp()-min(e.received_at)),0)
        FROM work_items w JOIN source_events e USING (tenant_id,event_id) WHERE w.status IN ('READY','RETRY')),
    'tenant_queue',(SELECT jsonb_object_agg(tenant_id,n) FROM (
        SELECT tenant_id,count(*) AS n FROM work_items WHERE status IN ('READY','RETRY') GROUP BY tenant_id) q),
    'activity',(SELECT jsonb_agg(jsonb_build_object('state',state,'wait_type',wait_event_type,'wait',wait_event,
        'transaction_age_ms',round(extract(epoch FROM (clock_timestamp()-xact_start))*1000),
        'blockers',pg_blocking_pids(pid),'query',left(query,170)))
        FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()),
    'database_io',(SELECT to_jsonb(d) FROM pg_stat_database d WHERE datname=current_database())
);
