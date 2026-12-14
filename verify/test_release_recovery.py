"""Cross-check related release drill exports without requiring a Docker daemon."""
import json
from pathlib import Path
import unittest

from bench.tenant_evidence import validate_pressure


BASE = Path(__file__).resolve().parents[1] / "docs/evidence"


class ReleaseRecovery(unittest.TestCase):
    revision = "f429cd5"
    pin_line = 2

    def read(self, label):
        return json.loads((BASE / f"{self.revision}-{label}.json").read_bytes())

    def test_release_images_and_invariants(self):
        browser = self.read("browser")
        restored = self.read("restore")
        trial = self.read("pressure")
        recovery = (BASE / f"{self.revision}-recovery.txt").read_text(encoding="utf-8").splitlines()
        pins = json.loads(recovery[self.pin_line])
        self.assertEqual(pins["revision"], browser["revision"])
        self.assertEqual(pins["revision"], trial["release_revision"])
        self.assertEqual(pins["postgres"], restored["databaseImage"])
        self.assertEqual(pins["image"], restored["applicationImage"])
        self.assertEqual(dict(line.split("|") for line in browser["release-images"]),
                         dict.fromkeys(["migrate", "worker", "api"], pins["image"]))
        expected = {"db-1": pins["postgres"], "migrate-1": pins["image"], "api-1": pins["image"]}
        for index in range(trial["configuration"]["workers"]):
            expected[f"worker-{index+1}"] = pins["image"]
        self.assertEqual(trial["release_images"], expected)
        for checks in [trial["invariant_counts"], browser["sql-invariants"], restored["sqlInvariants"]]:
            self.assertEqual(len(set(checks)), 8)
            self.assertTrue(all(line.endswith("|0") for line in checks))
        self.assertEqual(sum(line.endswith("SQL 8/8") for line in recovery), 12)

    def test_logical_restore_includes_governance(self):
        restored = self.read("restore")
        self.assertEqual(restored["applicationHealth"], "UP")
        self.assertEqual(restored["source"], self.read("browser")["project"] + "-db-1")
        rows = {t["relation"]: t["rows"] for t in restored["tables"]}
        self.assertEqual(len(rows), 44)
        for key in ("source_events", "ledger_accounts", "journals", "journal_lines", "payout_resolution_reviews",
                    "shortfall_reversal_proposals", "shortfall_reversal_approvals", "payout_allocation_releases"):
            self.assertGreater(rows[key], 0)

    def test_pagination_and_pressure(self):
        pages = self.read("browser")["browser"]["pagination"]
        self.assertEqual(len({p["resource"] for p in pages}), 9)
        self.assertEqual(sum(p["foreignEmpty"] and p["continuation"] and p["rows"] >= 2 for p in pages), 6)
        self.assertTrue(all(p["overflow"] == 400 for p in pages))
        self.assertEqual(sum(p["invalidCursor"] == 400 for p in pages), 6)
        trial = self.read("pressure")
        report = trial["results"]
        validate_pressure(trial["configuration"], report["pool_pressure"], report["tenants"])
        for row in trial["progress"]:
            tenant = report["tenants"][row["tenant"]]
            self.assertEqual(row["done"], tenant["accepted"])
            self.assertEqual(row["durable"]["journals"], tenant["verified_journals"])
            self.assertEqual(row["durable"]["facts"], tenant["events"])
            self.assertEqual(tenant["outage"]["storage_503"], tenant["outage"]["verified_retries"])


class SuccessorRecovery(ReleaseRecovery):
    revision = "89dbb39"
    pin_line = 6

    def test_bound_candidate(self):
        browser = self.read("browser")
        report = self.read("regression")
        self.assertEqual(browser["revision"], report["metadata"]["component"]["version"])
        self.assertEqual(browser["image"], self.read("restore")["applicationImage"])
        self.assertEqual(browser["database"], self.read("restore")["databaseImage"])
        self.assertEqual(len(browser["tenant-reads"]), 55)
        for check in browser["tenant-reads"]:
            self.assertEqual(check["expected"], check["status"], check)
        self.assertEqual(len(browser["route-checks"]), 63)
        self.assertEqual(len(self.read("bom")["components"]), 219)
        self.assertEqual(self.read("bom")["components"], self.read_previous_components())

    @staticmethod
    def read_previous_components():
        return json.loads((BASE / "c562bde-bom.json").read_bytes())["components"]
