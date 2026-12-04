"""Versioned, read-only candidate preview for synthetic reconciliation research."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations


@dataclass(frozen=True)
class Item:
    ref: str
    tenant: str
    group: str
    amount: int
    currency: str
    at: datetime


@dataclass(frozen=True)
class Policy:
    version: int = 1
    limit: int = 10
    amount_tolerance: int = 0
    time_tolerance_minutes: int = 0

    def __post_init__(self):
        if (type(self.version) is not int or self.version != 1 or type(self.limit) is not int or not 1 <= self.limit <= 12
                or type(self.amount_tolerance) is not int or not 0 <= self.amount_tolerance <= 100
                or type(self.time_tolerance_minutes) is not int or not 0 <= self.time_tolerance_minutes <= 1440):
            raise ValueError("Unsupported bounded preview policy")


def preview(anchor, candidates, policy):
    """Preview 1:N against an explicit group. Swapping sides enables N:1.

    Results are candidate references only. A caller can never post or allocate here.
    """
    if anchor.currency != "INR":
        return "UNSUPPORTED_CURRENCY", ()
    if not anchor.group or type(anchor.amount) is not int or anchor.amount <= 0 or anchor.at.utcoffset() is None:
        return "INVALID_ANCHOR", ()
    window = timedelta(minutes=policy.time_tolerance_minutes)
    qualified = {}
    invalid = duplicate = overflow = False
    for row in candidates:
        if (row.tenant, row.group, row.currency) != (anchor.tenant, anchor.group, anchor.currency):
            continue
        if not row.ref or row.at.utcoffset() is None or type(row.amount) is not int or row.amount <= 0:
            invalid = True
            continue
        if abs(row.at - anchor.at) > window:
            continue
        if row.ref in qualified:
            duplicate = True
        elif len(qualified) == policy.limit:
            overflow = True
        else:
            qualified[row.ref] = row.amount
    if invalid:
        return "INVALID_CANDIDATE", ()
    if overflow:
        return "CANDIDATE_LIMIT", ()
    if duplicate:
        return "AMBIGUOUS_REFERENCE", ()
    ranked = sorted(qualified.items())
    choice = ()
    for size in range(1, len(ranked) + 1):
        for subset in combinations(ranked, size):
            if abs(sum(amount for _, amount in subset) - anchor.amount) > policy.amount_tolerance:
                continue
            if choice:
                return "AMBIGUOUS", ()
            choice = tuple(ref for ref, _ in subset)
    return ("UNIQUE", choice) if choice else ("NO_MATCH", ())
