# System Overview

> **Purpose**: The single diagram every engineer looks at first. Understand the shape of the whole system before reading any other document.

---

## Layer Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                            CLIENTS                                  │
│          Integrating Service  │  Operator  │  Scheduler             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTP/REST
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        FASTAPI GATEWAY                              │
│  • Request parsing & input validation                               │
│  • Idempotency-Key header extraction                                │
│  • Route dispatch                                                   │
│  • Error envelope normalization                                     │
│  • Pagination enforcement                                           │
└──────────────────┬───────────────────────────┬──────────────────────┘
                   │                           │
         ┌─────────▼──────────┐   ┌────────────▼────────────┐
         │ IDEMPOTENCY SERVICE│   │  RECONCILIATION SERVICE  │
         │                    │   │                          │
         │ • Key lookup        │   │ • Run lifecycle mgmt     │
         │ • Duplicate detect  │   │ • Scope resolution       │
         │ • Cache response    │   │ • Report persistence     │
         │ • Key registration  │   │ • Result querying        │
         └─────────┬──────────┘   └────────────┬────────────┘
                   │                            │
         ┌─────────▼──────────┐   ┌────────────▼────────────┐
         │ TRANSACTION SERVICE│   │     MATCHING ENGINE      │
         │                    │   │                          │
         │ • Transaction build │   │ • Ledger pairing (merge) │
         │ • Ledger assignment │   │ • Tolerance evaluation   │
         │ • Status tracking   │   │ • Orphan detection       │
         │ • Query interface   │   │ • Mismatch classification│
         └─────────┬──────────┘   └────────────┬────────────┘
                   │                            │
                   └──────────────┬─────────────┘
                                  │
                    ┌─────────────▼──────────────┐
                    │      REPOSITORY LAYER        │
                    │                              │
                    │  TransactionRepo             │
                    │  IdempotencyRepo             │
                    │  ReconciliationRunRepo       │
                    │  ReconciliationResultRepo    │
                    │  AuditRepo                   │
                    └──────────┬──────────┬────────┘
                               │          │
              ┌────────────────▼──┐    ┌──▼─────────────────┐
              │     SQLITE (v1)   │    │    REDIS (v2+)      │
              │  PostgreSQL (v2+) │    │                     │
              │                   │    │ • Idempotency keys  │
              │ • transactions    │    │ • TTL enforcement   │
              │ • idempotency_rec │    │ • Cached responses  │
              │ • recon_runs      │    │                     │
              │ • recon_results   │    └─────────────────────┘
              │ • audit_events    │
              └───────────────────┘
                        │
                        ▼
            ┌───────────────────────┐
            │      AUDIT LOGGER     │
            │                       │
            │ • Append-only writes  │
            │ • Event classification│
            │ • Correlation IDs     │
            │ • No deletes, ever    │
            └───────────────────────┘
```

---

## Component Ownership Summary

| Layer | Component | Owns | Does Not Own |
|---|---|---|---|
| Gateway | FastAPI Gateway | HTTP contract, validation, routing | Any business logic |
| Service | Idempotency Service | Key lifecycle, duplicate detection | Transaction semantics |
| Service | Transaction Service | Transaction building, ledger assignment | Comparison logic |
| Service | Reconciliation Service | Run lifecycle, scoping, reporting | Pairing/matching decisions |
| Engine | Matching Engine | Pairing + tolerance classification | Persistence of results |
| Repository | All Repos | Storage I/O behind stable interface | Business decisions |
| Storage | SQLite/PostgreSQL | Durable persistence | Query-shaping logic |
| Storage | Redis | Fast key-value, TTL enforcement | Relational queries |
| Cross-cutting | Audit Logger | Append-only event record | Operational reporting |

---

## Deployment View (v1)

```
┌──────────────────────────────────┐
│        Single Docker Container   │
│                                  │
│  FastAPI (uvicorn)               │
│  ├── Idempotency Service         │
│  ├── Transaction Service         │
│  ├── Reconciliation Service      │
│  └── Matching Engine             │
│                                  │
│  SQLite file: reconcore.db       │
│  (all tables in one file)        │
└──────────────────────────────────┘
```

> v2 migration trigger conditions are defined in `architecture-decisions.md` (ADR-001).

---

## Key Invariants

These properties must never be violated, regardless of future changes:

1. **Every write path passes through Idempotency Service before the Ledger Store.** There is no direct route from the Gateway to the Transaction Service that bypasses key checking.
2. **The Audit Logger receives writes only after primary writes are confirmed.** An audit entry for a failed operation is worse than a missing audit entry.
3. **The Matching Engine never persists.** It returns a classification; the Reconciliation Service persists it. These are never merged into one step.
4. **Repository interfaces are stable across storage-backend swaps.** Swapping SQLite → PostgreSQL touches only the repository implementation, never the service layer.
