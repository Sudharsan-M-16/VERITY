import unittest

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
