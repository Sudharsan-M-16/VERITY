"""Exercise a split settlement, exclusive approval, late evidence and historical replay."""

import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.generate import event
from scripts.demo_adjustment import call, require, wait_for_receipts


def run(url, call=call, actors=("analyst","reviewer")):
    ref = "demo-recommendation-" + uuid4().hex[:10]
    rows = (
        event(ref + "-capture", "CAPTURE", "PROCESSOR", ref, 100, paymentRef=ref + "-pay"),
        event(ref + "-declaration", "PAYOUT_DECLARED", "PROCESSOR", ref, 100),
        event(ref + "-bank-a", "BANK_SETTLEMENT", "BANK", ref, 40),
        event(ref + "-bank-b", "BANK_SETTLEMENT", "BANK", ref, 60),
    )
    receipts = [call(url, "ingestor", "events", row, 202)["eventId"] for row in rows]
    wait_for_receipts(url, receipts, call)
    path = f"payouts/{ref}/recommendations"

    def suggest():
        return call(url, "analyst", path, {"recommendationId": str(uuid4()), "anchorId": receipts[1],
                    "expectedRuleVersion": 1, "candidateLimit": 6, "amountToleranceMinor": 0,
                    "timeToleranceMinutes": 0})

    first = suggest()
    require(first["outcome"]["status"] == "UNIQUE"
            and set(first["outcome"]["candidates"]) == set(receipts[2:]), "Split suggestion differs from fixture")
    competing = suggest()
    require(first["recommendationId"] in competing["overlaps"], "Expected overlap between scoped suggestions")
    approval_path = path + "/" + first["recommendationId"] + "/approval"
    approval_request = {"expectedRuleVersion": first["ruleVersion"], "scopeDigest": first["scopeDigest"],
                        "note": "Synthetic split agrees with the declaration and capture"}
    approval = call(url, "reviewer", approval_path, approval_request)
    require(actors[0] != actors[1] and (approval["maker"], approval["reviewer"]) == actors,
            "Expected two independent actors")
    require(sorted((m["eventType"], m["amountMinor"]) for m in approval["movements"]) ==
            [("BANK_SETTLEMENT", 40), ("BANK_SETTLEMENT", 60), ("CAPTURE", 100), ("PAYOUT_DECLARED", 100)],
            "Approval ownership differs from worked fixture")
    require(call(url, "reviewer", approval_path, approval_request) == approval, "Retry changed the committed approval")
    call(url, "reviewer", path + "/" + competing["recommendationId"] + "/approval", approval_request, 409)
    late = event(ref + "-late", "BANK_SETTLEMENT", "BANK", ref, 100)
    late_id = call(url, "ingestor", "events", late, 202)["eventId"]
    replayed = call(url, "auditor", path + "/" + first["recommendationId"] + "/replay")
    require(not replayed["current"] and replayed["outcome"] == first["outcome"], "Late evidence failed stale replay check")
    wait_for_receipts(url, [late_id], call)
    result = suggest()
    require(result["outcome"]["status"] == "AMBIGUOUS" and not result["outcome"]["candidates"],
            "Ambiguous alternatives must abstain")
    require(call(url, "auditor", approval_path) == approval, "Late evidence changed approved ownership")
    print(json.dumps({"payout": ref, "approved_recommendation_id": first["recommendationId"],
                      "ambiguous_recommendation_id": result["recommendationId"],
                      "declaration_receipt": receipts[1], "late_bank_receipt": late_id,
                      "unique_candidates": 2, "overlap": True,
                      "approved_movements": len(approval["movements"]), "competing_approval": 409,
                      "historical_replay": "STALE", "late_outcome": "AMBIGUOUS"}, indent=2))
    return ref, late_id, first["recommendationId"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    run(parser.parse_args().url)
