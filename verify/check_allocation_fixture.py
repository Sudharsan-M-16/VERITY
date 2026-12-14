"""Verify the worked release/reacquisition fixture from exported PostgreSQL results."""

import json
import sys
from datetime import datetime
from collections import Counter
from pathlib import Path


def balances(entries):
    totals = Counter()
    for entry in entries:
        _, account, side, amount = entry.rsplit(":", 3)
        if side not in ("DEBIT", "CREDIT") or int(amount) <= 0:
            raise ValueError("Invalid accounting line")
        totals[account] += int(amount) if side == "DEBIT" else -int(amount)
    return dict(totals)


def check(result):
    expected = {"PROCESSOR_RECEIVABLE": 0, "BANK_CASH": 100, "SALES_REVENUE": -100}
    if len(result["before"]) != 6 or result["before"] != result["after"]:
        raise ValueError("Release modified the original journal projection")
    if len(result["final"]) != 10 or any(balances(result[key]) != expected for key in ("before", "after", "final")):
        raise ValueError("Capture, bank return and bank replacement do not agree with the 100-minor-unit fixture")
    manual, automatic = result["manual"], result["automatic"]
    if len(manual) != 1 or len(automatic) != 1 or result["released"]:
        raise ValueError("Incorrect historical ownership intervals")
    if manual[0]["ownership"] != "MANUAL" or automatic[0]["ownership"] != "AUTOMATIC":
        raise ValueError("Incorrect owner types")
    start, gap, end = map(datetime.fromisoformat, result["cutoffs"])
    first, last = manual[0], automatic[0]
    if not (datetime.fromisoformat(first["decidedAt"]) <= start < gap
            < datetime.fromisoformat(last["decidedAt"]) <= end):
        raise ValueError("Ownership outside the observed historical cutoffs")
    if any(row["payoutRef"] != "reacquire" or row["currency"] != "INR" for row in (first, last)):
        raise ValueError("Wrong payout or currency")
    if (first["recommendationId"] != result["recommendation"] or first["decisionId"] is not None
            or last["recommendationId"] is not None or not last["decisionId"]):
        raise ValueError("Approval or automatic decision identity mismatch")
    if (len(first["eventIds"]) != 4 or len(last["eventIds"]) != 5
            or sorted(first["eventIds"]) != sorted(result["manualReceipts"])):
        raise ValueError("Incorrect receipt identity or repeated ownership")
    old_events, new_events = map(lambda row: set(row["eventIds"]), (manual[0], automatic[0]))
    if len(old_events) != 4 or len(new_events) != 5 or len(old_events & new_events) != 3:
        raise ValueError("Unexpected movement overlap across the released and reacquired intervals")


if __name__ == "__main__":
    check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print("Verified unchanged release journals and ownership across three cutoffs")
