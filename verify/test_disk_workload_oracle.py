import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from bench.generate import generate
from verify.compare_payments import canonical
from verify.disk_workload_oracle import actual_digest, digest_workload
from verify.reference import evaluate


class DiskWorkloadOracleTest(unittest.TestCase):
    def test_digest_matches_in_memory_and_rejects_checksum_valid_false_label(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            generate(root, 35, 52, 5)
            legacy = evaluate(map(json.loads, (root / "events.ndjson").read_text(encoding="utf-8").splitlines()))
            result = digest_workload(root, root)
            self.assertEqual(result["canonical_sha256"], hashlib.sha256(canonical(legacy).encode()).hexdigest())
            self.assertEqual(result["verified_payouts"], 7)
            observed = root / "canonical.json"
            observed.write_bytes(canonical(legacy).encode() + b"\n")
            self.assertEqual(actual_digest(observed), result["canonical_sha256"])
            observed.write_bytes(b"x" * 65536 + b"\n")
            self.assertNotEqual(actual_digest(observed), result["canonical_sha256"])
            observed.write_bytes(b"truncated")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                actual_digest(observed)
            path = root / "labels.ndjson"
            labels = list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
            labels[0]["observedNetMinor"] += 1
            data = "".join(canonical(row) + "\n" for row in labels).encode()
            path.write_bytes(data)
            manifest_path = root / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["label_sha256"] = hashlib.sha256(data).hexdigest()
            manifest_path.write_text(canonical(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Label disagrees"):
                digest_workload(root, root)
