"""Offline verification of paired site backup integrity."""
from pathlib import Path
import os
import tempfile
import io
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

from scripts import site_backup as backups


class SiteBackupTest(unittest.TestCase):
    def setUp(self):
        if os.name != "posix":
            # Only the manifest logic is portable. Linux enforces owner and mode checks.
            self.enterContext(patch.object(backups, "private_directory"))
            self.enterContext(patch.object(backups, "signing_key", return_value=bytes(32)))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("site.json", "files.json", "initialized"):
            (self.root / name).touch()
        (self.root / "secrets").mkdir()
        (self.root / "secrets/ca.crt").write_text("synthetic")

    def snapshot(self):
        def docker(*args, **options):
            if args[0] == "inspect":
                svc = "identitydb" if "identitydb" in args[-1] else "db"
                return ("sha256:" + "a" * 64 + " demo " + svc).encode()
            if "stdout" in options:
                options["stdout"].write(b"test")
            return b""

        with patch.object(backups, "docker", docker), patch.object(backups, "sql", return_value=b"one"):
            return backups.backup(self.root, "demo")

    def test_invalid_backup_rejected_before_create(self):
        key = self.snapshot()
        with patch.object(backups, "docker") as docker:
            backups.verify(self.root, "demo", key)
            for invalid in (key + "/..", "../" + key, ""):
                with self.assertRaises(RuntimeError):
                    backups.restore(self.root, "demo", invalid)
            with self.assertRaisesRegex(RuntimeError, "wrong-site"):
                backups.restore(self.root, "another", key)
            for name in ("identitydb.dump", "db.dump", "secrets.tar", "manifest.json"):
                path = self.root / "backups" / key / name
                original = path.read_bytes()
                path.write_bytes(original[:-1])
                with self.assertRaises(RuntimeError):
                    backups.restore(self.root, "demo", key)
                path.write_bytes(original)
            docker.assert_not_called()

    def test_active_writer(self):
        with patch.object(backups, "docker", return_value=b"demo-idp-1"):
            with self.assertRaisesRegex(RuntimeError, "Stop all writers"):
                backups.backup(self.root, "demo")

    def test_combined_preflight_rejects_wrong_port_and_missing_cutoff_before_creating_targets(self):
        (self.root / 'site.json').write_text('{"project":"demo","port":58760}')
        key = self.snapshot()
        with patch.object(backups, 'docker') as docker:
            with self.assertRaisesRegex(RuntimeError,'backed-up port'):
                backups.restore(self.root, 'demo', key, posting_port=58761, identity=True)
            with self.assertRaisesRegex(RuntimeError,'after audit'):
                backups.restore(self.root, 'demo', key, posting_port=58760, identity=True)
            docker.assert_not_called()
            self.assertEqual(list(self.root.glob('verity-recovery-*')),[])

    def test_retention_holds_verified_backups_and_blocks_incomplete_sets(self):
        key = self.snapshot()
        text = io.StringIO()
        with redirect_stdout(text):
            backups.retention(self.root, "demo")
        self.assertIn(key, text.getvalue())
        self.assertIn("KEEP daily,weekly", text.getvalue())
        (self.root / "backups" / key / "identitydb.dump").write_bytes(b"incomplete")
        with self.assertRaisesRegex(RuntimeError,"checksum mismatch"):
            backups.retention(self.root, "demo")
        self.assertTrue((self.root / "backups" / key / "db.dump").exists())
