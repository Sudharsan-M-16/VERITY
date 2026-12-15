import unittest
from datetime import date
from unittest.mock import patch

from simulator.product import examples
from scripts.site_finance import product_demo

from scripts.site_finance import check_lines, fixture


class SiteFinanceTest(unittest.TestCase):
    def test_identity_and_references_survive_replay_and_change_for_new_batch(self):
        first = fixture("smoke")
        self.assertEqual(first, fixture("smoke"))
        self.assertEqual(first[1]["sourceRecordId"], first[2]["relatedRecordRef"])
        self.assertEqual(first[0]["paymentRef"], first[1]["paymentRef"])
        self.assertEqual(first[-1]["payoutRef"], first[3]["payoutRef"])
        for field in ("sourceEventId", "sourceRecordId", "paymentRef", "payoutRef"):
            original = {row[field] for row in first if row.get(field)}
            self.assertTrue(original.isdisjoint(row.get(field) for row in fixture("second")))
        with self.assertRaises(RuntimeError):
            fixture("invalid batch")

    def test_recorded_order_anchors_later_demo_replays(self):
        with patch("scripts.site_finance.connection") as connect, \
                patch("scripts.site_finance.admit", return_value=([], "", {})) as admit, \
                patch("verify.product_fixture.verify", return_value={}):
            connect.return_value = (lambda sql: ["2024-02-01"], None, {})
            result = product_demo(None, 58920)
        self.assertEqual(result["through"], "2024-03-01")
        rows, payments, payouts = examples(date(2024, 3, 1))
        self.assertEqual(admit.call_args.args[-1], rows)
        self.assertEqual(len({(r["source"], r["sourceEventId"]) for r in rows}), len(rows))
        self.assertEqual({r["currency"] for r in rows}, {"INR"})
        self.assertEqual(len({r["occurredAt"][:10] for r in rows}), 30)
        self.assertEqual(len(rows), 186)
        self.assertEqual(len(payouts), len(payments))
        self.assertEqual(set(payouts.values()),
                         {"AMBIGUOUS", "MATCHED", "PENDING", "AMOUNT_MISMATCH", "MISSING_BANK"})

    def test_balanced_wrong_postings_fail(self):
        ids = ["order", "capture", "fee", "payout", "bank"]
        lines = [
            "capture|INR|DEBIT|PROCESSOR_RECEIVABLE|100000",
            "capture|INR|CREDIT|SALES_REVENUE|100000",
            "fee|INR|DEBIT|PROCESSING_FEE_EXPENSE|2000",
            "fee|INR|CREDIT|PROCESSOR_RECEIVABLE|2000",
            "bank|INR|DEBIT|BANK_CASH|98000",
            "bank|INR|CREDIT|PROCESSOR_RECEIVABLE|98000",
        ]
        check_lines(lines[::-1], ids)
        for old, new in [("fee|", "payout|"), ("98000", "98001"), ("INR", "USD"),
                         ("BANK_CASH", "PROCESSING_FEE_EXPENSE")]:
            with self.subTest(change=old), self.assertRaises(RuntimeError):
                check_lines([line.replace(old, new) for line in lines], ids)
