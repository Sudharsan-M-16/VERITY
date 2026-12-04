from datetime import datetime, timedelta, timezone
import random
import unittest

from simulator.match_preview import Item, Policy, preview


class MatchingPreviewTest(unittest.TestCase):
    def test_labeled_review_cases_and_permutation_invariance(self):
        time = datetime(2026, 12, 4, tzinfo=timezone.utc)

        def item(ref, amount, *, delay=0, tenant="t1", currency="INR", group="g1"):
            return Item(ref, tenant, group, amount, currency, time + timedelta(minutes=delay))

        policy = Policy(limit=4, amount_tolerance=1, time_tolerance_minutes=10)
        expected = [
            (item("anchor", 100), [item("whole", 100)], "UNIQUE", ("whole",)),
            (item("anchor", 100), [item("b", 60), item("a", 40)], "UNIQUE", ("a", "b")),
            (item("bank", 100), [item("payer-a", 30), item("payer-b", 69, delay=10)], "UNIQUE", ("payer-a", "payer-b")),
            (item("anchor", 100), [item("whole", 100), item("a", 40), item("b", 60)], "AMBIGUOUS", ()),
            (item("anchor", 100), [item("late", 100, delay=11)], "NO_MATCH", ()),
            (item("anchor", 100), [item("a", 100), item("a", 101)], "AMBIGUOUS_REFERENCE", ()),
            (item("anchor", 100), [item("foreign", 100, tenant="t2")], "NO_MATCH", ()),
            (item("anchor", 100), [item("unrelated", 100, group="g2")], "NO_MATCH", ()),
            (item("anchor", 100, currency="USD"), [item("a", 100, currency="USD")], "UNSUPPORTED_CURRENCY", ()),
            (item("anchor", 100), [item(str(index), 20) for index in range(5)], "CANDIDATE_LIMIT", ()),
        ]
        for seed in range(64):
            for anchor, candidates, status, refs in expected:
                with self.subTest(seed=seed, result=status, anchor=anchor.ref):
                    random.Random(seed).shuffle(candidates)
                    self.assertEqual((status, refs), preview(anchor, candidates, policy))

    def test_policy_rejects_unknown_version_and_unbounded_search(self):
        for config in ({"version": 2}, {"version": True}, {"limit": 13}, {"amount_tolerance": -1},
                       {"time_tolerance_minutes": 1441}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                Policy(**config)
