import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verify.compare_grammar import compare, expected_counts
from verify.lifecycle import MAX, SOURCE
from verify.lifecycle_grammar import FUTURE, PAST, SEEDS, describe, reconstruct, trials


class GrammarTest(unittest.TestCase):
    def test_declared_corpus_and_replay_by_pair(self):
        inputs = trials()
        self.assertEqual(list(SEEDS), [trial["seed"] for trial in inputs])
        self.assertEqual(inputs[:2], trials(SEEDS[1]))
        self.assertEqual(inputs[-2:], trials(SEEDS[-2]))
        with self.assertRaises(ValueError):
            trials(SEEDS.stop)
        result = describe(inputs)
        self.assertEqual("3f22bbdb340c9bbda3e444d78e2ca883f59d90f0e7d0cc1426c105a9ff3aedd6", result["sha256"])
        self.assertEqual((128, 126, 397), (result["bodies"], result["stage_multisets"], result["stages"]))
        self.assertEqual({202, 200, 409}, set(result["http"]))
        self.assertTrue({"MISSING_BANK", "INVALID_LIFECYCLE", "AMBIGUOUS", "ECONOMIC_CONFLICT",
                         "STATUS_MISMATCH", "MATCHED"} <= result["decisions"].keys())
        self.assertGreater(result["owner_snapshots"], 0)

    def test_boundaries_include_outsize_aggregates_and_pending_work(self):
        inputs = trials()
        events = [row for t in inputs for stage in t["stages"] for row in stage["deliveries"]]
        self.assertEqual(set(SOURCE), {e["eventType"] for e in events})
        self.assertTrue({PAST, FUTURE} <= {e["occurredAt"] for e in events})
        self.assertTrue({1, 2**53 + 1, MAX} <= {e["amountMinor"] for e in events})
        self.assertGreater(max(abs(b) for t in inputs for _, _, view in reconstruct(t)
                               for b in view["balances"].values()), MAX)
        self.assertEqual(47 + 55 + 198,
                         sum(expected_counts(inputs[i:i + 2])["work_not_done"] for i in range(0, len(inputs), 2)))

    def test_failures_are_kept_for_both_tenants_and_sql(self):
        inputs = trials(SEEDS[0])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "observations.ndjson"
            path.write_text(json.dumps([{"seed": 0}, {"seed": 1, "pairInvariants": {}}]) + "\n")
            issues = compare(inputs, path)["failures"]
            self.assertEqual([730000, 730001], [issue["seed"] for issue in issues[:2]])
            self.assertEqual([730000, 730001], issues[2]["pair"])
            path.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "pair count"):
                compare(inputs, path)
