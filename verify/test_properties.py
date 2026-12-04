import json
import random
import tempfile
import unittest
from pathlib import Path

from bench.generate import event, generate
from bench.run import read_verified
from verify.reference import evaluate
from verify.compare_payments import expected_payments


class WorkloadProperties(unittest.TestCase):
    def test_seeded_shuffles_replays_and_independent_truth(self):
        for seed in range(128):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as temporary:
                folder = Path(temporary)
                generate(folder, count=12, seed=seed, batch_size=3)
                manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                events = read_verified(folder / "events.ndjson", manifest["event_sha256"])
                truth = read_verified(folder / "labels.ndjson", manifest["label_sha256"])
                expected = evaluate(events)
                self.assertEqual(4, len(expected["payouts"]))
                payments = expected_payments(events)
                self.assertEqual(12, len(payments))
                self.assertEqual({"MATCHED"}, {payment["status"] for payment in payments.values()})
                self.assertGreater(len(expected["journals"]), 24)
                for entry in truth:
                    actual = expected["payouts"][entry["payoutRef"]]
                    self.assertEqual(entry, {**{key: actual[key] for key in entry if key != "payoutRef"},
                                            "payoutRef": entry["payoutRef"]})
                reordered = events + events[::4]
                random.Random(seed).shuffle(reordered)
                self.assertEqual(expected, evaluate(reordered))
                self.assertEqual(0, sum(expected["debit_positive_balances"].values()))

    def test_adversarial_transport_conflicts_economic_aliases_and_missing_fees(self):
        for seed in range(128):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as temporary:
                folder = Path(temporary)
                generate(folder, count=5, seed=seed, batch_size=5)
                manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                events = read_verified(folder / "events.ndjson", manifest["event_sha256"])
                fee = next(event for event in events if event["eventType"] == "PROCESSING_FEE")
                with self.assertRaisesRegex(ValueError, "Conflicting transport identity"):
                    evaluate([*events, {**fee, "amountMinor": fee["amountMinor"] + 1}])
                with self.assertRaisesRegex(ValueError, "Economic duplicates are outside this workload"):
                    evaluate([*events, {**fee, "sourceEventId": fee["sourceEventId"] + "-redelivered"}])
                with self.assertRaisesRegex(ValueError, "incomplete payout history"):
                    evaluate([event for event in events if event is not fee])

    def test_exact_reference_absent_ambiguous_and_mismatched_candidates(self):
        for seed in range(128):
            with self.subTest(seed=seed):
                amount = random.Random(seed).randrange(1, 2**63 - 1)
                order = event("order", "ORDER_CREATED", "MERCHANT", None, amount, paymentRef="p", orderRef="order")
                capture = event("capture", "CAPTURE", "PROCESSOR", "batch", amount, paymentRef="p", orderRef="order")
                other = {**capture, "sourceRecordId": "other", "sourceEventId": "other"}
                self.assertEqual("MATCHED", expected_payments([capture, order])["p"]["status"])
                self.assertEqual("PENDING", expected_payments([order, {**other, "paymentRef": "different"}])["p"]["status"])
                self.assertEqual("STATUS_MISMATCH", expected_payments([order, {**capture, "orderRef": "different"}])["p"]["status"])
                mismatch = expected_payments([order, {**capture, "amountMinor": amount + 1}])["p"]
                self.assertEqual(("AMOUNT_MISMATCH", 1), (mismatch["status"], mismatch["deltaMinor"]))
                ambiguous = expected_payments([other, order, capture])["p"]
                self.assertEqual(("AMBIGUOUS", None), (ambiguous["status"], ambiguous["observedMinor"]))

    def test_oracle_rejects_multi_tenant_export_with_overlapping_refs(self):
        order = event("order", "ORDER_CREATED", "MERCHANT", None, 10, paymentRef="p", orderRef="order")
        with self.assertRaisesRegex(ValueError, "single tenant"):
            expected_payments([order, {**order, "tenantId": "demo-merchant-02"}])


if __name__ == "__main__":
    unittest.main()
