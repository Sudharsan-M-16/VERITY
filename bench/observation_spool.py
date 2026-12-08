"""Disk-backed receipt identity, exact latency, and canonical observed state."""

from collections import Counter
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

from verify.compare_payments import canonical
from verify.disk_workload_oracle import write_map


class ObservationSpool:
    def __init__(self, db, path):
        self.db = db
        self.path = path
        self.balances = Counter()
        self.receipts = 0
        self.samples = 0
        db.executescript("""
            PRAGMA cache_size=-4096;
            PRAGMA temp_store=FILE;
            CREATE TABLE receipts (
                id TEXT PRIMARY KEY, source TEXT NOT NULL, delivery TEXT NOT NULL,
                seen INTEGER NOT NULL DEFAULT 0, UNIQUE (source, delivery)
            );
            CREATE TABLE latency (ordinal INTEGER PRIMARY KEY, ns INTEGER NOT NULL);
            CREATE INDEX by_latency ON latency(ns);
            CREATE TABLE journals (id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE payouts (id TEXT PRIMARY KEY, body TEXT NOT NULL);
        """)

    def acknowledge(self, entries, latency):
        try:
            with self.db:
                self.db.executemany("INSERT INTO receipts(id,source,delivery) VALUES (?,?,?)", entries)
                self.db.execute("INSERT INTO latency(ns) VALUES (?)", (latency,))
        except sqlite3.IntegrityError as error:
            raise RuntimeError("Ingestion returned duplicate receipt identities") from error
        self.receipts += len(entries)
        self.samples += 1

    def delivery(self, event_id):
        row = self.db.execute("SELECT delivery FROM receipts WHERE id=?", (event_id,)).fetchone()
        if row is None:
            raise RuntimeError(f"Unknown acknowledged event {event_id}")
        return row[0]

    def observe(self, row):
        kind = row["kind"]
        if kind == "receipt":
            updated = self.db.execute(
                "UPDATE receipts SET seen=1 WHERE id=? AND source=? AND delivery=? AND seen=0",
                (row["eventId"], row["source"], row["sourceEventId"]))
            if row["status"] != "DONE" or updated.rowcount != 1:
                raise RuntimeError(f"Receipt differs from acknowledged workload: {row}")
            return
        if kind == "payout":
            details = row["details"]
            allocated = details["allocatedEventIds"]
            if len(allocated) > 2048 or len(allocated) != len(set(allocated)):
                raise RuntimeError("Payout allocation contains duplicate or oversized evidence")
            payload = {key: details[key] for key in ("expectedNetMinor", "observedNetMinor", "deltaMinor", "status")}
            payload["allocated"] = sorted(self.delivery(event_id) for event_id in allocated)
            self.insert("payouts", row["ref"], payload)
        elif kind == "journal":
            self.delivery(row["eventId"])
            payload = {key: row[key] for key in ("debit", "credit", "amountMinor", "currency")}
            self.insert("journals", row["economicEffectKey"], payload)
            self.balances[payload["debit"]] += payload["amountMinor"]
            self.balances[payload["credit"]] -= payload["amountMinor"]
        else:
            raise RuntimeError(f"Unknown snapshot row {kind}")

    def insert(self, table, key, payload):
        try:
            self.db.execute(f"INSERT INTO {table} VALUES (?,?)", (key, canonical(payload)))
        except sqlite3.IntegrityError as error:
            raise RuntimeError(f"Duplicate {table} observation {key}") from error

    def export(self, stream):
        if self.db.execute("SELECT 1 FROM receipts WHERE seen=0 LIMIT 1").fetchone():
            raise RuntimeError("Database snapshot omitted acknowledged receipts")
        self.db.commit()
        digest = hashlib.sha256()

        def emit(block):
            digest.update(block)
            stream.write(block)

        emit(b'{"debit_positive_balances":' + canonical(dict(self.balances)).encode())
        counts = {}
        for table in ("journals", "payouts"):
            emit(b",")
            with closing(self.db.execute(f"SELECT id,body FROM {table} ORDER BY id")) as rows:
                write_map(emit, table, rows)
            counts["verified_" + table] = self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        emit(b"}")
        stream.write(b"\n")
        return dict(counts, canonical_sha256=digest.hexdigest())

    def latency_percentiles(self):
        report = {}
        for percentile in (50, 95, 99):
            offset = (self.samples * percentile + 99) // 100 - 1
            latency, = self.db.execute("SELECT ns FROM latency ORDER BY ns LIMIT 1 OFFSET ?", (offset,)).fetchone()
            report[f"p{percentile}_ms"] = round(latency / 1e6, 3)
        return report

    def write_latencies(self, path):
        with path.open("w", encoding="ascii") as stream:
            for (latency,) in self.db.execute("SELECT ns FROM latency ORDER BY ordinal"):
                stream.write(f"{latency}\n")


@contextmanager
def open_spool(output):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="observed-", dir=output) as scratch:
        path = Path(scratch) / "observed.sqlite"
        with closing(sqlite3.connect(path)) as db:
            yield ObservationSpool(db, path)
