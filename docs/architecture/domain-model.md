# Domain Model

> **Read this before the database schema.** The domain model defines what the system *thinks about*. The database schema is just how those thoughts are stored.

---

## The Nouns (Domain Entities)

These are the real-world concepts this system reasons about. Every class, table, and API response maps back to one of these.

---

### 1. `Transaction`

> A single logical financial event. The atom of this system.

**What it is**: One real-world financial occurrence — a payment, credit, or debit — as submitted by an integrating service. Immutable once persisted.

**Key attributes**:
- `transaction_id` — externally supplied, globally unique identity of the event itself
- `amount` — exact decimal, never floating-point
- `transaction_date` — the date the event logically occurred (not when it was submitted)
- `description` — human-readable label from the source
- `source_ledger` — which ledger this record belongs to (`LEDGER_A` or `LEDGER_B`)
- `received_at` — when this system first saw it (system clock, not the event's own timestamp)

**Invariants**:
- Once written, never modified. If a correction is needed, a superseding transaction is submitted.
- `transaction_id` must be externally provided — this system does not generate identity.
- `amount` is stored and compared as `Decimal`, not `float`.

**Does NOT contain**: Idempotency key (that lives in `IdempotencyRecord` — see separation rationale in `database-design.md`).

---

### 2. `IdempotencyRecord`

> The system's memory of "I have seen this exact intended operation before."

**What it is**: A record that a specific idempotency key has been processed. Its existence *is* the duplicate-detection mechanism — the uniqueness constraint on this entity enforces the at-most-once guarantee.

**Key attributes**:
- `idempotency_key` — the client-supplied key (primary key, uniqueness enforced at DB level)
- `transaction_id` — the transaction that was created on the first (and only) processing
- `cached_response` — serialized JSON of the response returned on original creation, returned verbatim to duplicates
- `created_at` — when first seen

**Invariants**:
- `idempotency_key` is the primary key. A second insert with the same key raises a constraint violation, which the service layer interprets as "duplicate."
- `cached_response` is set atomically with creation — it is never null after insert.
- Records are never deleted in v1 (key retention is an open question — see `architecture-decisions.md` ADR-003).

**Relationship to Transaction**: One-to-one. One key created one transaction. These are separate entities so that key expiry policy can evolve independently of the transaction record.

---

### 3. `Ledger`

> A named, append-only collection of transactions from one specific source of truth.

**What it is**: Not a table — a logical concept. In v1, it is the grouping of all `Transaction` records with the same `source_ledger` value. The two ledgers (`LEDGER_A`, `LEDGER_B`) represent two independent systems' views of the same domain of financial events.

**Key attributes** (logical, not stored separately):
- `name` — identifier (`LEDGER_A` / `LEDGER_B`)
- `transactions` — the set of all `Transaction` records belonging to this ledger

**Invariants**:
- A transaction belongs to exactly one ledger.
- A ledger never "owns" comparison logic — the Matching Engine does.

---

### 4. `ReconciliationRun`

> A single, bounded, atomic execution of the comparison between two ledgers.

**What it is**: The event of "compare Ledger A and Ledger B over scope X, once, completely, and record the findings." Atomic — it either produces a full report or it produces nothing. A partial report is a system defect, not an accepted state.

**Key attributes**:
- `run_id` — system-generated UUID
- `scope_description` — human-readable or structured description of what was compared (date range, transaction set, etc.)
- `status` — `SCHEDULED | RUNNING | COMPLETED | FAILED`
- `started_at`, `completed_at`
- `total_matched`, `total_mismatched`, `total_orphaned` — summary counters written at completion

**Invariants**:
- Status transitions are strictly: `SCHEDULED → RUNNING → COMPLETED` or `RUNNING → FAILED`.
- A failed run is never resumed — a new run is created.
- A run in `COMPLETED` state is immutable. No fields change after that point.

---

### 5. `ReconciliationResult`

> The verdict for one transaction identity from one reconciliation run.

**What it is**: For every transaction ID observed in either ledger during a run, exactly one `ReconciliationResult` is produced. The three possible verdicts are:

| Classification | Meaning |
|---|---|
| `MATCHED` | Present in both ledgers; all compared fields within tolerance |
| `MISMATCHED` | Present in both ledgers; at least one field outside tolerance |
| `ORPHAN` | Present in exactly one ledger; absent from the other |

**Key attributes**:
- `result_id` — system-generated UUID
- `run_id` — which run produced this result
- `transaction_id` — the identity being classified
- `classification` — one of the three above
- `mismatch_reasons` — JSON array; non-null only when `MISMATCHED`; each element names the field and quantifies the disagreement
- `orphan_side` — `LEDGER_A` or `LEDGER_B`; non-null only when `ORPHAN`

**Invariants**:
- Exactly one result per `(run_id, transaction_id)` pair.
- `mismatch_reasons` is never empty when classification is `MISMATCHED`; it is always empty when classification is `MATCHED` or `ORPHAN`.
- Results are immutable once written.

---

### 6. `MismatchReason`

> The precise, field-level explanation of a single disagreement within a mismatched transaction pair.

**What it is**: A value object (not a separate table) embedded in `ReconciliationResult.mismatch_reasons`. Represents one field that disagreed between the two ledger records.

**Structure** (serialized to JSON):
```json
{
  "field": "amount",
  "ledger_a_value": "100.00",
  "ledger_b_value": "100.05",
  "delta": "0.05",
  "tolerance": "0.01"
}
```

**Invariants**:
- `delta` is always `|ledger_a_value - ledger_b_value|`.
- `tolerance` is the configured window that was exceeded.
- Values are stored as strings to preserve exact decimal representation.

---

### 7. `AuditEvent`

> An immutable, timestamped record of every decision this system has made.

**What it is**: The compliance and forensics layer. Every time this system makes a meaningful decision (accepted a new transaction, detected a duplicate, classified a reconciliation result, completed a run), an `AuditEvent` is appended. Nothing is ever deleted from this log.

**Key attributes**:
- `event_id` — system-generated UUID
- `event_type` — see taxonomy below
- `related_entity_id` — the ID of the entity this decision was about
- `occurred_at` — when the decision was made
- `detail` — JSON blob with enough context to reconstruct the decision without reading any other table

**Event Type Taxonomy**:

| Event Type | Triggered by |
|---|---|
| `TRANSACTION_ACCEPTED` | New transaction successfully persisted |
| `DUPLICATE_DETECTED` | Idempotency key matched existing record |
| `RECONCILIATION_RUN_STARTED` | Run transitions to `RUNNING` |
| `RECONCILIATION_RUN_COMPLETED` | Run transitions to `COMPLETED` |
| `RECONCILIATION_RUN_FAILED` | Run transitions to `FAILED` |
| `RESULT_CLASSIFIED` | Each individual reconciliation result written |

**Invariants**:
- Only inserts. No updates. No deletes. Ever.
- `detail` is set at write time and never modified.
- Written only after the primary operation it describes has been confirmed.

---

## Entity Relationship Map

```
IdempotencyRecord ──── (1:1) ──── Transaction ──── (N:M) ──── ReconciliationResult
       │                              │                              │
       │                              │                              │
  (enforces                    (belongs to a               (belongs to a
   uniqueness                    Ledger via              ReconciliationRun)
   constraint)                 source_ledger)                        │
                                      │                              │
                                      └────────── (1:N) ────────────┘
                                                                     │
                                                            MismatchReason[]
                                                        (embedded in Result)

AuditEvent ──── (N:1) ──── Any Entity (via related_entity_id)
```

---

## What Is NOT a Domain Entity

| Concept | Why it's not an entity |
|---|---|
| "Ledger" as a table | It's a logical grouping of Transactions by `source_ledger`. No table needed for v1. |
| "Report" as a table | A report is a `ReconciliationRun` + its `ReconciliationResult` rows. No separate table. |
| "User" / "Tenant" | Out of scope for v1 (single-tenant, see §4.2 of spec). |
| "Payment" | This system records that a payment occurred. It is not a payment processor. |
| "Currency" | v1 assumes single-currency amounts. No FX entity. |
