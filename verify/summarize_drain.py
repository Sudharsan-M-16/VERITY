"""Summarize one verified drain profile without exporting financial payloads."""

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import re
from statistics import median


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def percentile_95(values):
    return sorted(values)[math.ceil(len(values) * 0.95) - 1] if values else None


def container_resources(path):
    units = {"B": 1, "kB": 1000, "MB": 1000**2, "GB": 1000**3,
             "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3}

    def as_bytes(size):
        match = re.fullmatch(r"([0-9.]+)([a-zA-Z]+)", size.strip())
        return round(float(match[1]) * units[match[2]])

    result = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        fields = re.split(r"\s{2,}", line.strip())
        if len(fields) < 8 or not re.fullmatch(r"[a-f0-9]{12}", fields[0]):
            continue
        _, name, cpu, memory, _, _, block_io, _ = fields
        service = name.removeprefix(re.match(r"verity-check-[0-9a-f]{10}-", name)[0])
        stats = result.setdefault(service, {"samples": 0, "peak_cpu_percent": 0, "peak_memory_bytes": 0,
                                             "last_sample_block_written_bytes": 0})
        stats["samples"] += 1
        stats["peak_cpu_percent"] = max(stats["peak_cpu_percent"], float(cpu.rstrip("%")))
        stats["peak_memory_bytes"] = max(stats["peak_memory_bytes"], as_bytes(memory.split("/")[0]))
        stats["last_sample_block_written_bytes"] = as_bytes(block_io.split("/")[1])
    return result


def backlog_intervals(snapshots, accepted):
    intervals = []
    for before, after in zip(snapshots, snapshots[1:]):
        earlier = before["queue"] or {}
        later = after["queue"] or {}
        if sum(earlier.values()) < accepted or earlier.get("DONE", 0) == sum(earlier.values()):
            continue
        elapsed = (datetime.fromisoformat(after["at"]) - datetime.fromisoformat(before["at"])).total_seconds()
        if elapsed > 0:
            intervals.append((elapsed, (later.get("DONE", 0) - earlier.get("DONE", 0)) / elapsed))
    rates = [rate for _, rate in intervals]
    return {"samples": len(rates), "min_events_per_second": min(rates, default=None),
            "median_events_per_second": median(rates) if rates else None,
            "max_events_per_second": max(rates, default=None),
            "longest_sample_interval_seconds": max((seconds for seconds, _ in intervals), default=None)}


def summarize(folder):
    oracle = folder / "oracle"
    counts = (oracle / "sql-invariants.txt").read_text(encoding="utf-8-sig").splitlines()
    if len(counts) != 8 or any(not line.endswith("|0") for line in counts):
        raise ValueError("Expected eight passing SQL invariants")
    configuration = load(folder / "configuration.json")
    report = load(oracle / "report.json")
    completed = load(folder / "drain-completions.json")
    verified = load(oracle / "payment-verification.json")["verified_payment_projections"]
    if report["accepted"] != completed["completed_events"] or verified != report["manifest"]["logical_payments"]:
        raise ValueError("Verified cardinalities do not agree")

    before, after = (load(folder / f"drain-{when}.json") for when in ("before", "after"))
    if before["wal"]["stats_reset"] != after["wal"]["stats_reset"]:
        raise ValueError("WAL counters were reset during the profile")
    database = {key: after["database"][key] - before["database"][key] for key in (
        "xact_commit", "xact_rollback", "blks_hit", "blks_read", "blk_read_time", "blk_write_time")}
    wal_io = [next(row for row in snapshot["io"] if row["object"] == "wal" and row["context"] == "normal")
              for snapshot in (before, after)]
    if wal_io[0]["stats_reset"] != wal_io[1]["stats_reset"]:
        raise ValueError("Client backend I/O counters were reset during the profile")
    wal_io_delta = {key: wal_io[1][key] - wal_io[0][key] for key in (
        "writes", "write_bytes", "write_time", "fsyncs", "fsync_time")}
    snapshots = [json.loads(line) for line in
                 (folder / "drain-samples.ndjson").read_text(encoding="utf-8-sig").splitlines()]
    sessions = [snapshot["activity"] or [] for snapshot in snapshots]
    active = [session for sample in sessions for session in sample if session["transaction_age_ms"] is not None]

    with (folder / "drain-statements.csv").open(encoding="utf-8-sig", newline="") as stream:
        statements = list(csv.DictReader(stream))
    claim = [row for row in statements if "FOR UPDATE OF w SKIP LOCKED" in row["statement"]]
    guard = [row for row in statements if "pg_advisory_xact_lock" in row["statement"]]
    evidence = [row for row in statements if row["statement"].startswith(
        ("INSERT INTO payout_evidence ", "INSERT INTO payment_evidence "))]

    return {
        "configuration": configuration,
        "canonical_sha256": report["canonical_sha256"],
        "verified": {"payments": verified, "payouts": report["verified_payouts"],
                     "journals": report["verified_journals"], "sql_checks": len(counts)},
        **({"admission_events_per_second": report["accepted_events_per_second"]}
           if "accepted_events_per_second" in report else {
               "recovery_receipts_per_second": report["recovery_receipts_per_second"],
               "new_receipts": report["new_receipts"], "replayed_receipts": report["replayed_receipts"],
               "http_503_retries": report["http_503_retries"]}),
        "receipt_ms": report["receipt_latency"],
        "drain": completed,
        "durable_payout_timings": load(oracle / "durable-timings.json"),
        "verified_elapsed_seconds": report["total_verified_seconds"],
        "wal_bytes": after["wal"]["wal_bytes"] - before["wal"]["wal_bytes"],
        "client_wal_io_delta": wal_io_delta,
        "database_counter_delta": database,
        "queue_claim": {"calls": sum(int(row["calls"]) for row in claim),
                        "milliseconds": round(sum(float(row["total_ms"]) for row in claim), 3),
                        "shared_buffer_hits": sum(int(row["shared_blks_hit"]) for row in claim)},
        "tenant_advisory_guard": {"calls": sum(int(row["calls"]) for row in guard),
                                  "milliseconds": round(sum(float(row["total_ms"]) for row in guard), 3)},
        "case_evidence_inserts": {"calls": sum(int(row["calls"]) for row in evidence),
                                  "rows": sum(int(row["rows"]) for row in evidence),
                                  "milliseconds": round(sum(float(row["total_ms"]) for row in evidence), 3)},
        "activity_snapshots": len(sessions),
        "sampled_backlog_intervals": backlog_intervals(snapshots, report["accepted"]),
        "sampled_wait_events": dict(Counter(session["wait"] or "none" for session in active)),
        "sampled_open_transaction_age_p95_ms": percentile_95([session["transaction_age_ms"] for session in active]),
        "container_resources": container_resources(folder / "container-samples.log"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps([summarize(folder) for folder in args.profiles], indent=2))
