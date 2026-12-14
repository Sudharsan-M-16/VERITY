"""Cross-check related release drill exports without requiring a Docker daemon."""
import json
from pathlib import Path
import unittest

from bench.tenant_evidence import validate_pressure


BASE = Path(__file__).resolve().parents[1] / "docs/evidence"


def read(label):
    return json.loads((BASE / f"f429cd5-{label}.json").read_bytes())


class ReleaseRecovery(unittest.TestCase):
    def test_release_images_and_invariants(self):
        browser = read("browser")
        restored = read("restore")
        trial = read("pressure")
        recovery = (BASE / "f429cd5-recovery.txt").read_text(encoding="utf-8").splitlines()
        pins = json.loads(recovery[2])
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
        restored = read("restore")
        self.assertEqual(restored["applicationHealth"], "UP")
        self.assertEqual(restored["source"], read("browser")["project"] + "-db-1")
        rows = {t["relation"]: t["rows"] for t in restored["tables"]}
        self.assertEqual(len(rows), 44)
        for key in ("source_events", "ledger_accounts", "journals", "journal_lines", "payout_resolution_reviews",
                    "shortfall_reversal_proposals", "shortfall_reversal_approvals", "payout_allocation_releases"):
            self.assertGreater(rows[key], 0)

    def test_pagination_and_pressure(self):
        pages = read("browser")["browser"]["pagination"]
        self.assertEqual(len({p["resource"] for p in pages}), 9)
        self.assertEqual(sum(p["foreignEmpty"] and p["continuation"] and p["rows"] >= 2 for p in pages), 6)
        self.assertTrue(all(p["overflow"] == 400 for p in pages))
        self.assertEqual(sum(p["invalidCursor"] == 400 for p in pages), 6)
        trial = read("pressure")
        report = trial["results"]
        validate_pressure(trial["configuration"], report["pool_pressure"], report["tenants"])
        for row in trial["progress"]:
            tenant = report["tenants"][row["tenant"]]
            self.assertEqual(row["done"], tenant["accepted"])
            self.assertEqual(row["durable"]["journals"], tenant["verified_journals"])
            self.assertEqual(row["durable"]["facts"], tenant["events"])
            self.assertEqual(tenant["outage"]["storage_503"], tenant["outage"]["verified_retries"])
