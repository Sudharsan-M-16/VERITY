# Database Design

> **Purpose**: Every table, every column, every constraint, every index — designed before any migration is written. This is the contract the schema must implement. Changes here require a migration; changes to a migration that aren't reflected here are a documentation debt.

---

## Design Principles Applied

1. **Exact decimal storage**: `amount` fields use `NUMERIC` / `DECIMAL(19,4)` — never `FLOAT` or `REAL`.
2. **String UUIDs as primary keys**: consistent, externally-safe, no integer sequences leaking information.
3. **All timestamps in UTC**: stored as `TEXT` in ISO 8601 format for SQLite v1; native `TIMESTAMPTZ` in PostgreSQL v2.
4. **No soft deletes**: records are never deleted. Audit events are appended; results are immutable.
5. **Constraints are enforced at the DB layer, not just in application code**: uniqueness, not-null, and FK constraints are always present.

---

## Table: `transactions`

Stores every accepted transaction from either ledger.

```
┌──────────────────────────────────────────────────────────────────────┐
│  transactions                                                         │
├─────────────────┬──────────────────┬──────────────────────────────── │
│  Column          │  Type            │  Constraints / Notes            │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  transaction_id  │  TEXT            │  PRIMARY KEY                    │
│                  │                  │  Externally supplied. System    │
│                  │                  │  does not generate identity.    │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  amount          │  NUMERIC(19,4)   │  NOT NULL                       │
│                  │                  │  NEVER float. Exact decimal.    │
│                  │                  │  CHECK (amount >= 0)            │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  transaction_date│  TEXT            │  NOT NULL                       │
│                  │                  │  ISO 8601 date: YYYY-MM-DD      │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  description     │  TEXT            │  NULLABLE                       │
│                  │                  │  Free-form label from source    │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  source_ledger   │  TEXT            │  NOT NULL                       │
│                  │                  │  CHECK (source_ledger IN        │
│                  │                  │    ('LEDGER_A', 'LEDGER_B'))    │
├─────────────────┼──────────────────┼──────────────────────────────── │
│  received_at     │  TEXT            │  NOT NULL                       │
│                  │                  │  ISO 8601 UTC timestamp         │
│                  │                  │  Set by system on insert        │
└─────────────────┴──────────────────┴──────────────────────────────── ┘

Indexes:
  PRIMARY KEY (transaction_id)
  INDEX idx_txn_source_ledger ON transactions(source_ledger)
  INDEX idx_txn_date ON transactions(transaction_date)
  INDEX idx_txn_ledger_date ON transactions(source_ledger, transaction_date)
    ← composite: used by reconciliation scope queries

Relationships:
  ← referenced by idempotency_records.transaction_id
  ← referenced by reconciliation_results.transaction_id
  ← referenced by audit_events.related_entity_id (loose FK, by convention)
```

---

## Table: `idempotency_records`

The enforcement mechanism for the at-most-once guarantee. The `UNIQUE` constraint on `idempotency_key` IS the idempotency guarantee — not application code.

```
┌──────────────────────────────────────────────────────────────────────┐
│  idempotency_records                                                  │
├──────────────────┬──────────────────┬─────────────────────────────── │
│  Column           │  Type            │  Constraints / Notes           │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  idempotency_key  │  TEXT            │  PRIMARY KEY                   │
│                   │                  │  Client-supplied. Unique.      │
│                   │                  │  Max 255 chars.                │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  transaction_id   │  TEXT            │  NOT NULL                      │
│                   │                  │  FK → transactions(transaction_│
│                   │                  │  id) ON DELETE RESTRICT        │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  cached_response  │  TEXT            │  NOT NULL                      │
│                   │                  │  JSON-serialized response      │
│                   │                  │  returned verbatim to          │
│                   │                  │  duplicate requests            │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  created_at       │  TEXT            │  NOT NULL                      │
│                   │                  │  ISO 8601 UTC timestamp        │
└──────────────────┴──────────────────┴─────────────────────────────── ┘

Indexes:
  PRIMARY KEY (idempotency_key)   ← this IS the uniqueness constraint
  INDEX idx_idem_txn ON idempotency_records(transaction_id)

Why separate from transactions:
  1. The uniqueness constraint is scoped to the exact field it protects.
  2. Key expiry policy (v2) can be applied to this table without touching
     the transactions table.
  3. Reflects the Ingestion/Ledger bounded-context separation.
```

---

## Table: `reconciliation_runs`

One row per reconciliation run. Immutable once status reaches `COMPLETED` or `FAILED`.

```
┌──────────────────────────────────────────────────────────────────────┐
│  reconciliation_runs                                                  │
├──────────────────┬──────────────────┬─────────────────────────────── │
│  Column           │  Type            │  Constraints / Notes           │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  run_id           │  TEXT            │  PRIMARY KEY (UUID)            │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  scope_start_date │  TEXT            │  NOT NULL                      │
│                   │                  │  ISO 8601 date                 │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  scope_end_date   │  TEXT            │  NOT NULL                      │
│                   │                  │  ISO 8601 date                 │
│                   │                  │  CHECK (scope_end_date >=      │
│                   │                  │    scope_start_date)           │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  status           │  TEXT            │  NOT NULL                      │
│                   │                  │  CHECK (status IN (            │
│                   │                  │    'SCHEDULED', 'RUNNING',     │
│                   │                  │    'COMPLETED', 'FAILED',      │
│                   │                  │    'REPORTED', 'ARCHIVED'))    │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  started_at       │  TEXT            │  NULLABLE (set on RUNNING)     │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  completed_at     │  TEXT            │  NULLABLE (set on COMPLETED)   │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  total_matched    │  INTEGER         │  NULLABLE (set on COMPLETED)   │
│                   │                  │  CHECK (total_matched >= 0)    │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  total_mismatched │  INTEGER         │  NULLABLE (set on COMPLETED)   │
│                   │                  │  CHECK (total_mismatched >= 0) │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  total_orphaned   │  INTEGER         │  NULLABLE (set on COMPLETED)   │
│                   │                  │  CHECK (total_orphaned >= 0)   │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  error_detail     │  TEXT            │  NULLABLE (set on FAILED)      │
│                   │                  │  JSON describing the failure   │
└──────────────────┴──────────────────┴─────────────────────────────── ┘

Indexes:
  PRIMARY KEY (run_id)
  INDEX idx_run_status ON reconciliation_runs(status)
  INDEX idx_run_scope ON reconciliation_runs(scope_start_date, scope_end_date)
```

---

## Table: `reconciliation_results`

One row per (run, transaction_id) pair. Written once, immutable.

```
┌──────────────────────────────────────────────────────────────────────┐
│  reconciliation_results                                               │
├──────────────────┬──────────────────┬─────────────────────────────── │
│  Column           │  Type            │  Constraints / Notes           │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  result_id        │  TEXT            │  PRIMARY KEY (UUID)            │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  run_id           │  TEXT            │  NOT NULL                      │
│                   │                  │  FK → reconciliation_runs(run_id)
│                   │                  │  ON DELETE RESTRICT            │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  transaction_id   │  TEXT            │  NOT NULL                      │
│                   │                  │  FK → transactions(transaction_│
│                   │                  │  id) ON DELETE RESTRICT        │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  classification   │  TEXT            │  NOT NULL                      │
│                   │                  │  CHECK (classification IN (    │
│                   │                  │    'MATCHED', 'MISMATCHED',    │
│                   │                  │    'ORPHAN'))                  │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  mismatch_reasons │  TEXT            │  NULLABLE                      │
│                   │                  │  JSON array of MismatchReason  │
│                   │                  │  Non-null iff MISMATCHED       │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  orphan_side      │  TEXT            │  NULLABLE                      │
│                   │                  │  CHECK (orphan_side IN (       │
│                   │                  │    'LEDGER_A', 'LEDGER_B'))    │
│                   │                  │  Non-null iff ORPHAN           │
└──────────────────┴──────────────────┴─────────────────────────────── ┘

Indexes:
  PRIMARY KEY (result_id)
  UNIQUE (run_id, transaction_id)          ← one result per (run, txn) pair
  INDEX idx_result_run ON reconciliation_results(run_id)
  INDEX idx_result_classification ON reconciliation_results(run_id, classification)
  INDEX idx_result_txn ON reconciliation_results(transaction_id)

`mismatch_reasons` JSON structure (each element):
{
  "field": "amount" | "transaction_date",
  "ledger_a_value": "string",
  "ledger_b_value": "string",
  "delta": "string",          // absolute difference, as exact decimal string
  "tolerance": "string"       // the tolerance window that was exceeded
}
```

---

## Table: `audit_events`

Append-only. No deletes. No updates. Ever.

```
┌──────────────────────────────────────────────────────────────────────┐
│  audit_events                                                         │
├──────────────────┬──────────────────┬─────────────────────────────── │
│  Column           │  Type            │  Constraints / Notes           │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  event_id         │  TEXT            │  PRIMARY KEY (UUID)            │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  event_type       │  TEXT            │  NOT NULL                      │
│                   │                  │  CHECK (event_type IN (        │
│                   │                  │    'TRANSACTION_ACCEPTED',     │
│                   │                  │    'DUPLICATE_DETECTED',       │
│                   │                  │    'RECONCILIATION_RUN_STARTED'│
│                   │                  │    'RECONCILIATION_RUN_COMPLETED'
│                   │                  │    'RECONCILIATION_RUN_FAILED',│
│                   │                  │    'RESULT_CLASSIFIED'))       │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  related_entity_id│  TEXT            │  NOT NULL                      │
│                   │                  │  ID of the entity this event   │
│                   │                  │  describes (txn_id, run_id,    │
│                   │                  │  result_id, or idem_key)       │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  occurred_at      │  TEXT            │  NOT NULL                      │
│                   │                  │  ISO 8601 UTC timestamp        │
├──────────────────┼──────────────────┼─────────────────────────────── │
│  detail           │  TEXT            │  NOT NULL                      │
│                   │                  │  JSON blob with enough context │
│                   │                  │  to reconstruct the decision   │
│                   │                  │  without joining other tables  │
└──────────────────┴──────────────────┴─────────────────────────────── ┘

Indexes:
  PRIMARY KEY (event_id)
  INDEX idx_audit_entity ON audit_events(related_entity_id)
  INDEX idx_audit_type ON audit_events(event_type)
  INDEX idx_audit_time ON audit_events(occurred_at)

No FK on related_entity_id: audit events outlive the entities they describe
if archival ever occurs. The entity ID is preserved as a string reference.
```

---

## Entity Relationship Diagram

```
transactions ─────────────────── idempotency_records
    │   (1:1)     transaction_id PK = idempotency_key FK
    │
    │ (1:N)
    │
    ├──────────────────────── reconciliation_results
    │             transaction_id FK → transactions
    │             run_id FK → reconciliation_runs
    │
    └── (loose, via related_entity_id)
                              audit_events
                              (not a DB FK; entity ID stored as text)

reconciliation_runs ─── (1:N) ─── reconciliation_results
    (run_id FK)
```

---

## Tolerance Configuration (Not a Table — Stored in Config)

Tolerance values are configuration, not data. They live in `config.py` / environment variables, not the database.

| Field | Default Tolerance | Unit | Rationale |
|---|---|---|---|
| `amount` | `0.01` | Currency units | Rounding differences from upstream sources |
| `transaction_date` | `1` | Days | Settlement timing / timezone differences |

Any change to these values should be documented as an ADR revision, not a silent config change.

---

## SQLite-Specific Notes (v1)

- `NUMERIC(19,4)` is stored as a `REAL` by SQLite's type affinity rules. **To preserve exact decimal precision, amounts are stored as `TEXT` in the format `"100.0000"` in v1**, then read back as `Decimal` in Python. This is the correct approach for SQLite; it changes to native `NUMERIC` in PostgreSQL v2.
- All `datetime` values are stored as ISO 8601 UTC text strings (`"2024-01-15T14:30:00Z"`).
- WAL mode (`PRAGMA journal_mode=WAL`) is enabled on startup to improve read concurrency for v1's single-writer model.
- Foreign key enforcement requires `PRAGMA foreign_keys=ON` at connection time — this is set in the connection factory, not assumed.
