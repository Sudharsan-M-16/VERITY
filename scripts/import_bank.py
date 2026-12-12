"""Preflight and submit a bounded synthetic VERITY bank credit CSV v1."""
import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.error import HTTPError

from scripts.send_signed_event import submit
from simulator.adapters import canonical

HEADER = ["statement_line", "processor_batch", "credit", "currency", "value_at"]
MAX_BYTES = 1024 * 1024
MAX_ROWS = 1000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


def parse(raw, tenant):
    if not ID.fullmatch(tenant) or len(raw) > MAX_BYTES:
        raise ValueError("invalid tenant or oversized statement")
    rows = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("expected bank credit v1 header")
    events = {}
    for index, row in enumerate(rows, 1):
        if index > MAX_ROWS or len(row) != len(HEADER):
            raise ValueError(f"invalid row count or width at record {index}")
        record, payout, credit, currency, occurred = row
        if (not ID.fullmatch(record) or len("bank_settlement-" + record) > 128
                or not ID.fullmatch(payout) or record in events):
            raise ValueError(f"duplicate or invalid identifier at record {index}")
        if currency != "INR" or not re.fullmatch(r"(0|[1-9][0-9]{0,16})\.[0-9]{2}", credit):
            raise ValueError(f"unsupported currency or precision at record {index}")
        amount = int(credit.replace(".", ""))
        if not 0 < amount < 2**63:
            raise ValueError(f"credit out of range at record {index}")
        if not re.fullmatch(r"(19|20|21)[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", occurred):
            raise ValueError(f"expected UTC seconds at record {index}")
        datetime.strptime(occurred, "%Y-%m-%dT%H:%M:%SZ")
        events[record] = canonical(tenant, "BANK", "BANK_SETTLEMENT", record, amount,
                                   payoutRef=payout, occurred=occurred)
    if not events:
        raise ValueError("empty statement")
    return events.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("statement", type=Path)
    parser.add_argument("tenant")
    parser.add_argument("--key-id", help="omit for local validation only")
    parser.add_argument("--sha256", help="required for submission, from the reviewed preflight")
    parser.add_argument("--url", default="http://127.0.0.1:8080/api/v1/signed-events")
    args = parser.parse_args()
    try:
        with args.statement.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        events = parse(raw, args.tenant)
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))
    digest = hashlib.sha256(raw).hexdigest()
    if args.sha256 is not None and args.sha256 != digest:
        parser.error("statement checksum mismatch")
    if args.key_id is not None and not args.sha256:
        parser.error("submit only after reviewing the statement with --sha256")
    print(json.dumps(dict(contract="bank-credit-v1", sha256=digest, tenant=args.tenant,
                          rows=len(events), totalMinor=sum(e["amountMinor"] for e in events))), flush=True)
    if args.key_id is None:
        return
    for index, event in enumerate(events, 1):
        try:
            status, body = submit(args.url, args.key_id, json.dumps(event).encode())
            receipt = json.loads(body)
            if ((status, receipt.get("disposition")) not in {(200, "DUPLICATE"), (202, "ACCEPTED")}
                    or not receipt.get("eventId")):
                raise ValueError("unexpected receipt")
        except HTTPError as exc:
            parser.error(f"record {index} rejected with HTTP {exc.code}")
        except (KeyError, OSError, ValueError, AttributeError):
            parser.error(f"record {index} unconfirmed, check configuration and replay unchanged input")
        print(json.dumps(dict(record=index, eventId=receipt["eventId"], status=status)), flush=True)


if __name__ == "__main__":
    main()
