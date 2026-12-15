"""Check the walkthrough against persisted records, independently of console rendering."""
from collections import Counter, defaultdict
import json
import re

from verify.compare_payments import expected_payments
from verify.reference import evaluate


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(rows, payments, payouts, query, checks):
    # Query only names produced by the fixed simulator. Do not accept arbitrary SQL text.
    tenant, = {row["tenantId"] for row in rows}
    check(tenant == "demo-merchant-01", "Unexpected demonstration tenant")
    names = [r["sourceEventId"] for r in rows]
    check(all(re.fullmatch("[a-zA-Z0-9_-]+", n) for n in names + list(payments) + list(payouts)), "Invalid fixture name")

    def literals(values):
        return ",".join("'" + name + "'" for name in values)

    def latest(kind, refs):
        data = query(f"""SELECT DISTINCT ON ({kind}_ref) details FROM {kind}_decisions
                WHERE tenant_id='{tenant}' AND {kind}_ref IN ({literals(refs)})
                ORDER BY {kind}_ref,decision_id DESC;""")
        observed = {item[kind+"Ref"]: item for item in map(json.loads, data)}
        check({key: item["status"] for key, item in observed.items()} == refs, kind + " status differs")
        return observed

    pay, out = latest("payment", payments), latest("payout", payouts)
    for ref, truth in expected_payments(rows).items():
        check(all(pay[ref][key] == value for key, value in truth.items()), "Payment projection differs")
    groups = defaultdict(list)
    journals = {}
    accounts = {
        "CAPTURE": ("PROCESSOR_RECEIVABLE", "SALES_REVENUE"),
        "PROCESSING_FEE": ("PROCESSING_FEE_EXPENSE", "PROCESSOR_RECEIVABLE"),
        "BANK_SETTLEMENT": ("BANK_CASH", "PROCESSOR_RECEIVABLE"),
    }
    for row in rows:
        kind = row["eventType"]
        if "payoutRef" in row:
            groups[row["payoutRef"]].append(row)
        if kind in accounts:
            debit, credit = accounts[kind]
            journals[":".join((row["source"], kind, row["sourceRecordId"]))] = {
                "debit": debit, "credit": credit, "amountMinor": row["amountMinor"], "currency": "INR"}
    # The benchmark oracle accepts complete single-bank histories only.
    comparable = 0
    for ref, group in groups.items():
        members = [e for e in group if e["eventType"] != "SOURCE_WINDOW_CLOSED"]
        bank = [e for e in members if e["eventType"] == "BANK_SETTLEMENT"]
        if len(bank) == 1:
            reference = evaluate(members)
            for key, value in reference["journals"].items():
                check(journals[key] == value, "Journal oracle differs")
            for key, value in reference["payouts"][ref].items():
                if key != "allocated":
                    check(out[ref][key] == value, "Single-bank reference model differs")
            comparable += 1
        gross, = [e["amountMinor"] for e in members if e["eventType"] == "CAPTURE"]
        fee, = [e["amountMinor"] for e in members if e["eventType"] == "PROCESSING_FEE"]
        net = gross - fee
        observed = None if not bank or payouts[ref] == "AMBIGUOUS" else sum(r["amountMinor"] for r in bank)
        expect = dict(grossMinor=gross, feeMinor=fee, expectedNetMinor=net, declaredNetMinor=net,
                      observedNetMinor=observed, deltaMinor=None if observed is None else observed-net)
        check(all(out[ref][name] == amount for name, amount in expect.items()), "Payout amounts differ")
    actual = query(f"""
        SELECT j.economic_effect_key,j.currency,l.side,l.account_code,l.amount_minor
        FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
        JOIN source_events e USING (tenant_id,event_id)
        WHERE e.tenant_id='{tenant}' AND e.source_event_id IN ({literals(names)});
        """)
    expected = [f"{key}|INR|{side.upper()}|{item[side]}|{item['amountMinor']}"
                for key, item in journals.items() for side in ("debit", "credit")]
    check(sorted(actual) == sorted(expected), "Posted journal lines differ")
    labels = re.findall("^SELECT '([a-z_]+)'", checks, re.M)
    check(len(labels) >= 8 and query(checks) == [label+"|0" for label in labels], "SQL invariant failed")
    return dict(receipts=len(rows), journals=len(journals), exact_lines=len(actual), payments=len(pay), payouts=len(out),
                outcomes=dict(sorted(Counter(payouts.values()).items())), single_bank_oracle=comparable,
                zero_checks=len(labels), sums_minor={kind:sum(r["amountMinor"] for r in rows if r["eventType"] == kind)
                                                   for kind in accounts})
