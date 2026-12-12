import unittest
from fractions import Fraction

from verify.fx_fixture import CATALOG, Exchange
from verify.fx_settlement import Settlement, value, verify


class WholeLotReview(unittest.TestCase):
    a = Exchange("sale-a", "fx-review-v1", "Q1", CATALOG["Q1"], 0, 125)
    b = Exchange("sale-b", "fx-review-v1", "Q2", CATALOG["Q2"], 60, 125)
    c = Exchange("sale-c", "fx-review-v1", "Q3", CATALOG["Q3"], 59, 1)
    gain = Settlement("sale-a", None, "whole-lot-review-v1", "book-v1/A", a, Fraction(-1, 4),
                      (("INR", "cash", 10417), ("INR", "foreign_cash_basis", -10240),
                       ("INR", "realized_gain", -177)))
    loss = Settlement("sale-b", None, "whole-lot-review-v1", "book-v1/B", b, Fraction(1, 2),
                      (("INR", "cash", 10312), ("INR", "foreign_cash_basis", -10417),
                       ("INR", "realized_loss", 105)))
    flat = Settlement("sale-c", None, "whole-lot-review-v1", "book-v1/C", c, Fraction(-1, 2),
                      (("INR", "cash", 56), ("INR", "foreign_cash_basis", -56)))
    undo = Settlement("undo-b", "sale-b", "whole-lot-review-v1", "book-v1/B", b, Fraction(-1, 2),
                      (("INR", "cash", -10312), ("INR", "foreign_cash_basis", 10417),
                       ("INR", "realized_loss", -105)))

    def test_realized_gain_loss_break_even_and_reversal(self):
        entries = [self.gain, self.loss, self.flat]
        for item in entries:
            self.assertEqual(value(item.lot_id, item.exchange), item)
            self.assertEqual(sum(n for _, _, n in item.lines), 0)
        verify(entries + [self.undo], [(x.lot_id, x.exchange) for x in entries], [("sale-b", "undo-b")])

    def test_reject_partial_future_wrong_currency_or_unknown_lots(self):
        for lot, event in [("book-v1/A", self.a._replace(amount=124)), ("book-v1/B", self.a),
                           ("book-v1/C", self.a._replace(amount=1)), ("book-v2/A", self.a)]:
            with self.subTest(lot=lot), self.assertRaises(ValueError):
                value(lot, event)

    def test_reject_balanced_drift_substitution_and_duplicate_effects(self):
        original, undo = self.loss, self.undo
        pin = [(original.lot_id, self.b)]
        drift = (("INR", "cash", 10313), ("INR", "foreign_cash_basis", -10417),
                 ("INR", "realized_loss", 104))
        for entries in ([], [original._replace(lines=drift)], [original._replace(residual=0.5)],
                        [original._replace(policy="other")], [original._replace(lot_id="book-v1/A")],
                        [original._replace(exchange=self.b._replace(at=61))],
                        [original, undo._replace(exchange=self.b._replace(amount=125.0))],
                        [undo], [original, undo._replace(lines=original.lines)],
                        [original, undo, undo._replace(identity="again")],
                        [original, undo, original._replace(identity="resell")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                verify(entries, pin, [("sale-b", "undo-b")] if undo.identity in [x.identity for x in entries] else [])
        with self.assertRaises(ValueError):
            verify([original], pin * 2)
        with self.assertRaises(ValueError):
            verify([original, undo], pin)
        with self.assertRaises(ValueError):
            verify([original], pin, [("sale-b", "undo-b")])
