"""Exercise tree checks against disposable synthetic Git objects without printing secrets."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ReleaseTreeTest(unittest.TestCase):
    def test_synthetic_findings_and_redaction(self):
        script = Path(__file__).with_name("release_tree.py").resolve()
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                subprocess.run(["git", *args], check=True, cwd=folder, capture_output=True)

            def scan(expected):
                git("add", "-f", ".")
                git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgSign=false", "commit", "-m", "fixture")
                result = subprocess.run([sys.executable, str(script), "HEAD"], cwd=folder,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, int(expected > 0))
                self.assertIn(f"{expected} findings", result.stdout)
                self.assertNotIn("X" * 16, result.stdout + result.stderr)
                return result.stdout

            root = Path(folder)
            git("init", "--quiet")
            (root / "safe").write_bytes(b"example")
            (root / ".env.example").write_bytes(b"VERITY_DB_PASSWORD=\nVERITY_INGEST_PASSWORD=\n")
            scan(0)
            token = b"X" * 40
            (root / "unsafe").write_bytes(b"\n".join([b"ghp_" + token, b"AKIA" + token[:16],
                b"Bearer " + token, b"https://fixture:" + token + b"@example.invalid",
                b"-----BEGIN " + b"PRIVATE KEY-----"]))
            (root / "snapshot.db").write_bytes(b"synthetic")
            (root / "bulk").write_bytes(b"x" * 2097153)
            output = scan(7)
            for artifact in (".env.production", "staging.env", "snapshot.sql.gz", "wallet.pfx",
                             "cluster.backup", "data.sqlite-wal", "database.bak"):
                (root / artifact).write_bytes(b"synthetic")
            (root / "renamed").write_bytes(b"PGDMP" + bytes(30))
            (root / "session.txt").write_bytes(b"eyJ" + token + b".eyJ" + token + b"." + token)
            (root / "local.txt").write_bytes(b"VERITY_DB_PASSWORD=" + token + b"\r\n")
            scan(17)
            self.assertIn("restricted artifact path", output)
            self.assertIn("unexpected object or size", output)
