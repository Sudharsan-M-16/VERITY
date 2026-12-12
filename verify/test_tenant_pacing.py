"""Deterministic tests for the optional shared workload rate."""
from concurrent.futures import ThreadPoolExecutor
import unittest

from bench.multitenant import TenantPacer, pacing


class TenantPacingTest(unittest.TestCase):
    manifest = {"logical_payments": 1000, "tenant_event_counts": {"a": 3300, "b": 350}}

    def test_rate_tracks_count_not_client_split(self):
        pacers = pacing(self.manifest, 365)
        self.assertEqual([p.share for p in pacers.values()], [330, 35])
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda p: p.ready(), pacers.values()))
        self.assertEqual(pacing(self.manifest, None), {})
        for invalid in (0, 24, 2001, True, 35.5):
            with self.assertRaises(ValueError):
                pacing(self.manifest, invalid)
        with self.assertRaises(ValueError):
            pacing(dict(self.manifest, logical_payments=10000), 100)

    def test_batch_size_no_catchup_and_concurrent_reservations(self):
        class Clock:
            now = 0

            def advance(self, duration):
                self.now += duration

        clock = Clock()
        pacer = TenantPacer(None, 8, lambda: clock.now, clock.advance)
        pacer.offer(8)
        self.assertEqual(clock.now, 0)
        pacer.offer(4)
        self.assertEqual(clock.now, 1)
        pacer.offer(2)
        self.assertEqual(clock.now, 1.5)
        clock.advance(10)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(pacer.offer, [2] * 8))
        self.assertEqual(clock.now, 11.5 + 7 * .25)
