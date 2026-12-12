from contextlib import closing
import sqlite3
import unittest

from verify.disk_workload_oracle import populate
from verify.reference import evaluate


def event(kind, amount):
    source = {"BANK_SETTLEMENT": "BANK", "ORDER_CREATED": "MERCHANT"}.get(kind, "PROCESSOR")
    return dict(tenantId="tenant", source=source, eventType=kind, sourceEventId=kind,
                sourceRecordId=kind, payoutRef="p", currency="INR", amountMinor=amount)


def on_disk_path(rows):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE intake(source, delivery, kind, record, payout, body)")
        return populate(db, rows)


class WorkloadMoneyTest(unittest.TestCase):
    def test_invalid_money_rejected_before_delivery_dedup(self):
        valid = event("ORDER_CREATED", 1)
        for key, value in (("amountMinor", True), ("amountMinor", 1.0), ("amountMinor", "1"),
                           ("currency", "USD"), ("currency", None), ("source", "BANK")):
            for oracle in (evaluate, on_disk_path):
                with self.subTest(oracle=oracle.__name__, key=key, value=value):
                    with self.assertRaisesRegex(ValueError, "canonical INR|Unsupported workload"):
                        oracle([valid, {**valid, key: value}])

    def test_reject_wrong_sign_and_overflow(self):
        for kind in ("CAPTURE", "PROCESSING_FEE", "REFUND", "PAYOUT_DECLARED", "BANK_SETTLEMENT", "ORDER_CREATED"):
            for amount in (-2**63, -1, 0, 2**63):
                if amount == 0 and kind == "PAYOUT_DECLARED":
                    continue
                for oracle in (evaluate, on_disk_path):
                    with self.subTest(kind=kind, amount=amount, oracle=oracle.__name__):
                        with self.assertRaisesRegex(ValueError, "signed 64-bit"):
                            oracle([event(kind, amount)])

    def test_zero_net_declaration_and_largest_credit(self):
        top = 2**63 - 1
        rows = [event("CAPTURE", top), event("REFUND", top), event("PAYOUT_DECLARED", 0),
                event("BANK_SETTLEMENT", 1)]
        self.assertEqual(sum(on_disk_path(rows).values()), 4)
        result = evaluate(rows)
        self.assertEqual(result["debit_positive_balances"]["PROCESSOR_RECEIVABLE"], -1)
        self.assertEqual(result["payouts"]["p"], dict(status="AMOUNT_MISMATCH", expectedNetMinor=0,
                                                     observedNetMinor=1, deltaMinor=1, allocated=[]))
