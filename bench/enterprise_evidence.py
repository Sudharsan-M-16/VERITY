"""Summarize completed single-tenant concurrent profiles without exporting SQL text or source rows."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_timings(report, completed, timing, latencies):
    """Cross-check database timestamps, measured request samples and published statistics."""
    start, end = (datetime.fromisoformat(completed[k]) for k in ("first_completed", "last_completed"))
    span = (end - start).total_seconds()
    require(start.tzinfo and end.tzinfo and span > 0 and span == completed["completion_span_seconds"],
            "invalid completion interval")
    require(math.isclose(completed["events_per_second"], completed["completed_events"] / span,
                         rel_tol=1e-9), "durable rate mismatch")
    require(0 < report["ingest_seconds"] <= report["observed_terminal_seconds"] <= report["total_verified_seconds"],
            "invalid phase ordering")
    # Both the rate and elapsed time are independently rounded to three decimal places.
    seconds, rate = report["ingest_seconds"], report["accepted_events_per_second"]
    require(rate > 0 and (seconds - .0005) * (rate - .0005) <= report["accepted"]
            <= (seconds + .0005) * (rate + .0005), "admission rate mismatch")
    for key in ("first_receipt_to_final_decision_ms", "last_receipt_to_final_decision_ms"):
        values = timing[key]
        require(len(values) == 3 and all(math.isfinite(v) and v >= 0 for v in values)
                and values == sorted(values), "invalid payout latency")
    require(all(x >= y for x, y in zip(timing["first_receipt_to_final_decision_ms"],
                                       timing["last_receipt_to_final_decision_ms"])), "inverted payout timing")
    # One line per HTTP request. Bound allocation to the 100k qualification envelope.
    count = report["receipt_samples"]
    require(type(count) is int and 0 < count <= min(report["accepted"], 365000), "invalid request count")
    ns = []
    for line in latencies:
        require(len(ns) < count and re.fullmatch(r"[1-9][0-9]{0,18}", line.strip()), "invalid request sample")
        ns.append(int(line))
    require(len(ns) == count, "incomplete request samples")
    ns.sort()
    for p in (50, 95, 99):
        measured = ns[(p * count - 1) // 100]
        require(round(measured / 1_000_000, 3) == report["receipt_latency"][f"p{p}_ms"],
                "receipt percentile mismatch")


def container_samples(run, config):
    observed = {}
    with (run / "container-samples.log").open(encoding="utf-8-sig") as stream:
        for line in stream:
            fields = line.split()
            if len(fields) < 4 or not fields[1].startswith(config["project"] + "-"):
                continue
            service = fields[1][len(config["project"]) + 1:]
            cpu = float(fields[2].removesuffix("%"))
            memory, unit = re.fullmatch(r"([0-9.]+)(KiB|MiB|GiB|B)", fields[3]).groups()
            mib = float(memory) * {"GiB": 1024, "MiB": 1, "KiB": 1/1024, "B": 1/1048576}[unit]
            stats = observed.setdefault(service, dict(samples=0, max_cpu_percent=0, max_mib=0))
            stats["samples"] += 1
            stats["max_cpu_percent"] = max(stats["max_cpu_percent"], cpu)
            stats["max_mib"] = max(stats["max_mib"], mib)
    return observed


def summarize(run, source):
    oracle = run / "oracle"
    config = read(run / "configuration.json")
    report = read(oracle / "report.json")
    manifest = read(source / "manifest.json")
    require(config["profile_concurrent"] and not config["worktree_dirty"], "need clean concurrent profile")
    require(re.fullmatch("[0-9a-f]{40}", config["source_revision"]), "missing revision")
    require(not config["recovery_replay"] and "tenant_topology" not in manifest, "single-tenant baseline required")
    require(config["input"] == manifest == report["manifest"], "manifest mismatch")
    for kind in ("event", "label"):
        require(digest(source / (kind + "s.ndjson")) == manifest[kind + "_sha256"], "input checksum mismatch")
    completed = read(run / "drain-completions.json")
    timing = read(oracle / "durable-timings.json")
    payments = read(oracle / "payment-verification.json")["verified_payment_projections"]
    require(manifest["logical_payments"] == payments, "incomplete payment comparison")
    require(sum(manifest["source_counts"].values()) == report["accepted"] == completed["completed_events"],
            "admitted and completed populations differ")
    require(manifest["payout_count"] == report["verified_payouts"] == timing["payout_samples"]
            and timing["negative_last_receipt_samples"] == 0, "invalid payout population")
    require(timing["fsync"] == timing["synchronous_commit"] == "on", "unexpected durability")
    checks = (oracle / "sql-invariants.txt").read_text(encoding="utf-8-sig").splitlines()
    expected = re.findall(r"^SELECT '([a-z_]+)'", Path("verify/invariants.sql").read_text(), re.M)
    require(len(expected) >= 8 and checks == [name + "|0" for name in expected], "SQL gate incomplete")
    before, after = (read(run / f"drain-{stage}.json") for stage in ("before", "after"))
    wal = int(after["wal"]["wal_bytes"]) - int(before["wal"]["wal_bytes"])
    require(wal > 0, "invalid WAL sample")
    # The worker can override the database default per transaction.
    require(config["clients"] == report["clients"] and config["http_batch"] == report["http_batch_size"],
            "profile settings mismatch")
    require(config.get("progress_probe", False) == report.get("progress_probe", False),
            "progress probe setting mismatch")
    with (oracle / "receipt-latency-ns.txt").open(encoding="ascii") as stream:
        validate_timings(report, completed, timing, stream)
    db_delta = {key: after["database"][key] - before["database"][key]
                for key in ("deadlocks", "temp_bytes", "xact_rollback", "xact_commit", "blks_read", "blks_hit")}
    require(all(v >= 0 for v in db_delta.values()), "database counters reset")
    with (run / "drain-statements.csv").open(encoding="utf-8-sig", newline="") as stream:
        locks = [{k: row[k] for k in ("calls", "total_ms", "mean_ms")} for row in csv.DictReader(stream)
                 if row["statement"].startswith("SELECT pg_advisory_xact_lock(")]
    peaks, waits = Counter(), Counter()
    samples = 0
    with (run / "drain-samples.ndjson").open(encoding="utf-8-sig") as stream:
        for line in stream:
            row = json.loads(line)
            peaks |= Counter(row["queue"])
            waits.update(a["wait"] for a in row["activity"] if a["wait_type"] == "Lock")
            samples += 1
    observed = container_samples(run, config)
    required = {"api-1", "db-1"} | {f"worker-{n+1}" for n in range(config["workers"])}
    require(required <= observed.keys() and samples, "missing resource samples")
    return dict(config=config, oracle=report, verified_payments=payments, sql_passed=len(checks),
                timing=timing, durable_completion=completed, wal_bytes_delta=wal,
                lock_query_stats=locks, sampled_lock_waits=waits, sampled_peak_queue=peaks,
                database_samples=samples, container_observations=observed, database_delta=db_delta,
                receipt_samples_sha256=digest(oracle / "receipt-latency-ns.txt"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.run, args.source), indent=2))
