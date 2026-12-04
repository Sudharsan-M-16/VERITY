"""Verify the final exact-reference projection independently of payout journals."""
import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.reference import identities


def expected_payments(events):
    groups = defaultdict(lambda: {"ORDER_CREATED": [], "CAPTURE": []})
    for event in identities(events).values():
        kind = event["eventType"]
        if kind in {"ORDER_CREATED", "CAPTURE"}:
            groups[event["paymentRef"]][kind].append(event)
    expected = {}
    for ref, group in groups.items():
        orders, captures = group["ORDER_CREATED"], group["CAPTURE"]
        order = orders[0] if len(orders) == 1 else None
        capture = captures[0] if len(captures) == 1 else None
        intended = order["amountMinor"] if order else None
        observed = capture["amountMinor"] if capture else None
        delta = observed - intended if intended is not None and observed is not None else None
        if len(orders) > 1 or len(captures) > 1:
            status = "AMBIGUOUS"
        elif order is None or capture is None:
            status = "PENDING"
        elif capture.get("orderRef") not in (None, order["orderRef"]):
            status = "STATUS_MISMATCH"
        elif delta:
            status = "AMOUNT_MISMATCH"
        else:
            status = "MATCHED"
        expected[ref] = {"paymentRef": ref, "status": status, "expectedMinor": intended,
                         "observedMinor": observed, "deltaMinor": delta}
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workload", type=Path)
    parser.add_argument("actual", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.workload / "manifest.json").read_text(encoding="utf-8"))
    data = (args.workload / "events.ndjson").read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest["event_sha256"]:
        raise SystemExit("Input checksum mismatch")
    expected = expected_payments(map(json.loads, data.splitlines()))
    with args.actual.open(encoding="utf-8-sig") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    actual = {row["paymentRef"]: row for row in rows}
    if len(actual) != len(rows) or actual != expected:
        raise SystemExit("Exact-reference payment projection differs from workload oracle")
    print(json.dumps({"verified_payment_projections": len(actual)}))
