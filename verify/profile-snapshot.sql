SELECT jsonb_build_object(
    'at',clock_timestamp(),
    'queue',(SELECT jsonb_object_agg(status,n) FROM (SELECT status,count(*) AS n FROM work_items GROUP BY status) q),
    'activity',(SELECT jsonb_agg(jsonb_build_object('state',state,'wait_type',wait_event_type,'wait',wait_event,
        'transaction_age_ms',round(extract(epoch FROM (clock_timestamp()-xact_start))*1000),
        'blockers',pg_blocking_pids(pid),'query',left(query,170)))
        FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()),
    'database_io',(SELECT to_jsonb(d) FROM pg_stat_database d WHERE datname=current_database())
);
