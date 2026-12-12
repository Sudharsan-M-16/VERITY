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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import database_state
from bench.run import run
from verify.compare_payments import compare_disk
from verify.workload_input import verified_rows


class TenantPacer:
    """A fixed share of the offered event budget. Never catch up in bursts."""

    def __init__(self, barrier, share, clock=time.monotonic, sleep=time.sleep):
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


def pacing(manifest, rate):
    if rate is None:
        return {}
    counts = manifest["tenant_event_counts"]
    if (type(rate) is not int or not 25 <= rate <= 2000 or manifest["logical_payments"] != 1000
            or len(counts) != 2 or not all(type(n) is int and n > 0 for n in counts.values())
            or sum(counts.values()) > 10000):
        raise ValueError("Pacing requires two nonempty tenants at 1k and 25..2000 events/s")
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


def execute(args):
    manifest, groups = partition(args.input, args.output)
    pacers = pacing(manifest, args.events_per_second)

    def verify_tenant(tenant, clients):
        directory = args.output / tenant
        run(args.url, directory / "input", directory / "oracle", clients, args.http_batch, args.database_container,
            args.distro, completion_timeout=args.completion_timeout, tenant=tenant, pacer=pacers.get(tenant))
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
        return stats

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {tenant: pool.submit(verify_tenant, tenant, clients) for tenant, clients in
                zip(groups, (args.clients // 2, args.clients - args.clients // 2), strict=True)}
        results = {tenant: job.result() for tenant, job in jobs.items()}
    first = min(datetime.fromisoformat(result["first_receipt"]) for result in results.values())
    last = max(datetime.fromisoformat(result["last_done"]) for result in results.values())
    report = {"manifest": manifest, "tenants": results,
              "aggregate_receipt_to_done_seconds": (last - first).total_seconds(),
              "aggregate_durable_events_per_second": sum(result["events"] for result in results.values())
              / (last - first).total_seconds()}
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
    execute(parser.parse_args())
