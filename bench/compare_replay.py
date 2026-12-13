"""Check a series of independently reconstructed 1k trials before comparing rates."""
import argparse
from pathlib import Path
import json
from bench.enterprise_evidence import require, read


def compare(records):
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
            events = cfg["input"]["tenant_event_counts"][tenant]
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
