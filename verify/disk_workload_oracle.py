"""Calculate and verify a canonical workload digest with disk-backed state."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
from itertools import groupby
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify.compare_payments import canonical
from verify.reference import evaluate
from verify.workload_input import verified_rows


def populate(db, events, tenant=None):
    counts = Counter()
    for row in events:
        counts[row["source"]] += 1
        tenant = row["tenantId"] if tenant is None else tenant
        if row["tenantId"] != tenant:
            raise ValueError("Oracle export keys require a single tenant")
        kind, body = row["eventType"], canonical(row)
        if row["currency"] != "INR" or type(row["amountMinor"]) is not int:
            raise ValueError("Oracle supports canonical INR minor units")
        if kind != "ORDER_CREATED" and not row.get("payoutRef"):
            raise ValueError("Financial event is missing its payout reference")
        prior = db.execute("SELECT body FROM intake WHERE source=? AND delivery=?",
                           (row["source"], row["sourceEventId"])).fetchone()
        if prior:
            if prior[0] != body:
                raise ValueError("Conflicting transport identity")
            continue
        try:
            db.execute("INSERT INTO intake VALUES (?,?,?,?,?,?)",
                       (row["source"], row["sourceEventId"], kind, row["sourceRecordId"],
                        row.get("payoutRef") if kind != "ORDER_CREATED" else None, body))
        except sqlite3.IntegrityError as error:
            raise ValueError("Economic duplicates are outside this workload") from error
    return counts


def write_map(emit, name, rows):
    emit(canonical(name).encode() + b":{")
    first = True
    for key, body in rows:
        if not first:
            emit(b",")
        emit((canonical(key) + ":" + body).encode())
        first = False
    emit(b"}")


def actual_digest(path):
    """Hash the observed canonical file, excluding the export's final newline."""
    digest = hashlib.sha256()
    tail = b""
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            block = tail + chunk
            digest.update(block[:-1])
            tail = block[-1:]
    if tail != b"\n":
        raise ValueError("Canonical state export is incomplete")
    return digest.hexdigest()


def label_for_tenant(label, tenant):
    if "tenantId" not in label:
        return label
    if label["tenantId"] != tenant:
        raise ValueError("Payout label belongs to a different tenant")
    return {key: value for key, value in label.items() if key != "tenantId"}


def digest_workload(folder, spool, tenant=None):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="verity-workload-oracle-", dir=spool) as scratch:
        path = Path(scratch) / "oracle.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                PRAGMA temp_store=FILE;
                PRAGMA cache_size=-4096;
                CREATE TABLE intake (
                    source TEXT, delivery TEXT, kind TEXT, record TEXT, payout TEXT, body TEXT,
                    PRIMARY KEY (source,delivery), UNIQUE (source,kind,record)
                );
                CREATE INDEX by_payout ON intake(payout);
                CREATE TABLE journals (id TEXT PRIMARY KEY, body TEXT);
                CREATE TABLE payouts (id TEXT PRIMARY KEY, body TEXT);
                CREATE TABLE labels (id TEXT PRIMARY KEY, body TEXT);
            """)
            counts = populate(db, verified_rows(folder / "events.ndjson", manifest["event_sha256"]), tenant)
            if counts != manifest["source_counts"]:
                raise ValueError("Source counts differ from manifest")
            try:
                db.executemany("INSERT INTO labels VALUES (?,?)", (
                    (label["payoutRef"], canonical(label_for_tenant(label, tenant or manifest.get("tenant"))))
                    for label in verified_rows(folder / "labels.ndjson", manifest["label_sha256"])))
            except sqlite3.IntegrityError as error:
                raise ValueError("Duplicate payout label") from error
            balances = Counter()
            with closing(db.execute("SELECT payout,body FROM intake WHERE payout IS NOT NULL ORDER BY payout")) as rows:
                for key, group in groupby(rows, key=lambda row: row[0]):
                    batch = []
                    for _, payload in group:
                        if len(batch) >= 2048:
                            raise ValueError("Payout exceeds bounded oracle fixture size")
                        batch.append(json.loads(payload))
                    state = evaluate(batch)
                    decision = state["payouts"][key]
                    label = db.execute("SELECT body FROM labels WHERE id=?", (key,)).fetchone()
                    expected_label = dict(payoutRef=key, **{k: v for k, v in decision.items() if k != "allocated"})
                    if not label or label[0] != canonical(expected_label):
                        raise ValueError(f"Label disagrees with independent payout calculation for {key}")
                    db.execute("INSERT INTO payouts VALUES (?,?)", (key, canonical(decision)))
                    db.executemany("INSERT INTO journals VALUES (?,?)",
                                   ((k, canonical(v)) for k, v in state["journals"].items()))
                    balances.update(state["debit_positive_balances"])
            payout_count = db.execute("SELECT count(*) FROM payouts").fetchone()[0]
            label_count = db.execute("SELECT count(*) FROM labels").fetchone()[0]
            if payout_count != manifest["payout_count"] or label_count != payout_count or sum(balances.values()):
                raise ValueError("Payout coverage or aggregate ledger balance is incorrect")
            db.commit()
            digest = hashlib.sha256()
            digest.update(b'{"debit_positive_balances":' + canonical(dict(balances)).encode() + b",")
            for index, name in enumerate(("journals", "payouts")):
                if index:
                    digest.update(b",")
                with closing(db.execute(f"SELECT id,body FROM {name} ORDER BY id")) as records:
                    write_map(digest.update, name, records)
            digest.update(b"}")
            return {"canonical_sha256": digest.hexdigest(), "verified_payouts": payout_count,
                    "verified_journals": db.execute("SELECT count(*) FROM journals").fetchone()[0],
                    "spool_bytes": path.stat().st_size, "seconds": round(time.perf_counter() - started, 3)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workload", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--canonical-state", type=Path, help="Defaults to canonical.json next to the report")
    args = parser.parse_args()
    observed = json.loads(args.report.read_text(encoding="utf-8-sig"))
    try:
        result = digest_workload(args.workload, args.report.parent)
        if any(result[field] != observed[field] for field in ("canonical_sha256", "verified_payouts", "verified_journals")):
            raise ValueError("Observed report differs from bounded workload oracle")
        if actual_digest(args.canonical_state or args.report.with_name("canonical.json")) != result["canonical_sha256"]:
            raise ValueError("Observed canonical state file differs from bounded workload oracle")
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(json.dumps(result))
