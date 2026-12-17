"""Reduce one stopped, synthetic, signed trial to non-secret admission evidence.

Run under Fedora WSL from the repository root. The existing tenant verifier
uses an isolated copy of the stopped database, with the source mounted read-only.
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re

from bench.enterprise_evidence import digest, read, require
from bench.tenant_evidence import summarize


def percentile(values):
    ordered = sorted(values)
    require(ordered and all(math.isfinite(v) and v >= 0 for v in ordered), "Invalid sample")
    return [round(ordered[(p * len(ordered) - 1) // 100], 4) for p in (50, 95, 99)]


def validate_offers(tenant, rows):
    """Verify actual client attempts, including the path from each refusal to a final receipt."""
    pressure = tenant["pressure"]
    start, end = pressure["start_ns"], pressure["end_ns"]
    require(end > start and round((end-start)/1e9, 3) == tenant["ingest_seconds"], "Invalid client window")
    attempts = {}
    require(len(rows) == pressure["offered_requests"], "Incomplete offer trace")
    for offered, sent, returned, status in sorted(rows):
        require(start <= offered <= sent <= returned <= end and status in (202, 429), "Invalid offer sample")
        history = attempts.setdefault(offered, [])
        if history:
            prior, code = history[-1]
            require(code == 429 and sent-prior >= 2_000_000_000, "Unjustified or early retry")
        history.append((returned, status))
    require(len(attempts) == tenant["accepted"] > 1 and
            len(rows)-len(attempts) == pressure["rejections"] and
            all(h[-1][1] == 202 and len(h) <= 31 for h in attempts.values()), "Offer accounting mismatch")
    first = sorted(attempts)
    span = first[-1]-first[0]
    require(span > 0 and (len(first)-1)*1e9 <= tenant["target_events_per_second"]*span,
            "Initial offers exceed configured budget")
    delta_ms = [(b-a)/1e6 for a,b in zip(first, first[1:])]
    return dict(first_offers=len(first), attempts=len(rows),
                offered_per_s=round(len(rows)*1e9/(end-start), 3),
                first_offer_gap_ms=percentile(delta_ms), first_offer_span_s=round(span/1e9, 6),
                attempt_ms=percentile([(t-s)/1e6 for _,s,t,_ in rows]))


def gate_timings(folder):
    with (folder / "drain-statements.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    gates = {}
    for row in rows:
        statement = row["statement"].lower().strip()
        if statement.startswith("insert into work_items "):
            key = "work_insert"
        elif "queue_admission_limits" in statement and "for update" in statement:
            key = "gate_select"
        elif statement.startswith("select count(*) from (select from public.work_items ") and "limit " in statement:
            key = "tenant_depth" if "tenant_id" in statement else "shared_depth"
        else:
            continue
        require(key not in gates, "Unexpected duplicate statement group")
        gates[key] = dict(calls=int(row["calls"]), total_ms=float(row["total_ms"]),
                          mean_ms=float(row["mean_ms"]), rows=int(row["rows"]))
    require("work_insert" in gates, "Missing work insert timing")
    return gates


def verify_trial(run, source):
    config = read(run / "configuration.json")
    policy = config["admission_mode"]
    require(policy in ("disabled", "shared", "tenant", "combined"), "Unrecognized policy")
    nested = config.get("profile_gates", False)
    constrained = nested and config["workers"] == 1
    profile = "backlog" if constrained else "paced" if nested else "regular"
    require(config["http_batch"] == 1 and config["worker_batch"] == 8 and config["clients"] == 8
            and config["events_per_second"] == 300 and config["profile_interval_seconds"] == 1
            and (config["workers"], config["worker_poll_ms"]) == ((1, 500) if constrained else (2, 100))
            and not any(config[k] for k in ("worker_loss", "database_outage", "pool_pressure",
                                           "replay_percent", "worktree_dirty")), "Unexpected trial inputs")
    policy_rows = [s for s in (run / "admission-policy.txt").read_text(encoding="utf-8-sig").splitlines() if s]
    shared = "256|128" if policy in ("shared", "combined") else "0|0"
    local = "64|32" if policy in ("tenant", "combined") else "0|0"
    require(policy_rows == ["GLOBAL|" + shared, "demo-merchant-01|" + local, "demo-merchant-02|" + local],
            "Database admission policy did not match requested mode")
    revision = (run / "release-revision.txt").read_text(encoding="utf-8-sig").strip()
    images = dict(line.split("|") for line in
                  (run / "release-images.txt").read_text(encoding="utf-8-sig").splitlines())
    expected = {"db-1", "api-1", "migrate-1"} | {f"worker-{i+1}" for i in range(config["workers"])}
    require(re.fullmatch("[a-f0-9]{40}", revision) and set(images) == expected
            and all(re.fullmatch("sha256:[a-f0-9]{64}", v) for v in images.values())
            and all(v == images["api-1"] for k, v in images.items() if k != "db-1"), "Release identities differ")
    full = summarize(run, source)
    report = full["results"]
    reviewers = report["reviewer_samples"]
    require(len(reviewers) == 12 and all(r["queued"] >= 0 for r in reviewers), "Reviewer sample gap")
    timings = gate_timings(run)
    if nested:
        require("gate_select" in timings, "Missing nested gate measurements")
        require(("tenant_depth" in timings) == (local != "0|0") and
                ("shared_depth" in timings) == (shared != "0|0"), "Missing or unexpected gate counts")
    samples = [json.loads(line) for line in
               (run / "drain-samples.ndjson").read_text(encoding="utf-8-sig").splitlines()]
    require(len(samples) > 1, "No useful queue activity samples")
    locks = Counter(a["wait"] for s in samples for a in s["activity"] if a["wait_type"] == "Lock")
    inserts = sum(a["wait_type"] == "Lock" and a["query"].lower().startswith("insert into work_items")
                  for s in samples for a in s["activity"])
    tenants = {}
    for progress in full["progress"]:
        tenant = progress["tenant"]
        t = report["tenants"][tenant]
        if profile == "paced":
            require(t.get("pacing_clock") == "perf_counter" and
                    0 < t["pacing_resolution_s"] <= 1/t["target_events_per_second"],
                    "Clock too coarse for this offered rate")
        pressure = t["pressure"]
        observed = {}
        if profile == "paced" or "start_ns" in pressure:
            trace = run / "oracle" / tenant / "oracle" / "admission-attempts.json"
            observed = validate_offers(t, read(trace))
            observed["trace_sha256"] = digest(trace)
        rejects = pressure["rejections"]
        require(t["admission_authentication"] == "HMAC-SHA256"
                and rejects == len(pressure["response_ns"]) == len(pressure["rejected_at_ns"])
                and rejects + t["accepted"] == pressure["offered_requests"]
                and pressure["minimum_retry_after_seconds"] == 2, "Malformed request accounting")
        tenants[tenant] = dict(
            actual=observed, accepted=t["accepted"], offered=pressure["offered_requests"], refused=rejects,
            target_events_per_second=t["target_events_per_second"], pacing_clock=t.get("pacing_clock"),
            pacing_resolution_s=t.get("pacing_resolution_s"),
            admission_s=t["ingest_seconds"], observer_s=t["observer_receipt_recording_seconds"],
            accepted_per_s=t["accepted_events_per_second"], durable_per_s=round(t["durable_events_per_second"], 3),
            admission_ms=list(t["receipt_latency"][f"p{p}_ms"] for p in (50, 95, 99)),
            receipt_to_done_ms=[round(x, 4) for x in progress["receipt_to_done_ms"]],
            verified=[t["verified_payments"], t["verified_payouts"], t["verified_journals"]],
            financial_sha256=t["canonical_sha256"], ownership_sha256=progress["durable"]["ownership_sha256"],
            done_by_5s=progress["completed_by_5s"], last_done_s=progress["last_done_s"],
            longest_gap_s=progress["max_between_completions_s"],
            # Includes records still waiting for a prerequisite, unlike the admission gate.
            oldest_unfinished_s=max(x["oldest_pending_s"] for x in progress["progress_5s"]),
            sampled_peak=max((s["tenant_queue"] or {}).get(tenant, 0) for s in samples))
    seconds = max(t["admission_s"] for t in tenants.values())
    if profile == "paced":
        windows = [t["pressure"] for t in report["tenants"].values()]
        require(max(w["start_ns"] for w in windows) < min(w["end_ns"] for w in windows),
                "Tenants did not overlap")
        seconds = (max(w["end_ns"] for w in windows)-min(w["start_ns"] for w in windows))/1e9
    used = sum(t["accepted"] for t in tenants.values())
    offered = sum(t["offered"] for t in tenants.values())
    require(used == 3650 and all(t["done_by_5s"] > 0 for t in tenants.values()), "Missing tenant progress")
    before, after = [read(run / f"drain-{key}.json")["database"] for key in ("before", "after")]
    return dict(policy=policy, profile=profile,
                source=config["source_revision"], application=revision, images=images,
                raw_reviewer_samples=[{k: sample[k] for k in ("http_ms", "queued", "oldest_seconds")}
                                      for sample in reviewers],
                raw_report_sha256=digest(run / "oracle/multi-tenant-report.json"),
                input_sha256=config["input"]["event_sha256"],
                client_s=round(seconds, 6), offered_per_s=round(offered/seconds, 3), accepted_per_s=round(used/seconds, 3),
                durable_per_s=round(report["aggregate_durable_events_per_second"], 3),
                refused=offered-used, accepted=used, tenants=tenants,
                review_ms=percentile([x["http_ms"] for x in reviewers]),
                reviews_during_backlog=sum(x["queued"] > 0 for x in reviewers),
                review_queue_range=[min(x["queued"] for x in reviewers), max(x["queued"] for x in reviewers)],
                samples=len(samples), sampled_peak=max(sum((s["tenant_queue"] or {}).values()) for s in samples),
                sampled_oldest_ready_retry_s=max(s["oldest_pending_seconds"] for s in samples),
                sampled_lock_waits=dict(locks), sampled_work_insert_waits=inserts, statements=timings,
                wal_bytes=full["wal_bytes"], temp_bytes=full["temp_bytes"],
                deadlocks=after["deadlocks"] - before["deadlocks"],
                resources=full["container_observations"], invariant_counts=full["invariant_counts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify_trial(args.run, args.source), indent=2, allow_nan=False))
