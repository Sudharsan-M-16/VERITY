"""Compare two independently scoped tenant histories against one disposable deployment."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import database_state
from bench.run import run
from verify.compare_payments import expected_payments
from verify.workload_input import verified_rows


def partition(folder, output):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    tenants = {"demo-merchant-01", "demo-merchant-02"}
    if manifest.get("tenant_topology") not in {"balanced", "dominant"} or set(manifest["tenant_event_counts"]) != tenants:
        raise ValueError("Expected a balanced or dominant two-tenant input")
    groups = {tenant: {name: [] for name in ("events", "labels")} for tenant in sorted(tenants)}
    for name, digest in [("events", "event_sha256"), ("labels", "label_sha256")]:
        for row in verified_rows(folder / (name + ".ndjson"), manifest[digest]):
            groups[row["tenantId"]][name].append(row)
    if sum(len(group["labels"]) for group in groups.values()) != manifest["payout_count"]:
        raise ValueError("Incorrect payout label count")
    for tenant, group in groups.items():
        directory = output / tenant / "input"
        directory.mkdir(parents=True, exist_ok=True)
        source_counts = {}
        for row in group["events"]:
            source_counts[row["source"]] = source_counts.get(row["source"], 0) + 1
        if len(group["events"]) != manifest["tenant_event_counts"][tenant]:
            raise ValueError("Incorrect event count for " + tenant)
        metadata = {**manifest, "payout_count": len(group["labels"]), "source_counts": source_counts,
                    "logical_payments": source_counts["MERCHANT"], "tenant": tenant}
        for name, digest in [("events", "event_sha256"), ("labels", "label_sha256")]:
            with (directory / (name + ".ndjson")).open("wb") as stream:
                checksum = hashlib.sha256()
                for row in group[name]:
                    line = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                    checksum.update(line)
                    stream.write(line)
            metadata[digest] = checksum.hexdigest()
        (directory / "manifest.json").write_text(json.dumps(metadata) + "\n", encoding="utf-8")
    return manifest, groups


def execute(args):
    manifest, groups = partition(args.input, args.output)

    def verify_tenant(tenant, clients):
        directory = args.output / tenant
        run(args.url, directory / "input", directory / "oracle", clients, args.http_batch, args.database_container,
            args.distro, completion_timeout=args.completion_timeout, tenant=tenant)
        command = database_state.command(args.database_container, args.distro, manifest["seed"], tenant)

        def export(sql):
            return subprocess.run(command, input=sql, text=True, encoding="utf-8", capture_output=True, check=True).stdout

        rows = [json.loads(line) for line in export(
            (database_state.SQL_ROOT / "workload-payments.sql").read_text(encoding="utf-8")).splitlines() if line]
        actual = {row["paymentRef"]: row for row in rows}
        if len(rows) != len(actual) or actual != expected_payments(groups[tenant]["events"]):
            raise ValueError("Exact payment comparison failed for " + tenant)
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
        if stats["events"] != len(groups[tenant]["events"]):
            raise ValueError("Incomplete queue timing evidence for " + tenant)
        stats["durable_events_per_second"] = stats["events"] / stats["backlog_span_seconds"]
        stats["verified_payments"] = len(actual)
        stats.update(json.loads((directory / "oracle/report.json").read_text(encoding="utf-8")))
        # Raw per-request samples already live in each tenant's oracle report.
        stats.pop("receipt_latency_ns")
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
    execute(parser.parse_args())
