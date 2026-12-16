"""Five signed events, no policy changes. Run only on a quiet V2 synthetic rehearsal."""
from contextlib import contextmanager
import os
from pathlib import Path
import select
import subprocess
import time

from site_check import query
from site_finance import TENANT, QueuePressure, connection, fixture, require, run, submit
from site_queue import report


def check_scope(runtime):
    expected = Path.home() / ".local/share/verity-v2-f474653"
    require(os.environ.get("VERITY_TRUST_STORE") == str(expected),
            "Use the isolated V2 rehearsal store for this drill")
    shared, tenant = report(runtime, "queue", "tenant=" + TENANT)
    require(shared["queued"] == shared["waiting"] == 0 and
            (shared["stopAt"] == 0 or shared["stopAt"] >= 5) and
            (tenant["stopAt"], tenant["resumeAt"]) == (4, 1),
            "Requires a quiet site, global limit off or >=5 and demo-merchant-01 limit 4:1")


@contextmanager
def held_review(runtime):
    """Simulate a concurrent tenant review, bounded even if the client is interrupted."""
    # The tenant lock is the same one used by the reviewer and worker. The
    # connection cannot write rows and holds no row or schema locks.
    with subprocess.Popen(["docker", "exec", "-i", runtime.project + "-db-1",
                           "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "verity_bootstrap", "verity"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True) as review:
        try:
            review.stdin.write(f"""BEGIN READ ONLY;
                SET LOCAL idle_in_transaction_session_timeout = '60s';
                SELECT pg_try_advisory_xact_lock(hashtextextended('{TENANT}',923732));
            """)
            review.stdin.flush()
            require(select.select([review.stdout], [], [], 5)[0] and review.stdout.readline().strip() == "t",
                    "Review busy or database not ready")
            yield
        finally:
            # EOF also aborts the read-only transaction.
            result, _ = review.communicate("ROLLBACK;\nSELECT 1;\n", timeout=10)
            require(review.returncode == 0 and result.strip() == "1", "Review expired during the drill")


def telemetry(runtime, active):
    start = time.monotonic()
    expected = {"api:8080", "peer:8080"}
    while time.monotonic() - start < 41:
        test = " > 0" if active else " == 0"
        expression = (f'(verity_queue_lock_deferred{{job="verity"}}{test}) and on(instance) '
                      f'(verity_queue_oldest_pending_seconds{{job="verity"}}{test}) and on(instance) '
                      '(verity_queue_snapshot_up{job="verity"} == 1)')
        series = query(runtime.root, runtime.port, expression)
        if {s["metric"]["instance"] for s in series} == expected:
            return round(time.monotonic() - start, 2)
        time.sleep(2)
    raise RuntimeError("Both peers must show the queue transition. Check metrics and the worker.")


def exercise(runtime):
    check_scope(runtime)
    port = runtime.port
    read, context, producers = connection(runtime.root, port)
    rows = fixture("pressure")
    require(len(rows) == 5, "Expected the five-event fixture")
    require(read(f"""SELECT count(*) FROM source_events WHERE tenant_id='{TENANT}'
        AND (payment_ref='site-pressure-pay' OR payout_ref='site-pressure-batch')""") == ["0"],
            "This single-use sample already exists. Replay site_finance with --batch pressure instead.")
    seen = []
    with held_review(runtime):
        for i, row in enumerate(rows[:4]):
            status, receipt = submit(port + i % 2, context, producers[row["source"]], row)
            require(status == 202, "Expected fresh signed work")
            seen.append(receipt)
        for peer in (port, port + 1):
            try:
                submit(peer, context, producers[rows[4]["source"]], rows[4])
            except QueuePressure:
                time.sleep(2)
            else:
                raise RuntimeError("Fifth receipt admitted above the tenant limit")
        require(submit(port + 1, context, producers[rows[0]["source"]], rows[0]) == (200, seen[0]),
                "The paused tenant cannot replay a committed receipt")
        raised = telemetry(runtime, True)
        current = report(runtime, "queue", "tenant=" + TENANT)[1]
        require(current["queued"] == 4 and current["lockContention"] > 0
                and current["admission"] == "defer", "Queue did not hold four receipts")
    cleared = telemetry(runtime, False)
    counts = run(runtime.root, port, "pressure")
    selected = ",".join(f"'{receipt}'" for receipt in seen)
    require(counts["new"] == 1 and read(f"""SELECT count(*),sum(attempt_count) FROM work_items
        WHERE tenant_id='{TENANT}' AND event_id IN ({selected}) AND status='DONE'""") == ["4|0"],
            "A receipt changed, disappeared or consumed the failure budget")
    return dict(peakQueued=current["queued"], peersRejecting=2, retryAfterSeconds=2,
                contended=current["lockContention"], observedAfterSeconds=raised,
                clearedAfterSeconds=cleared, **counts)
