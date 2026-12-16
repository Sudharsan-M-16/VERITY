
"""Strict benchmark oracle. For ordered receipts, disputes, splits, incomplete
histories and cutoff comparisons use verify.lifecycle and verify.compare_lifecycle.
"""
from collections import defaultdict


WORKLOAD_SOURCES = {
    "ORDER_CREATED": "MERCHANT", "CAPTURE": "PROCESSOR", "PROCESSING_FEE": "PROCESSOR",
    "REFUND": "PROCESSOR", "PAYOUT_DECLARED": "PROCESSOR", "BANK_SETTLEMENT": "BANK",
}


def validate_workload_event(row):
    kind = row.get("eventType")
    if not isinstance(kind, str) or kind not in WORKLOAD_SOURCES or row.get("source") != WORKLOAD_SOURCES[kind]:
        raise ValueError("Unsupported workload source or event type")
    amount = row.get("amountMinor")
    if row.get("currency") != "INR" or type(amount) is not int:
        raise ValueError("Oracle supports canonical INR minor units")
    # In this benchmark, fees and refunds use positive magnitudes. Their
    # accounting direction is determined by the posting, never the input sign.
    minimum = 0 if kind == "PAYOUT_DECLARED" else 1
    if not minimum <= amount <= 2**63 - 1:
        raise ValueError("Workload amount outside supported signed 64-bit range or sign")
    if kind != "ORDER_CREATED" and not row.get("payoutRef"):
        raise ValueError("Financial event is missing its payout reference")
    return row


def identities(events):
    transport = {}
    economics = {}
    tenant = None
    for event in events:
        key = event["tenantId"], event["source"], event["sourceEventId"]
        if tenant is None:
            tenant = key[0]
        elif key[0] != tenant:
            raise ValueError("Oracle export keys require a single tenant")
        if key in transport:
            if transport[key] != event:
                raise ValueError(f"Conflicting transport identity {key}")
            continue
        transport[key] = event
        effect = event["tenantId"], event["source"], event["eventType"], event["sourceRecordId"]
        if effect in economics:
            raise ValueError(f"Economic duplicates are outside this workload: {effect}")
        economics[effect] = event
    return economics


def evaluate_by_tenant(events):
    """Keep separate effect, payout, and balance maps even when references overlap."""
    partitions = defaultdict(list)
    for row in events:
        partitions[row["tenantId"]].append(row)
    return {tenant: evaluate(rows) for tenant, rows in sorted(partitions.items())}


def evaluate(events):
    # Validate every delivery before deduplication: True == 1 in Python.
    economic = identities(map(validate_workload_event, events))
    expected_journals = {}
    expected_payouts = defaultdict(lambda: {"member_total": 0, "processor": None, "bank": None, "members": []})
    accounts = {
        "CAPTURE": ("PROCESSOR_RECEIVABLE", "SALES_REVENUE"),
        "PROCESSING_FEE": ("PROCESSING_FEE_EXPENSE", "PROCESSOR_RECEIVABLE"),
        "REFUND": ("SALES_RETURNS", "PROCESSOR_RECEIVABLE"),
        "BANK_SETTLEMENT": ("BANK_CASH", "PROCESSOR_RECEIVABLE"),
    }
    for (tenant, source, kind, record), row in economic.items():
        amount = row["amountMinor"]
        if kind == "ORDER_CREATED":
            continue
        batch = expected_payouts[row["payoutRef"]]
        ref = row["sourceEventId"]
        if kind == "PAYOUT_DECLARED":
            if batch["processor"] is not None:
                raise ValueError("Workload has a duplicate payout declaration")
            batch["processor"] = amount
            continue
        debit, credit = accounts[kind]
        expected_journals[f"{source}:{kind}:{record}"] = {
            "debit": debit, "credit": credit, "amountMinor": amount, "currency": "INR"}
        batch["members"].append(ref)
        if kind == "BANK_SETTLEMENT":
            if batch["bank"] is not None:
                raise ValueError("Workload has more than one statement line per payout")
            batch["bank"] = amount
        else:
            batch["member_total"] += amount if debit == "PROCESSOR_RECEIVABLE" else -amount
    decisions = {}
    for ref, batch in expected_payouts.items():
        bank, declared, member_total = batch["bank"], batch["processor"], batch["member_total"]
        if bank is None or declared != member_total:
            raise ValueError(f"Unsupported incomplete payout history {ref}")
        residual = bank - member_total
        decisions[ref] = {"status": "MATCHED" if residual == 0 else "AMOUNT_MISMATCH",
                          "expectedNetMinor": member_total, "observedNetMinor": bank, "deltaMinor": residual,
                          "allocated": sorted(batch["members"]) if residual == 0 else []}
    balances = defaultdict(int)
    for item in expected_journals.values():
        balances[item["debit"]] += item["amountMinor"]
        balances[item["credit"]] -= item["amountMinor"]
    return {"journals": expected_journals, "payouts": decisions, "debit_positive_balances": dict(balances)}
