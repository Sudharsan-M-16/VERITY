"""Seeded source-only histories for the PostgreSQL lifecycle comparison.

Generation uses no Java output. Both synthetic tenants deliberately reuse references.
Run with --write to maintain the reviewed input file, then without it to check bytes.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import random

from verify.lifecycle import History, MAX

INPUT = Path(__file__).resolve().parents[1] / "src/test/resources/generated-lifecycle.json"


def generate():
    trials = []
    for seed in (7, 81, 915, 20261216):
        for tenant in ("demo-merchant-01", "demo-merchant-02"):
            rng = random.Random(seed)
            prefix = "generated-" + str(seed)
            pay, payout, cap, debit, declaration = [prefix + "-" + n for n in ("pay","out","capture","debit","decl")]
            gross = MAX if seed == 7 else rng.randint(100_000, 9_000_000)
            fee, refund = rng.randint(1, 999), rng.randint(2, 999)
            def row(key, kind, amount, parent=None, payment=pay, group=payout, second=2):
                source = "BANK" if kind.startswith("BANK_") else "MERCHANT" if kind == "ORDER_CREATED" else "PROCESSOR"
                item = dict(tenantId=tenant, schemaVersion=1, source=source, eventType=kind,
                            sourceEventId=key, sourceRecordId=key, amountMinor=amount,
                            currency="INR", occurredAt=f"2026-12-01T00:00:{second:02d}Z", attributes={})
                if kind == "ORDER_CREATED":item["orderRef"]=prefix+"-order"
                for k,v in (("paymentRef",payment),("payoutRef",group),("relatedRecordRef",parent)):
                    if v is not None:item[k]=v
                return item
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


def render():
    return json.dumps(generate(),sort_keys=True,separators=(",",":"))+"\n"


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    data=render().encode()
    if args.write:INPUT.write_bytes(data)
    elif INPUT.read_bytes()!=data:raise SystemExit("Generated histories differ from seed inputs")
    print("Eight histories, four seeds, two isolated tenants, three boundaries each")
