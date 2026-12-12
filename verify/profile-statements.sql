\pset format csv
SELECT calls, round(total_exec_time::numeric,3) AS total_ms, round(mean_exec_time::numeric,4) AS mean_ms,
       rows, shared_blks_hit, shared_blks_read, shared_blks_written, wal_bytes,
       temp_blks_read, temp_blks_written,
       regexp_replace(query, '[[:space:]]+', ' ', 'g') AS statement
FROM pg_stat_statements
WHERE dbid=(SELECT oid FROM pg_database WHERE datname=current_database())
ORDER BY total_exec_time DESC;
