"""Compare live, staged PostgreSQL exports to an independent source-only reconstruction."""
import argparse
import json
from pathlib import Path
from uuid import UUID

from verify.lifecycle import History, canonical, instant

SCENARIO = Path(__file__).resolve().parents[1] / "src/test/resources/settlement-lifecycle.json"


def unique_pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate field in input")
    return result


def read(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique_pairs)


def equal(label, expected, actual):
    # JSON equality must distinguish whole minor units from booleans and floats.
    if json.dumps(expected, sort_keys=True, allow_nan=False) != json.dumps(actual, sort_keys=True, allow_nan=False):
        raise ValueError(f"{label} differs from the source-only reconstruction")


def index(rows, key):
    by_id = {row[key]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError(f"Duplicate {key}")
    return by_id


def reconcile_stage(stage, snapshot, book, ids):
    equal("boundary", stage["name"], snapshot["name"])
    equal("delivery count", len(stage["deliveries"]), len(snapshot["deliveries"]))
    for delivery, reply in zip(stage["deliveries"], snapshot["deliveries"]):
        key, http, disposition = book.receive(delivery)
        receipt = str(UUID(reply["id"]))
        equal("receipt response", {"http": http, "result": disposition, "id": ids.setdefault(key, receipt)}, reply)
    keys = {uid: key for key, uid in ids.items()}
    equal("distinct IDs", len(ids), len(keys))
    book.drain()
    expected = book.project()
    actual = index(snapshot["receipts"], "id")
    equal("receipt coverage", sorted(keys), sorted(actual))
    for uid, key in keys.items():
        row = actual[uid]
        equal("canonical payload", book.receipts[key], canonical(row["payload"]))
        equal("worker disposition", book.states[key], [row["status"], row["reason"]])
        equal("economic recognition", book.states[key] == ("DONE", None), row["recognized"])
        equal("conflict count", len(book.conflicts[key]), row["conflicts"])
    journals = index(snapshot["journals"], "effect")
    equal("economic journal keys", sorted(expected["journals"]), sorted(journals))
    for effect, entry in expected["journals"].items():
        journal = journals[effect]
        equal(f"journal {effect}", {**entry, "effect": effect},
              {**journal, "effective": instant(journal["effective"]), "receipt": keys[journal["receipt"]]})
    balances = index(snapshot["balances"], "account")
    equal("signed balances", {k: {"account": k, "currency": "INR", "net": v}
                              for k, v in expected["balances"].items()}, balances)
    equal("journal conservation", 0, sum(expected["balances"].values()))
    owners = index(snapshot["owners"], "receipt")
    equal("movement ownership", expected["owners"],
          {keys[k]: [v["payout"], v["kind"], v["amount"]] for k, v in owners.items()})
    for kind in ("payments", "payouts"):
        decisions = index(snapshot[kind], "reference")
        equal(kind, sorted(expected[kind]), sorted(decisions))
        for ref, head in expected[kind].items():
            stored = decisions[ref]
            detail = stored["details"]
            version = stored["version"]
            if type(version) is not int or version < 1:
                raise ValueError("Invalid decision version")
            equal(f"{ref} status", head["status"], stored["status"])
            equal(f"{ref} evidence records", head["evidence"], sorted(keys[uid] for uid in stored["proof"]))
            equal(f"{ref} evidence details", head["evidence"], sorted(keys[uid] for uid in detail["evidenceEventIds"]))
            equal("decision reference", ref, detail[kind[:-1] + "Ref"])
            equal("decision currency", "INR", detail["currency"])
            for field, value in head.items():
                if field == "evidence":
                    continue
                if field == "excessDebitMinor" and value is None:
                    equal(f"{ref} excess field", None, detail.get(field))
                    continue
                observed = detail[field]
                if field == "bankCutoff" and observed is not None:
                    observed = instant(observed)
                equal(f"{ref} {field}", value, observed)
            if kind == "payouts":
                moves = sorted(k for k, v in expected["owners"].items() if v[0] == ref)
                equal(f"{ref} allocations", moves, sorted(keys[uid] for uid in detail["allocatedEventIds"]))
                for key in moves:
                    equal("active owner version", version, owners[ids[key]]["version"])
    return expected


def compare(stages, snapshots):
    if not stages or not stages[0]["deliveries"]:
        raise ValueError("Empty scenario")
    equal("boundary count", len(stages), len(snapshots))
    book = History(stages[0]["deliveries"][0]["tenantId"])
    ids = {}
    return [reconcile_stage(stage, snapshot, book, ids) for stage, snapshot in zip(stages, snapshots)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    stages, snapshots = read(SCENARIO), read(args.observations)
    projections = compare(stages, snapshots)
    for stage, snap, expected in zip(stages, snapshots, projections):
        print(f"{stage['name']}: {len(snap['receipts'])} receipts, {len(expected['journals'])} journals, "
              f"{len(expected['payments'])} payments, {len(expected['payouts'])} payouts, "
              f"{len(expected['owners'])} current ownership links agree")


if __name__ == "__main__":
    main()
