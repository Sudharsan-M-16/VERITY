"""Run a repeatable signed INR posting and receipt check on a local site."""
import argparse
import base64
import hashlib
import hmac
from http.client import HTTPSConnection
import json
from pathlib import Path
import re
import secrets
import ssl
import subprocess
import sys
import time
from uuid import UUID, uuid4

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from simulator import adapters, golden

TENANT = "demo-merchant-01"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def keys(config):
    result = {}
    for entry in config.strip().split(";"):
        identifier, tenant, source, encoded = entry.split(":")
        if tenant == TENANT:
            secret = base64.b64decode(encoded, validate=True)
            require(len(secret) == 32, "Invalid producer key length")
            result.setdefault(source, (identifier, secret))
    require(set(result) == {"MERCHANT", "PROCESSOR", "BANK"}, "Need three producer scopes")
    return result


class QueuePressure(RuntimeError):
    """Only the explicit 429 contract is safe for this client to retry."""

    def __init__(self, response):
        problem = json.loads(response.read(8192))
        require(isinstance(problem, dict) and problem.get("code") == "QUEUE_PRESSURE"
                and response.getheader("Retry-After") == "2",
                "Unexpected admission response. Inspect the site before replay.")
        UUID(problem["correlationId"])
        super().__init__("Queue pressure (HTTP 429). Wait at least two seconds and replay the same batch.")


def submit(port, context, key, event):
    identifier, secret = key
    raw = json.dumps(event, separators=(",", ":")).encode()
    stamp, nonce = str(int(time.time())), str(uuid4())
    prefix = "\n".join(("verity-ingest-v1", identifier, TENANT, event["source"], stamp, nonce, ""))
    signature = hmac.new(secret, prefix.encode() + raw, hashlib.sha256).hexdigest()
    conn = HTTPSConnection("127.0.0.1", port, context=context, timeout=15)
    try:
        conn.request("POST", "/api/v1/signed-events", raw, {
            "Content-Type": "application/json", "X-Verity-Key": identifier,
            "X-Verity-Timestamp": stamp, "X-Verity-Nonce": nonce, "X-Verity-Signature": signature})
        response = conn.getresponse()
        if response.status == 429:
            raise QueuePressure(response)
        require(response.status in (200, 202), f"Signed admission failed with HTTP {response.status}")
        return response.status, str(UUID(json.loads(response.read(8192))["eventId"]))
    finally:
        conn.close()


def fixture(batch):
    require(re.fullmatch("[a-z0-9]{1,20}", batch), "Use a short lowercase alphanumeric batch")
    source = [*adapters.merchant(golden.MERCHANT, TENANT),
              *adapters.processor(golden.PROCESSOR, TENANT), *adapters.bank(golden.BANK, TENANT)]
    return [{k: v.replace("demo-", f"site-{batch}-") if isinstance(v, str) and k != "tenantId" else v
             for k, v in row.items()} for row in source]


def check_lines(lines, ids):
    expected = []
    for index, debit, credit, amount in [
            (1, "PROCESSOR_RECEIVABLE", "SALES_REVENUE", 100000),
            (2, "PROCESSING_FEE_EXPENSE", "PROCESSOR_RECEIVABLE", 2000),
            (4, "BANK_CASH", "PROCESSOR_RECEIVABLE", 98000)]:
        expected.extend([f"{ids[index]}|INR|DEBIT|{debit}|{amount}",
                         f"{ids[index]}|INR|CREDIT|{credit}|{amount}"])
    require(sorted(lines) == sorted(expected), "Journal links, lines or amounts differ")


def connection(root, port):
    require(1024 <= port <= 65535, "Expected a loopback application port")
    config = root / "secrets"
    producers = keys((config / "api/VERITY_SIGNING_KEYS").read_text())
    context = ssl.create_default_context(cafile=str(config / "ca.crt"))
    db = root.name + "-db-1"
    bindings = subprocess.check_output(["docker", "port", root.name + "-api-1", "8080/tcp"],
                                       text=True, timeout=15).splitlines()
    require(bindings == [f"127.0.0.1:{port}"], "Port does not match this site's API")

    def query(sql):
        return subprocess.check_output(["docker", "exec", "-i", db, "psql", "-XAtq",
                                        "-v", "ON_ERROR_STOP=1", "-U", "verity_bootstrap", "-d", "verity"],
                                       input=sql, text=True, timeout=30).splitlines()

    return query, context, producers


def admit(port, context, producers, query, events):
    # A signed nonce is per request. Preserve the document and delivery
    # identity while submit() issues a fresh timestamp, nonce and signature.
    first = []
    retries = 0
    for row in events:
        for attempt in range(6):
            try:
                first.append(submit(port, context, producers[row["source"]], row))
                break
            except QueuePressure:
                if attempt == 5 or retries >= 60:
                    raise
                retries += 1
                # QueuePressure validates the two-second floor. Add 1–500 ms
                # independently per retry so cooperating clients spread out.
                time.sleep(2 + (1 + secrets.randbelow(500)) / 1000)
    ids = [event_id for _, event_id in first]
    require(len(set(ids)) == len(events) > 0, "Unexpected receipt count")
    for row, event_id in zip(events, ids):
        require(submit(port, context, producers[row["source"]], row) == (200, event_id),
                "Replay did not preserve receipt identity")

    # All interpolated values are canonical UUIDs or restricted fixture names.
    selected = ",".join(f"'{event_id}'" for event_id in ids)
    deadline = time.monotonic() + 60
    while query(f"SELECT count(*) FROM work_items WHERE tenant_id='{TENANT}' "
                f"AND event_id IN ({selected}) AND status='DONE'") != [str(len(events))]:
        require(time.monotonic() < deadline, "Worker did not complete all fixture receipts")
        time.sleep(.5)
    counts = dict(new=sum(status == 202 for status, _ in first), done=len(ids), pressureRetries=retries,
                  receipt_sha256=hashlib.sha256("\n".join(ids).encode()).hexdigest(),
                  verified_replays=len(ids))
    return ids, selected, counts


def product_demo(root, port):
    """Use the first recorded order to replay the same 30 UTC dates on every run."""
    from datetime import date, datetime, timedelta, timezone
    from simulator.product import FIRST_RECORD, examples
    from verify.product_fixture import verify

    query, context, producers = connection(root, port)
    stored = query(f"""SELECT (occurred_at AT TIME ZONE 'UTC')::date FROM source_events
                       WHERE tenant_id='{TENANT}' AND source='MERCHANT'
                       AND source_event_id='order_created-{FIRST_RECORD}'""")
    require(len(stored) <= 1, "Inconsistent walkthrough anchor")
    through = (date.fromisoformat(stored[0]) + timedelta(days=29) if stored
               else datetime.now(timezone.utc).date() - timedelta(days=1))
    events, payments, payouts = examples(through)
    _, _, counts = admit(port, context, producers, query, events)
    observed = verify(events, payments, payouts, query, (REPO / "verify/invariants.sql").read_text())
    return dict(through=through.isoformat(), **counts, **observed)


def run(root, port, batch):
    query, context, producers = connection(root, port)
    ids, selected, counts = admit(port, context, producers, query, fixture(batch))
    actual = {}
    for kind, ref in [("payment", "pay"), ("payout", "batch")]:
        status = query(f"SELECT status FROM {kind}_decisions WHERE tenant_id='{TENANT}' "
                       f"AND {kind}_ref='site-{batch}-{ref}' ORDER BY decision_id DESC LIMIT 1")
        require(status == ["MATCHED"], f"Unexpected {kind} outcome")
        actual[kind + "_status"] = status[0]
    lines = query("SELECT event_id,currency,side,account_code,amount_minor FROM journals "
                  "JOIN journal_lines USING (tenant_id,journal_id,currency) "
                  f"WHERE tenant_id='{TENANT}' AND event_id IN ({selected})")
    check_lines(lines, ids)
    actual["journal_count"] = len({line.split("|")[0] for line in lines})
    for name, account in [("bank_minor", "BANK_CASH"), ("fees_minor", "PROCESSING_FEE_EXPENSE"),
                          ("receivable_minor", "PROCESSOR_RECEIVABLE")]:
        actual[name] = sum(int(value) * (1 if side == "DEBIT" else -1)
                           for _, _, side, code, value in (row.split("|") for row in lines)
                           if account == code)
    require(actual == golden.TRUTH, "Unexpected financial totals")
    sql = (REPO / "verify/invariants.sql").read_text()
    expected = re.findall("^SELECT '([a-z_]+)'", sql, re.M)
    require(len(expected) >= 8 and query(sql) == [name + "|0" for name in expected],
            "Site SQL invariants failed. Check queue drainage and integrity before retrying.")
    return dict(batch=batch, zero_checks=len(expected), **counts, **actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("port", type=int)
    parser.add_argument("--batch", default="smoke")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.root, args.port, args.batch), sort_keys=True))
    except (ValueError, KeyError):
        parser.error("Invalid producer configuration or receipt shape")
    except RuntimeError as error:
        parser.error(str(error))
