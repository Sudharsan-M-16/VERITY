"""Deterministic interleavings around the lost promotion acknowledgement."""
import unittest
from unittest.mock import patch

from verify import recovery_drill as drill


class PromotionRetry(unittest.TestCase):
    def test_finished_between_probe_and_retry(self):
        prior = RuntimeError("ERROR:  recovery is not in progress\nHINT:  already promoted")
        with patch.object(drill, "docker", side_effect=["false", "{}", "false", "{}"]), \
                patch.object(drill, "sql", side_effect=["t", prior, "f", "f", "2"]) as calls:
            drill.promote()
            self.assertIn("pg_control_checkpoint", calls.call_args.args[1])
            self.assertEqual(sum("pg_promote" in c.args[1] for c in calls.call_args_list), 1)

    def test_other_errors_and_incomplete_transitions_fail_closed(self):
        for message, state in [("connection lost", "f"), ("ERROR:  recovery is not in progress", "t")]:
            with self.subTest(message=message), patch.object(drill, "docker", return_value="false") as docker, \
                    patch.object(drill, "sql", side_effect=["t", RuntimeError(message), state]):
                docker.side_effect = ["false", "{}", "false", "{}"]
                with self.assertRaisesRegex(RuntimeError, message):
                    drill.promote()

    def test_fence_must_still_hold(self):
        with patch.object(drill, "docker", side_effect=["false", "{}", "true"]), \
                patch.object(drill, "sql", side_effect=["t", RuntimeError("ERROR:  recovery is not in progress"), "f", "f", "2"]):
            with self.assertRaisesRegex(RuntimeError, "former primary not fenced"):
                drill.promote()
