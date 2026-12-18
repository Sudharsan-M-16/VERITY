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
            with patch("scripts.site_finance.secrets.randbelow", return_value=249) as jitter:
                ids, _, stats = admit(59000,None,keys,lambda _:["2"],rows)
            jitter.assert_called_once_with(500)
            pause.assert_called_once_with(2.25)
            self.assertEqual(ids,["a","b"])
            self.assertEqual([c.args[-1] for c in send.call_args_list], [rows[i] for i in (0,1,1,0,1)])
            self.assertEqual(stats["new"],2)
            self.assertEqual(stats["pressureRetries"],1)
            self.assertEqual(stats["verified_replays"],2)

    def test_signed_retry_keeps_the_document_renews_the_nonce_and_waits_past_the_minimum(self):
        from scripts import site_finance as finance
        event = {'source':'PROCESSOR', 'sourceEventId':'retry-1'}
        producers = {'PROCESSOR': ('lab', b'synthetic')}
        busy = Mock(status=429)
        busy.read.return_value = b'{"code":"QUEUE_PRESSURE","correlationId":"00000000-0000-4000-8000-000000000001"}'
        busy.getheader.return_value = '2'
        accepted, duplicate = Mock(status=202), Mock(status=200)
        accepted.read.return_value = duplicate.read.return_value = b'{"eventId":"00000000-0000-4000-8000-000000000002"}'
        with patch.object(finance,'HTTPSConnection') as make, patch.object(finance.time,'sleep') as wait:
            conn = make.return_value
            conn.getresponse.side_effect = [busy, busy, accepted, duplicate]
            with patch.object(finance.secrets, 'randbelow', side_effect=[0, 499]):
                ids, _, counts = finance.admit(1, None, producers, lambda _: ['1'], [event])
            self.assertEqual(ids,['00000000-0000-4000-8000-000000000002'])
            self.assertEqual(counts['pressureRetries'],2)
            self.assertEqual([call.args[0] for call in wait.call_args_list], [2.001, 2.5])
            calls = conn.request.call_args_list
            self.assertEqual(len({call.args[2] for call in calls}),1)
            self.assertEqual(len({call.args[3]['X-Verity-Nonce'] for call in calls}),4)
            self.assertEqual(len({call.args[3]['X-Verity-Signature'] for call in calls}),4)
            wait.reset_mock()
            conn.getresponse.side_effect = [Mock(status=503)]
            with self.assertRaisesRegex(RuntimeError,'HTTP 503'):
                finance.admit(1, None, producers, lambda _: ['1'], [event])
            wait.assert_not_called()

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
