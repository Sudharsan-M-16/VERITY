import unittest
from dataclasses import replace
from fractions import Fraction

from verify.fx_fixture import CATALOG, Evidence, Exchange, calculate, check_history


class SyntheticFx(unittest.TestCase):
    event = Exchange("trade", "fx-review-v1", "Q1", CATALOG["Q1"], 0, 125)
    original = Evidence("trade", None, event, Fraction(-1, 4),
                        (("USD", "cash", -125), ("USD", "clearing", 125),
                         ("INR", "cash", 10417), ("INR", "clearing", -10417)))
    reversal = Evidence("undo", "trade", event, Fraction(1, 4),
                        (("USD", "cash", 125), ("USD", "clearing", -125),
                         ("INR", "cash", -10417), ("INR", "clearing", 10417)))

    def test_hand_calculated_rounding_and_scale(self):
        self.assertEqual(calculate(self.event), self.original)
        for key, amount, rounded, residual in [
            ("Q2", 1, 82, Fraction(1, 2)), ("Q2", 3, 248, Fraction(-1, 2)),
            ("Q3", 1, 56, Fraction(-1, 2)), ("Q3", 2, 111, Fraction(0)),
        ]:
            q = CATALOG[key]
            result = calculate(self.event._replace(quote_id=key, quote=q, amount=amount, at=q.start))
            self.assertEqual(result.lines[2], ("INR", "cash", rounded))
            self.assertEqual(result.residual, residual)
            for currency in (q.base, q.counter):
                self.assertEqual(sum(n for code, _, n in result.lines if code == currency), 0)

    def test_untrusted_direction_version_time_and_precision(self):
        for change in (dict(policy="v2"), dict(quote_id="Q2"), dict(at=-1), dict(at=60),
                       dict(amount=0), dict(amount=1.2), dict(amount=True), dict(amount=2**63 - 1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                calculate(self.event._replace(**change))
        for change in (dict(source="other"), dict(version=2), dict(rate=Fraction(83)),
                       dict(base="INR", counter="USD"), dict(end=61)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                calculate(self.event._replace(quote=replace(self.event.quote, **change)))

    def test_reversal_and_balanced_mutations(self):
        a, b = self.original, self.reversal
        check_history([a, b])
        bad = a.lines[:2] + (("INR", "cash", 10416), ("INR", "clearing", -10416))
        for history in ([a, a], [b], [a, b, b._replace(identity="second")], [a._replace(lines=bad)],
                        [a, b._replace(lines=a.lines)], [a, b._replace(lines=b.lines[:-1])],
                        [a, b._replace(exchange=self.event._replace(at=1))],
                        [a, b._replace(residual=Fraction(0))]):
            with self.assertRaises(ValueError):
                check_history(history)
