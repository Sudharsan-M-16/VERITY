import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bench.observation_spool import open_spool


class ObservationSpoolTest(unittest.TestCase):
    def test_missing_duplicate_and_conflicting_receipts(self):
        with TemporaryDirectory() as temp, open_spool(Path(temp)) as spool:
            spool.acknowledge([("a", "BANK", "x"), ("b", "PROCESSOR", "x")], 9_000_000)
            with self.assertRaisesRegex(RuntimeError, "duplicate"):
                spool.acknowledge([("c", "BANK", "z"), ("d", "BANK", "x")], 4_000_000)
            with self.assertRaisesRegex(RuntimeError, "Unknown"):
                spool.delivery("c")
            row = dict(kind="receipt", eventId="a", source="BANK", sourceEventId="x", status="DONE")
            with self.assertRaisesRegex(RuntimeError, "differs"):
                spool.observe(dict(row, source="PROCESSOR"))
            spool.observe(row)
            with self.assertRaisesRegex(RuntimeError, "differs"):
                spool.observe(row)
            with self.assertRaisesRegex(RuntimeError, "omitted"):
                spool.export(io.BytesIO())
            spool.observe(dict(row, eventId="b", source="PROCESSOR"))
            spool.export(io.BytesIO())

    def test_out_of_order_snapshot_and_exact_latency(self):
        def observe(folder, backwards, changed=False):
            with open_spool(folder) as spool:
                for event_id, sample in (("a", 9), ("b", 1), ("c", 5)):
                    spool.acknowledge([(event_id, "BANK", event_id.upper())], sample * 1_000_000)
                rows = [dict(kind="receipt", eventId=key, source="BANK",
                             sourceEventId=key.upper(), status="DONE") for key in "abc"]
                rows.append(dict(kind="journal", eventId="a", economicEffectKey="j",
                                 debit="CASH", credit="CLEARING", amountMinor=101 if changed else 100,
                                 currency="INR"))
                for row in reversed(rows) if backwards else rows:
                    spool.observe(row)
                with self.assertRaisesRegex(RuntimeError, "Duplicate journals"):
                    spool.observe(rows[-1])
                self.assertEqual({"p50_ms": 5, "p95_ms": 9, "p99_ms": 9}, spool.latency_percentiles())
                output = io.BytesIO()
                return spool.export(output), output.getvalue()

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            self.assertEqual(observe(folder, False), observe(folder, True))
            self.assertNotEqual(observe(folder, True), observe(folder, True, changed=True))
