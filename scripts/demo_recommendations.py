"""Exercise durable split suggestions, overlap, stale replay and abstention on V12."""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.generate import event
from scripts.demo_adjustment import call, require, wait_for_receipts


def run(url):
    ref = "demo-recommendation-" + uuid4().hex[:10]
    rows = (
        event(ref + "-capture", "CAPTURE", "PROCESSOR", ref, 100, paymentRef=ref + "-pay"),
        event(ref + "-declaration", "PAYOUT_DECLARED", "PROCESSOR", ref, 100),
        event(ref + "-bank-a", "BANK_SETTLEMENT", "BANK", ref, 40),
        event(ref + "-bank-b", "BANK_SETTLEMENT", "BANK", ref, 60),
    )
    receipts = [call(url, "ingestor", "events", row, 202)["eventId"] for row in rows]
    wait_for_receipts(url, receipts)
    path = f"payouts/{ref}/recommendations"

    def suggest():
        return call(url, "analyst", path, {"recommendationId": str(uuid4()), "anchorId": receipts[1],
                    "expectedRuleVersion": 1, "candidateLimit": 6, "amountToleranceMinor": 0,
                    "timeToleranceMinutes": 0})

    first = suggest()
    require(first["outcome"]["status"] == "UNIQUE"
            and set(first["outcome"]["candidates"]) == set(receipts[2:]), "Split suggestion differs from fixture")
    require(first["recommendationId"] in suggest()["overlaps"], "Expected overlap between scoped suggestions")
    late = event(ref + "-late", "BANK_SETTLEMENT", "BANK", ref, 100)
    late_id = call(url, "ingestor", "events", late, 202)["eventId"]
    replayed = call(url, "auditor", path + "/" + first["recommendationId"] + "/replay")
    require(not replayed["current"] and replayed["outcome"] == first["outcome"], "Late evidence failed stale replay check")
    wait_for_receipts(url, [late_id])
    result = suggest()
    require(result["outcome"]["status"] == "AMBIGUOUS" and not result["outcome"]["candidates"],
            "Ambiguous alternatives must abstain")
    print(json.dumps({"payout": ref, "unique_candidates": 2, "overlap": True,
                      "historical_replay": "STALE", "late_outcome": "AMBIGUOUS"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    run(parser.parse_args().url)
