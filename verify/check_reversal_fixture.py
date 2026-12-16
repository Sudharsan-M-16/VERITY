"""Independently reconcile the worked compensating-reversal fixture."""

import json
import sys
from uuid import UUID
from collections import Counter
from pathlib import Path


def check(report):
    if UUID(report["originalJournalId"]) != UUID(report["reversalOf"]):
        raise ValueError("Compensation references a different journal")
    capture, initial_settlement, final_settlement = 100, 90, 10
    shortfall = capture - initial_settlement
    receiver = "PROCESSOR_RECEIVABLE"
    expense = "SETTLEMENT_SHORTFALL_EXPENSE"
    if sorted(report.get("adjustment", [])) != sorted([
            f"{expense}:DEBIT:{shortfall}", f"{receiver}:CREDIT:{shortfall}"]):
        raise ValueError("Original journal does not recognize the worked shortfall")
    changes = Counter()
    for account, side, amount in (line.split(":") for line in report["reversal"]):
        if side not in ("DEBIT", "CREDIT") or not amount.isdecimal() or int(amount) <= 0:
            raise ValueError("Unexpected journal side")
        changes[account] += int(amount) if side == "DEBIT" else -int(amount)
    if len(report["reversal"]) != 2 or dict(changes) != {receiver: shortfall, expense: -shortfall}:
        raise ValueError("Reversal does not invert the original shortfall")
    expected = {
        "BANK_CASH": initial_settlement + final_settlement,
        "SALES_REVENUE": -capture,
        receiver: capture - initial_settlement - shortfall - final_settlement + changes[receiver],
        expense: shortfall + changes[expense],
    }
    accounts = {key: int(amount) for key, amount in (line.split(":") for line in report["balances"])}
    if len(report["balances"]) != len(expected) or accounts != expected or sum(accounts.values()) != 0:
        raise ValueError("Ledger balances do not agree with independent accounting")


if __name__ == "__main__":
    check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    print("Verified shortfall posting, linked compensation and final ledger balances")
