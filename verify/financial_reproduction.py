"""Reconcile the recorded fa79a57 seed-81 observations offline, without a running service."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bench.generate import generate
from verify.compare_payments import compare_disk
from verify.disk_workload_oracle import actual_digest, digest_workload
from verify.workload_input import verified_rows


EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence"


def reproduce():
    record = json.loads((EVIDENCE / "fa79a57-financial.json").read_text(encoding="utf8"))
    smoke = record["smoke"]
    observed = EVIDENCE / "fa79a57-smoke"
    for name in ("canonical.json", "payment-projection.ndjson", "receipt-latency-ns.txt"):
        if hashlib.sha256((observed / name).read_bytes()).hexdigest() != smoke["offline_observations"]["sha256"][name]:
            raise ValueError(f"Observed file differs from the recorded export: {name}")
    state = observed / "canonical.json"
    with TemporaryDirectory(prefix="verity-seed81-") as directory:
        work = Path(directory)
        generate(work, count=20, seed=81, batch_size=5)
        manifest = json.loads((work / "manifest.json").read_text(encoding="utf8"))
        if manifest != smoke["manifest"] or sum(manifest["source_counts"].values()) != smoke["accepted"]:
            raise ValueError("Recreated workload, labels or event totals differ")
        expected = digest_workload(work, work)
        if any(expected[key] != smoke[key] for key in ("verified_journals", "verified_payouts", "canonical_sha256")):
            raise ValueError("Financial result differs from the recorded smoke measurement")
        if actual_digest(state) != expected["canonical_sha256"]:
            raise ValueError("Observed postings, balances or allocations differ from independent expectations")
        events = verified_rows(work / "events.ndjson", manifest["event_sha256"])
        with (observed / "payment-projection.ndjson").open(encoding="utf8") as rows:
            payments = compare_disk(events, (json.loads(row) for row in rows), work)
        if payments != smoke["verified_payment_projections"] or payments != manifest["logical_payments"]:
            raise ValueError("Payment projection count differs")

    # Show how the residual is explained by one open payout, independently
    # of the canonical serializer. All amounts in this fixture are INR paise.
    facts = json.loads(state.read_text(encoding="utf8"))
    totals = defaultdict(int)
    for entry in facts["journals"].values():
        amount = entry["amountMinor"]
        if entry["currency"] != "INR" or type(amount) is not int or amount <= 0:
            raise ValueError("Invalid journal magnitude or currency")
        totals[entry["debit"]] += amount
        totals[entry["credit"]] -= amount
    if dict(totals) != facts["debit_positive_balances"] or sum(totals.values()):
        raise ValueError("Journal lines do not reproduce the observed balances")
    differences = {ref: p["observedNetMinor"] - p["expectedNetMinor"]
                   for ref, p in facts["payouts"].items() if p["observedNetMinor"] != p["expectedNetMinor"]}
    if differences != {"bench-81-1": -150} or totals["PROCESSOR_RECEIVABLE"] != 150:
        raise ValueError("Unresolved payout does not explain the receivable")

    latencies = sorted(int(x) for x in (observed / "receipt-latency-ns.txt").read_text(encoding="ascii").splitlines())
    if len(latencies) != smoke["receipt_samples"] or len(latencies) != smoke["accepted"] or latencies[0] < 0:
        raise ValueError("Expected one nonnegative receipt latency per single-event request")
    percentiles = {f"p{p}_ms": round(latencies[(p * len(latencies) + 99) // 100 - 1] / 1e6, 3)
                   for p in (50, 95, 99)}
    if percentiles != smoke["receipt_latency"]:
        raise ValueError("Receipt percentiles differ from the ordered observations")
    return {"application": record["application"], "payments": payments, "journals": len(facts["journals"]),
            "payouts": len(facts["payouts"]), "differences_minor": differences,
            "debit_positive_minor": dict(totals), "receipt_latency": percentiles,
            "canonical_sha256": expected["canonical_sha256"]}


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2))
