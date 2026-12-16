"""Reconcile vendor evidence with the exact immutable database inventory."""
from collections import Counter
import json
import unittest
from verify import database_review as db


class DatabaseReview(unittest.TestCase):
    def test_native_policy_and_vendor_coverage(self):
        result = db.record("fa79a57-database-review")
        self.assertEqual(result["inventory_sha256"], db.sha256(db.INVENTORY.read_bytes()).hexdigest())
        self.assertEqual(result["image"], db.record("fa79a57-financial")["active_images"]["db"])
        inv = db.inventory()
        candidates = db.record("f429cd5-debian-policy")["candidate_by_binary"]
        self.assertEqual({n:r[0] for n,r in inv.items() if "pgdg" not in r[2]}, candidates)
        self.assertEqual(result["policy"]["binaries"], len(candidates))
        self.assertEqual(result["policy"]["newer"], [])
        vendor = result["pgdg"]
        self.assertEqual(set(vendor["packages"]), set(db.PG_SCOPE))
        self.assertEqual(vendor["index"]["signer"], db.pgdg.FINGERPRINT)
        for row in vendor["packages"].values():
            self.assertEqual(inv[row["binary"]], (row["installed"], row["source"], row["revision"]))
            self.assertEqual(row["installed"], max(row["available"], key=db.published_rank))

    def test_v21_changes_only_reviewed_native_packages(self):
        inv = db.inventory(db.V21)
        result = json.loads((db.V21.parent / "review.json").read_bytes())
        self.assertEqual(result["inventory_sha256"], db.sha256(db.V21.read_bytes()).hexdigest())
        self.assertEqual(result["image"], db.V21.with_suffix(".id").read_text().strip())
        self.assertEqual(result["policy"]["binaries"], sum("pgdg" not in v for _, _, v in inv.values()))
        self.assertEqual(result["policy"]["newer"], [])
        self.assertEqual(set(result["pgdg"]["packages"]), set(db.PG_SCOPE))
        for row in result["pgdg"]["packages"].values():
            self.assertEqual(inv[row["binary"]], (row["installed"], row["source"], row["revision"]))
        self.assertEqual(result["pgdg"]["index"]["signer"], db.pgdg.FINGERPRINT)
        actual = {(s, key) for s, group in result["sources"].items() for key in group["findings"]}
        prior = db.record("fa79a57-database-review")
        expected = {(s, key) for s, group in prior["sources"].items() for key in group["findings"]}
        self.assertEqual(actual, expected | db.PRODUCT_RECORDS.keys() | db.V21_RECORDS.keys())
        self.assertEqual(result["sources"]["shadow"]["binaries"],
                         {"login.defs": db.SHADOW, "passwd": db.SHADOW})

    def test_retained_and_new_tracker_rows(self):
        prior = db.record("distribution-review")
        result = db.record("fa79a57-database-review")
        self.assertEqual(result["absent_tracker_sources"], prior["missing_tracker_sources"])
        observed = {}
        for source, group in result["sources"].items():
            self.assertTrue(group["mitigation"] and group["context"])
            for name, issue in group["findings"].items():
                self.assertTrue(issue["feature"] and issue["evidence"])
                observed[source, name] = issue["trixie"]
        old = {(row["source"], row["id"]) for row in prior["findings"]}
        self.assertTrue(old <= observed.keys())
        self.assertEqual({i for s,i in observed.keys()-old}, set(db.DIRECT))
        self.assertEqual(Counter(observed.values()), result["status_counts"])

    def test_fresh_source_pair_and_threshold_require_reassessment(self):
        # A minimal, offline replay of the reviewed set. Synthetic order must
        # not matter. Prior rows retain their exact source and status.
        prior = db.record("fa79a57-database-review")
        baseline = db.record("distribution-review")
        feed = {s: {} for _, s, v in db.inventory().values()
                if "pgdg" not in v and s not in prior["absent_tracker_sources"]}
        for source, group in prior["sources"].items():
            for name, issue in group["findings"].items():
                trixie = {"status": issue["trixie"], "repositories": {"trixie": group["revision"]}}
                feed[source][name] = {"releases": {"trixie": trixie}}
        for source, name in db.PRODUCT_RECORDS:
            version = prior["sources"][source]["revision"]
            trixie = {"status": "open", "repositories": {"trixie": version}}
            feed[source][name] = {"releases": {"trixie": trixie}}

        def compare():
            return db.debian(json.dumps(feed).encode(), baseline)[0]

        groups = compare()
        self.assertEqual(sum(len(g["findings"]) for g in groups.values()), 161)
        self.assertEqual(groups["perl"]["findings"]["CVE-2026-139841"]["evidence"],
                         "FILE_PRESENT_USE_UNCONFIRMED")
        key = "CVE-2026-131917"
        feed["perl"][key] = feed["perl"]["CVE-2026-139841"]
        with self.assertRaisesRegex(ValueError, "new tracker record"):
            compare()
        del feed["perl"][key]
        row = feed["krb5"][key]["releases"]["trixie"]
        row["fixed_version"] = "future"
        with self.assertRaisesRegex(ValueError, "fixed threshold"):
            compare()
        del feed["krb5"][key]
        with self.assertRaisesRegex(ValueError, "coverage changed"):
            compare()
