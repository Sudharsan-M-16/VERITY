"""Seeded source-only histories for the PostgreSQL lifecycle comparison.

Generation uses no Java output. Both synthetic tenants deliberately reuse references.
Run with --write to maintain the reviewed input files, then without it to check bytes.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import random

from verify.lifecycle import History, MAX, SOURCE

INPUT = Path(__file__).resolve().parents[1] / "src/test/resources/generated-lifecycle.json"
VARIED = INPUT.with_name("varied-lifecycle.json")
TENANTS = ("demo-merchant-01", "demo-merchant-02")
# Selected for different event graphs, each seeded independently.
SEEDS = (11000, 11001, 11002, 11003, 11006, 11008, 11013, 11037)


def row_builder(tenant, pay, payout):
    def row(key, kind, amount, parent=None, payment=pay, group=payout, second=2):
        source = SOURCE[kind]
        item = dict(tenantId=tenant, schemaVersion=1, source=source, eventType=kind,
                    sourceEventId=key, sourceRecordId=key, amountMinor=amount,
                    currency="INR", occurredAt=f"2026-12-01T00:00:{second:02d}Z", attributes={})
        if kind == "ORDER_CREATED":
            item["orderRef"] = key
        for k,v in (("paymentRef",payment),("payoutRef",group),("relatedRecordRef",parent)):
            if v is not None:item[k]=v
        return item
    return row


def generate():
    trials = []
    for seed in (7, 81, 915, 20261216):
        for tenant in TENANTS:
            rng = random.Random(seed)
            prefix = "generated-" + str(seed)
            pay, payout, cap, debit, declaration = [prefix + "-" + n for n in ("pay","out","capture","debit","decl")]
            gross = MAX if seed == 7 else rng.randint(100_000, 9_000_000)
            fee, refund = rng.randint(1, 999), rng.randint(2, 999)
            row = row_builder(tenant, pay, payout)
            capture = row(cap,"CAPTURE",gross,second=1)
            opening = [row(prefix+"-order","ORDER_CREATED",gross,group=None,second=0),
                       capture, row(prefix+"-fee","PROCESSING_FEE",fee,cap),
                       row(prefix+"-refund-a","REFUND",refund//2,cap),
                       row(prefix+"-refund-b","REFUND",refund-refund//2,cap),
                       row(debit,"CHARGEBACK_DEBIT",gross,cap),
                       row(prefix+"-incomplete","REFUND",1,prefix+"-absent",payment=prefix+"-waiting",group=None)]
            rng.shuffle(opening)
            # Duplicate delivery and same economic fact under another transport ID.
            opening += [deepcopy(capture), dict(capture,sourceEventId=prefix+"-economic-replay")]
            wrong = dict(capture,amountMinor=gross-1)
            opening.append(wrong)
            returned = gross-refund
            net = gross-refund-fee
            split = rng.randint(1,net-1)
            late = [row(prefix+"-return-a","CHARGEBACK_REVERSAL",returned,debit,second=3),
                    row(declaration,"PAYOUT_DECLARED",net,payment=None),
                    row(prefix+"-bank-a","BANK_SETTLEMENT",split,declaration,payment=None),
                    row(prefix+"-bank-b","BANK_SETTLEMENT",net-split,declaration,payment=None)]
            rng.shuffle(late)
            final = [row(prefix+"-return-b","CHARGEBACK_REVERSAL",refund,debit,second=4),
                     row(prefix+"-invalid-refund","REFUND",gross,cap,second=5),
                     row(prefix+"-invalid-return","CHARGEBACK_REVERSAL",1,debit,second=5)]
            book=History(tenant)
            stages=[]
            for name,rows in (("opening",opening),("bank evidence",late),("returned debit",final)):
                for item in rows:book.receive(item)
                book.drain()
                stages.append(dict(name=f"{prefix} {name}",deliveries=rows))
            final_head=book.project()
            assert sum(final_head["balances"].values())==0
            assert final_head["balances"]["BANK_CASH"]==net
            trials.append(dict(seed=seed,tenant=tenant,stages=stages))
    return trials


def varied(seed, tenant, pair):
    """Choose the graph before amounts. Both tenants reuse the pair's references."""
    rng = random.Random(seed)
    mode = rng.choice(("single", "split", "late", "missing", "ambiguous", "reversal", "mismatch", "wrong-link"))
    members, refunds, delayed = rng.randint(1, 3), rng.randrange(4), rng.choice([True, False])
    prefix = f"varied-{pair}"
    payout, declaration = prefix + "-out", prefix + "-decl"
    opening, closing, movements = [], [], []
    net = 0
    for i in range(members):
        key = f"{prefix}-{i}"
        row = row_builder(tenant, key + "-pay", payout)
        cap = key + "-cap"
        gross = rng.randint(100_000, 9_000_000)
        order = gross + (1 if mode == "mismatch" and i == 0 else 0)
        opening.append(row(key + "-order", "ORDER_CREATED", order, group=None, second=0))
        target = closing if delayed and i == 0 else opening
        target.append(row(cap, "CAPTURE", gross, second=1))
        net += gross
        if (delayed and i == 0) or rng.choice([True, False]):
            fee = rng.randint(1, 999)
            opening.append(row(key + "-fee", "PROCESSING_FEE", fee, cap))
            net -= fee
        for n in range(refunds if i == 0 else 0):
            amount = rng.randint(1, 500)
            closing.append(row(f"{key}-refund-{n}", "REFUND", amount, cap))
            net -= amount
        if rng.choice([True, False]):
            dispute = rng.randint(1000, 5000)
            opening.append(row(key + "-debit", "CHARGEBACK_DEBIT", dispute, cap))
            returned = rng.choice([0, dispute // 2, dispute])
            if returned:
                closing.append(row(key + "-return", "CHARGEBACK_REVERSAL", returned, key + "-debit", second=3))
            net -= dispute - returned
    bank = row_builder(tenant, None, payout)
    closing.append(bank(declaration, "PAYOUT_DECLARED", net, second=4))
    rng.shuffle(opening)
    rng.shuffle(closing)
    stages = [("opening", opening), ("declaration", closing)]
    if mode in ("missing", "late"):
        stages.append(("closed", [bank(prefix + "-close", "SOURCE_WINDOW_CLOSED", 0, second=6)]))
    if mode != "missing":
        parts = {"split": 3, "ambiguous": 2}.get(mode, 1)
        link = {"ambiguous": None, "wrong-link": prefix + "-other"}.get(mode, declaration)
        total = net - 1 if mode == "mismatch" else net
        cuts = [0, *sorted(rng.sample(range(1, total), parts - 1)), total]
        for n in range(parts):
            movements.append(bank(f"{prefix}-bank-{n}", "BANK_SETTLEMENT", cuts[n + 1] - cuts[n], link, second=5))
        stages.append(("bank", movements))
    if mode == "reversal":
        amount = rng.randint(1, net - 1)
        stages.append(("returned", [bank(prefix + "-return", "BANK_REVERSAL", -amount, prefix + "-bank-0", second=7)]))
        stages.append(("replacement", [bank(prefix + "-replace", "BANK_SETTLEMENT", amount, declaration, second=8)]))
    return dict(seed=seed, tenant=tenant, stages=[
        dict(name=f"{prefix} {mode} {name}", deliveries=rows) for name, rows in stages])


def independent():
    return [varied(seed, TENANTS[i % 2], i // 2) for i, seed in enumerate(SEEDS)]


def counts(trials):
    bodies, shapes = set(), set()
    for trial in trials:
        stages = [s["deliveries"] for s in trial["stages"]]
        bodies.add(json.dumps([[{k:v for k,v in event.items() if k != "tenantId"} for event in stage]
                               for stage in stages], sort_keys=True))
        shapes.add(tuple(tuple(sorted(event["eventType"] for event in stage)) for stage in stages))
    return (len(bodies), len(shapes), len(trials), sum(len(t["stages"]) for t in trials))


def render(trials):
    return (json.dumps(trials, sort_keys=True, separators=(",", ":")) + "\n").encode()


def checked_inputs(write=False):
    trials = []
    for path, group in ((INPUT, generate()), (VARIED, independent())):
        data = render(group)
        if write:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"{path.name} differs from seed inputs")
        trials.extend(group)
    return trials


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    trials = checked_inputs(args.write)
    print("%d distinct bodies, %d stage shapes, %d tenant executions, %d boundaries" % counts(trials))
