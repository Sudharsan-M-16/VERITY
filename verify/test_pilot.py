"""Exercise the pilot's safety gates and measured-rate accounting without starting services."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bench.pilot import NS, STEP, quantiles, timing
from bench.pilot_observation import check_sample


class PilotTest(unittest.TestCase):
    def test_load_is_derived_from_actual_starts_and_retries_are_not_first_offers(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "window.json").write_text(json.dumps(dict(start_ns=0, planned_end_ns=4 * STEP)))
            (path / "drain.json").write_text(json.dumps(dict(end_ns=3 * NS)))
            attempts = [[i, str(i % 2), 0, i * STEP, i * NS // 4, i * NS // 4 + 1, 202] for i in range(4)]
            attempts[0][-1] = 429
            attempts.append([0, "0", 1, 0, 2 * NS, 2 * NS + 1, 202])
            acks = {i: end for i, _, _, _, _, end, status in attempts if status == 202}
            results = timing(path, attempts, acks, {i: at + 1 for i, at in acks.items()}, {i: i for i in acks})
            self.assertEqual(results["first_per_s"], 4)
            self.assertLess(results["accepted_per_s"], 2)
            self.assertLess(results["observed_done_per_s"], results["accepted_per_s"])
            self.assertEqual(results["scopes"]["all"]["ack_ms"][-1], 2000)
            self.assertEqual(quantiles([i * 10**6 for i in range(1, 101)]), [50, 95, 99, 100])
            (path / "drain.json").write_text(json.dumps(dict(end_ns=STEP)))
            with self.assertRaisesRegex(ValueError, "Incomplete experiment"):
                timing(path, attempts, acks, acks, {i: i for i in acks})

    def test_headroom_quarantine_and_per_tenant_stall(self):
        sample = {f"{name}_{kind}": 20 * 1024**3 for name in ("wsl", "windows")
                  for kind in ("free_disk", "available")}
        sample.update(started="boot", observed_ns=0, db_bytes=10,
                      tenants={"a": dict(done=0, ready=1, waiting=0, quarantine=0, oldest_s=1)})
        progress = {}
        check_sample(sample, sample, progress)
        for change in [dict(wsl_available=1), dict(windows_free_disk=2), dict(started="restart"),
                       dict(db_bytes=5 * 1024**3), dict(observed_ns=121 * NS)]:
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                check_sample(sample | change, sample, progress)
        for change in [dict(quarantine=1), dict(oldest_s=121)]:
            with self.assertRaises(RuntimeError):
                check_sample(sample | dict(tenants={"a": sample["tenants"]["a"] | change}), sample, progress)
