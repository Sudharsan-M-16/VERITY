"""Compare two independently scoped tenant histories against one disposable deployment."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import database_state
from bench.run import run, check_replay
from scripts.demo import request
from verify.compare_payments import compare_disk
from verify.workload_input import verified_rows


class TenantPacer:
    """A fixed share of the offered event budget. Never catch up in bursts."""

    # On Windows before Python 3.13 the monotonic clock can tick much
    # more slowly than one offer interval. Use the elapsed-time counter.
    def __init__(self, barrier, share, clock=time.perf_counter, sleep=time.sleep):
        self.barrier = barrier
        self.share = share
        self.clock = clock
        self.sleep = sleep
        self.lock = threading.Lock()
        self.next_offer = 0

    def ready(self):
        self.barrier.wait(timeout=60)

    def offer(self, count):
        # Serialize permission only. The HTTP requests themselves may overlap.
        with self.lock:
            remaining = self.next_offer - self.clock()
            while remaining > 0:
                self.sleep(remaining)
                remaining = self.next_offer - self.clock()
            self.next_offer = self.clock() + count / self.share


def sustained_input(manifest):
    """Keep the larger pilot restricted to the reviewed generator profile."""
    return (manifest.get("logical_payments") == 10000
            and manifest.get("generator_version") == 2
            and manifest.get("batch_size") == 5
            and manifest.get("payout_count") == 2000
            and manifest.get("tenant_topology") == "dominant"
            and manifest.get("tenant_event_counts") == {"demo-merchant-01": 32900, "demo-merchant-02": 3600}
            and manifest.get("source_counts") == {"BANK": 2000, "MERCHANT": 10000, "PROCESSOR": 24500})


def pacing(manifest, rate):
    if rate is None:
        return {}
    counts = manifest["tenant_event_counts"]
    pilot = sustained_input(manifest)
    if (type(rate) is not int or not 25 <= rate <= (300 if pilot else 2000)
            or (not pilot and manifest["logical_payments"] != 1000)
            or len(counts) != 2 or not all(type(n) is int and n > 0 for n in counts.values())
            or sum(counts.values()) > (36500 if pilot else 10000)):
        raise ValueError("Expected two tenants at 1k (25..2000/s) or dominant 10k (25..300/s)")
    barrier = threading.Barrier(2)
    return {tenant: TenantPacer(barrier, rate * count / sum(counts.values()))
            for tenant, count in counts.items()}


def partition(folder, output):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    tenants = {"demo-merchant-01", "demo-merchant-02"}
    if manifest.get("tenant_topology") not in {"balanced", "dominant"} or set(manifest["tenant_event_counts"]) != tenants:
        raise ValueError("Expected a balanced or dominant two-tenant input")
    groups = {tenant: {**manifest, "source_counts": {}, "payout_count": 0, "tenant": tenant}
              for tenant in sorted(tenants)}
    for tenant in groups:
        (output / tenant / "input").mkdir(parents=True, exist_ok=True)
    for name, digest in [("events", "event_sha256"), ("labels", "label_sha256")]:
        checksums = {tenant: hashlib.sha256() for tenant in groups}
        with ExitStack() as stack:
            streams = {tenant: stack.enter_context((output / tenant / "input" / (name + ".ndjson")).open("wb"))
                       for tenant in groups}
            for row in verified_rows(folder / (name + ".ndjson"), manifest[digest]):
                tenant = row["tenantId"]
                metadata = groups[tenant]
                if name == "labels":
                    metadata["payout_count"] += 1
                else:
                    counts = metadata["source_counts"]
                    counts[row["source"]] = counts.get(row["source"], 0) + 1
                line = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                checksums[tenant].update(line)
                streams[tenant].write(line)
        for tenant, checksum in checksums.items():
            groups[tenant][digest] = checksum.hexdigest()
    if sum(group["payout_count"] for group in groups.values()) != manifest["payout_count"]:
        raise ValueError("Incorrect payout label count")
    for tenant, metadata in groups.items():
        if sum(metadata["source_counts"].values()) != manifest["tenant_event_counts"][tenant]:
            raise ValueError("Incorrect event count for " + tenant)
        metadata["logical_payments"] = metadata["source_counts"]["MERCHANT"]
        (output / tenant / "input" / "manifest.json").write_text(json.dumps(metadata) + "\n", encoding="utf-8")
    return manifest, groups


def completed_probes(url, tenant, folder, export):
    """After drain, race two duplicate deliveries and challenge tenant and identity boundaries."""
    actor = "ingestor-two" if tenant == "demo-merchant-02" else "ingestor"
    other = "ingestor" if actor == "ingestor-two" else "ingestor-two"
    with (folder / "events.ndjson").open(encoding="utf8") as stream:
        event = next(row for row in map(json.loads, stream) if row["amountMinor"] > 1)
    payload = json.dumps(event).encode()
    # Fixed table names, no event fields interpolated in SQL.
    snapshot = "\\set ON_ERROR_STOP on\n" + "\n".join(
        f"SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY md5(row_to_json(t)::text))) "
        f"FROM {table} t WHERE tenant_id=:'tenant';"
        for table in ("source_events", "work_items", "journals", "journal_lines", "payout_movement_ownership"))
    before = export(snapshot)
    probe = json.dumps(dict(event, sourceEventId="limit-probe")).encode()
    for endpoint, data, reason in (
        ("events", probe.ljust(65537), "PAYLOAD_TOO_LARGE"),
        ("events/batch", probe.ljust(1048577), "BATCH_TOO_LARGE"),
        ("events/batch", b"\n".join([probe] * 65), "BATCH_TOO_MANY_EVENTS"),
    ):
        try:
            request(url, endpoint, actor, data,
                    content_type="application/json" if endpoint == "events" else "application/x-ndjson")
        except HTTPError as error:
            with error:
                if error.code != 413 or json.load(error).get("code") != reason:
                    raise RuntimeError("Unexpected size rejection " + reason)
        else:
            raise RuntimeError("Oversized input accepted " + reason)

    if len(before.splitlines()) != 5:
        raise RuntimeError("Incomplete post-drain snapshot")
    ids = json.loads(export("""SELECT jsonb_object_agg(source || ':' || source_event_id,event_id)
        FROM source_events WHERE tenant_id=:'tenant' AND starts_with(source_event_id,:'prefix');"""))
    receipt = ids[event["source"] + ":" + event["sourceEventId"]]
    gate = threading.Barrier(2)

    def duplicate():
        gate.wait(timeout=10)
        status, body = request(url, "events", actor, payload)
        if status != 200:
            raise RuntimeError("Missing historical receipt")
        check_replay([(receipt,)], [body])

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(duplicate) for _ in range(2)]
        for job in jobs:
            job.result()
    changed = json.dumps(dict(event, amountMinor=event["amountMinor"] - 1)).encode()
    for user, data, code, expected in ((actor, changed, 409, "IDENTITY_CONFLICT"),
                                       (other, payload, 403, "TENANT_DENIED")):
        try:
            request(url, "events", user, data)
        except HTTPError as error:
            with error:
                problem = json.load(error)
            if (error.code != code or problem.get("code") != expected
                    or (code == 409 and problem.get("eventId") != receipt)):
                raise RuntimeError("Unexpected replay rejection")
        else:
            raise RuntimeError("Invalid replay accepted")
    if before != export(snapshot):
        raise RuntimeError("Post-drain challenges changed durable state")
    return dict(concurrent_duplicates=2, identity_conflict=409, foreign_tenant=403, unchanged_tables=5)


def execute(args):
    manifest, groups = partition(args.input, args.output)
    pacers = pacing(manifest, args.events_per_second)
    if sustained_input(manifest) and (not pacers or args.replay_percent or args.database_outage):
        raise ValueError("10k pilot requires paced control traffic")
    if args.replay_percent and not pacers:
        raise ValueError("Replay requires paced admission")

    def verify_tenant(tenant, clients):
        directory = args.output / tenant
        run(args.url, directory / "input", directory / "oracle", clients, args.http_batch, args.database_container,
            args.distro, completion_timeout=args.completion_timeout, tenant=tenant, pacer=pacers.get(tenant),
            replay_percent=args.replay_percent, database_outage=args.database_outage, queue_pressure=getattr(args,"queue_pressure",False))
        command = database_state.command(args.database_container, args.distro, manifest["seed"], tenant)

        def export(sql):
            return subprocess.run(command, input=sql, text=True, encoding="utf-8", capture_output=True, check=True).stdout

        projection = directory / "oracle/payment-projection.ndjson"
        with (database_state.SQL_ROOT / "workload-payments.sql").open("rb") as sql, projection.open("wb") as stream:
            subprocess.run(command, stdin=sql, stdout=stream, check=True)
        events = verified_rows(directory / "input/events.ndjson", groups[tenant]["event_sha256"])
        with projection.open(encoding="utf-8") as stream:
            verified = compare_disk(events, (json.loads(line) for line in stream), projection.parent)
        stats = json.loads(export("""
            WITH f AS (
                SELECT e.received_at,w.completed_at FROM source_events e JOIN work_items w USING (tenant_id,event_id)
                WHERE e.tenant_id=:'tenant' AND starts_with(e.source_event_id,:'prefix')
            )
            SELECT jsonb_build_object('events',count(*),'first_receipt',min(received_at),
                'last_done',max(completed_at),'backlog_span_seconds',extract(epoch FROM max(completed_at)-min(received_at)),
                'receipt_to_done_seconds',percentile_cont(ARRAY[0.5,0.95,0.99]) WITHIN GROUP
                    (ORDER BY extract(epoch FROM completed_at-received_at)))
            FROM f;
            """))
        if stats["events"] != manifest["tenant_event_counts"][tenant]:
            raise ValueError("Incomplete queue timing evidence for " + tenant)
        stats["durable_events_per_second"] = stats["events"] / stats["backlog_span_seconds"]
        stats["verified_payments"] = verified
        stats.update(json.loads((directory / "oracle/report.json").read_text(encoding="utf-8")))
        if pacers:
            stats["after_drain"] = completed_probes(args.url, tenant, directory / "input", export)
            stats["size_rejections_413"] = 3
        return stats

    reviewer = None
    if getattr(args, "queue_pressure", False):
        from bench.reviewer_probe import prepare, measure
        reviewer = prepare(args.url,args.database_container,args.distro,manifest["seed"])
    with ThreadPoolExecutor(max_workers=3) as pool:
        review_job = pool.submit(measure,args.url,reviewer) if reviewer else None
        jobs = {tenant: pool.submit(verify_tenant, tenant, clients) for tenant, clients in
                zip(groups, (args.clients // 2, args.clients - args.clients // 2), strict=True)}
        results = {tenant: job.result() for tenant, job in jobs.items()}
        review_samples = review_job.result() if review_job else []
    first = min(datetime.fromisoformat(result["first_receipt"]) for result in results.values())
    last = max(datetime.fromisoformat(result["last_done"]) for result in results.values())
    report = {"manifest": manifest, "tenants": results,
              "aggregate_receipt_to_done_seconds": (last - first).total_seconds(),
              "aggregate_durable_events_per_second": sum(result["events"] for result in results.values())
              / (last - first).total_seconds()}
    if review_samples:
        report["reviewer_samples"] = review_samples
    (args.output / "multi-tenant-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", required=True)
    parser.add_argument("--database-container", required=True)
    parser.add_argument("--distro", required=True)
    parser.add_argument("--clients", required=True, type=int, choices=range(2, 17))
    parser.add_argument("--http-batch", required=True, type=int, choices=range(1, 65))
    parser.add_argument("--completion-timeout", type=int, default=300)
    parser.add_argument("--events-per-second", type=int, help="Combined offered event budget, weighted by input")
    parser.add_argument("--replay-percent", type=int, default=0, choices=range(301))
    parser.add_argument("--database-outage", action="store_true")
    parser.add_argument("--queue-pressure", action="store_true")
    execute(parser.parse_args())
