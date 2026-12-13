"""Check a series of independently reconstructed 1k trials before comparing rates."""
import argparse
from datetime import datetime
import math
import re
from pathlib import Path
import json
from bench.enterprise_evidence import require, read


def compare(records):
    sql = (Path(__file__).resolve().parents[1] / "verify/invariants.sql").read_text()
    checks = [n + "|0" for n in re.findall(r"^SELECT '([a-z_]+)'", sql, re.M)]
    controls = set()
    seen = set()
    expected = None
    outcomes = None
    summary = []
    for trial in records:
        cfg = trial["configuration"]
        require(cfg["project"] not in seen and cfg["worktree_dirty"] is False, "duplicate or dirty run")
        seen.add(cfg["project"])
        settings = {k: v for k, v in cfg.items() if k not in
                    ("project", "subnet", "api_port", "replay_percent", "worker_loss")}
        if expected is None:
            expected = settings
        require(settings == expected, "different input or runtime configuration")
        report = trial["results"]
        metrics = report["tenants"]
        counts = cfg["input"]["tenant_event_counts"]
        require(report["manifest"] == cfg["input"] and counts.keys() == metrics.keys(), "manifest mismatch")
        require(len(checks) >= 8 and trial["invariant_counts"] == checks, "invariant failure")
        end = max(datetime.fromisoformat(m["last_done"]) for m in metrics.values())
        start = min(datetime.fromisoformat(m["first_receipt"]) for m in metrics.values())
        elapsed = (end - start).total_seconds()
        rate = report["aggregate_durable_events_per_second"]
        require(elapsed > 0 and type(rate) in (int, float)
                and elapsed == report["aggregate_receipt_to_done_seconds"]
                and math.isclose(rate, sum(counts.values()) / elapsed), "invalid durable rate")
        percent = cfg["replay_percent"]
        require(type(percent) is int and 0 <= percent <= 300, "invalid extra fraction")
        require(bool(trial["worker_loss"]) == cfg["worker_loss"], "unverified interruption")
        if not cfg["worker_loss"]:
            controls.add(percent)
        actual = {}
        deliveries = 0
        for row in trial["progress"]:
            tenant = row["tenant"]
            item = metrics[tenant]
            require(tenant not in actual, "repeated tenant")
            actual[tenant] = (item["canonical_sha256"], row["durable"], item["verified_payments"],
                              item["verified_payouts"], item["verified_journals"])
            events = counts[tenant]
            transport = item["transport"]
            require(events == row["done"] == row["events"] == item["accepted"] == item["events"]
                    == transport["unique_accepted"] == row["durable"]["facts"], "receipt drift")
            require(transport["extra_percent"] == percent and
                    transport["duplicates"] == events * percent // 100, "duplicate count drift")
            attempts = events + events * percent // 100
            require(item["transport"]["delivery_attempts"] == attempts, "wrong transport population")
            deliveries += attempts
        require(len(actual) == 2 and actual.keys() == metrics.keys(), "tenant population mismatch")
        if outcomes is None:
            outcomes = actual
        require(actual == outcomes, "financial digest, audit or ownership drift")
        summary.append(dict(project=cfg["project"], extra_percent=percent, deliveries=deliveries,
                            worker_loss=cfg["worker_loss"], durable_eps=report["aggregate_durable_events_per_second"]))
    require(0 in controls and max(controls) > 0, "missing control or replay treatment")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    print(json.dumps(compare(map(read, parser.parse_args().files)), indent=2))
