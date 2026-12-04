
"""Normalize merchant JSON, processor NDJSON and bank CSV into VERITY v1."""
import argparse
import csv
import json
from pathlib import Path

PROCESSOR_TYPES = {
    "captured": "CAPTURE", "fee": "PROCESSING_FEE", "payout": "PAYOUT_DECLARED",
    "refund": "REFUND", "chargeback": "CHARGEBACK_DEBIT", "chargeback_reversed": "CHARGEBACK_REVERSAL",
}
DEMO_TIME = "2026-12-03T10:00:00Z"


def minor_units(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        return int(value)
    raise ValueError("Amount must be integer minor units")


def canonical(tenant, source, kind, record, amount, *, occurred, **references):
    return {"schemaVersion": 1, "tenantId": tenant, "source": source, "eventType": kind,
            "sourceEventId": f"{kind.lower()}-{record}", "sourceRecordId": record,
            "amountMinor": minor_units(amount), "currency": "INR", "occurredAt": occurred, **references}


def merchant(rows, tenant):
    for row in rows:
        yield canonical(tenant, "MERCHANT", "ORDER_CREATED", row["order_id"], row["price_paise"],
                        paymentRef=row["intent_id"], orderRef=row["order_id"],
                        occurred=row.get("placed_at", DEMO_TIME))


def processor(rows, tenant):
    for row in rows:
        yield canonical(tenant, "PROCESSOR", PROCESSOR_TYPES[row["event"]], row["record"], row["gross"],
                        paymentRef=row.get("payment"), payoutRef=row["batch"], orderRef=row.get("merchant_order"),
                        relatedRecordRef=row.get("linked_capture") or row.get("linked_debit"),
                        occurred=row.get("posted_at", DEMO_TIME))


def bank(rows, tenant):
    for row in rows:
        yield canonical(tenant, "BANK", "BANK_SETTLEMENT", row["statement_line"], row["credit_paise"],
                        payoutRef=row["processor_batch"], occurred=row.get("value_at") or DEMO_TIME)


def events(directory, tenant):
    yield from merchant(json.loads((directory / "merchant.json").read_text(encoding="utf-8")), tenant)
    with (directory / "processor.ndjson").open(encoding="utf-8") as stream:
        yield from processor((json.loads(line) for line in stream if line.strip()), tenant)
    with (directory / "bank.csv").open(encoding="utf-8", newline="") as stream:
        yield from bank(csv.DictReader(stream), tenant)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", type=Path)
    parser.add_argument("--tenant", default="demo-merchant-01")
    options = parser.parse_args()
    for event in events(options.sources, options.tenant):
        print(json.dumps(event, separators=(",", ":")))
