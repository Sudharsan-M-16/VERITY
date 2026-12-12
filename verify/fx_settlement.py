"""Offline INR valuation view of synthetic, whole foreign-cash lot disposals."""
from fractions import Fraction
from types import MappingProxyType
from typing import NamedTuple

from verify.fx_fixture import Exchange, calculate


class Lot(NamedTuple):
    currency: str
    units: int
    carrying_paise: int
    booked_at: int


# Prior book values are independent fixture inputs. Never infer them from proceeds.
BOOK = MappingProxyType({
    "book-v1/A": Lot("USD", 125, 10240, -1),
    "book-v1/B": Lot("USD", 125, 10417, 10),
    "book-v1/C": Lot("JPY", 1, 56, -1),
})


class Settlement(NamedTuple):
    identity: str
    original: str | None
    policy: str
    lot_id: str
    exchange: Exchange
    residual: Fraction
    lines: tuple


def value(lot_id, exchange):
    """Value the complete lot in INR. Positive amounts are debits."""
    lot = BOOK.get(lot_id)
    gross = calculate(exchange)
    if (not lot or lot.currency != exchange.quote.base or exchange.quote.counter != "INR"
            or lot.units != exchange.amount or lot.booked_at > exchange.at):
        raise ValueError("unavailable or incompatible carrying basis")
    proceeds = gross.lines[2][2]
    difference = lot.carrying_paise - proceeds
    lines = (("INR", "cash", proceeds), ("INR", "foreign_cash_basis", -lot.carrying_paise))
    if difference:
        account = "realized_gain" if difference < 0 else "realized_loss"
        lines += (("INR", account, difference),)
    return Settlement(exchange.identity, None, "whole-lot-review-v1", lot_id,
                      exchange, gross.residual, lines)


def verify(entries, instructions, reversals=()):
    """Compare a complete review period to pinned (lot, exchange) instructions."""
    pending = dict(instructions)
    corrections = dict(reversals)
    if len(pending) != len(instructions) or len(corrections) != len(reversals):
        raise ValueError("duplicate lot or correction instruction")
    seen, active = set(), {}
    for item in entries:
        if type(item.identity) is not str or not item.identity or item.identity in seen:
            raise ValueError("missing or duplicate identity")
        seen.add(item.identity)
        if item.original is None:
            event = pending.pop(item.lot_id, None)
            if event is None:
                raise ValueError("unknown or consumed lot")
            expected = value(item.lot_id, event)
            active[item.identity] = expected
        else:
            if corrections.pop(item.original, None) != item.identity:
                raise ValueError("unrequested correction")
            original = active.pop(item.original, None)
            if original is None:
                raise ValueError("missing or reversed settlement")
            expected = original._replace(identity=item.identity, original=original.identity,
                                         residual=-original.residual,
                                         lines=tuple((c, a, -n) for c, a, n in original.lines))
        # Validate types even where Python equates booleans, floats and integers.
        calculate(item.exchange)
        if (type(item.residual) is not Fraction or any(type(n) is not int for _, _, n in item.lines)
                or item != expected):
            raise ValueError("settlement differs from instruction")
    if pending or corrections:
        raise ValueError("missing settlement or correction")
