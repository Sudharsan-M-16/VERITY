import random
import tempfile
import unittest
from pathlib import Path

from bench.generate import generate
from bench.run import read_verified
from verify.reference import evaluate
from verify.compare_payments import expected_payments
import json


class WorkloadProperties(unittest.TestCase):
    def test_seeded_shuffles_replays_and_independent_truth(self):
        for seed in range(64):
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


if __name__ == "__main__":
    unittest.main()
