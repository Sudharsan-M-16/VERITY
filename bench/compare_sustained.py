"""Compare two reconstructed dominant 10k controls. Requires the raw recheck first."""
import argparse
import json
import math
from pathlib import Path
import re

from bench.enterprise_evidence import read, require
from bench.multitenant import sustained_input


def summarize(record):
    cfg = record["configuration"]
    report = record["results"]
    manifest = cfg["input"]
    require(cfg["worktree_dirty"] is False and sustained_input(manifest)
            and cfg["profile_concurrent"] and not cfg["worker_loss"] and not cfg["database_outage"]
            and cfg["replay_percent"] == 0 and manifest == report["manifest"], "invalid control")
    sql = (Path(__file__).resolve().parents[1] / "verify/invariants.sql").read_text()
    checks = [n + "|0" for n in re.findall(r"^SELECT '([a-z_]+)'", sql, re.M)]
    require(len(checks) >= 8 and record["invariant_counts"] == checks, "invariant mismatch")
    tenants = manifest["tenant_event_counts"]
    rows = record["progress"]
    require(len(rows) == 2 and {r["tenant"] for r in rows} == set(tenants) == set(report["tenants"]),
            "incorrect tenant set")
    end = max(r["last_done_s"] for r in rows)
    admission = max(r["last_receipt_s"] for r in rows)
    overlap = min(r["last_receipt_s"] for r in rows)
    require(5 <= overlap <= admission <= end <= 3600 and end == report["aggregate_receipt_to_done_seconds"]
            and math.isclose(36500 / end, report["aggregate_durable_events_per_second"]), "invalid timing")
    outcomes = {}
    for row in rows:
        name = row["tenant"]
        stats = report["tenants"][name]
        require(row["done"] == row["events"] == stats["accepted"] == tenants[name]
                and row["durable"]["tenant_id"] == name and row["dependency"]["invalid"] == 0,
                "incomplete or misplaced tenant")
        require(all(math.isclose(ms, sec * 1000, abs_tol=.001) for ms, sec in
                    zip(row["receipt_to_done_ms"], stats["receipt_to_done_seconds"], strict=True)), "latency mismatch")
        samples = row["progress_5s"]
        require(len(samples) == math.ceil(end / 5) + 1, "incomplete history")
        admitted = completed = 0
        for i, s in enumerate(samples):
            require(s["second"] == 5 * i and admitted <= s["admitted"] <= tenants[name]
                    and completed <= s["completed"] <= s["admitted"]
                    and s["pending"] == s["admitted"] - s["completed"]
                    and 0 <= s["oldest_pending_s"] <= s["second"], "invalid queue history")
            admitted, completed = s["admitted"], s["completed"]
        require(completed == row["done"], "unfinished queue")
        outcomes[name] = (row["durable"], stats["canonical_sha256"], stats["verified_payments"],
                          stats["verified_payouts"], stats["verified_journals"])
    ticks = list(zip(*(r["progress_5s"] for r in rows), strict=True))
    intervals = int(overlap // 5)
    return outcomes, dict(target=cfg["events_per_second"], durable_per_s=36500/end,
                          receipt_span_per_s=36500/admission, drain_s=end-admission,
                          peak_pending=max(sum(s["pending"] for s in pair) for pair in ticks),
                          oldest_s=max(s["oldest_pending_s"] for pair in ticks for s in pair),
                          overlap_intervals=intervals,
                          both_progressed=sum(all(b["completed"] > a["completed"] for a, b in zip(prev, curr))
                                              for prev, curr in zip(ticks[:intervals], ticks[1:intervals+1])))


def compare(first, second):
    a, b = first["configuration"], second["configuration"]
    differences = {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
    require({"project", "events_per_second"} <= differences <=
            {"project", "api_port", "subnet", "source_revision", "events_per_second"}, "unmatched controls")
    outcome, left = summarize(first)
    other, right = summarize(second)
    require(outcome == other, "financial or ownership discrepancy")
    return [left, right]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs=2)
    print(json.dumps(compare(*(read(p) for p in parser.parse_args().records)), indent=2))
