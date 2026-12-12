import unittest

from scripts.import_bank import parse, MAX_BYTES, MAX_ROWS
from verify.bank_drill import HEADER, FIRST, SECOND


class StatementContract(unittest.TestCase):
    def events(self, text):
        return list(parse(text.encode(), "demo-merchant-01"))

    def test_exact_and_stable(self):
        first, second = self.events(HEADER + FIRST + SECOND)
        self.assertEqual([1234, 1], [first["amountMinor"], second["amountMinor"]])
        self.assertEqual("bank_settlement-line-1", first["sourceEventId"])
        self.assertEqual("pay-1", first["payoutRef"])
        self.assertEqual([second, first], self.events((HEADER + SECOND + FIRST).replace("\n", "\r\n")))
        maximum, = self.events(HEADER + FIRST.replace("12.34", "92233720368547758.07"))
        self.assertEqual(2**63 - 1, maximum["amountMinor"])

    def test_reject_ambiguous_money(self):
        for value in ("0.00", "-1.00", "1e3", "0.001", "2.0", "１２.３４", "92233720368547758.08"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.events(HEADER + FIRST.replace("12.34", value))

    def test_reject_incomplete_or_conflicting_evidence(self):
        for text in (HEADER, FIRST, HEADER + FIRST * 2, HEADER + FIRST + FIRST.replace("12.34", "12.35"),
                     HEADER + FIRST.replace("INR", "USD"), HEADER + FIRST.replace("pay-1", ""),
                     HEADER + FIRST.replace("01-01", "02-30"), HEADER + FIRST.replace("Z", ""),
                     HEADER + FIRST.replace("line-1", "x" * 113), HEADER + FIRST + "extra\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.events(text)

    def test_resource_limits(self):
        body = HEADER + "".join(FIRST.replace("line-1", str(i)) for i in range(MAX_ROWS))
        self.assertEqual(MAX_ROWS, len(self.events(body)))
        with self.assertRaises(ValueError):
            self.events(body + SECOND)
        with self.assertRaises(ValueError):
            parse(b"x" * (MAX_BYTES + 1), "demo-merchant-01")
