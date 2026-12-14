"""Offline regression for the ordinary local demo client."""
import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from scripts import demo


class DemoTest(unittest.TestCase):
    def test_detached_start_waits_before_the_first_write(self):
        responses = [URLError("still starting"), HTTPError("health", 503, "starting", {}, None),
                     io.BytesIO(b'{"status":"DOWN"}'), io.BytesIO(b'{"status":"UP"}')]
        with patch.object(demo.urllib.request, "urlopen", side_effect=responses) as fetch, \
                patch.object(demo.time, "sleep"):
            demo.wait_for_api("http://localhost:1234")
        self.assertEqual([c.args[0] for c in fetch.call_args_list],
                         ["http://localhost:1234/actuator/health"] * 4)

    def test_stopped_service_has_a_deadline(self):
        with patch.object(demo.urllib.request, "urlopen", side_effect=URLError("still starting")), \
                patch.object(demo.time, "monotonic", side_effect=[0, 0, 2, 2]), \
                patch.object(demo.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "did not become ready"):
                demo.wait_for_api("http://localhost:1234", timeout=1)

    def test_golden_journals_can_follow_unrelated_demo_activity(self):
        first = [{"journalId": f"{i:04}", "eventId": "unrelated"} for i in range(200)]
        last = [{"journalId": "0200", "eventId": "capture", "economicEffectKey": "sale"}]
        with patch.object(demo, "request", side_effect=[(200, first), (200, last)]) as read:
            self.assertEqual(demo.demo_journals("local", ["capture"]), last)
            self.assertEqual(read.call_args_list[1].args[1], "ledger/journals?limit=200&after=0199")

    def test_repeated_effect_is_not_collapsed(self):
        rows = [{"journalId": str(i), "eventId": "capture", "economicEffectKey": "sale"} for i in (1, 2)]
        with patch.object(demo, "request", return_value=(200, rows)):
            with self.assertRaisesRegex(RuntimeError, "Duplicate"):
                demo.demo_journals("local", ["capture"])
