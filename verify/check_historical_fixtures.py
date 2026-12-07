"""Verify worked PostgreSQL responses using the fixture's independent financial facts."""

import argparse
import json
from collections import Counter
from pathlib import Path


def require(actual, expected):
    if actual != expected:
        raise ValueError(f"Expected {expected!r}, received {actual!r}")


def verify(report, run):
    # The fixture admits one capture, one declaration and one bank receipt of 100.
    sources = Counter({"BANK": 1, "PROCESSOR": 2})
    for phase, complete in (("before", False), ("after", True)):
        snapshot = report[phase]
        require({(r["source"], r["currency"]): (r["received"], r["pending"], r["completed"], r["quarantined"])
                 for r in snapshot["sources"]},
                {(source, "INR"): (n, 0 if complete else n, n if complete else 0, 0)
                 for source, n in sources.items()})
        # Capture adds 100 to receivables. Settlement releases those 100 to cash.
        require({(r["accountCode"], r["currency"]): r["balanceMinor"] for r in snapshot["balances"]},
                {("BANK_CASH", "INR"): 100, ("PROCESSOR_RECEIVABLE", "INR"): 0,
                 ("SALES_REVENUE", "INR"): 100} if complete else {})
        require([(r["status"], r["expectedMinor"], r["observedMinor"]) for r in snapshot["payouts"]],
                [("MATCHED", 100, 100)] if complete else [])
        require(snapshot["adjustments"], [])
    # This separate fixture pins a single unprocessed capture, with no declaration or bank receipt.
    require(run["scope"]["mode"], "RECOMPUTE")
    require(run["summary"], {"resultCount": 1, "statuses": {"PENDING": 1}})
    require(len(run["results"]), 1)
    row = run["results"][0]
    require((row["reference"], row["ordinal"], row["status"], row["ruleVersion"], row["policyVersion"]),
            ("raw-payout", 1, "PENDING", 1, 1))
    require(row["decision"]["allocatedEventIds"], [])
    require(len(row["decision"]["evidenceEventIds"]), 1)


def verify_window(run):
    # Two processed captures of 137 and one admitted capture of 8, with no bank or declaration.
    expected = [("window-a", 137, "DONE"), ("window-b", 137, "DONE"), ("window-c", 0, "READY")]
    require(run["status"], "COMPLETED")
    require(run["summary"], {"resultCount": 3, "statuses": {"PENDING": 3}})
    if not run["recoveredFrom"]:
        raise ValueError("Expected provenance linking the recovery to the failed run")
    require([(r["reference"], r["decision"]["expectedNetMinor"], r["evidence"][0]["state"])
             for r in run["results"]], expected)
    require([r["decision"]["allocatedEventIds"] for r in run["results"]], [[], [], []])
    require([r["ordinal"] for r in run["results"]], [1, 2, 3])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--window", type=Path)
    args = parser.parse_args()
    verify(json.loads(args.reports.read_text(encoding="utf-8")), json.loads(args.runs.read_text(encoding="utf-8")))
    print("Verified two historical report snapshots and one raw-evidence run")
    if args.window:
        verify_window(json.loads(args.window.read_text(encoding="utf-8")))
        print("Verified three scoped payout totals and the recovered window provenance")
