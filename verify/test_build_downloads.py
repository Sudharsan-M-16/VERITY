import json
from pathlib import Path
from unittest import TestCase

from verify.build_downloads import downloads, review


class BuildReview(TestCase):
    def test_wrapped_lines_and_incomplete_downloads(self):
        root = "https://repo.maven.apache.org/maven2/"
        path = "org/example/tool/1.2/tool-1.2.jar"
        text = ("[INFO] Downloading from central: " + root + "missing.jar\n"
                "[INFO] Downloaded from central: " + root + path[:12] + "\r\n" + path[12:] + " (10 kB)\n"
                "[INFO] Downloaded from other: " + root + "other.jar (4 kB)\n")
        for encoding in ("utf-8", "utf-16"):
            self.assertEqual(downloads(text.encode(encoding)), [path])
        with self.assertRaises(ValueError):
            review(Path("verify"), "../pom.xml")

    def test_removed_versions_and_plugin_selection(self):
        report = json.loads(Path("docs/evidence/1dc04c9-build.json").read_bytes())
        rows = report["rows"]
        self.assertEqual(len({row["path"] for row in rows}), 181)
        self.assertTrue(all(row["licenses"] and row["advisories"] == [] for row in rows))
        self.assertEqual(len(report["prior"]["removed"]), 5)
        for old in report["prior"]["removed"]:
            self.assertTrue(old["advisories"])
            marker = old["name"] + ":jar:" + old["version"]
            self.assertIn(marker, "\n".join(report["before_plugin_realms"]))
            self.assertNotIn(marker, "\n".join(report["after_plugin_realms"]))
            self.assertFalse(any(r["path"] == old["path"] for r in rows))
