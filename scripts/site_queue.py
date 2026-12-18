"""Explicit site-owner control of shared and per-tenant admission policy (schema 26+)."""
import json
import re
import sys

from site_runtime import require


def warn_if_unbounded(runtime):
    # Return only aggregate coverage. Tenant identities stay out of logs.
    coverage = runtime.sql("""
        SELECT EXISTS (SELECT FROM queue_admission_limits WHERE tenant_id IS NULL AND stop_at>0),
               count(*) FROM tenants t WHERE NOT EXISTS (
                   SELECT FROM queue_admission_limits q WHERE q.tenant_id=t.tenant_id AND q.stop_at>0);
    """)
    require(re.fullmatch(r'[tf]\|[0-9]+', coverage), 'Incomplete admission policy check')
    shared, count = coverage.split('|')
    tenants = '1 tenant' if count == '1' else f'{count} tenants'
    if shared == 'f':
        reason = f'unbounded for {tenants}' if int(count) else 'bounded per tenant only'
        warning = f'is {reason}, shared limit is off'
    elif int(count):
        warning = f'for {tenants} depends on the shared limit alone'
    else:
        return
    print(f'WARNING: Queue admission {warning}. Inspect queue and queue-limit before ingestion.',
          file=sys.stderr, flush=True)


def parse(action, value):
    """Only the write command takes thresholds. Zero/zero disables that one scope."""
    require(action in ('queue', 'queue-limit'), 'Unknown queue operation')
    if action == 'queue' and value is None:
        value = 'global'
    match = re.fullmatch(r'(?:global|tenant=([A-Za-z0-9][A-Za-z0-9._-]{0,127}))'
                         r'(?::([0-9]{1,7}):([0-9]{1,7}))?', value or '')
    require(match and bool(match[2]) == (action == 'queue-limit'),
            'Use queue [global|tenant=ID] or queue-limit global:STOP:RESUME or tenant=ID:STOP:RESUME')
    if not match[2]:
        return match[1], None
    high, low = int(match[2]), int(match[3])
    require(high == low == 0 or 0 <= low < high <= 1_000_000,
            'Require 0 <= RESUME < STOP <= 1000000, or 0:0 to disable this limit')
    return match[1], (high, low)


def report(runtime, action, value):
    tenant, limits = parse(action, value)
    # SQL literals are drawn only from the entire bounded ASCII identifier
    # matched above and parsed integers. No raw SQL or arbitrary paths.
    scope = 'NULL' if tenant is None else f"'{tenant}'"
    configure = '' if limits is None else f'SELECT configure_queue_limit({scope},{limits[0]},{limits[1]});'
    raw = runtime.sql(f"""
        BEGIN {'READ ONLY' if not limits else ''};
        SET LOCAL ROLE verity_owner;
        SET LOCAL lock_timeout = '2s';
        SET LOCAL statement_timeout = '15s';
        {configure}
        WITH scopes AS (
            SELECT NULL::text AS tenant_id
            UNION ALL SELECT tenant_id FROM tenants WHERE tenant_id={scope}
        ), backlog AS (
            SELECT w.tenant_id,w.status,w.reason,e.received_at
              FROM work_items w JOIN source_events e USING (tenant_id,event_id)
             WHERE w.status IN ('READY','RETRY','WAITING')
        ), depths AS (
            SELECT s.tenant_id,
                   count(*) FILTER (WHERE b.status IN ('READY','RETRY')) AS queued,
                   count(*) FILTER (WHERE b.status='RETRY') AS retries,
                   count(*) FILTER (WHERE b.status='RETRY' AND b.reason='LOCK_CONTENTION') AS contended,
                   count(*) FILTER (WHERE b.status='WAITING') AS waiting,
                   min(b.received_at) FILTER (WHERE b.status IN ('READY','RETRY')) AS oldest,
                   min(b.received_at) FILTER (WHERE b.status='WAITING') AS prerequisite
              FROM scopes s LEFT JOIN backlog b ON s.tenant_id IS NULL OR b.tenant_id=s.tenant_id
             GROUP BY s.tenant_id
        )
        SELECT json_build_object(
            'scope', CASE WHEN d.tenant_id IS NULL THEN 'global' ELSE 'selected tenant' END,
            'queued',d.queued, 'retry',d.retries, 'lockContention',d.contended, 'waiting',d.waiting,
            'oldestQueuedAt',d.oldest, 'oldestWaitingAt',d.prerequisite,
            'stopAt',coalesce(q.stop_at,0), 'resumeAt',coalesce(q.resume_at,0),
            'admission',CASE WHEN coalesce(q.stop_at,0)=0 THEN 'limit off'
                       WHEN d.queued>=q.stop_at OR (q.paused AND d.queued>q.resume_at) THEN 'defer'
                       ELSE 'below limit' END)
        FROM depths d LEFT JOIN queue_admission_limits q ON q.tenant_id IS NOT DISTINCT FROM d.tenant_id
        ORDER BY d.tenant_id NULLS FIRST;
        COMMIT;
    """)
    observations = [json.loads(line) for line in raw.splitlines() if line.strip()]
    require(len(observations) == (2 if tenant else 1), 'Unknown tenant or incomplete queue observation')
    if limits:
        require((observations[-1]['stopAt'], observations[-1]['resumeAt']) == limits, 'Queue policy differs')
    return observations
