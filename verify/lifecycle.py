"""Sequential synthetic INR oracle for small, ordered, single-tenant histories.

This consumes source documents only, never the Java decision, ledger or allocation
tables. Large benchmark histories still use verify.reference's strict contract.
Each stage ends after all currently satisfiable prerequisites have drained.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re

# Transfer from credit account to debit account. Positive magnitudes in the
# ledger, negative observed bank returns only on the source side.
TRANSFERS = {
    "CAPTURE": ("SALES_REVENUE", "PROCESSOR_RECEIVABLE"),
    "PROCESSING_FEE": ("PROCESSOR_RECEIVABLE", "PROCESSING_FEE_EXPENSE"),
    "REFUND": ("PROCESSOR_RECEIVABLE", "SALES_RETURNS"),
    "CHARGEBACK_DEBIT": ("PROCESSOR_RECEIVABLE", "CHARGEBACK_EXPENSE"),
    "CHARGEBACK_REVERSAL": ("CHARGEBACK_EXPENSE", "PROCESSOR_RECEIVABLE"),
    "BANK_SETTLEMENT": ("PROCESSOR_RECEIVABLE", "BANK_CASH"),
    "BANK_REVERSAL": ("BANK_CASH", "PROCESSOR_RECEIVABLE"),
}
PARENTS = {"PROCESSING_FEE": "CAPTURE", "REFUND": "CAPTURE", "CHARGEBACK_DEBIT": "CAPTURE",
           "CHARGEBACK_REVERSAL": "CHARGEBACK_DEBIT", "BANK_REVERSAL": "BANK_SETTLEMENT"}
SOURCE = {name: origin for origin, kinds in {
    "PROCESSOR": ("CAPTURE", "AUTHORIZED", "CAPTURE_FAILED", "PROCESSING_FEE", "REFUND", "CHARGEBACK_DEBIT",
                  "CHARGEBACK_REVERSAL", "PAYOUT_DECLARED", "PROCESSOR_WINDOW_CLOSED"),
    "MERCHANT": ("ORDER_CREATED", "MERCHANT_WINDOW_CLOSED"),
    "BANK": ("BANK_SETTLEMENT", "BANK_REVERSAL", "SOURCE_WINDOW_CLOSED"),
}.items() for name in kinds}
REFS = ("paymentRef", "orderRef", "payoutRef", "relatedRecordRef")
IDENTITY = ("tenantId", "sourceEventId", "sourceRecordId")
ALLOWED = {*REFS, *IDENTITY, "source", "schemaVersion", "eventType", "amountMinor", "currency", "occurredAt",
           "attributes", "sourceSequence"}
MAX = 2**63 - 1


def instant(value):
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6}0{0,3})?(?:Z|[+-]\d\d:\d\d)", value):
        raise ValueError("Expected an offset with microsecond or coarser precision")
    utc = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    if not 1900 <= utc.year < 2200:
        raise ValueError("Time outside the supported window")
    return utc.isoformat(timespec="microseconds")


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", value)


def canonical(row):
    if not isinstance(row, dict) or set(row) - ALLOWED:
        raise ValueError("Unexpected input fields")
    kind, amount = row.get("eventType"), row.get("amountMinor")
    if (type(row.get("schemaVersion")) is not int or row.get("schemaVersion") != 1
            or not isinstance(kind, str) or kind not in SOURCE or SOURCE[kind] != row.get("source")):
        raise ValueError("Unsupported version, source or type")
    if type(amount) is not int or row.get("currency") != "INR" or abs(amount) > MAX:
        raise ValueError("Use signed 64-bit whole paise, excluding the unnegatable minimum")
    if kind.endswith("_WINDOW_CLOSED"):
        valid = amount == 0
    elif kind == "BANK_REVERSAL":
        valid = amount < 0
    else:
        valid = amount > 0 or (amount == 0 and kind in ("CAPTURE_FAILED", "PAYOUT_DECLARED"))
    if not valid:
        raise ValueError("Invalid amount sign")
    required = set(IDENTITY)
    required.add("payoutRef" if SOURCE[kind] == "BANK" or kind == "PAYOUT_DECLARED" else "paymentRef")
    if kind in PARENTS:
        required.add("relatedRecordRef")
    if kind == "ORDER_CREATED":
        required.add("orderRef")
    for name in {*REFS, *IDENTITY}:
        if (name in required or row.get(name) is not None) and not identifier(row.get(name)):
            raise ValueError(f"Invalid or missing {name}")
    sequence = row.get("sourceSequence")
    if sequence is not None and (type(sequence) is not int or not 0 <= sequence <= MAX):
        raise ValueError("Invalid sequence")
    attrs = row.get("attributes", {})
    if not isinstance(attrs, dict) or len(attrs) > 32 or any(
            not identifier(key) or not isinstance(val, str) or "\x00" in val or len(val.encode("utf-16-le")) > 512
            for key, val in attrs.items()):
        raise ValueError("Invalid attributes")
    return {**dict.fromkeys(REFS), **row, "occurredAt": instant(row.get("occurredAt")),
            "attributes": dict(attrs), "sourceSequence": sequence}


def transport(row):
    return row["source"] + ":" + row["sourceEventId"]


def effect(row):
    return ":".join((row["source"], row["eventType"], row["sourceRecordId"]))


@dataclass
class History:
    tenant: str
    receipts: dict = field(default_factory=dict)
    states: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    conflicts: dict = field(default_factory=lambda: defaultdict(list))
    totals: Counter = field(default_factory=Counter)

    def receive(self, raw):
        row = canonical(raw)
        if row["tenantId"] != self.tenant:
            raise ValueError("Partition the input by tenant before verification")
        key = transport(row)
        if key not in self.receipts:
            self.receipts[key] = row
            return key, 202, "ACCEPTED"
        if self.receipts[key] == row:
            return key, 200, "DUPLICATE"
        if row not in self.conflicts[key]:
            self.conflicts[key].append(row)
        return key, 409, "IDENTITY_CONFLICT"

    def _recognize(self, row):
        key, kind = effect(row), row["eventType"]
        existing = self.facts.get(key)
        if existing:
            if any(row[name] != existing[name] for name in (*REFS, "amountMinor", "currency", "occurredAt")):
                return "QUARANTINED", "ECONOMIC_CONFLICT"
            return "DONE", "DUPLICATE_ECONOMIC_EFFECT"
        if kind in PARENTS:
            parent_key = ":".join((row["source"], PARENTS[kind], row["relatedRecordRef"]))
            parent = self.facts.get(parent_key)
            if parent is None:
                return "WAITING", PARENTS[kind]
            total = self.totals[parent_key, kind] + abs(row["amountMinor"])
            if (parent["paymentRef"] != row["paymentRef"] or parent["occurredAt"] > row["occurredAt"]
                    or kind == "BANK_REVERSAL" and parent["payoutRef"] != row["payoutRef"]
                    or kind != "PROCESSING_FEE" and total > parent["amountMinor"]):
                return "QUARANTINED", "INVALID_LIFECYCLE"
            self.totals[parent_key, kind] = total
        self.facts[key] = row
        return "DONE", None

    def drain(self):
        # Reconsider waiting children whenever progress establishes a new parent.
        # A fixture without a parent has a well-defined WAITING result.
        pending = [k for k in self.receipts if k not in self.states or self.states[k][0] == "WAITING"]
        while pending:
            for index, key in enumerate(pending):
                self.states[key] = self._recognize(self.receipts[key])
                if self.states[key][0] != "WAITING":
                    pending.pop(index)
                    break
            else:
                break

    def journals(self):
        for key, row in self.facts.items():
            kind = row["eventType"]
            if kind not in TRANSFERS:
                continue
            credit, debit = TRANSFERS[kind]
            amount = abs(row["amountMinor"])
            parent = None
            if kind.endswith("_REVERSAL"):
                parent = ":".join((row["source"], PARENTS[kind], row["relatedRecordRef"]))
            yield key, {"receipt": transport(row), "effective": row["occurredAt"], "reverses": parent,
                        "currency": "INR", "lines": [[debit, "DEBIT", amount, "INR"], [credit, "CREDIT", amount, "INR"]]}

    def project(self):
        if len(self.states) != len(self.receipts):
            raise ValueError("Drain before comparing a boundary")
        balances = Counter()
        journals = dict(self.journals())
        for entry in journals.values():
            for account, side, amount, _ in entry["lines"]:
                balances[account] += amount if side == "DEBIT" else -amount
        result = {"journals": journals, "balances": dict(balances), "owners": {}}
        for group, decide in (("payment", payment), ("payout", payout)):
            groups = defaultdict(list)
            for key, row in self.receipts.items():
                if row[group + "Ref"]:
                    groups[row[group + "Ref"]].append(key)
            heads = {}
            for ref, keys in groups.items():
                observed = defaultdict(list)
                for key in keys:
                    if self.states[key] == ("DONE", None):
                        row = self.receipts[key]
                        observed[row["eventType"]].append(row)
                head = decide(observed, {self.states[key][1] for key in keys})
                head["evidence"] = sorted(keys)
                heads[ref] = head
                if group == "payout" and head["status"] == "MATCHED":
                    for kind in TRANSFERS:
                        for row in observed[kind]:
                            key = transport(row)
                            if key in result["owners"]:
                                raise AssertionError("Movement reused")
                            result["owners"][key] = [ref, kind, row["amountMinor"]]
            result[group + "s"] = heads
        return result


def only(rows):
    return rows[0] if len(rows) == 1 else None


def total(group, kind):
    return sum(row["amountMinor"] for row in group[kind])


def missing_parent(reasons):
    return not reasons.isdisjoint(PARENTS.values())


def closed(group, source, item):
    return any(end["occurredAt"] >= item["occurredAt"] for end in group[source + "_WINDOW_CLOSED"])


def payment(group, reasons):
    orders = group["ORDER_CREATED"]
    captures = group["CAPTURE"]
    order, capture = only(orders), only(captures)
    expected = order["amountMinor"] if order else None
    observed = capture["amountMinor"] if capture else None
    difference = observed - expected if order and capture else None
    rule = 2 if group["REFUND"] and group["CHARGEBACK_DEBIT"] else 1
    excess = None
    if rule == 2 and capture:
        returned = total(group, "REFUND")
        disputed = total(group, "CHARGEBACK_DEBIT") - total(group, "CHARGEBACK_REVERSAL")
        excess = max(0, disputed - (observed - returned))
    if "ECONOMIC_CONFLICT" in reasons:
        status = "ECONOMIC_CONFLICT"
    elif len(captures) > 1 or len(orders) > 1:
        status = "AMBIGUOUS"
    elif "INVALID_LIFECYCLE" in reasons:
        status = "INVALID_LIFECYCLE"
    elif excess or order and group["CAPTURE_FAILED"]:
        status = "STATUS_MISMATCH"
    elif missing_parent(reasons):
        status = "PENDING"
    elif order and capture:
        if capture["orderRef"] not in (None, order["orderRef"]):
            status = "STATUS_MISMATCH"
        else:
            status = "AMOUNT_MISMATCH" if difference else "MATCHED"
    elif order and closed(group, "PROCESSOR", order):
        status = "MISSING_PROCESSOR"
    elif capture and closed(group, "MERCHANT", capture):
        status = "MISSING_MERCHANT"
    else:
        status = "PENDING"
    reason = {
        "AMBIGUOUS": "MULTIPLE_EXACT_REFERENCE_CANDIDATES",
        "PENDING": "UNPROCESSED_EVIDENCE" if missing_parent(reasons) else "MISSING_EXACT_REFERENCE_COUNTERPART",
        "AMOUNT_MISMATCH": "CAPTURE_AMOUNT_DIFFERS", "MATCHED": "EXACT_PAYMENT_REFERENCE_AGREES",
        "MISSING_PROCESSOR": "PROCESSOR_WINDOW_CLOSED", "MISSING_MERCHANT": "MERCHANT_WINDOW_CLOSED",
    }.get(status, status)
    if status == "STATUS_MISMATCH":
        reason = ("REFUND_AND_DISPUTE_EXCEED_CAPTURE" if excess else
                  "PROCESSOR_REPORTED_CAPTURE_FAILURE" if group["CAPTURE_FAILED"] else "ORDER_REFERENCE_DIFFERS")
    return {"expectedMinor": expected, "observedMinor": observed, "deltaMinor": difference,
            "excessDebitMinor": excess, "status": status, "ruleVersion": rule, "reason": reason}


def payout(group, reasons):
    # Default payout policy without manual owners. The release and shortfall
    # verifiers separately test historical human decisions and compensations.
    declaration = only(group["PAYOUT_DECLARED"])
    declared = declaration["amountMinor"] if declaration else None
    gross, fee, refunds, dispute, returned = (total(group, kind) for kind in (
        "CAPTURE", "PROCESSING_FEE", "REFUND", "CHARGEBACK_DEBIT", "CHARGEBACK_REVERSAL"))
    expected = gross + returned - (refunds + fee + dispute)
    banks = group["BANK_SETTLEMENT"]
    linked = declaration and all(b["relatedRecordRef"] == declaration["sourceRecordId"] for b in banks)
    ambiguous = len(group["PAYOUT_DECLARED"]) > 1 or (len(banks) > 1 and not linked)
    wrong_link = (declaration and len(banks) == 1 and banks[0]["relatedRecordRef"] is not None and not linked)
    observed = None
    if len(banks) == 1 or len(banks) > 1 and linked:
        observed = total(group, "BANK_SETTLEMENT") + total(group, "BANK_REVERSAL")
    residual = observed - expected if observed is not None else None
    complete = bool(declaration and closed(group, "SOURCE", declaration))
    if "ECONOMIC_CONFLICT" in reasons:
        status = reason = "ECONOMIC_CONFLICT"
    elif ambiguous:
        status = "AMBIGUOUS"
        reason = "MULTIPLE_PAYOUT_DECLARATIONS" if len(group["PAYOUT_DECLARED"]) > 1 else "MULTIPLE_BANK_SETTLEMENTS"
    elif "INVALID_LIFECYCLE" in reasons or wrong_link:
        status = "INVALID_LIFECYCLE"
        reason = status if status in reasons else "BANK_DECLARATION_REFERENCE_DIFFERS"
    elif missing_parent(reasons):
        status, reason = "PENDING", "UNPROCESSED_EVIDENCE"
    elif not gross or not declaration:
        status, reason = "PENDING", "NO_DECLARATION" if not declaration else "NO_CAPTURE_MEMBERS"
    elif declared != expected:
        status = "PENDING" if observed is None else "AMOUNT_MISMATCH"
        reason = "DECLARATION_MEMBER_TOTAL_DIFFERS"
    elif observed is None:
        if complete and declared > 0:
            status, reason = "MISSING_BANK", "BANK_WINDOW_CLOSED"
        else:
            status, reason = "PENDING", "AWAITING_BANK_EVIDENCE"
    elif not residual:
        status, reason = "MATCHED", "EXPLICIT_PAYOUT_NET_AGREES"
    else:
        status, reason = "AMOUNT_MISMATCH", "BANK_NET_DIFFERS"
    cutoff = max((row["occurredAt"] for row in group["SOURCE_WINDOW_CLOSED"]), default=None)
    return {"status": status, "reason": reason, "bankCutoff": cutoff,
            "grossMinor": gross, "feeMinor": fee, "refundMinor": refunds,
            "chargebackMinor": dispute, "chargebackReversalMinor": returned, "expectedNetMinor": expected,
            "declaredNetMinor": declared, "observedNetMinor": observed, "deltaMinor": residual,
            "sourceWindowComplete": complete, "ruleVersion": 1}
