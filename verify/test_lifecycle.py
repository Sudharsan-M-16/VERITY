"""Worked examples and seeded, order-independent properties of the source-only model."""
import random
import unittest
from copy import deepcopy

from verify.compare_generated import reported_totals
from verify.compare_lifecycle import SCENARIO, equal, read
from verify.generated_lifecycle import counts, generate, independent
from verify.lifecycle import History, MAX, canonical, transport


STAGES = read(SCENARIO)
SAMPLE = {r["sourceEventId"]: r for s in STAGES for r in s["deliveries"]}
TENANT = "demo-merchant-01"


def history(rows):
    book = History(TENANT)
    for row in rows:
        book.receive(row)
    book.drain()
    return book


class LifecycleTest(unittest.TestCase):
    def test_generated_mirrors_and_independent_graphs_have_different_coverage(self):
        mirrored, varied = generate(), independent()
        self.assertEqual(counts(mirrored), (4, 1, 8, 24))
        for left, right in zip(mirrored[::2], mirrored[1::2]):
            self.assertNotEqual(left["tenant"], right["tenant"])
            self.assertEqual(left["seed"], right["seed"])
            self.assertEqual(counts([left, right])[0], 1)
        self.assertEqual(counts(varied), (8, 8, 8, 27))
        self.assertEqual(len({t["seed"] for t in varied}), len(varied))
        self.assertEqual(counts(mirrored + varied), (12, 9, 16, 51))

    def test_generated_reports_separate_missing_attribution_from_a_zero_delta(self):
        outcomes = {}
        for trial in independent():
            book = History(trial["tenant"])
            results = []
            for stage in trial["stages"]:
                for row in stage["deliveries"]:
                    book.receive(row)
                book.drain()
                projection = book.project()
                report = reported_totals(book, projection, "2026-12-02T00:00:00.000000+00:00")
                status, = report["payouts"]
                total = report["payouts"][status]
                self.assertEqual(sum(projection["balances"].values()), 0)
                self.assertEqual(bool(projection["owners"]), status == "MATCHED")
                results.append((status, total["observedMinor"], total["unresolvedAbsoluteDeltaMinor"]))
            outcomes[trial["seed"]] = results
        self.assertEqual(outcomes[11006][-1], ("AMBIGUOUS", None, None))
        self.assertEqual(outcomes[11008][-1][2], 1)
        self.assertEqual(outcomes[11013][-2][0], "MISSING_BANK")
        self.assertEqual(outcomes[11013][-1][0], "MATCHED")
        net = outcomes[11002][-3][1]
        reduced = outcomes[11002][-2][1]
        self.assertGreater(net, reduced)
        self.assertEqual(outcomes[11002][-2], ("AMOUNT_MISMATCH", reduced, net - reduced))
        self.assertEqual(outcomes[11002][-1], ("MATCHED", net, None))

    def test_worked_closing_snapshot_and_late_changes(self):
        book = history(STAGES[0]["deliveries"])
        first = book.project()
        frozen = deepcopy(first)
        self.assertEqual(first["balances"], {"SALES_REVENUE": -1425000, "BANK_CASH": 1048000,
                                           "PROCESSING_FEE_EXPENSE": 2000, "PROCESSOR_RECEIVABLE": 175000,
                                           "CHARGEBACK_EXPENSE": 100000, "SALES_RETURNS": 100000})
        self.assertEqual(16, len(first["journals"]))
        self.assertEqual(("WAITING", "CAPTURE"), book.states["PROCESSOR:ref-106"])
        self.assertEqual("MISSING_BANK", first["payouts"]["SET-103"]["status"])
        self.assertEqual("MISSING_PROCESSOR", first["payments"]["PAY-108"]["status"])
        self.assertEqual(-25000, first["payments"]["PAY-102"]["deltaMinor"])
        self.assertEqual(-25000, first["payouts"]["SET-102"]["deltaMinor"])
        self.assertEqual(100000, first["payments"]["PAY-105"]["excessDebitMinor"])
        for index, stage in enumerate(STAGES[1:]):
            for row in stage["deliveries"]:
                book.receive(row)
            book.drain()
            if index == 0:
                second = book.project()
                self.assertEqual(1, second["payments"]["PAY-105"]["excessDebitMinor"])
                self.assertEqual("MATCHED", second["payouts"]["SET-106"]["status"])
        final = book.project()
        self.assertEqual(first, frozen)
        self.assertEqual(25, len(final["journals"]))
        self.assertEqual(75000, final["balances"]["PROCESSOR_RECEIVABLE"])
        self.assertEqual(0, final["balances"]["CHARGEBACK_EXPENSE"])
        self.assertEqual("MATCHED", final["payments"]["PAY-105"]["status"])
        self.assertEqual("MATCHED", final["payouts"]["SET-103"]["status"])
        self.assertEqual("ECONOMIC_CONFLICT", final["payments"]["PAY-106"]["status"])
        self.assertEqual("INVALID_LIFECYCLE", final["payments"]["PAY-108"]["status"])
        self.assertEqual("BANK:BANK_SETTLEMENT:bank-107",
                         final["journals"]["BANK:BANK_REVERSAL:cb-107"]["reverses"])
        self.assertEqual(0, final["payouts"]["SET-107"]["observedNetMinor"])
        self.assertEqual({"SET-101", "SET-103"}, {v[0] for v in final["owners"].values()})

    def test_arrival_order_does_not_excuse_a_refund_dated_before_capture(self):
        refund = dict(SAMPLE["ref-106"], occurredAt="2026-11-19T09:00:00Z")
        book = history([refund])
        self.assertEqual(("WAITING", "CAPTURE"), book.states[transport(refund)])
        book.receive(SAMPLE["cap-106"])
        book.drain()
        self.assertEqual(("QUARANTINED", "INVALID_LIFECYCLE"), book.states[transport(refund)])
        self.assertEqual(1, len(book.project()["journals"]))

    def test_amount_agreement_without_attribution_does_not_assign_bank_credits(self):
        rows = STAGES[0]["deliveries"][:6]
        summary = history(rows).project()
        self.assertEqual(98000, summary["balances"]["BANK_CASH"])
        self.assertEqual(0, summary["balances"]["PROCESSOR_RECEIVABLE"])
        self.assertEqual(4, len(summary["owners"]))
        for link in (None, "wrong-declaration"):
            altered = rows[:-1] + [dict(rows[-1], relatedRecordRef=link)]
            current = history(altered).project()
            self.assertEqual(summary["balances"], current["balances"])
            self.assertIsNone(current["payouts"]["SET-101"]["observedNetMinor"])
            self.assertEqual("AMBIGUOUS", current["payouts"]["SET-101"]["status"])
            self.assertFalse(current["owners"])

    def test_transport_and_economic_identity_are_different(self):
        capture = SAMPLE["cap-101"]
        book = History(TENANT)
        delivery = book.receive(capture)
        self.assertEqual(202, delivery[1])
        self.assertEqual(200, book.receive(dict(capture, occurredAt="2026-11-19T14:30:00+05:30"))[1])
        for _ in range(2):
            self.assertEqual(409, book.receive(dict(capture, attributes={"note": "changed"}))[1])
        self.assertEqual(1, len(book.conflicts[delivery[0]]))
        book.receive(dict(capture, sourceEventId="new", attributes={"note": "retry"}))
        book.receive(dict(capture, sourceEventId="bad", amountMinor=1))
        book.drain()
        self.assertEqual(1, len(book.project()["journals"]))
        self.assertEqual(("DONE", "DUPLICATE_ECONOMIC_EFFECT"), book.states["PROCESSOR:new"])
        self.assertEqual(("QUARANTINED", "ECONOMIC_CONFLICT"), book.states["PROCESSOR:bad"])
        other = dict(capture, tenantId="other")
        with self.assertRaises(ValueError):
            book.receive(other)
        self.assertEqual(202, History("other").receive(other)[1])

    def test_permutations_preserve_effects_for_valid_noncompeting_claims(self):
        for seed in range(128):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                gross = rng.randint(100, MAX)
                fee, first, second, debit = [rng.randint(1, gross // 6) for _ in range(4)]
                net = gross - first - second - fee
                split = rng.randint(1, net - 1)
                rows = [dict(SAMPLE[key], amountMinor=value) for key, value in (
                    ("ord-101", gross), ("cap-101", gross), ("fee-101", fee),
                    ("decl-101", net), ("bank-101-a", split), ("bank-101-b", net - split))]
                rows.extend(dict(SAMPLE[key], paymentRef="PAY-101", payoutRef="SET-101",
                                 relatedRecordRef="cap-101", amountMinor=value)
                            for key, value in (("ref-105-a", first), ("ref-105-b", second), ("debit-105", debit)))
                rows.append(dict(SAMPLE["debit-return-105-a"], paymentRef="PAY-101", payoutRef="SET-101",
                                 amountMinor=debit))
                original = history(rows).project()
                self.assertEqual("MATCHED", original["payouts"]["SET-101"]["status"])
                self.assertEqual(8, len(original["owners"]))
                self.assertEqual(0, sum(original["balances"].values()))
                self.assertEqual(net, original["balances"]["BANK_CASH"])
                self.assertEqual(first + second, original["balances"]["SALES_RETURNS"])
                self.assertEqual(0, original["balances"]["PROCESSOR_RECEIVABLE"])
                rng.shuffle(rows)
                book = History(TENANT)
                for row in rows:
                    book.receive(row)
                    book.drain()
                    self.assertEqual((transport(row), 200, "DUPLICATE"), book.receive(row))
                self.assertEqual(original, book.project())

    def test_precision_and_invalid_inputs_fail_closed(self):
        capture = SAMPLE["cap-101"]
        for changes in (dict(amountMinor=True), dict(amountMinor=10.0), dict(amountMinor=MAX + 1),
                        dict(currency="USD"), dict(occurredAt="2026-01-01T00:00:00.0000001Z"),
                        dict(occurredAt="2026-01-01T00:00:00"), dict(sourceSequence=-1),
                        dict(paymentRef=None), dict(attributes={"raw": "invalid\x00char"})):
            with self.assertRaises(ValueError):
                canonical({**capture, **changes})
        book = history([dict(capture, amountMinor=MAX), dict(capture, sourceEventId="second",
                        sourceRecordId="another", paymentRef="another", amountMinor=MAX)])
        self.assertEqual(MAX * 2, book.project()["balances"]["PROCESSOR_RECEIVABLE"])
        for value in (True, 1.0):
            with self.assertRaises(ValueError):
                equal("amount", 1, value)
