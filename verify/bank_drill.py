"""Synthetic signed bank CSV, real API, worker and PostgreSQL. Run as a module."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

from verify import recovery_drill as db

HEADER = "statement_line,processor_batch,credit,currency,value_at\n"
FIRST = "line-1,pay-1,12.34,INR,2026-01-01T00:00:00Z\n"
SECOND = "line-2,pay-1,0.01,INR,2026-01-01T00:00:01Z\n"


def drill(image, subnet):
    image = db.docker("image", "inspect", "-f", "{{.Id}}", image)
    print(db.project, image)
    db.docker("network", "create", "--subnet", subnet, db.project)
    db.start("bankdb", db.postgres, ["-e", "POSTGRES_USER=verity_bootstrap", "-e", "POSTGRES_DB=verity",
             "-v", str(Path("infra/init-db.sh").resolve()) + ":/docker-entrypoint-initdb.d/10-runtime.sh:ro"],
             keys=["POSTGRES_PASSWORD", "VERITY_DB_PASSWORD", "VERITY_MIGRATION_PASSWORD"])
    db.ready("bankdb")
    db.application("migration", image, "bankdb", "migrate")
    secret = base64.b64encode(secrets.token_bytes(32)).decode()
    db.credentials.update(VERITY_SIGNING_KEYS=f"fixture:demo-merchant-01:BANK:{secret}",
                          VERITY_REQUIRE_SIGNED_INGEST="true")
    api = db.application("bankapi", image, "bankdb", "api", ["VERITY_SIGNING_KEYS", "VERITY_REQUIRE_SIGNED_INGEST"])
    db.application("bankworker", image, "bankdb", "worker")

    def send(rows, failure="", tenant="demo-merchant-01", digest=None):
        with tempfile.TemporaryDirectory() as folder:
            statement = Path(folder) / "statement.csv"
            statement.write_bytes((HEADER + rows).encode())
            checksum = digest or hashlib.sha256(statement.read_bytes()).hexdigest()
            result = subprocess.run([sys.executable, "-m", "scripts.import_bank", str(statement), tenant,
                                     "--key-id", "fixture", "--sha256", checksum,
                                     "--url", api + "/api/v1/signed-events"],
                                    env={**os.environ, "VERITY_EVENT_SIGNING_SECRET": secret},
                                    text=True, capture_output=True, timeout=45)
            if failure:
                assert result.returncode and failure in result.stderr, result.stderr
                return
            assert result.returncode == 0, result.stderr
            return [json.loads(line) for line in result.stdout.splitlines()[1:]]

    def sql(query):
        return db.sql("bankdb", query)

    send(FIRST + SECOND.replace("INR", "USD"), "unsupported currency")
    send(FIRST, "checksum mismatch", digest="0" * 64)
    send(FIRST, "HTTP 401", "other-tenant")
    assert sql("select count(*) from source_events") == "0"
    original, = send(FIRST)
    assert original["status"] == 202
    replay, new = send(FIRST + SECOND)
    assert replay["status"] == 200 and replay["eventId"] == original["eventId"] and new["status"] == 202
    send(FIRST.replace("12.34", "12.35"), "HTTP 409")
    db.wait_for(lambda: sql("select count(*) from work_items where status='DONE'") == "2", "bank settlement")
    assert sql("select count(*) from ingest_conflicts") == "1"
    assert sql("select count(*) from source_events") == sql("select count(*) from journals") == "2"
    actual = sql("""select j.event_id,l.account_code,l.side,l.amount_minor,l.currency
        from journals j join journal_lines l using(tenant_id,journal_id,currency)
        where j.tenant_id='demo-merchant-01'""")
    expected = [f"{event}|{account}|{side}|{amount}|INR"
                for event, amount in [(original["eventId"], 1234), (new["eventId"], 1)]
                for account, side in [("BANK_CASH", "DEBIT"), ("PROCESSOR_RECEIVABLE", "CREDIT")]]
    assert sorted(actual.splitlines()) == sorted(expected), actual
    checks = sql(Path("verify/invariants.sql").read_text()).splitlines()
    assert len(checks) == 8 and all(row.endswith("|0") for row in checks), checks
    print("PASS preflight, checksum, tenant denial, prefix replay, identity conflict, 2 journals, 1235 minor, SQL 8/8")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        sys.exit("python3 -m verify.bank_drill IMAGE FREE_SUBNET (assertions required)")
    try:
        drill(*sys.argv[1:])
    finally:
        if db.containers:
            db.docker("stop", *reversed(db.containers))
