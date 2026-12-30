"""Four-hour synthetic experiment, or a separate one-minute calibration. See docs/qualification."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import time
from urllib.error import HTTPError
from uuid import UUID

from bench.generate import generate
from bench.multitenant import partition
from bench.observation_spool import open_spool
from bench.pilot_observation import Observer, check_sample
from bench.run import queue_retry_after
from scripts.demo import request, wait_for_api
from verify.compare_payments import compare_disk
from verify.disk_workload_oracle import digest_workload
from verify.workload_input import verified_rows

SEED = 4181
STEP = 200_000_000
NS = 1_000_000_000
JAR = Path("target/verity-0.1.0-SNAPSHOT.jar")
clock = time.perf_counter_ns


def save(path, data):
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, sort_keys=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def services(run, db, url, port):
    jdbc = os.environ["VERITY_JDBC_URL"]
    if not re.fullmatch(r"jdbc:postgresql://127\.0\.0\.1:\d+/verity", jdbc):
        raise ValueError("Expected loopback verity database")
    binding = subprocess.check_output(["wsl", "-d", db.distro, "--", "docker", "port",
                                       db.container, "5432/tcp"], text=True).strip()
    if jdbc != f"jdbc:postgresql://{binding}/verity" or db.sql("select to_regclass('public.tenants');"):
        raise ValueError("Use a fresh disposable database with a matching port")
    java = [str(Path(os.environ["JAVA_HOME"]) / "bin/java.exe"), "-XX:ActiveProcessorCount=2",
            "-Xmx384m", "-Xms64m", "-jar", str(JAR)]
    with (run / "migration.log").open("xb") as log:
        subprocess.run(java + ["--spring.profiles.active=migrate"], stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=120)
    limits = db.sql("""
        BEGIN;
        SELECT configure_queue_limit(NULL,256,128);
        SELECT configure_queue_limit(tenant_id,64,32) FROM tenants;
        COMMIT;
        SELECT coalesce(tenant_id,'GLOBAL'),stop_at,resume_at FROM queue_admission_limits
        ORDER BY tenant_id NULLS FIRST;
    """)
    if limits.splitlines() != ["GLOBAL,256,128", "demo-merchant-01,64,32", "demo-merchant-02,64,32"]:
        raise ValueError("Unexpected admission configuration")
    (run / "policy.txt").write_text(limits, encoding="ascii")
    os.environ["VERITY_SECOND_INGEST_PASSWORD"] = secrets.token_hex(16)
    processes = []
    with ExitStack() as stack:
        try:
            for name, flags in (("api", [f"--server.port={port}"]),
                                ("worker", ["--spring.profiles.active=worker", "--VERITY_WORKER_BATCH_SIZE=8"])):
                log = stack.enter_context((run / (name + ".log")).open("xb"))
                processes.append(subprocess.Popen(java + flags, stdout=log, stderr=subprocess.STDOUT))
            wait_for_api(url, 75)
            yield processes
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.terminate()
            for proc in processes:
                proc.wait(timeout=20)


def send(url, ordinal, row, due, trace):
    user = {"demo-merchant-01": "ingestor", "demo-merchant-02": "ingestor-two"}[row["tenantId"]]
    payload = json.dumps(row).encode()
    for retry in range(4):
        started = clock()
        if not retry and started - due > 5 * NS:
            raise RuntimeError("Excessive scheduling slip")
        status = None
        try:
            status, receipt = request(url, "events", user, payload, timeout=5)
            if status != 202 or receipt["disposition"] != "ACCEPTED":
                raise RuntimeError("Unexpected receipt")
            return str(UUID(receipt["eventId"])), clock()
        except HTTPError as error:
            with error:
                status = error.code
                if queue_retry_after(error) is None or retry == 3:
                    raise
        finally:
            trace.append([ordinal, row["tenantId"], retry, due, started, clock(), status])
        time.sleep(2 + (1 + (ordinal * 71 + retry * 37) % 500) / 1000)


def exercise(run, db, url, processes, manifest):
    """Keep scheduling independent of the HTTP response. Poll committed DONE on a separate session."""
    rows = verified_rows(run / "fixture/events.ndjson", manifest["event_sha256"])
    count = sum(manifest["source_counts"].values())
    pending, futures, progress = {}, {}, {}
    issued = accepted = completed = 0
    initial = db.sample(processes)
    check_sample(initial, initial, progress)
    with ExitStack() as stack:
        def file(name):
            return stack.enter_context((run / name).open("x", encoding="utf-8", buffering=1))

        samples, attempts, receipts, done = map(file, ("samples.ndjson", "attempts.ndjson", "acks.ndjson", "done.ndjson"))
        print(json.dumps(initial), file=samples)
        http = stack.enter_context(ThreadPoolExecutor(max_workers=4))
        monitor = stack.enter_context(ThreadPoolExecutor(max_workers=1))
        wall_start = time.time_ns()
        origin = clock()
        end = origin + count * STEP
        save(run / "window.json", dict(start_utc=utc(), start_ns=origin, planned_end_ns=end, step_ns=STEP))
        next_read, next_sample = origin, origin + 30 * NS
        sample = None
        while True:
            now = clock()
            if any(proc.poll() is not None for proc in processes):
                raise RuntimeError("Application process exited")
            if abs(time.time_ns() - wall_start - (now - origin)) > 2 * NS:
                raise RuntimeError("Clock discontinuity")
            if now > end + 180 * NS:
                raise TimeoutError("Drain deadline exceeded")
            for future in list(futures):
                if future.done():
                    ordinal, row, trace = futures.pop(future)
                    for attempt in trace:
                        print(json.dumps(attempt), file=attempts)
                    event, at = future.result()
                    if event in pending:
                        raise ValueError("Duplicate response ID")
                    pending[event] = row["tenantId"]
                    print(json.dumps([ordinal, event, at]), file=receipts)
                    accepted += 1
            if sample and sample.done():
                data = sample.result()
                print(json.dumps(data), file=samples)
                check_sample(data, initial, progress)
                if (now - origin) // NS % 300 < 20:
                    print(utc(), issued, accepted, completed, "offered, accepted, observed DONE", flush=True)
                sample = None
            if now >= next_sample and not sample:
                sample = monitor.submit(db.sample, processes)
                next_sample += 30 * NS
            if issued < count and now >= origin + issued * STEP:
                if len(futures) >= 24 or now - (origin + issued * STEP) > 5 * NS:
                    raise RuntimeError("Outstanding offers or scheduling slip exceeded budget")
                row, trace = next(rows), []
                future = http.submit(send, url, issued, row, origin + issued * STEP, trace)
                futures[future] = (issued, row, trace)
                issued += 1
            if pending and now >= next_read:
                for event in db.observe(pending):
                    pending.pop(event)
                    print(json.dumps([event, clock()]), file=done)
                    completed += 1
                next_read = now + STEP // 2
            if issued == completed == count and now >= end:
                break
            time.sleep(0.01)
        if next(rows, None) is not None or accepted != count:
            raise ValueError("Intake count disagreement")
        stop = clock()
        save(run / "drain.json", dict(end_utc=utc(), end_ns=stop, completed=completed))
        last = sample.result() if sample else db.sample(processes)
        print(json.dumps(last), file=samples)
        check_sample(last, initial, progress)
        if sum(t["done"] for t in last["tenants"].values()) != count:
            last = db.sample(processes)
            print(json.dumps(last), file=samples)
            check_sample(last, initial, progress)
        if sum(t["done"] for t in last["tenants"].values()) != count or last["failures"] or last["deadlocks"]:
            raise ValueError("Unexpected final work or database failures")


def verify(run, db, manifest, groups, expected):
    """Join every actual UUID to its source. Compare with the existing per-tenant state verifiers."""
    def lines(name):
        with (run / name).open(encoding="utf-8") as stream:
            yield from map(json.loads, stream)

    identities = {i: event for i, event, _ in lines("acks.ndjson")}
    transactions = list(lines("attempts.ndjson"))
    offers = {i: start for i, _, retry, _, start, _, _ in transactions if retry == 0}
    responses = {i: end for i, _, _, _, _, end, status in transactions if status == 202}
    finished = dict(lines("done.ndjson"))
    count = sum(manifest["source_counts"].values())
    if not (len(identities) == len(offers) == len(responses) == len(finished) == count
            and set(identities.values()) == set(finished)):
        raise ValueError("Incomplete delivery trace")
    report = dict(accepted=count, attempts=len(transactions), retries=len(transactions)-count,
                  tenant={}, ended_utc=utc())
    for tenant, group in groups.items():
        folder = run / tenant
        with open_spool(folder) as spool:
            for i, row in enumerate(verified_rows(run / "fixture/events.ndjson", manifest["event_sha256"])):
                if row["tenantId"] == tenant:
                    spool.acknowledge([(identities[i], row["source"], row["sourceEventId"])],
                                      responses[i] - offers[i])
            for line in db.sql(Path("verify/workload-state.sql").read_text(), tenant, 180).splitlines():
                spool.observe(json.loads(line))
            with (folder / "canonical.json").open("xb") as stream:
                state = spool.export(stream)
            if any(expected[tenant][key] != value for key, value in state.items()):
                raise ValueError("Observed financial state disagrees with source and labels")
            payments = db.sql(Path("verify/workload-payments.sql").read_text(), tenant, 90)
            state["payments"] = compare_disk(verified_rows(folder / "input/events.ndjson", group["event_sha256"]),
                                             map(json.loads, payments.splitlines()), folder)
            if state["payments"] != group["logical_payments"]:
                raise ValueError("Missing payment projections")
            state["receipts"] = spool.receipts
            report["tenant"][tenant] = state
    sql = db.sql(Path("verify/invariants.sql").read_text(), timeout=180)
    (run / "invariants.txt").write_text(sql, encoding="utf-8")
    checks = dict(line.split(",") for line in sql.splitlines())
    if len(checks) != 8 or set(checks.values()) != {"0"}:
        raise ValueError("Database invariants failed")
    report["sql"] = checks
    work = json.loads(db.sql(Path("verify/pilot-state.sql").read_text()))
    if work["events"] != count or work["negative_samples"] or work["ready_or_retry"]:
        raise ValueError("Unexpected worker timestamp coverage")
    report["work"] = work
    report["payouts"] = json.loads(db.sql(Path("verify/workload-metrics.sql").read_text()))
    if report["payouts"]["payout_samples"] != manifest["payout_count"]:
        raise ValueError("Incomplete payout timing coverage")
    report.update(timing(run, transactions, responses, finished, identities))
    save(run / "result.json", report)
    if abs(report["first_per_s"] - 5) > 0.05:
        raise ValueError("Observed rate outside budget")
    print(json.dumps(report), flush=True)


def quantiles(times):
    values = sorted(times)
    return [round(values[(len(values) * p - 1) // 100] / 1e6, 3) for p in (50, 95, 99, 100)]


def timing(run, transactions, responses, finished, identities):
    window = json.loads((run / "window.json").read_bytes())
    start = window["start_ns"]
    end = json.loads((run / "drain.json").read_bytes())["end_ns"]
    first = sorted((i, tenant, due, sent) for i, tenant, retry, due, sent, _, _ in transactions if retry == 0)
    if len(first) != len(identities) or end < window["planned_end_ns"]:
        raise ValueError("Incomplete experiment")
    by_scope = {}
    for scope in ["all", *sorted({row[1] for row in first})]:
        group = [(i, due, sent) for i, tenant, due, sent in first if scope in ("all", tenant)]
        origin = min(sent for _, _, sent in group)
        last = max(sent for _, _, sent in group)
        by_scope[scope] = dict(
            count=len(group), first_span_rate=(len(group) - 1) * NS / (last - origin),
            first_offset_s=(origin - start)/NS, last_offset_s=(last - start)/NS,
            offer_slip_ms=quantiles(sent - due for _, due, sent in group),
            ack_ms=quantiles(responses[i] - sent for i, _, sent in group),
            observed_done_ms=quantiles(finished[identities[i]] - sent for i, _, sent in group))
    return dict(first_per_s=by_scope["all"]["first_span_rate"],
                accepted_per_s=len(first)*NS/(max(responses.values()) - start),
                observed_done_per_s=len(first)*NS/(max(finished.values()) - start),
                elapsed_s=(end - start)/NS, observed_drain_s=(max(finished.values()) - max(responses.values()))/NS,
                scopes=by_scope)


def main(args):
    os.environ["no_proxy"] = "127.0.0.1"
    db = Observer(args.project + "-db-1", args.distro, SEED)
    run = Path(".local") / args.project / "pilot"
    run.mkdir()
    url = f"http://127.0.0.1:{args.port}"
    count = {"calibration": 80, "sustained": 19200}[args.mode]
    save(run / "experiment.json", dict(mode=args.mode, python=platform.python_version(),
         java=subprocess.check_output(["java", "-version"], stderr=subprocess.STDOUT, text=True).strip(),
         revision=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
         jar=sha(JAR), image=(run.parent / "database-image.txt").read_text().strip(), seed=SEED))
    generate(run / "fixture", count, SEED, 4, "dominant")
    manifest, groups = partition(run / "fixture", run)
    expected = {t: digest_workload(run / t / "input", run / t, t) for t in groups}
    save(run / "expected.json", expected)
    with services(run, db, url, args.port) as processes:
        with db:
            exercise(run, db, url, processes, manifest)
        verify(run, db, manifest, groups, expected)
        # Preserve plans on a populated database. Only examine read-only predicates.
        for name, query in (
            ("payment", "SELECT event_id FROM source_events WHERE tenant_id='demo-merchant-01' "
                        "AND payment_ref='bench-4181-0-p0'"),
            ("parent", "SELECT event_id FROM economic_facts WHERE tenant_id='demo-merchant-01' "
                       "AND source='PROCESSOR' AND event_type='CAPTURE' AND source_record_id='bench-4181-0-p0-cap'"),
            ("gate", "SELECT count(*) FROM work_items WHERE status IN ('READY','RETRY') "
                     "AND tenant_id='demo-merchant-01'"),
        ):
            plan = db.sql(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query};")
            save(run / f"plan-{name}.json", json.loads(plan))
        if any(proc.poll() is not None for proc in processes):
            raise RuntimeError("Application exited during verification")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["calibration", "sustained"])
    parser.add_argument("project")
    parser.add_argument("distro")
    parser.add_argument("port", type=int)
    main(parser.parse_args())
