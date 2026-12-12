"""Review-only synthetic FX vectors. No application or database dependencies."""
from dataclasses import dataclass
from fractions import Fraction
from typing import NamedTuple


@dataclass(frozen=True)
class Quote:
    source: str
    version: int
    base: str
    counter: str
    rate: Fraction
    start: int
    end: int


# Immutable synthetic quotes. Integer times are seconds on the fixture clock.
CATALOG = {
    "Q1": Quote("fixture", 1, "USD", "INR", Fraction(83334, 1000), 0, 60),
    "Q2": Quote("fixture", 2, "USD", "INR", Fraction(165, 2), 60, 120),
    "Q3": Quote("fixture", 1, "JPY", "INR", Fraction(555, 1000), 0, 60),
}
SCALE = {"USD": 2, "INR": 2, "JPY": 0}


class Exchange(NamedTuple):
    identity: str
    policy: str
    quote_id: str
    quote: Quote
    at: int
    amount: int


class Evidence(NamedTuple):
    identity: str
    original: str | None
    exchange: Exchange
    residual: Fraction
    lines: tuple


def calculate(event):
    q = event.quote
    if (not isinstance(event.identity, str) or not event.identity or event.policy != "fx-review-v1"
            or not isinstance(q, Quote) or type(q.version) is not int or type(q.rate) is not Fraction
            or type(q.start) is not int or type(q.end) is not int
            or CATALOG.get(event.quote_id) != q or type(event.at) is not int
            or not q.start <= event.at < q.end):
        raise ValueError("unverified quote or policy")
    if type(event.amount) is not int or not 0 < event.amount < 2**63:
        raise ValueError("invalid input minor units")
    exact = event.amount * q.rate * 10**SCALE[q.counter] / 10**SCALE[q.base]
    rounded = round(exact)
    if not 0 < rounded < 2**63:
        raise ValueError("unsupported target amount")
    return Evidence(event.identity, None, event, exact - rounded,
                    ((q.base, "cash", -event.amount), (q.base, "clearing", event.amount),
                     (q.counter, "cash", rounded), (q.counter, "clearing", -rounded)))


def check_history(entries):
    """Compare complete economic legs, including reversals, to the pinned source."""
    originals, reversed_ids, seen = {}, set(), set()
    for item in entries:
        if type(item.identity) is not str or not item.identity or item.identity in seen:
            raise ValueError("invalid or duplicate identity")
        seen.add(item.identity)
        expected = calculate(item.exchange)
        if item.original is None:
            originals[item.identity] = expected
        else:
            if item.original not in originals or item.original in reversed_ids:
                raise ValueError("missing or already reversed exchange")
            original = originals[item.original]
            reversed_ids.add(item.original)
            expected = Evidence(item.identity, original.identity, original.exchange, -original.residual,
                                tuple((currency, account, -n) for currency, account, n in original.lines))
        if (type(item.residual) is not Fraction or any(type(n) is not int for _, _, n in item.lines)
                or item != expected):
            raise ValueError("incorrect evidence or economic legs")
