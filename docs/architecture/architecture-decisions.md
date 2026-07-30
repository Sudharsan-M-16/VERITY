# Architecture Decision Records (ADRs)

> **Purpose**: Every significant architectural decision, with the context, the options considered, the decision made, and the consequences. These are never deleted — if a decision changes, a new ADR supersedes the old one and references it. The history of changed minds is itself valuable.

---

## ADR-001: Storage Backend — SQLite for v1

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

v1 is built and operated by a single engineer. The target scale is low-hundreds of transactions per reconciliation run and single concurrent users. A storage backend must be chosen.

### Options Considered

| Option | Pro | Con |
|---|---|---|
| SQLite | Zero ops, single file, correct for single-writer use case | Single-writer limitation, no native replication |
| PostgreSQL | Production-grade, concurrent writes, managed backups | Ops overhead unjustified at v1 scale |
| PostgreSQL + Redis | Full production stack | Introduces distributed-systems considerations before any requirement exists for them |

### Decision

**SQLite for v1.** It is the *correct* choice for the actual requirement, not a shortcut. Its single-writer model matches v1's single-process, single-user deployment. Its zero-ops footprint matches the single-engineer constraint.

### Trigger Conditions for Migration (ADR-001-v2)

Migration to PostgreSQL + Redis is triggered by the first occurrence of **either**:

1. Idempotency Enforcement needs to serve genuinely concurrent traffic (multiple simultaneous writers in production, not test load).
2. Ledger data volume reaches a point where SQLite's lack of native replication/backup tooling represents an operational risk that cannot be mitigated by filesystem-level backups.

Until one of these conditions is observably true, no migration is initiated.

### Consequences

- Repository layer must abstract storage behind stable interfaces (done — see `component-diagram.md`).
- SQLite amounts stored as TEXT to preserve exact decimal precision (see `database-design.md`).
- `--workers 1` is required for uvicorn (documented in `deployment.md`).

---

## ADR-002: Idempotency Enforcement via Unique Constraint

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

The system must guarantee exactly-once processing per idempotency key under concurrent duplicate requests.

### Options Considered

| Option | How | Why Rejected/Accepted |
|---|---|---|
| Application check-then-act | SELECT then INSERT if absent | **Rejected** — race window between SELECT and INSERT means two concurrent requests can both pass the check and both write |
| DB unique constraint (insert-and-catch) | Attempt INSERT; treat constraint violation as "duplicate" | **Accepted for v1** — DB serializes concurrent inserts atomically; no race window |
| Redis SET NX EX | Distributed lock + TTL | **Deferred to v2** — correct approach when scaling beyond SQLite, unnecessary infrastructure for v1 |

### Decision

**Unique constraint on `idempotency_records.idempotency_key`.** The database enforces uniqueness atomically. A constraint violation on INSERT is interpreted as "duplicate" by the service layer.

### Principle

**The guarantee comes from the storage layer's atomicity, never from application-level sequencing.** Any future change to this component must preserve this property.

### Consequences

- `idempotency_records` is a separate table from `transactions` (see ADR-005 for this decision).
- The service layer catches DB constraint violations, not generic exceptions — the distinction is meaningful.
- Concurrency tests (not just sequential tests) are required for this component (see `ARCHITECTURE.md §21`).

---

## ADR-003: Idempotency Key Retention — Indefinite in v1

**Status**: Open  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

How long should an idempotency key be retained? Unbounded retention means unbounded storage growth. A TTL means potential double-processing for retries after expiry.

### Options Considered

| Option | Pro | Con |
|---|---|---|
| Retain forever (v1) | Simplest; safest for correctness | Unbounded storage growth |
| 24-hour TTL (Stripe's model) | Bounded storage; matches real retry patterns | Requires TTL enforcement mechanism (Redis EX or cron job) |
| Configurable TTL | Flexible | Complexity without justification from real data |

### Decision

**Retain indefinitely in v1.** This is a deliberate deferral, not a default. The question is explicitly tracked as open rather than answered with an arbitrary number. v2 will introduce Redis-based TTL expiry.

**Rationale for the Stripe 24-hour figure** (not yet adopted): Based on observation that retries beyond 24 hours are vanishingly rare. This assumption should be validated against ReconCore's own usage pattern before adopting it.

### Trigger for Revisiting

When storage size of `idempotency_records` grows to a level that requires attention, or when v2 Redis migration occurs (ADR-001-v2), whichever comes first.

---

## ADR-004: In-Flight Duplicate Handling — v1 Known Limitation

**Status**: Accepted (as a known limitation)  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

When a duplicate request arrives *while the original is still being processed*, what should the duplicate receive?

### v1 Behavior

The second request's INSERT into `idempotency_records` fails with a constraint violation (the first request's row was inserted before full processing completed). The second request observes "duplicate" — but the `cached_response` may not be fully populated yet if the first request is still running.

v1 returns a `202 Accepted` with a `processing` status in this specific race. The caller can retry after a short delay and will receive the completed response on the next attempt.

### Decision

Accept this as a known v1 limitation. It is not an oversight — it is documented here so it is not rediscovered as a surprise.

### v2 Resolution

A proper `pending → completed` request-state machine on `idempotency_records`:

```
status: 'PENDING'   ← set at INSERT time
status: 'COMPLETED' ← set after full processing, with cached_response populated
```

A duplicate arriving while status is `PENDING` receives: `202 Accepted, poll again`. This is its own scoped piece of work, independent of the storage backend migration.

---

## ADR-005: `IDEMPOTENCY_RECORD` Separated from `TRANSACTION`

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

Should `idempotency_key` be a column on the `transactions` table, or in a separate `idempotency_records` table?

### Decision

**Separate table.**

### Rationale

1. The uniqueness constraint is scoped to exactly the field it protects — it is not entangled with the transaction's own identity.
2. Key expiry (ADR-003) can be applied to `idempotency_records` without restructuring `transactions`.
3. A future evolution allowing a transaction to be reachable by multiple historical keys doesn't require schema changes to `transactions`.
4. Reflects the Ingestion/Ledger bounded-context separation — idempotency is an Ingestion concern; the transaction record is a Ledger concern.

### Consequences

- All queries for "has this key been seen?" go through `idempotency_records`, never through `transactions`.
- No denormalization of `idempotency_key` into `transactions`.

---

## ADR-006: Amounts Stored as Decimal Strings in SQLite

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

SQLite does not have a native decimal type. `NUMERIC` columns with values like `100.05` are stored as `REAL` (floating-point) due to SQLite's type affinity rules, which can introduce representation errors.

### Decision

**Store amounts as `TEXT` in the format `"100.0500"` (4 decimal places, zero-padded) in SQLite v1.** Read back as Python `Decimal`.

### Rationale

A financial system that loses precision in storage is incorrect by definition. The cost (slightly awkward SQL queries against the amount column) is lower than the risk (silent precision loss).

### Consequences

- All `ORDER BY amount` or `WHERE amount > X` queries in SQL are **not reliable** against the TEXT column — they must be performed in Python after retrieval, or the column must be cast at query time.
- In v2 (PostgreSQL), amounts use native `NUMERIC(19,4)` — no special handling needed.
- This decision is reversed in v2 with no application-layer change required (the repository implementation handles the difference).

---

## ADR-007: Reconciliation Engine is Stateless (No I/O)

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

Should the Matching Engine read from the database directly, or receive pre-loaded data from the Reconciliation Service?

### Decision

**The Matching Engine receives pre-loaded lists and returns results. It performs no I/O.**

### Rationale

1. Pure functions are trivially testable — inputs in, outputs out, no mocks needed.
2. The correctness of the matching logic is isolated from any storage concern.
3. A future streaming implementation swaps the data-loading mechanism in the Reconciliation Service, not in the Engine.

### Consequences

- For very large ledgers, the Reconciliation Service must handle loading efficiently before passing data to the Engine.
- The Engine's merge-join algorithm is already designed for streaming over sorted data (not an in-memory cross-product), anticipating this concern.

---

## ADR-008: Failed Runs Are Never Resumed

**Status**: Accepted  
**Date**: Sprint 0  
**Supersedes**: None  

### Context

If a reconciliation run fails mid-execution, should it resume from where it stopped, or should a new run be created?

### Decision

**A failed run is never resumed. A new run is created over the same scope.**

### Rationale

Resuming a partial run requires the run to be idempotent at sub-run granularity (tracking which pairs were already evaluated and safely skipping them). This is significant complexity. The correctness argument for resumption is harder to make and maintain than the correctness argument for "start fresh."

A failed run produces **no partial report**. Either a run completes fully or it produces nothing. This is the atomic-transaction model applied to reconciliation runs themselves.

### Consequences

- Some computation is wasted on retry of a failed run.
- The `FAILED` state on a run is terminal and informational only.
- No "resume_from" field or concept exists in the domain model.
