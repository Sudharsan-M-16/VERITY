"""Corrupt copies of live VerityPostgresIT exports to test the checkers, not the application."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from verify.check_allocation_fixture import check as ownership
from verify.check_reversal_fixture import check as compensation


def reject(check, source, mutate):
    damaged = deepcopy(source)
    mutate(damaged)
    try:
        check(damaged)
    except ValueError:
        return
    raise AssertionError("Verifier accepted a damaged governance export")


def verify(directory):
    allocation = json.loads((directory / "allocation-reacquisition-fixture.json").read_bytes())
    reversal = json.loads((directory / "shortfall-reversal-fixture.json").read_bytes())
    ownership(allocation)
    compensation(reversal)
    reject(compensation, reversal, lambda r: r.update(reversalOf="00000000-0000-0000-0000-000000000000"))
    reject(compensation, reversal, lambda r: r["balances"].append(r["balances"][0]))
    reject(compensation, reversal, lambda r: r.update(reversal=[
        "PROCESSOR_RECEIVABLE:CREDIT:-10", "SETTLEMENT_SHORTFALL_EXPENSE:DEBIT:-10"]))
    reject(ownership, allocation, lambda r: r.update(released=r["manual"]))
    reject(ownership, allocation, lambda r: r.update(released=r["automatic"]))
    reject(ownership, allocation, lambda r: r["cutoffs"].reverse())
    reject(ownership, allocation, lambda r: r["automatic"][0].update(decidedAt=r["cutoffs"][0]))
    reject(ownership, allocation, lambda r: r["manual"][0].update(recommendationId=None))
    reject(ownership, allocation, lambda r: r["automatic"][0]["eventIds"].append(r["automatic"][0]["eventIds"][0]))
    reject(ownership, allocation, lambda r: r["manual"][0].update(currency="USD"))
    print("Both governance exports verified and 10 deliberate export corruptions rejected")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
