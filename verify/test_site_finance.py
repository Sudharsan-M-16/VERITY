import unittest
from datetime import date
from unittest.mock import Mock, patch

from simulator.product import examples
from scripts.site_finance import product_demo

from scripts.site_finance import QueuePressure, admit, check_lines, fixture


class SiteFinanceTest(unittest.TestCase):
    @staticmethod
    def pressure():
        response = Mock()
        response.getheader.return_value = "2"
        response.read.return_value = b'{"code":"QUEUE_PRESSURE","correlationId":"00000000-0000-4000-8000-000000000001"}'
        return QueuePressure(response)

    def test_signed_client_retries_only_the_deferred_row_and_preserves_acknowledgements(self):
        rows = fixture("retry")[:2]
        keys = {r["source"]: object() for r in rows}
        with patch("scripts.site_finance.submit") as send, patch("scripts.site_finance.time.sleep") as pause:
            send.side_effect = [(202,"a"), self.pressure(), (202,"b"), (200,"a"), (200,"b")]
            ids, _, stats = admit(59000,None,keys,lambda _:["2"],rows)
            pause.assert_called_once_with(2)
            self.assertEqual(ids,["a","b"])
            self.assertEqual([c.args[-1] for c in send.call_args_list], [rows[i] for i in (0,1,1,0,1)])
            self.assertEqual(stats["new"],2)
            self.assertEqual(stats["pressureRetries"],1)
            self.assertEqual(stats["verified_replays"],2)

    def test_client_stops_on_persistent_pressure_or_an_unknown_outcome(self):
        rows = fixture("retry")[:1]
        keys = {rows[0]["source"]: object()}
        with patch("scripts.site_finance.submit") as send, patch("scripts.site_finance.time.sleep") as pause:
            send.side_effect = self.pressure()
            with self.assertRaises(QueuePressure):
                admit(59000,None,keys,None,rows)
            self.assertEqual(send.call_count,6)
            self.assertEqual(pause.call_count,5)
            send.reset_mock()
            send.side_effect = TimeoutError()
            with self.assertRaises(TimeoutError):
                admit(59000,None,keys,None,rows)
            send.assert_called_once()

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
