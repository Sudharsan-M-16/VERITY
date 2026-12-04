
"""Three independently shaped source files for the hand-calculated demo."""
import argparse
import csv
import json
from pathlib import Path

MERCHANT = [
    {"order_id": "demo-order", "intent_id": "demo-pay", "price_paise": 100000},
]
PROCESSOR = [
    {"event": "captured", "record": "demo-capture", "gross": 100000, "payment": "demo-pay", "batch": "demo-batch"},
    {"event": "fee", "record": "demo-fee", "gross": 2000, "payment": "demo-pay", "batch": "demo-batch",
     "linked_capture": "demo-capture"},
    {"event": "payout", "record": "demo-declaration", "gross": 98000, "batch": "demo-batch"},
]
BANK = [{"statement_line": "demo-credit", "processor_batch": "demo-batch", "credit_paise": 98000}]
TRUTH = {"payment_status": "MATCHED", "payout_status": "MATCHED", "receivable_minor": 0,
         "bank_minor": 98000, "fees_minor": 2000, "journal_count": 3}


def write_fixtures(path):
    path.mkdir(parents=True, exist_ok=True)
    (path / "merchant.json").write_text(json.dumps(MERCHANT), encoding="utf-8")
    with (path / "processor.ndjson").open("w", encoding="utf-8") as stream:
        for row in PROCESSOR:
            stream.write(json.dumps(row) + "\n")
    with (path / "bank.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(BANK[0]))
        writer.writeheader()
        writer.writerows(BANK)
    (path / "truth.json").write_text(json.dumps(TRUTH, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    write_fixtures(parser.parse_args().output)
