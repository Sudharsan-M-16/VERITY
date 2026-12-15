"""Both modern rollback targets and legacy reports preserve the cutoff."""
import unittest

from verify.report_restore import check_history


class ReportRestoreTest(unittest.TestCase):
    def test_history_contract(self):
        legacy = "0b11d3d775b340a517a60f0af9fcb800100391b7"
        previous = "fa79a57903805060b926f9da59424b091baf7d2f"
        totals = {"asOf": "2026-12-01T00:00:00Z", "minor": 901}
        digest = "a" * 64
        complete = dict(totals, csvSha256=digest)
        check_history(totals, totals, digest, legacy)
        check_history(complete, totals, digest, previous)
        with self.assertRaisesRegex(RuntimeError, "export"):
            check_history(totals, totals, digest, previous)
        for revision in (legacy, previous):
            with self.subTest(revision=revision):
                with self.assertRaisesRegex(RuntimeError, "export"):
                    check_history(complete, totals, "b" * 64, revision)
                with self.assertRaisesRegex(RuntimeError, "totals"):
                    check_history(dict(complete, minor=902), totals, digest, revision)
