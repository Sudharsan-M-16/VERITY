
"""Submit the three shaped synthetic sources and assert the hand-calculated outcome."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simulator.adapters import events


def request(url, path, username, data=None, content_type="application/json", timeout=5):
    password = os.environ[{"ingestor": "VERITY_INGEST_PASSWORD", "ingestor-two": "VERITY_SECOND_INGEST_PASSWORD",
                           "auditor": "VERITY_AUDIT_PASSWORD"}[username]]
    auth = base64.b64encode(f"{username}:{password}".encode()).decode()
    req = urllib.request.Request(url + "/api/v1/" + path, data=data, headers={
        "Authorization": "Basic " + auth, "Content-Type": content_type,
    })
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.status, json.load(response)


def run(url, directory):
    truth = json.loads((directory / "truth.json").read_text(encoding="utf-8"))
    receipts = []
    first = None
    for event in events(directory, "demo-merchant-01"):
        data = json.dumps(event).encode()
        status, receipt = request(url, "events", "ingestor", data)
        if status not in {200, 202}:
            raise RuntimeError(f"Unexpected ingest status {status}")
        receipts.append(receipt["eventId"])
        if first is None:
            first = data
    status, duplicate = request(url, "events", "ingestor", first)
    if status != 200 or duplicate["eventId"] != receipts[0]:
        raise RuntimeError("Replay did not return the original receipt")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        states = [request(url, "events/" + event, "auditor")[1]["processingStatus"] for event in receipts]
        if all(state == "DONE" for state in states):
            break
        if "QUARANTINED" in states:
            raise RuntimeError(f"Event quarantined: {states}")
        time.sleep(0.15)
    else:
        raise RuntimeError(f"Worker did not drain: {states}")
    _, payout = request(url, "payouts/demo-batch", "auditor")
    _, payment = request(url, "payments/demo-pay", "auditor")
    _, journals = request(url, "ledger/journals", "auditor")
    chains = {journal["economicEffectKey"]: journal for journal in journals if journal["eventId"] in receipts}
    actual = {"payout_status": payout["status"], "payment_status": payment["status"], "journal_count": len(chains)}
    for outcome, account in [("receivable_minor", "PROCESSOR_RECEIVABLE"), ("bank_minor", "BANK_CASH"),
                             ("fees_minor", "PROCESSING_FEE_EXPENSE")]:
        actual[outcome] = sum(j["amountMinor"] * ((j["debit"] == account) - (j["credit"] == account))
                              for j in chains.values())
    if actual != truth:
        raise RuntimeError(f"Golden result differs: expected {truth}, observed {actual}")
    print(json.dumps({"source_events": len(receipts), "receipt_ids": receipts, "replay_status": status, **actual}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    options = parser.parse_args()
    run(options.url, options.sources)
