import json
from unittest import TestCase
from unittest.mock import patch

from verify.database_programs import ROOT, classify
from verify.grafana_manifests import reconcile


class ImageScopeTest(TestCase):
    def test_program_presence_blocks_exclusion(self):
        rows = json.loads((ROOT / "distribution-review.json").read_bytes())["findings"]
        controls = ["postgres", "gpgsm", "libsqlite3.so.0", "chsh"]
        with self.assertRaises(ValueError):
            classify([], rows)
        self.assertEqual(classify(controls, rows),
                         json.loads((ROOT / "database-programs.json").read_bytes())["checks"])
        actual = classify(controls + ["/usr/bin/sqlite3"], rows)
        self.assertEqual(actual["CVE-2026-119586"]["status"], "REVIEW_REQUIRED")

    @patch("verify.grafana_manifests.subprocess.check_output")
    def test_unobserved_manifest_is_unknown_and_extra_api_plugin_fails(self, cat):
        image = "sha256:" + "9" * 64
        paths = ["/usr/share/grafana/public/app/plugins/" + name + "/plugin.json"
                 for name in ("panel", "other")]
        cat.return_value = b'{"id":"p","type":"panel"}\n{"id":"q","type":"panel"}'
        api = [{"id": "p", "type": "panel", "enabled": True}]
        self.assertIsNone(reconcile(image, api, paths)["q"]["enabled"])
        with self.assertRaises(ValueError):
            reconcile(image, api + [dict(api[0], id="extra")], paths)

    def test_both_profiles_match_the_recorded_manifest_ids(self):
        manifests = json.loads((ROOT / "89dbb39-manifests.json").read_bytes())
        self.assertEqual(sum(len(m["files"]) for m in manifests.values()), 68)
        enabled = {k for k, v in manifests.items() if v["enabled"]}
        self.assertEqual(len(enabled), 47)
        for profile in json.loads((ROOT / "89dbb39-monitoring.json").read_bytes()).values():
            self.assertEqual(enabled, {p["id"] for p in profile["plugins"]})
            self.assertTrue(all(p["core"] and p["enabled"] and p["signature"] == "internal"
                                for p in profile["plugins"]))
