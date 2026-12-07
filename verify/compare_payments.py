"""Verify the final exact-reference projection independently of payout journals."""
import argparse
import json
import sqlite3
import sys
import tempfile
from collections import defaultdict
from contextlib import closing
from itertools import zip_longest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.reference import identities
from verify.workload_input import verified_rows


def expected_payments(events):
    groups = defaultdict(lambda: {"ORDER_CREATED": [], "CAPTURE": []})
    for event in identities(events).values():
        kind = event["eventType"]
        if kind in {"ORDER_CREATED", "CAPTURE"}:
            groups[event["paymentRef"]][kind].append(event)
    expected = {}
    for ref, group in groups.items():
        orders, captures = group["ORDER_CREATED"], group["CAPTURE"]
        order = orders[0] if len(orders) == 1 else None
        capture = captures[0] if len(captures) == 1 else None
        intended = order["amountMinor"] if order else None
        observed = capture["amountMinor"] if capture else None
        expected[ref] = payment(ref, len(orders), len(captures), intended, observed,
                                order.get("orderRef") if order else None, capture.get("orderRef") if capture else None)
    return expected


def payment(ref, orders, captures, intended, observed, order_ref, capture_ref):
    delta = observed - intended if intended is not None and observed is not None else None
    if orders > 1 or captures > 1:
        status = "AMBIGUOUS"
    elif not orders or not captures:
        status = "PENDING"
    elif capture_ref not in (None, order_ref):
        status = "STATUS_MISMATCH"
    elif delta:
        status = "AMOUNT_MISMATCH"
    else:
        status = "MATCHED"
    return {"paymentRef": ref, "status": status, "expectedMinor": intended,
            "observedMinor": observed, "deltaMinor": delta}


def canonical(row):
    return json.dumps(row, separators=(",", ":"), sort_keys=True)


def compare_disk(events, actual_rows, spool_dir):
    """Validate input identity on disk and compare two bounded-memory cursors."""
    with tempfile.TemporaryDirectory(prefix="payment-oracle-", dir=spool_dir) as directory:
        db = sqlite3.connect(Path(directory) / "projection.sqlite")
        try:
            db.executescript("""
                PRAGMA temp_store=FILE;
                PRAGMA cache_size=-4096;
                CREATE TABLE intake (
                    source TEXT, delivery TEXT, kind TEXT, record TEXT, body TEXT,
                    PRIMARY KEY(source,delivery), UNIQUE(source,kind,record)
                );
                CREATE TABLE members (ref TEXT, kind TEXT, amount INTEGER, order_ref TEXT);
                CREATE INDEX members_ref ON members(ref);
                CREATE TABLE actual (ref TEXT PRIMARY KEY, body TEXT);
            """)
            tenant = None
            for row in events:
                tenant = row["tenantId"] if tenant is None else tenant
                if tenant != row["tenantId"]:
                    raise ValueError("Oracle export keys require a single tenant")
                source, delivery, kind, record = (row[field] for field in
                    ("source", "sourceEventId", "eventType", "sourceRecordId"))
                body = canonical(row)
                prior = db.execute("SELECT body FROM intake WHERE source=? AND delivery=?", (source, delivery)).fetchone()
                if prior:
                    if prior[0] != body:
                        raise ValueError("Conflicting transport identity")
                    continue
                try:
                    db.execute("INSERT INTO intake VALUES (?,?,?,?,?)", (source, delivery, kind, record, body))
                except sqlite3.IntegrityError as error:
                    raise ValueError("Economic duplicates are outside this workload") from error
                if kind in {"ORDER_CREATED", "CAPTURE"}:
                    db.execute("INSERT INTO members VALUES (?,?,?,?)",
                               (row["paymentRef"], kind, row["amountMinor"], row.get("orderRef")))
            try:
                db.executemany("INSERT INTO actual VALUES (?,?)",
                               ((row["paymentRef"], canonical(row)) for row in actual_rows))
            except sqlite3.IntegrityError as error:
                raise ValueError("Duplicate payment projection") from error
            expected = db.execute("""
                SELECT ref,
                    count(*) FILTER (WHERE kind='ORDER_CREATED'),count(*) FILTER (WHERE kind='CAPTURE'),
                    min(amount) FILTER (WHERE kind='ORDER_CREATED'),min(amount) FILTER (WHERE kind='CAPTURE'),
                    min(order_ref) FILTER (WHERE kind='ORDER_CREATED'),min(order_ref) FILTER (WHERE kind='CAPTURE')
                FROM members GROUP BY ref ORDER BY ref
            """)
            count = 0
            with closing(expected), closing(db.execute("SELECT body FROM actual ORDER BY ref")) as actual:
                for aggregate, observed in zip_longest(expected, actual):
                    if aggregate is None or observed is None:
                        raise ValueError("Missing or unexpected payment projection")
                    ref, orders, captures, intended, amount, order_ref, capture_ref = aggregate
                    computed = payment(ref, orders, captures, intended if orders == 1 else None,
                                       amount if captures == 1 else None, order_ref, capture_ref)
                    if canonical(computed) != observed[0]:
                        raise ValueError(f"Exact-reference payment projection differs for {ref}")
                    count += 1
            return count
        finally:
            db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workload", type=Path)
    parser.add_argument("actual", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.workload / "manifest.json").read_text(encoding="utf-8"))
    try:
        with args.actual.open(encoding="utf-8-sig") as stream:
            count = compare_disk(verified_rows(args.workload / "events.ndjson", manifest["event_sha256"]),
                                 (json.loads(line) for line in stream if line.strip()), args.actual.parent)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(json.dumps({"verified_payment_projections": count}))
