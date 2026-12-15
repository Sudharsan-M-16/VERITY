"""Operator attestation tests. Docker and live signing keys are unnecessary."""
from pathlib import Path
import json
import hashlib
import unittest
from unittest.mock import patch

from scripts import operator_sign as signing


class OperatorSignTest(unittest.TestCase):
    def test_inventory_and_archive_bound_to_signer_and_image(self):
        bom = (signing.ROOT / "docs/evidence/3630245-bom.json").read_bytes()
        metadata = json.loads(bom)["metadata"]
        rev = metadata["component"]["version"]
        image = metadata["properties"][0]["value"]
        docker = [{"Id": image, "Config": {"Labels": {"org.opencontainers.image.revision": rev}}}]
        metadata["properties"][1]["value"] = hashlib.sha256(b"fixture").hexdigest()
        bom = json.dumps(dict(bomFormat="CycloneDX", components=[{"name": "fixture"}],
                              metadata=metadata)).encode()
        with patch.object(signing, "output", return_value=json.dumps(docker)), patch.object(
                signing, "archive", return_value=b"fixture"):
            msg = signing.claim(rev, image, bom, "test")
            self.assertEqual(json.loads(msg)["bom_sha256"],
                             hashlib.sha256(bom).hexdigest())
            self.assertNotEqual(msg, signing.claim(rev, image, bom + b"\n", "test"))
            self.assertNotEqual(msg, signing.claim(rev, image, bom, "other"))
            with self.assertRaisesRegex(ValueError, "Image identity"):
                signing.claim(rev, "sha256:" + "0" * 64, bom, "test")
            with patch.object(signing, "archive", return_value=b"altered"):
                with self.assertRaisesRegex(ValueError, "Inventory differs"):
                    signing.claim(rev, image, bom, "test")

    def test_revocation_precedes_signature_verification(self):
        with patch.object(signing, "private"), patch.object(Path, "exists", return_value=True):
            with self.assertRaisesRegex(ValueError, "Signer revoked"):
                signing.verify_signature(Path("store"), "alice", b"body", "sig")
