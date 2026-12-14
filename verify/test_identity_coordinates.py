import json
from unittest import TestCase
from unittest.mock import patch

from verify.identity_coordinates import BASE, candidate, resolve


class IdentityCoordinates(TestCase):
    def test_label_is_only_a_hint(self):
        self.assertEqual(candidate("io.opentelemetry.instrumentation.opentelemetry-micrometer-1.5-2.28.1-alpha.jar"),
                         ("io.opentelemetry.instrumentation", "opentelemetry-micrometer-1.5", "2.28.1-alpha"))
        self.assertIsNone(candidate("quarkus-run.jar"))
        with patch("verify.identity_coordinates.fetch", return_value=b"different"):
            row = resolve(("org.example.util-1.0.jar", {"sha256": "0" * 64}))
        self.assertEqual(row["status"], "HASH_MISMATCH")
        self.assertNotIn("version", row)

    def test_identity_scope(self):
        base = json.loads((BASE / "identity-libraries.json").read_bytes())
        report = json.loads((BASE / "identity-coordinates.json").read_bytes())
        self.assertEqual(report["image"], base["image"])
        missing = {p: jar["sha256"] for p, jar in base["libraries"].items() if not jar["maven"]}
        self.assertEqual(len(missing), len(report["rows"]))
        self.assertEqual(missing, {r["path"]: r["sha256"] for r in report["rows"]})
        for row in report["rows"]:
            if row["status"] == "MATCH":
                self.assertIsInstance(row["advisories"], list)
                group, artifact, version = candidate(row["path"])
                self.assertEqual((group + ":" + artifact, version), (row["name"], row["version"]))
            else:
                self.assertNotIn("advisories", row)
        mismatch, = (r for r in report["rows"] if r["status"] == "HASH_MISMATCH")
        self.assertEqual(mismatch["comparison"]["matching_classes"], 1066)
        self.assertEqual(mismatch["comparison"]["differences"],
                         ["META-INF/MANIFEST.MF", "META-INF/native-image/reflect-config.json"])
