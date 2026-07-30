# Component Diagram

> **Purpose**: Show every component, what it contains, and which other components it talks to. This is the map engineers open when they're deciding where new code belongs.

---

## Full Component Map

```
╔══════════════════════════════════════════════════════════════════════════════════╗
║                              RECONCORE v1                                        ║
╠══════════════════════════════════════════════════════════════════════════════════╣
║                                                                                  ║
║  ┌─────────────────────────────────────────────────────────────────────────┐    ║
║  │                         API LAYER (FastAPI)                             │    ║
║  │                                                                         │    ║
║  │  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────────┐ │    ║
║  │  │ TransactionRouter│  │  ReconRouter      │  │    AuditRouter        │ │    ║
║  │  │                  │  │                   │  │                       │ │    ║
║  │  │ POST /txns       │  │ POST /recon-runs  │  │ GET /audit-events     │ │    ║
║  │  │ GET  /txns/:id   │  │ GET  /recon-runs  │  │                       │ │    ║
║  │  │                  │  │ GET  /recon/:id   │  │                       │ │    ║
║  │  │                  │  │ GET  /recon/:id/  │  │                       │ │    ║
║  │  │                  │  │      results      │  │                       │ │    ║
║  │  └────────┬─────────┘  └────────┬──────────┘  └───────────┬───────────┘ │    ║
║  │           │                     │                          │             │    ║
║  │  ┌────────▼─────────────────────▼──────────────────────────▼───────────┐ │    ║
║  │  │                     Middleware Stack                                 │ │    ║
║  │  │  [Request ID injection] → [Input validation] → [Error normalization]│ │    ║
║  │  └────────────────────────────────────────────────────────────────────-─┘ │    ║
║  └────────┬──────────────────────────┬───────────────────────────────────────┘    ║
║           │                          │                                            ║
║  ┌────────▼────────────┐   ┌─────────▼─────────────────────────────────────┐    ║
║  │  IDEMPOTENCY SERVICE│   │         RECONCILIATION SERVICE                  │    ║
║  │                     │   │                                                 │    ║
║  │  ┌───────────────┐  │   │  ┌──────────────────┐  ┌───────────────────┐  │    ║
║  │  │  KeyChecker   │  │   │  │   RunOrchestrator │  │  ResultQuerySvc   │  │    ║
║  │  │               │  │   │  │                   │  │                   │  │    ║
║  │  │ - lookup key  │  │   │  │ - create run      │  │ - list runs       │  │    ║
║  │  │ - detect dup  │  │   │  │ - load scope      │  │ - get run detail  │  │    ║
║  │  │ - register key│  │   │  │ - invoke engine   │  │ - list results    │  │    ║
║  │  │ - cache resp  │  │   │  │ - persist report  │  │ - filter results  │  │    ║
║  │  └───────────────┘  │   │  │ - update status   │  └───────────────────┘  │    ║
║  │                     │   │  └────────┬──────────┘                         │    ║
║  └────────┬────────────┘   │           │                                    │    ║
║           │                │  ┌────────▼──────────────────────────────────┐ │    ║
║  ┌────────▼────────────┐   │  │            MATCHING ENGINE                │ │    ║
║  │ TRANSACTION SERVICE │   │  │                                           │ │    ║
║  │                     │   │  │  ┌──────────────┐  ┌───────────────────┐ │ │    ║
║  │  ┌───────────────┐  │   │  │  │  LedgerPairer│  │ ToleranceEvaluator│ │ │    ║
║  │  │TransactionSvc │  │   │  │  │              │  │                   │ │ │    ║
║  │  │               │  │   │  │  │ - sort by id │  │ - compare amount  │ │ │    ║
║  │  │ - create txn  │  │   │  │  │ - merge-join │  │ - compare date    │ │ │    ║
║  │  │ - get txn     │  │   │  │  │ - emit pairs │  │ - emit orphans    │ │ │    ║
║  │  │ - list txns   │  │   │  │  │ - emit orphan│  │ - classify result │ │ │    ║
║  │  └───────┬───────┘  │   │  │  └──────────────┘  └───────────────────┘ │ │    ║
║  │          │          │   │  └────────────────────────────────────────────┘ │    ║
║  └──────────┼──────────┘   └─────────────────────────────────────────────────┘    ║
║             │                          │                                           ║
║             └──────────────┬───────────┘                                           ║
║                            │                                                       ║
║  ┌─────────────────────────▼─────────────────────────────────────────────────┐    ║
║  │                        REPOSITORY LAYER                                    │    ║
║  │                                                                             │    ║
║  │  ┌──────────────┐ ┌──────────────────┐ ┌──────────────────┐              │    ║
║  │  │TransactionRepo│ │IdempotencyRepo   │ │ReconciliationRepo│              │    ║
║  │  │              │ │                  │ │                  │              │    ║
║  │  │ create()     │ │ lookup(key)      │ │ create_run()     │              │    ║
║  │  │ get_by_id()  │ │ register(key,txn)│ │ update_status()  │              │    ║
║  │  │ list_by_     │ │ get_cached_resp()│ │ save_results()   │              │    ║
║  │  │  ledger()    │ │                  │ │ list_runs()      │              │    ║
║  │  │              │ │                  │ │ get_results()    │              │    ║
║  │  └──────┬───────┘ └────────┬─────────┘ └────────┬─────────┘              │    ║
║  │         │                  │                    │                          │    ║
║  │  ┌──────▼──────────────────▼────────────────────▼──────────────────────┐ │    ║
║  │  │                    AuditRepo                                         │ │    ║
║  │  │                                                                      │ │    ║
║  │  │  append(event_type, related_id, detail)                              │ │    ║
║  │  │  list_by_entity(related_entity_id)                                   │ │    ║
║  │  └──────────────────────────────────────────────────────────────────────┘ │    ║
║  └───────────────────────────┬────────────────────────────────────────────────┘    ║
║                              │                                                      ║
║              ┌───────────────▼──────────────────┐                                  ║
║              │           STORAGE                 │                                  ║
║              │                                   │                                  ║
║              │  ┌────────────────────────────┐   │                                  ║
║              │  │  SQLite (v1)               │   │                                  ║
║              │  │  reconcore.db              │   │                                  ║
║              │  │  - transactions            │   │                                  ║
║              │  │  - idempotency_records     │   │                                  ║
║              │  │  - reconciliation_runs     │   │                                  ║
║              │  │  - reconciliation_results  │   │                                  ║
║              │  │  - audit_events            │   │                                  ║
║              │  └────────────────────────────┘   │                                  ║
║              └───────────────────────────────────┘                                  ║
╚══════════════════════════════════════════════════════════════════════════════════════╝
```

---

## Component Interface Contracts

### Idempotency Service → Transaction Service

```
check_and_register(key, transaction_payload) → (is_new: bool, cached_response: dict | None)
```

- If `is_new=True`: Transaction Service proceeds to create and persist.
- If `is_new=False`: Gateway returns `cached_response` immediately; Transaction Service is never called.

### Transaction Service → Repository

```
TransactionRepo.create(transaction: Transaction) → Transaction
TransactionRepo.get_by_id(transaction_id: str) → Transaction | None
TransactionRepo.list_by_ledger(ledger: str, scope: Scope) → list[Transaction]
```

### Reconciliation Service → Matching Engine

```
MatchingEngine.run(ledger_a: list[Transaction], ledger_b: list[Transaction]) → list[ReconciliationResult]
```

- Engine is stateless. It receives lists, returns results. Never touches storage.

### Repository → Audit Logger (always via service, never directly from repo)

```
AuditRepo.append(event_type: str, related_entity_id: str, detail: dict) → None
```

---

## Dependency Rules (what can call what)

```
Gateway       →  Services only (never repos, never engine)
Services      →  Repos + Engine + AuditRepo
Engine        →  Nothing (pure computation, no I/O)
Repos         →  Storage only
AuditRepo     →  Storage only (append-only connection)
```

**Violations of these rules are architectural defects**, not style preferences.

---

## File Layout (maps components to code)

```
reconcore/
├── api/
│   ├── routers/
│   │   ├── transactions.py        # TransactionRouter
│   │   ├── reconciliation.py      # ReconRouter
│   │   └── audit.py               # AuditRouter
│   ├── middleware/
│   │   ├── request_id.py
│   │   └── error_handler.py
│   └── schemas/                   # Pydantic request/response models
│
├── services/
│   ├── idempotency.py             # IdempotencyService / KeyChecker
│   ├── transaction.py             # TransactionService
│   ├── reconciliation.py          # RunOrchestrator + ResultQuerySvc
│   └── audit.py                   # AuditService (thin wrapper on AuditRepo)
│
├── engine/
│   ├── pairer.py                  # LedgerPairer (merge-join logic)
│   └── tolerance.py               # ToleranceEvaluator
│
├── repositories/
│   ├── base.py                    # Abstract interface definitions
│   ├── transaction_repo.py
│   ├── idempotency_repo.py
│   ├── reconciliation_repo.py
│   └── audit_repo.py
│
├── models/
│   ├── transaction.py             # Domain model dataclasses
│   ├── idempotency.py
│   ├── reconciliation.py
│   └── audit.py
│
├── db/
│   ├── connection.py              # SQLite connection management
│   ├── migrations/                # Schema versioning
│   └── seed/                      # Test fixture data
│
└── config.py                      # Env-var based configuration
```
