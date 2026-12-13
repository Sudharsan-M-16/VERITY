-- Local HA drill only. Execute as the drill operator, never grant file access to the API.
\set ON_ERROR_STOP on
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
WITH replicas AS (
    SELECT count(*) FILTER (WHERE state='streaming' AND sync_state='sync') AS synchronous_peers,
           max(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn))
               FILTER (WHERE state='streaming' AND sync_state='sync') AS replay_gap_bytes
    FROM pg_stat_replication
), archive AS (
    SELECT count(*) AS archive_waiting,
           coalesce(extract(epoch FROM now() - min(modification)), 0) AS oldest_archive_wait_s
    FROM pg_ls_archive_statusdir() WHERE name LIKE '%.ready'
), backup AS (
    SELECT extract(epoch FROM now() -
           (pg_stat_file('/var/lib/postgresql/backup/backup_manifest', true)).modification) AS manifest_age_s
)
SELECT json_build_object(
    'synchronous_peers', synchronous_peers,
    'replay_gap_bytes', replay_gap_bytes,
    'sync_waiters', (SELECT count(*) FROM pg_stat_activity WHERE wait_event='SyncRep'),
    'archive_enabled', current_setting('archive_mode') <> 'off',
    'archived_count', archived_count,
    'archive_error', last_failed_time IS NOT NULL AND
        (last_archived_time IS NULL OR last_failed_time > last_archived_time),
    'archive_waiting', archive_waiting,
    'oldest_archive_wait_s', greatest(0, oldest_archive_wait_s),
    'manifest_age_s', manifest_age_s,
    'wal_bytes_on_disk', (SELECT sum(size) FROM pg_ls_waldir())
) FROM replicas CROSS JOIN archive CROSS JOIN backup CROSS JOIN pg_stat_archiver;
COMMIT;
