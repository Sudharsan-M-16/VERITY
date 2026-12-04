\set ON_ERROR_STOP on
SELECT jsonb_build_object(
    'at',clock_timestamp(), 'fsync',current_setting('fsync'),
    'synchronous_commit',current_setting('synchronous_commit'),
    'wal',(SELECT to_jsonb(w) FROM pg_stat_wal w),
    'io',(SELECT jsonb_agg(to_jsonb(i)) FROM pg_stat_io i WHERE i.backend_type='client backend'),
    'database',(SELECT to_jsonb(d) FROM pg_stat_database d WHERE datname=current_database()));
