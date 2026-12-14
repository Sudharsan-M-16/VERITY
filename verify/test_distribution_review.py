import json
from pathlib import Path
import unittest

from verify.distribution_review import pg_rows, ROOT


class ReviewTests(unittest.TestCase):
    def test_release_inventory_and_dispositions(self):
        report = json.loads((ROOT / "distribution-review.json").read_bytes())
        prior = json.loads((ROOT / "debian-advisory-disposition.json").read_bytes())
        known = {(r["source"], r["id"], r["installed"]) for r in prior["records"] if not r["removed"]}
        rows = report["findings"]
        self.assertEqual(known, {(r["source"], r["id"], r["installed"]) for r in rows if r["id"].startswith("CVE-")})
        self.assertEqual(len(rows), len({(r["source"], r["id"]) for r in rows}))
        self.assertEqual(sum(r["id"].startswith("TEMP-") for r in rows), 14)
        self.assertTrue(all(r["function_reachability"] == "UNRESOLVED" for r in rows))
        binaries = {(item["name"], item["version"], source)
                    for source, items in report["binary_map"].items() for item in items}
        binaries.update((p["name"], p["version"], p["source"]) for p in report["pgdg"])
        expected = (ROOT / "2026-12-14-service-pair/postgres.tsv").read_text().splitlines()
        self.assertEqual(binaries, {tuple(line.split("\t")[:3]) for line in expected})
        self.assertEqual(len(report["pgdg"]), 6)
        self.assertEqual(len(report["fixed_by_branch"]["18"]), 98)
        self.assertEqual(len(report["grafana_plugin_manifests"]), 68)

    def test_upstream_version_must_match_branch_and_unique_reference(self):
        head = "Security Information Affected Fixed"
        row = "<tr><td>CVE-2026-1234</td><td>18</td><td>18.7, 17.2</td><td>core</td><td>x</td></tr>"
        self.assertEqual(pg_rows(head + row, "18"), {"CVE-2026-1234": "18.7"})
        for bad in ("", head, head + row * 2, head + row.replace("18.7", "15.7")):
            with self.assertRaises(ValueError):
                pg_rows(bad, "18")
