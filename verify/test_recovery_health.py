"""Thresholds for the disposable synchronous PostgreSQL topology."""
import unittest

from verify.recovery_drill import recovery_alerts


class RecoveryHealthTest(unittest.TestCase):
    def test_boundaries_and_independent_failures(self):
        healthy = dict(synchronous_peers=1, replay_gap_bytes=16777216, sync_waiters=0,
                       archive_enabled=True, archive_error=False, oldest_archive_wait_s=60,
                       manifest_age_s=86400, space_used_percent=84)
        self.assertEqual(recovery_alerts(healthy), [])
        for field, value, alarm in (
            ("manifest_age_s", None, "BACKUP_MISSING_OR_STALE"),
            ("manifest_age_s", 86401, "BACKUP_MISSING_OR_STALE"),
            ("manifest_age_s", -1, "BACKUP_MISSING_OR_STALE"),
            ("replay_gap_bytes", None, "REPLAY_BEHIND"),
            ("replay_gap_bytes", 16777217, "REPLAY_BEHIND"),
            ("archive_enabled", False, "ARCHIVE_UNHEALTHY"),
            ("archive_error", True, "ARCHIVE_UNHEALTHY"),
            ("oldest_archive_wait_s", 61, "ARCHIVE_UNHEALTHY"),
            ("space_used_percent", 85, "STORAGE_PRESSURE"),
        ):
            with self.subTest(field=field, value=value):
                self.assertEqual(recovery_alerts({**healthy, field: value}), [alarm])
        self.assertEqual(recovery_alerts(dict(healthy, synchronous_peers=0, sync_waiters=2)),
                         ["NO_SYNC_PEER", "SYNC_WAIT"])
