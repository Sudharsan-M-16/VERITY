"""Reproducible, source-only productions for the bounded qualification.

Each pair shares references in a fresh database. Only the random stream and
tenant change. No decisions, IDs or balances from VERITY enter this generator.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from verify.generated_lifecycle import TENANTS, counts, render, row_builder
from verify.lifecycle import History, MAX

SEEDS = range(730000, 730128)
FUTURE = "2199-12-31T23:59:59.999999Z"
PAST = "1900-01-01T00:00:00Z"


def members(rng, tenant, opening, declared):
    """An order/capture graph with optional missing counterpart and dispute."""
    row = row_builder(tenant, "pay", "out")
    gross = rng.choice((1, 2**53 + 1, MAX, rng.randint(100, 10000000)))
    capture = row("cap", "CAPTURE", gross, second=1)
    order = rng.choice(("exact", "exact", "different", "wrong-link", "late", "absent"))
    if order == "wrong-link":
        capture["orderRef"] = "other"
    if order == "absent":
        opening.append(row("close", "MERCHANT_WINDOW_CLOSED", 0, group=None))
    else:
        amount = (gross - 1 or 2) if order == "different" else gross
        (declared if order == "late" else opening).append(
            row("order", "ORDER_CREATED", amount, group=None, second=0))
    if rng.choice((True, False)):
        opening.append(row("auth", "AUTHORIZED", gross, group=None))
    if rng.randrange(5) == 0:
        opening.append(row("failed", "CAPTURE_FAILED", 0, group=None))
    if rng.randrange(4) == 0:
        opening.append(row("absent-order", "ORDER_CREATED", 5, payment="absent", group=None))
        declared.append(row("close-processor", "PROCESSOR_WINDOW_CLOSED", 0, payment="absent", group=None))
    # In some histories leave children waiting across a committed boundary.
    (opening if rng.randrange(3) else declared).append(capture)
    fee = rng.choice((0, 1, gross // 30))
    if fee:
        opening.append(row("fee", "PROCESSING_FEE", fee, "cap"))
    refund = rng.choice((0, gross // 3, gross))
    if refund:
        first = rng.randint(1, refund)
        opening.append(row("refund", "REFUND", first, "cap"))
        if first != refund:
            declared.append(row("more", "REFUND", refund - first, "cap"))
    debit = rng.choice((0, gross // 2, gross))
    returned = 0
    if debit:
        opening.append(row("debit", "CHARGEBACK_DEBIT", debit, "cap"))
        returned = rng.choice((0, debit // 2, debit))
        if returned:
            declared.append(row("reverse", "CHARGEBACK_REVERSAL", returned, "debit", second=3))
    extra = rng.choice((0, 0, 13, MAX))
    if extra:
        # Individual signed-long inputs may sum outside signed-long range.
        opening.append(dict(row("backdated", "CAPTURE", extra, payment="second"), occurredAt=PAST))
    return capture, gross + extra - fee - refund - debit + returned, refund, debit, returned


def settlement(rng, tenant, net, declared, closing):
    bank = row_builder(tenant, None, "out")
    declared.append(bank("decl", "PAYOUT_DECLARED", min(MAX, max(0, net)), second=4))
    mode = rng.choice(("exact", "missing", "late", "split", "short", "ambiguous",
                       "wrong-link", "returned", "future", "over-return"))
    if mode in ("late", "missing"):
        declared.append(bank("closed", "SOURCE_WINDOW_CLOSED", 0, second=5))
    if mode == "missing":
        return
    total = max(1, net - (mode == "short"))
    pieces = 2 if mode in ("split", "ambiguous") or total > MAX else 1
    total = max(total, pieces)
    cut = rng.randint(max(1, total - MAX), min(MAX, total - 1)) if pieces == 2 else total
    link = {"ambiguous": None, "wrong-link": "unrelated"}.get(mode, "decl")
    first = bank("cash", "BANK_SETTLEMENT", cut, link, second=6)
    if mode == "future":
        first["occurredAt"] = FUTURE
    (closing if mode == "late" or rng.randrange(2) else declared).append(first)
    if pieces == 2:
        closing.append(bank("part", "BANK_SETTLEMENT", total - cut, link, second=7))
    if mode in ("returned", "over-return"):
        amount = rng.randint(1, cut) if mode == "returned" else cut
        closing.append(bank("return", "BANK_REVERSAL", -amount, "cash", second=8))
        if mode == "returned":
            closing.append(bank("replacement", "BANK_SETTLEMENT", amount, "decl", second=9))
        else:
            # Two returns consuming a single cap need a fixed order.
            return bank("over", "BANK_REVERSAL", -1, "cash", second=9)


def challenges(rng, tenant, capture, refund, debit, returned):
    row = row_builder(tenant, "pay", "out")
    gross = capture["amountMinor"]
    rows = []
    if rng.randrange(2):
        rows += [capture.copy(), dict(capture, attributes={"delivery": "changed"})]
    if rng.randrange(2):
        rows.append(dict(capture, sourceEventId="alias", sourceSequence=MAX))
    if rng.randrange(2):
        field, value = rng.choice((("payoutRef", "other"), ("paymentRef", "other"),
                                   ("orderRef", "other"), ("occurredAt", FUTURE)))
        rows.append(dict(capture, sourceEventId="counterclaim", **{field: value}))
    if rng.randrange(3) == 0:
        rows.append(row("orphan", "REFUND", 1, "unseen", payment="orphan", group=None))
    if rng.randrange(3) == 0:
        rows.append(row("wrong-pay", "REFUND", 1, "cap", payment="other"))
    if rng.randrange(3) == 0:
        rows.append(row("early", "REFUND", 1, "cap", second=0))
    for kind, parent, used, limit in (("REFUND", "cap", refund, gross),
                                      ("CHARGEBACK_DEBIT", "cap", debit, gross),
                                      ("CHARGEBACK_REVERSAL", "debit", returned, debit)):
        if used and rng.randrange(2):
            rows.append(row("excess-" + kind, kind, limit - used + 1, parent, second=8))
    return rows


def generate(seed):
    if seed not in SEEDS:
        raise ValueError("Seed outside the declared range")
    tenant, rng = TENANTS[seed % 2], Random(seed)
    opening, declared, closing = [], [], []
    capture, net, refund, debit, returned = members(rng, tenant, opening, declared)
    last = settlement(rng, tenant, net, declared, closing)
    closing.extend(challenges(rng, tenant, capture, refund, debit, returned))
    stages = []
    for name, rows in (("members", opening), ("declaration", declared), ("late", closing), ("excess", [last] if last else [])):
        if rows:
            rng.shuffle(rows)
            stages.append(dict(name=name, deliveries=rows))
    return dict(seed=seed, tenant=tenant, stages=stages)


def trials(seed=None):
    if seed is None:
        return [generate(n) for n in SEEDS]
    return [generate(seed & ~1), generate(seed | 1)]


def reconstruct(trial):
    book = History(trial["tenant"])
    for stage in trial["stages"]:
        replies = [book.receive(row)[1] for row in stage["deliveries"]]
        book.drain()
        yield book, replies, book.project()


def describe(inputs):
    ordered, decisions, replies, states = set(), Counter(), Counter(), Counter()
    totals = Counter()
    for trial in inputs:
        ordered.add(tuple(tuple(e["eventType"] for e in stage["deliveries"]) for stage in trial["stages"]))
        for book, codes, view in reconstruct(trial):
            replies.update(codes)
            for kind in ("payments", "payouts"):
                decisions.update(head["status"] for head in view[kind].values())
            totals["owner_snapshots"] += len(view["owners"])
            totals["journal_snapshots"] += len(view["journals"])
        states.update(state if reason is None else state + "/" + reason for state, reason in book.states.values())
    bodies, shapes, histories, stages = counts(inputs)
    return dict(histories=histories, bodies=bodies, stage_multisets=shapes, ordered_shapes=len(ordered),
                stages=stages, deliveries=sum(replies.values()), http=replies, decisions=decisions,
                final_dispositions=states, sha256=sha256(render(inputs)).hexdigest(), **totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, help="one failing seed, always paired with the other tenant")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args()
    inputs = trials(args.seed)
    print(json.dumps(describe(inputs), sort_keys=True))
    if args.write:
        args.write.write_bytes(render(inputs))
