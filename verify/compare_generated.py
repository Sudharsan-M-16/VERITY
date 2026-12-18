"""Compare generated PostgreSQL snapshots and re-read reports to source evidence."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from verify.compare_lifecycle import equal, index, read, reconcile_stage
from verify.generated_lifecycle import checked_inputs, counts
from verify.lifecycle import History, instant


def reported_totals(book, projection, cutoff):
    """Derive the default-policy report at a drained, committed receipt boundary."""
    sources = {}
    for identity, row in book.receipts.items():
        source = row["source"]
        summary = sources.setdefault(source, dict(source=source, currency="INR", received=0,
                                                  completed=0, quarantined=0, pending=0))
        summary["received"] += 1
        state = book.states[identity][0]
        summary[{"DONE": "completed", "QUARANTINED": "quarantined", "WAITING": "pending"}[state]] += 1

    # The report uses account-normal signs, unlike the debit-positive trial balance.
    balances = Counter()
    for journal in projection["journals"].values():
        if journal["effective"] <= cutoff:
            for account, side, amount, _ in journal["lines"]:
                normal = "CREDIT" if account == "SALES_REVENUE" else "DEBIT"
                balances[account] += amount if side == normal else -amount

    groups = defaultdict(list)
    for head in projection["payouts"].values():
        groups[head["status"]].append(head)
    payouts = {}
    for status, heads in groups.items():
        observed = [h["observedNetMinor"] for h in heads if h["observedNetMinor"] is not None]
        unresolved = [abs(h["deltaMinor"]) for h in heads if status != "MATCHED" and h["deltaMinor"] is not None]
        payouts[status] = dict(status=status, currency="INR", payouts=len(heads),
                               completeWindows=sum(h["sourceWindowComplete"] for h in heads),
                               expectedMinor=sum(h["expectedNetMinor"] for h in heads),
                               observedMinor=sum(observed) if observed else None,
                               unresolvedAbsoluteDeltaMinor=sum(unresolved) if unresolved else None)
    return {"sources": sources, "payouts": payouts,
            "balances": {k: dict(accountCode=k, currency="INR", balanceMinor=v) for k, v in balances.items()},
            "adjustments": []}


def verify_trial(trial, actual):
    equal("seed", trial["seed"], actual["seed"])
    equal("tenant", trial["tenant"], actual["tenant"])
    equal("boundary count", len(trial["stages"]), len(actual["snapshots"]))
    book = History(trial["tenant"])
    ids = {}
    previous = ""
    for stage, snapshot in zip(trial["stages"], actual["snapshots"]):
        result = reconcile_stage(stage, snapshot, book, ids)
        cutoff, report = instant(snapshot["cutoff"]), snapshot["report"]
        if cutoff <= previous:
            raise ValueError("Cutoffs must increase after each committed stage")
        previous = cutoff
        equal("requested cutoff", cutoff, instant(report["asOf"]))
        equal("historical report", reported_totals(book, result, cutoff),
              {"sources": index(report["sources"], "source"), "payouts": index(report["payouts"], "status"),
               "balances": index(report["balances"], "accountCode"), "adjustments": report["adjustments"]})
    return set(ids.values())


def verify(path):
    inputs, observed = checked_inputs(), read(path)
    equal("trial count", len(inputs), len(observed))
    for i, (trial, actual) in enumerate(zip(inputs, observed)):
        try:
            ids = verify_trial(trial, actual)
        except ValueError as exc:
            raise ValueError(f"Seed {trial['seed']} {trial['tenant']}: {exc}") from exc
        if i % 2 == 0:
            first = ids
        elif first & ids:
            raise ValueError("Receipt reused across the tenant pair")
    print("%d distinct bodies, %d stage shapes, %d tenant executions, %d PostgreSQL boundaries "
          "and corresponding fixed-cutoff reports agree" % counts(inputs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    verify(parser.parse_args().observations)
