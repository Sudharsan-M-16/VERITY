# State Machines

> **Purpose**: Every entity in this system that has a lifecycle has its states, valid transitions, and transition triggers defined here. These are not suggestions — they are the contract the code must enforce. An invalid transition is a bug.

---

## 1. Transaction Lifecycle

```
                          ┌──────────────────────────────────────┐
                          │                                      │
                          ▼                                      │
                    ┌─────────────┐                             │
            ┌──────►│  RECEIVED   │                             │
            │       └──────┬──────┘                             │
            │              │                                     │
            │   Idempotency check performed                      │
            │              │                                     │
            │    ┌─────────▼──────────┐                         │
            │    │ IDEMPOTENCY_CHECKED │                         │
            │    └──────┬─────────────┘                         │
            │           │                                        │
            │    ┌──────┴──────────┐                            │
            │    │                 │                             │
            │    ▼                 ▼                             │
            │ ┌──────────┐  ┌────────────────────┐              │
            │ │DUPLICATE │  │     PERSISTED       │              │
            │ └──────────┘  └──────────┬──────────┘              │
            │      │                   │                          │
            │  Cached response         │                          │
            │  returned                │                          │
            │      │           ┌───────▼──────────────────┐      │
            │      │           │  AWAITING_RECONCILIATION  │      │
            │      │           └───────┬──────────────────┘      │
            │      │                   │                          │
            │      │       Included in a reconciliation run      │
            │      │                   │                          │
            │      │           ┌───────▼──────────┐              │
            │      │           │    RECONCILED     │              │
            │      │           └──────────────────┘              │
            │      │                                              │
            └──────┴──────────────────────────────────────────── ┘
                                  (terminal)
```

### Transaction States

| State | Meaning | Entry Condition |
|---|---|---|
| `RECEIVED` | API has accepted and validated the submission | Valid request received by Gateway |
| `IDEMPOTENCY_CHECKED` | IdempotencyService has evaluated the key | Always follows `RECEIVED` |
| `DUPLICATE` | Key was already seen; no new processing | IdempotencyRecord exists for this key |
| `PERSISTED` | Transaction written to the ledger store | Key was new; DB insert succeeded |
| `AWAITING_RECONCILIATION` | Persisted, not yet included in any run | Follows `PERSISTED` immediately |
| `RECONCILED` | Appeared in at least one completed reconciliation run | Included in a `COMPLETED` run |

### Valid Transitions

| From | To | Trigger |
|---|---|---|
| `RECEIVED` | `IDEMPOTENCY_CHECKED` | IdempotencyService lookup completes |
| `IDEMPOTENCY_CHECKED` | `DUPLICATE` | Key found in IdempotencyRecord |
| `IDEMPOTENCY_CHECKED` | `PERSISTED` | Key not found; INSERT succeeds |
| `PERSISTED` | `AWAITING_RECONCILIATION` | Immediate (no separate trigger; same transition) |
| `AWAITING_RECONCILIATION` | `RECONCILED` | Included in a completed ReconciliationRun |

### Invalid Transitions (must never occur)

- `DUPLICATE` → any write state
- `RECONCILED` → any earlier state
- `PERSISTED` → `DUPLICATE` (cannot become a duplicate after successful write)

---

## 2. ReconciliationRun Lifecycle

```
                   ┌────────────┐
    POST received  │            │
   ────────────────►  SCHEDULED │
                   └─────┬──────┘
                         │
            RunOrchestrator.start() called
                         │
                   ┌─────▼──────┐
                   │  RUNNING   │
                   └─────┬──────┘
                         │
               ┌─────────┴──────────┐
               │                    │
    All pairs evaluated       Unrecoverable
    successfully              error occurs
               │                    │
        ┌──────▼───────┐    ┌───────▼──────┐
        │  COMPLETED   │    │   FAILED     │
        └──────┬───────┘    └───────┬──────┘
               │                    │
          Report available    New run created
          for querying        (same scope)
               │                    │
        ┌──────▼───────┐            │
        │   REPORTED   │            │  (back to SCHEDULED
        └──────┬───────┘            │   as a NEW run_id)
               │                    │
    Retention policy applied        │
               │                    │
        ┌──────▼───────┐            │
        │   ARCHIVED   │ ◄──────────┘ (not the failed run)
        └──────────────┘
```

### ReconciliationRun States

| State | Meaning | Queryable? | Mutable? |
|---|---|---|---|
| `SCHEDULED` | Created, not yet started | Yes | Yes (status only) |
| `RUNNING` | Actively comparing ledgers | Yes | Yes (status only) |
| `COMPLETED` | All results written, summary counts set | Yes | **No** |
| `FAILED` | Error halted the run; no partial results | Yes | **No** |
| `REPORTED` | Results have been accessed externally | Yes | **No** |
| `ARCHIVED` | Retention policy applied | Depends on policy | **No** |

### Valid Transitions

| From | To | Trigger |
|---|---|---|
| `SCHEDULED` | `RUNNING` | RunOrchestrator begins execution |
| `RUNNING` | `COMPLETED` | All `ReconciliationResult` rows written successfully |
| `RUNNING` | `FAILED` | Any unrecoverable exception during execution |
| `COMPLETED` | `REPORTED` | Any external query against this run's results |
| `REPORTED` | `ARCHIVED` | Retention policy TTL expires |

### Critical Invariants

1. `FAILED → RUNNING` is **not a valid transition**. A failed run never resumes. A new run is created.
2. Once `COMPLETED`, the run's `total_matched`, `total_mismatched`, `total_orphaned` counts are immutable.
3. A run in any terminal state (`COMPLETED`, `FAILED`, `ARCHIVED`) never transitions back.

---

## 3. ReconciliationResult Lifecycle

Results are simpler — they are written once and never change state. They are not stateful entities; they are immutable facts produced by a run.

```
            ┌─────────────────────┐
Run writes  │                     │
───────────►│      WRITTEN        │ ── (terminal, immutable)
            │                     │
            └─────────────────────┘
```

The "state" that matters for results is the `classification` field, which is set at write time:

```
             ┌──────────────────────────────────────┐
             │                                      │
  Identity   │  Present in both ledgers?            │
  found in   │                                      │
  ≥1 ledger  ├──── YES ─────►  All fields within    ├──► MATCHED
             │               tolerance?             │
             │                                      │
             │                    NO ───────────────►   MISMATCHED
             │                                      │   (+ mismatch_reasons)
             │                                      │
             ├──── NO ──────────────────────────────►   ORPHAN
             │                                      │   (+ orphan_side)
             └──────────────────────────────────────┘
```

This is a classification decision, not a state machine. The result is written once with the classification embedded.

---

## 4. Idempotency Key Lifecycle

```
              ┌───────────────┐
   First      │               │
   request ───►   REGISTERED  │ ─── (key stored, cached_response populated)
              │               │
              └───────────────┘
                     │
          v1: key lives forever
          v2: TTL applied (e.g., 24h via Redis expiry)
                     │
              ┌──────▼────────┐
              │   EXPIRED     │ ─── (v2 only; future requests with this key
              │               │      treated as NEW after expiry)
              └───────────────┘
```

**v1 behavior**: Keys are never expired. Every key registered is retained indefinitely. This is a known, deliberate open question (ADR-003).

---

## 5. AuditEvent Lifecycle

```
    ┌──────────┐
    │ APPENDED │ ─── (written once, never modified, never deleted)
    └──────────┘
```

There is no state machine. An audit event has one lifecycle: it is written, and then it exists permanently. The absence of a state machine here is the point.
