import json
import random
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from pathlib import Path

from bench.generate import event, generate
from bench.multitenant import partition
from bench.run import read_verified, run
from verify.disk_workload_oracle import digest_workload, label_for_tenant
from verify.reference import evaluate, evaluate_by_tenant
from verify.compare_payments import expected_payments


class WorkloadProperties(unittest.TestCase):
    def test_recovery_retries_an_interrupted_batch_and_counts_durable_duplicates(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            generate(folder, count=1, seed=52, batch_size=5)
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            rows = read_verified(folder / "events.ndjson", manifest["event_sha256"])
            truth = evaluate(rows)
            replies = [{"eventId": f"id:{row['sourceEventId']}",
                        "disposition": "DUPLICATE" if i == 0 else "ACCEPTED"}
                       for i, row in enumerate(rows)]
            payouts = {key: {**value, "allocatedEventIds": [f"id:{rid}" for rid in value["allocated"]]}
                       for key, value in truth["payouts"].items()}
            def observed(_container, _distro, _seed, spool, _deadline, _tenant, probe):
                self.assertIs(probe, False)
                for row, reply in zip(rows, replies, strict=True):
                    spool.observe(dict(kind="receipt", eventId=reply["eventId"], source=row["source"],
                                       sourceEventId=row["sourceEventId"], status="DONE"))
                for ref, details in payouts.items():
                    spool.observe(dict(kind="payout", ref=ref, details=details))
                for key, journal in truth["journals"].items():
                    spool.observe(dict(kind="journal", economicEffectKey=key, eventId=replies[0]["eventId"], **journal))
            error = HTTPError("http://127.0.0.1", 503, "storage unavailable", {}, None)
            with patch("bench.run.request", side_effect=[error, (200, replies)]) as submit, \
                    patch("bench.run.database_state.collect", side_effect=observed), \
                    patch("bench.run.time.sleep"), patch("builtins.print"):
                run("http://127.0.0.1", folder, folder, 1, 64, "fixture", resume=True)
                self.assertEqual(submit.call_args_list[0], submit.call_args_list[1])
            report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
            self.assertEqual((len(rows) - 1, 1, 1),
                             (report["new_receipts"], report["replayed_receipts"], report["http_503_retries"]))
            self.assertNotIn("accepted_events_per_second", report)
            with patch("bench.run.request", return_value=(200, replies)), self.assertRaisesRegex(
                    RuntimeError, "Unexpected workload disposition"):
                run("http://127.0.0.1", folder, folder, 1, 64, "fixture")

    def test_partitioned_oracle_checks_balanced_and_dominant_labels(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for topology, payout_counts in [("balanced", [10, 10]), ("dominant", [18, 2])]:
                with self.subTest(topology=topology):
                    generate(folder, count=100, seed=52, batch_size=5, topology=topology)
                    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                    rows = read_verified(folder / "events.ndjson", manifest["event_sha256"])
                    labels = read_verified(folder / "labels.ndjson", manifest["label_sha256"])
                    observed = evaluate_by_tenant(rows)
                    _, partitions = partition(folder, folder / "partitioned")
                    for tenant, metadata in partitions.items():
                        result = digest_workload(folder / "partitioned" / tenant / "input", folder, tenant)
                        self.assertEqual(metadata["payout_count"], result["verified_payouts"])
                    with self.assertRaisesRegex(ValueError, "different tenant"):
                        label_for_tenant(labels[0], "outside-fixture")
                    self.assertEqual(payout_counts, [len(result["payouts"]) for result in observed.values()])
                    self.assertEqual(len(rows), sum(manifest["tenant_event_counts"].values()))
                    for label in labels:
                        truth = observed[label["tenantId"]]["payouts"][label["payoutRef"]]
                        self.assertEqual({key: truth[key] for key in truth if key != "allocated"},
                                         {key: value for key, value in label.items() if key not in {"tenantId", "payoutRef"}})
                    for result in observed.values():
                        self.assertEqual(0, sum(result["debit_positive_balances"].values()))

    def test_tenants_can_reuse_identical_event_and_effect_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            generate(folder, count=5, seed=3, batch_size=5)
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            rows = read_verified(folder / "events.ndjson", manifest["event_sha256"])
            clone = [dict(row, tenantId="demo-merchant-02") for row in reversed(rows)]
            partitioned = evaluate_by_tenant(rows + clone)
            self.assertEqual({"demo-merchant-01", "demo-merchant-02"}, partitioned.keys())
            self.assertEqual(partitioned["demo-merchant-01"], partitioned["demo-merchant-02"])

    def test_changed_ndjson_bytes_fail_checksum_before_admission(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.ndjson"
            path.write_bytes(b'{"synthetic":true}\n')
            with self.assertRaisesRegex(RuntimeError, "Checksum mismatch"):
                read_verified(path, "0" * 64)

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
