"""Run a worked, synthetic payout write-off against a local VERITY API."""

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench.generate import event


ROLES = {"ingestor": "INGEST", "auditor": "AUDIT", "analyst": "ANALYST", "reviewer": "REVIEWER"}


def call(url, role, path, body=None, expected=200):
    password = os.environ[f"VERITY_{ROLES[role]}_PASSWORD"]
    auth = base64.b64encode(f"{role}:{password}".encode()).decode()
    request = Request(f"{url}/api/v1/{path}", data=None if body is None else json.dumps(body).encode(),
                      headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"})
    try:
        reply = urlopen(request, timeout=10)
    except HTTPError as failure:
        reply = failure
    with reply:
        if reply.status != expected:
            raise RuntimeError(f"{role} {path} returned {reply.status}, expected {expected}")
        raw = reply.read()
    return json.loads(raw) if raw else None


def wait_for_receipts(url, receipts, call=call):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        states = [call(url, "auditor", f"events/{rid}")["processingStatus"] for rid in receipts]
        if all(state == "DONE" for state in states):
            return
        if "QUARANTINED" in states:
            raise RuntimeError("A synthetic event was quarantined")
        time.sleep(0.25)
    raise RuntimeError("Synthetic events missed the processing deadline")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(url, call=call):
    ref = "demo-shortfall-" + uuid4().hex[:12]
    capture = event(ref + "-capture", "CAPTURE", "PROCESSOR", ref, 100, paymentRef=ref + "-payment")
    declaration = event(ref + "-declaration", "PAYOUT_DECLARED", "PROCESSOR", ref, 100)
    bank = event(ref + "-bank", "BANK_SETTLEMENT", "BANK", ref, 90)
    receipts = [call(url, "ingestor", "events", row, 202)["eventId"] for row in (capture, declaration, bank)]
    replay = call(url, "ingestor", "events", capture)
    require(replay["eventId"] == receipts[0], "Capture replay picked a different receipt")
    wait_for_receipts(url, receipts, call)
    path = f"payouts/{ref}/resolutions"

    def propose():
        head = call(url, "auditor", f"cases/{ref}")["history"][-1]
        require(head["deltaMinor"] == -10, "Expected a ten-minor-unit shortfall")
        draft = {"proposalId": str(uuid4()), "expectedVersion": head["version"],
                 "evidenceEventId": receipts[-1], "reason": "Synthetic final bank statement review",
                 "writeOffShortfall": True}
        proposal = call(url, "analyst", path, draft)
        require(proposal["shortfallMinor"] == 10, "Unexpected derived write-off")
        return draft

    def review(draft, expected=200):
        return call(url, "reviewer", f"{path}/{draft['proposalId']}/review",
                    {"expectedVersion": draft["expectedVersion"], "verdict": "APPROVED",
                     "reason": "Checked statement and declaration"}, expected)

    stale = propose()
    closure = event(ref + "-closed", "SOURCE_WINDOW_CLOSED", "BANK", ref, 0)
    receipt = call(url, "ingestor", "events", closure, 202)["eventId"]
    review(stale, 409)
    wait_for_receipts(url, [receipt], call)
    current = propose()
    approved = review(current)
    require(review(current) == approved, "Approval replay returned a different result")
    expected_key = f"PAYOUT_SHORTFALL:{ref}"
    cursor = ""
    journal = None
    while journal is None:
        page = call(url, "auditor", "ledger/journals?limit=200" + cursor)
        journal = next((row for row in page if row["economicEffectKey"] == expected_key), None)
        if len(page) < 200:
            break
        cursor = "&after=" + page[-1]["journalId"]
    require(journal is not None and journal["journalId"] == approved["adjustmentJournalId"]
            and journal["debit"] == "SETTLEMENT_SHORTFALL_EXPENSE"
            and journal["credit"] == "PROCESSOR_RECEIVABLE" and journal["amountMinor"] == 10,
            "Ledger did not contain the approved shortfall journal")
    history = call(url, "auditor", path)
    require(len(history) == 2 and history[0]["verdict"] is None and history[1]["verdict"] == "APPROVED",
            "Review history is incomplete")
    print(json.dumps({"payout": ref, "duplicate_receipt": replay["eventId"], "stale_approval_http": 409,
                      "approved_proposal_id": current["proposalId"], "bank_receipt": receipts[-1],
                      "adjustment_journal_id": journal["journalId"], "amount_minor": 10,
                      "review_history_entries": len(history)}, indent=2))
    return ref, receipts[-1], journal["journalId"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    run(parser.parse_args().url)
