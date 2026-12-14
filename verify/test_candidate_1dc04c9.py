"""Check the complete relationship between the candidate and its live gate exports."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from bench.tenant_evidence import validate_pressure


BASE = Path(__file__).resolve().parents[1] / "docs/evidence"


def read(name):
    return json.loads((BASE / ("1dc04c9-" + name + ".json")).read_bytes())


class CandidateTest(unittest.TestCase):
    def setUp(self):
        self.report = read("regression")
        self.image = dict((p["name"], p["value"]) for p in self.report["metadata"]["properties"])["verity:image"]

    def test_verified_artifacts(self):
        bom = (BASE / "1dc04c9-bom.json").read_bytes()
        self.assertEqual(sha256(bom).hexdigest(), self.report["bom_sha256"])
        self.assertEqual(json.loads(bom)["metadata"], self.report["metadata"])
        self.assertEqual(json.loads(bom)["components"],
                         json.loads((BASE / "c562bde-bom.json").read_bytes())["components"])
        self.assertEqual(read("build")["image"], self.image)
        self.assertEqual(read("build")["revision"], self.report["metadata"]["component"]["version"])
        self.assertEqual(len(self.report["formal"]), 12)

    def test_write_rejections_and_roles(self):
        obs = self.report["browser188"]
        self.assertEqual(len(self.report["trial178"]), 2)
        self.assertEqual(len(obs["write-boundaries"]), 24)
        self.assertEqual({r["status"] for r in obs["write-boundaries"]}, {400})
        self.assertEqual(obs["browser"]["unchangedTables"], 21)
        for key, count in (("anonymous", 63), ("malformed", 61), ("denial", 59)):
            self.assertEqual(sum(key in r for r in obs["route-checks"]), count)
        self.assertEqual(len(obs["tenant-reads"]), 55)
        self.assertTrue(all(r["status"] == r["expected"] for r in obs["tenant-reads"]))
        self.assertGreaterEqual(self.report["staging189"]["oidc-browser"]["keyPaginationRows"], 2)

    def test_recovery_and_pressure(self):
        pressure = read("pressure")
        result = pressure["results"]
        validate_pressure(pressure["configuration"], result["pool_pressure"], result["tenants"])
        self.assertEqual(pressure["release_revision"], read("build")["revision"])
        recovery = (BASE / "1dc04c9-recovery.txt").read_text(encoding="utf8").splitlines()
        pins = json.loads(recovery[0])
        self.assertEqual(pins["image"], self.image)
        self.assertEqual(sum(s.endswith("SQL 8/8") for s in recovery), 12)
        self.assertEqual(pins["postgres"], pressure["release_images"]["db-1"])
        self.assertEqual(set(pressure["release_images"].values()), {self.image, pins["postgres"]})
        for key in ("browser188", "staging189"):
            self.assertEqual(set(self.report[key]["images"].values()), {self.image})
        restore = read("restore")
        self.assertEqual(restore["applicationImage"], self.image)
        self.assertEqual(restore["databaseImage"], pins["postgres"])
        self.assertEqual(len({item["relation"] for item in restore["tables"]}), 44)
        checks = [self.report["sql"], self.report["browser188"]["sql"], self.report["staging189"]["sql"],
                  pressure["invariant_counts"], restore["sqlInvariants"]]
        for profile in read("monitoring").values():
            for service in ("api", "worker", "migrate"):
                self.assertEqual(profile["images"][service], self.image)
            checks.append(profile["invariants"])
        self.assertEqual([len(set(rows)) for rows in checks], [8, 8, 16, 8, 8, 8, 8])
        self.assertTrue(all(s.endswith("|0") for rows in checks for s in rows))

    def test_physical_recovery_preserves_posting_and_failure_evidence(self):
        lines = (BASE / "1dc04c9-recovery.txt").read_text(encoding="utf8").splitlines()
        pins = json.loads(lines[0])
        previous = json.loads((BASE / "c562bde-bom.json").read_bytes())["metadata"]
        self.assertEqual(pins["revision"], self.report["metadata"]["component"]["version"])
        self.assertEqual(pins["rollback"], dict((p["name"], p["value"]) for p in previous["properties"])["verity:image"])
        self.assertNotEqual(pins["rollback"], pins["image"])
        # Require the successful writes after both recoveries, not just a count of SQL runs.
        for line in ("restored verified receipts and journals 3 minor 1007 SQL 8/8",
                     "PASS partition alone insufficient for promotion",
                     "PASS resumed after promotion controller exit",
                     "PASS synchronous commit waited for replacement standby restart",
                     "rebuilt verified receipts and journals 6 minor 1072 SQL 8/8",
                     "PASS stale timeline 1 copy refused writer eligibility",
                     "PASS rejected missing 00000002.history",
                     "PASS rejected missing 000000020000000000000008",
                     "PASS rejected truncated 000000020000000000000008",
                     "clock verified receipts and journals 5 minor 1041 SQL 8/8",
                     "child verified receipts and journals 6 minor 1052 SQL 8/8",
                     "PASS damaged physical backup rejected"):
            self.assertIn(line, lines)
        self.assertEqual([line.split()[1] for line in lines if line.startswith("PITR ")], ["1", "2", "2"])

    def test_logical_recovery_has_the_recorded_source_and_populated_governance(self):
        restore = read("restore")
        self.assertIs(restore["offCluster"], True)
        self.assertEqual(restore["applicationHealth"], "UP")
        self.assertEqual(restore["source"], self.report["browser188"]["project"] + "-db-1")
        self.assertNotEqual(restore["source"], restore["restoredContainer"])
        self.assertEqual(restore["sourceDatabase"], restore["restoredDatabase"])
        self.assertEqual(len(restore["tables"]), 44)
        counts = {row["relation"]: row["rows"] for row in restore["tables"]}
        self.assertEqual(len(counts), 44)
        self.assertEqual(counts["source_events"], counts["work_items"])
        self.assertEqual(counts["journals"], 40)
        self.assertEqual(counts["journal_lines"], 2 * counts["journals"])
        for name in ("source_events", "payment_case_reviews", "payout_resolution_reviews",
                     "payout_recommendation_approvals", "payout_allocation_releases",
                     "payout_shortfall_adjustments", "shortfall_reversal_approvals", "reconciliation_run_outcomes"):
            self.assertGreater(counts[name], 0, name)
        for row in restore["tables"]:
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
