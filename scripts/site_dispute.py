"""Walk one signed, synthetic dispute through a V2 evaluation site.

Use the very same evidence as the offline example. Stages are explicit so a
reviewer can inspect the case and report between deliveries. Never backdate a
decision, create a manual resolution or mutate the database via the reader.
"""
import hashlib
import json

from site_config import CURRENT, V2_REVISIONS
from site_finance import REPO, TENANT, admit, connection, require
from verify.lifecycle import History, canonical, transport


STEPS = ("open", "partial", "resolve")
REF = "PAY-105"


def sample(step, revision, present):
    require(step in STEPS, "Use dispute-demo open, partial or resolve")
    require(revision in V2_REVISIONS or revision == CURRENT and step == "open",
            "Only the opening sample is available for a commercial-to-V2 upgrade")
    stages = json.loads((REPO / "src/test/resources/settlement-lifecycle.json").read_bytes())
    batches = [[r for r in stage["deliveries"] if r.get("paymentRef") == REF] for stage in stages]
    require([len(b) for b in batches] == [5, 1, 1], "Unexpected dispute fixture")
    index = STEPS.index(step)
    previous = [r for batch in batches[:index] for r in batch]
    rows = previous + batches[index]
    received = {transport(r):canonical(r) for r in present}
    require({transport(r) for r in previous} <= received.keys(), "Run the previous dispute step first")
    history = History(TENANT)
    for row in rows:
        history.receive(row)
    require(all(history.receipts.get(k) == row for k,row in received.items()),
            "Sample already advanced or reference occupied")
    history.drain()
    return rows, history.project()


def exercise(root, port, revision, step):
    query, context, producers = connection(root, port)
    scope = f"tenant_id='{TENANT}' AND payment_ref='{REF}'"
    present = query(f"""SELECT canonical_payload FROM source_events WHERE tenant_id='{TENANT}'
        AND (payment_ref='{REF}' OR payout_ref='SET-105' OR source_event_id IN
             ('ord-105','cap-105','ref-105-a','ref-105-b','debit-105','debit-return-105-a','debit-return-105-b'))
        LIMIT 8""")
    rows, truth = sample(step, revision, [json.loads(r) for r in present])
    ids, selected, counts = admit(port, context, producers, query, rows)
    receipts = {transport(row): receipt for row, receipt in zip(rows, ids)}
    expected = []
    for effect, journal in truth["journals"].items():
        for account, side, amount, currency in journal["lines"]:
            expected.append("|".join((receipts[journal["receipt"]], effect, journal["reverses"] or "",
                                      account, side, str(amount), currency)))
    lines = query(f"""
        SELECT j.event_id,j.economic_effect_key,parent.economic_effect_key,
               l.account_code,l.side,l.amount_minor,l.currency
          FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)
          LEFT JOIN journals parent ON (parent.tenant_id,parent.journal_id)=(j.tenant_id,j.reversal_of)
         WHERE j.tenant_id='{TENANT}' AND j.event_id IN ({selected})""")
    require(sorted(lines) == sorted(expected), "Dispute posting, link or amount differs")
    details = query(f"SELECT details FROM payment_decisions WHERE {scope} ORDER BY decision_id DESC LIMIT 1")
    require(len(details) == 1, "Missing dispute projection")
    payment = json.loads(details[0])
    expected_head = truth["payments"][REF]
    if revision in V2_REVISIONS:
        require(all(payment.get(k) == v for k, v in expected_head.items() if k != "evidence"),
                "V2 outcome differs from source evidence")
    else:
        require(payment["status"] == "MATCHED" and payment["ruleVersion"] == 1,
                "Expected the original commercial comparison")
    amount = expected_head["excessDebitMinor"]
    return dict(step=step, payment=REF, status=payment["status"], rule=payment["ruleVersion"],
                excessMinor=payment.get("excessDebitMinor"), sourceExcessMinor=amount, currency="INR",
                journalLines=len(lines), linesDigest=hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest(),
                **counts)
