
import unittest
import io
from pathlib import Path
from tempfile import TemporaryDirectory

from bench.observation_spool import open_spool
from simulator.adapters import bank, merchant, processor
from simulator.golden import BANK, MERCHANT, PROCESSOR, TRUTH
from verify.reference import evaluate


class ReferenceTest(unittest.TestCase):
    def setUp(self):
        tenant = "demo-merchant-01"
        self.rows = [*merchant(MERCHANT, tenant), *processor(PROCESSOR, tenant), *bank(BANK, tenant)]

    def test_hand_calculated_golden_and_metamorphic_duplicate_reorder(self):
        expected = evaluate(self.rows)
        self.assertEqual(expected, evaluate([*reversed(self.rows), self.rows[1]]))
        self.assertEqual(expected["payouts"]["demo-batch"]["status"], TRUTH["payout_status"])
        self.assertEqual(len(expected["journals"]), TRUTH["journal_count"])
        self.assertEqual(expected["debit_positive_balances"]["PROCESSOR_RECEIVABLE"], TRUTH["receivable_minor"])
        self.assertEqual(expected["debit_positive_balances"]["BANK_CASH"], TRUTH["bank_minor"])
        self.assertEqual(expected["debit_positive_balances"]["PROCESSING_FEE_EXPENSE"], TRUTH["fees_minor"])

    def test_missing_source_movement_is_detectable_despite_balanced_journals(self):
        expected = evaluate(self.rows)["journals"]
        omitted = {key: journal for key, journal in expected.items() if journal["debit"] != "PROCESSING_FEE_EXPENSE"}
        self.assertTrue(omitted)
        with TemporaryDirectory() as directory, open_spool(Path(directory)) as spool:
            for key, journal in reversed(list(expected.items())):
                spool.insert("journals", key, journal)
            complete = spool.export(io.BytesIO())["canonical_sha256"]
            for key in expected.keys() - omitted.keys():
                spool.db.execute("DELETE FROM journals WHERE id=?", (key,))
            self.assertNotEqual(complete, spool.export(io.BytesIO())["canonical_sha256"])
        missing_fee = [row for row in self.rows if row["eventType"] != "PROCESSING_FEE"]
        with self.assertRaisesRegex(ValueError, "incomplete payout history"):
            evaluate(missing_fee)


if __name__ == "__main__":
    unittest.main()
