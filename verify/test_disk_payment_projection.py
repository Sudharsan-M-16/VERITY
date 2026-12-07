import tempfile
import unittest

from verify.compare_payments import compare_disk, expected_payments


def event(kind, ref, amount):
    source = "MERCHANT" if kind == "ORDER_CREATED" else "PROCESSOR"
    return {"tenantId": "synthetic", "source": source, "sourceEventId": f"{kind}-{ref}",
            "sourceRecordId": ref, "eventType": kind, "paymentRef": ref, "orderRef": ref, "amountMinor": amount}


class DiskPaymentProjectionTest(unittest.TestCase):
    def test_stream_accepts_reordered_output_and_rejects_missing_duplicate_and_mutated_values(self):
        original = [event("ORDER_CREATED", "a", 2**63-1), event("CAPTURE", "a", 2**63-2),
                    event("ORDER_CREATED", "b", 1)]
        events = original + [original[0]]
        expected = list(expected_payments(events).values())
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(compare_disk(iter(events), reversed(expected), directory), 2)
            mutations = [expected[:1], expected + expected[:1], [dict(expected[0], observedMinor=0), expected[1]]]
            for actual in mutations:
                with self.subTest(actual=actual), self.assertRaises(ValueError):
                    compare_disk(iter(events), iter(actual), directory)
            with self.assertRaisesRegex(ValueError, "Conflicting transport"):
                compare_disk(iter(events + [dict(events[0], amountMinor=0)]), iter(expected), directory)
            with self.assertRaisesRegex(ValueError, "Economic duplicates"):
                compare_disk(iter(events + [dict(events[0], sourceEventId="new")]), iter(expected), directory)
