# Sequence Diagrams

> **Purpose**: Every important flow, drawn in full. These are the diagrams engineers check when implementing or debugging a specific workflow. If the code doesn't match one of these, either the code is wrong or this document needs a revision with the rationale written down.

---

## Flow 1 — New Transaction Submission (Happy Path)

**Precondition**: Idempotency key has never been seen.

```
Client          Gateway         IdempotencySvc    TransactionSvc    AuditRepo      DB
  │                │                  │                 │               │            │
  │ POST /txns     │                  │                 │               │            │
  │ Idem-Key: K   │                  │                 │               │            │
  ├───────────────►│                  │                 │               │            │
  │                │ validate input   │                 │               │            │
  │                │ extract key K    │                 │               │            │
  │                ├─────────────────►│                 │               │            │
  │                │                  │ lookup(K)       │               │            │
  │                │                  ├────────────────────────────────────────────►│
  │                │                  │                 │               │   SELECT   │
  │                │                  │◄────────────────────────────────────────────┤
  │                │                  │            NOT FOUND            │            │
  │                │                  │                 │               │            │
  │                │                  │ register(K)     │               │            │
  │                │                  ├────────────────────────────────────────────►│
  │                │                  │                 │               │   INSERT   │
  │                │                  │                 │               │ idem_record│
  │                │                  │◄────────────────────────────────────────────┤
  │                │                  │           OK (key reserved)     │            │
  │                │                  │                 │               │            │
  │                │                  │ create_txn(payload)             │            │
  │                │                  ├────────────────►│               │            │
  │                │                  │                 │ INSERT txn    │            │
  │                │                  │                 ├──────────────────────────►│
  │                │                  │                 │◄──────────────────────────┤
  │                │                  │                 │    persisted              │
  │                │                  │◄────────────────┤               │            │
  │                │                  │    Transaction{id, ...}         │            │
  │                │                  │                 │               │            │
  │                │                  │ append(TRANSACTION_ACCEPTED)    │            │
  │                │                  ├────────────────────────────────►│            │
  │                │                  │                 │               │ INSERT     │
  │                │                  │                 │               │ audit_event│
  │                │                  │◄────────────────────────────────┤            │
  │                │                  │                 │               │            │
  │                │ response{txn}    │                 │               │            │
  │◄───────────────┤                  │                 │               │            │
  │  201 Created   │                  │                 │               │            │
```

---

## Flow 2 — Duplicate Transaction Submission

**Precondition**: Idempotency key K has already been processed. `IdempotencyRecord` for K exists with `cached_response` set.

```
Client          Gateway         IdempotencySvc    TransactionSvc    DB
  │                │                  │                 │             │
  │ POST /txns     │                  │                 │             │
  │ Idem-Key: K   │                  │                 │             │
  ├───────────────►│                  │                 │             │
  │                │ validate input   │                 │             │
  │                │ extract key K    │                 │             │
  │                ├─────────────────►│                 │             │
  │                │                  │ lookup(K)       │             │
  │                │                  ├────────────────────────────►│
  │                │                  │                 │   SELECT   │
  │                │                  │◄────────────────────────────┤
  │                │                  │          FOUND (+ cached_response)          │
  │                │                  │                 │             │
  │                │                  │  ╔═══════════════════════╗   │
  │                │                  │  ║ TransactionSvc is     ║   │
  │                │                  │  ║ NEVER called.         ║   │
  │                │                  │  ║ No DB write occurs.   ║   │
  │                │                  │  ╚═══════════════════════╝   │
  │                │                  │                 │             │
  │                │ cached_response   │                 │             │
  │◄───────────────┤◄─────────────────┤                 │             │
  │  200 OK        │                  │                 │             │
  │  (identical body to original 201) │                 │             │
```

**Note**: The audit log is NOT written on a duplicate — the original `TRANSACTION_ACCEPTED` event already records the single processing. Writing a `DUPLICATE_DETECTED` event is done only in the idempotency service, not in the audit of the transaction itself.

---

## Flow 3 — Concurrent Duplicate (Race Condition)

**Precondition**: Two requests with the same key arrive simultaneously. Request R1 arrives a millisecond before R2.

```
Client-R1      Client-R2      Gateway      IdempotencySvc       DB
    │               │              │               │              │
    │               │   POST K     │               │              │
    ├───────────────────────────►  │               │              │
    │               │   POST K     │               │              │
    │               ├───────────►  │               │              │
    │               │              │               │              │
    │               │              │ R1: lookup(K) │              │
    │               │              ├──────────────►│   R1 SELECT  │
    │               │              │               ├─────────────►│
    │               │              │ R2: lookup(K) │              │ ← arrives before
    │               │              ├──────────────►│   R2 SELECT  │   R1's INSERT
    │               │              │               ├─────────────►│
    │               │              │               │◄─────────────┤ NOT FOUND (both)
    │               │              │               │◄─────────────┤ NOT FOUND (both)
    │               │              │               │              │
    │               │              │   R1: INSERT idempotency_record(K)
    │               │              │               ├─────────────►│
    │               │              │               │              │ ✓ SUCCESS
    │               │              │   R2: INSERT idempotency_record(K)
    │               │              │               ├─────────────►│
    │               │              │               │              │ ✗ UNIQUE VIOLATION
    │               │              │               │              │   (DB rejects)
    │               │              │               │              │
    │               │              │  R1 proceeds to TransactionSvc normally
    │               │              │  R2: treat violation as "duplicate"
    │               │              │      → return 200 with v1 acknowledgment
    │               │              │        (§12.3: v1 limitation — cached_response
    │               │              │         may not be populated yet for R2)
```

**v1 Known Limitation**: In this race, R2 may receive a `202 Accepted` with a `processing` status rather than the completed result. The `pending→completed` state machine (ADR-004) resolves this in a future revision.

---

## Flow 4 — Reconciliation Run (Full)

**Precondition**: Transactions from both ledgers already exist in the DB. Operator initiates a run.

```
Operator      Gateway    ReconSvc      MatchingEngine    ReconRepo    AuditRepo    DB
   │             │           │               │               │             │         │
   │ POST        │           │               │               │             │         │
   │ /recon-runs │           │               │               │             │         │
   ├────────────►│           │               │               │             │         │
   │             │ validate  │               │               │             │         │
   │             ├──────────►│               │               │             │         │
   │             │           │ create_run()  │               │             │         │
   │             │           ├──────────────────────────────►│             │         │
   │             │           │               │               │ INSERT run  │         │
   │             │           │               │               │ (RUNNING)   │         │
   │             │           │               │               ├────────────────────►  │
   │             │           │               │               │             │         │
   │             │           │ load ledger_a │               │             │         │
   │             │           ├──────────────────────────────────────────────────────►│
   │             │           │◄──────────────────────────────────────────────────────┤
   │             │           │  [Transaction, ...]           │             │         │
   │             │           │               │               │             │         │
   │             │           │ load ledger_b │               │             │         │
   │             │           ├──────────────────────────────────────────────────────►│
   │             │           │◄──────────────────────────────────────────────────────┤
   │             │           │  [Transaction, ...]           │             │         │
   │             │           │               │               │             │         │
   │             │           │ engine.run(a, b)              │             │         │
   │             │           ├──────────────►│               │             │         │
   │             │           │               │               │             │         │
   │             │           │               │ sort A by txn_id            │         │
   │             │           │               │ sort B by txn_id            │         │
   │             │           │               │ merge-join ──────────────────         │
   │             │           │               │    for each pair/orphan:    │         │
   │             │           │               │    ToleranceEvaluator       │         │
   │             │           │               │    .classify(pair)          │         │
   │             │           │               │ ───────────────────────────►│         │
   │             │           │               │    → MATCHED / MISMATCHED / ORPHAN    │
   │             │           │               │                             │         │
   │             │           │◄──────────────┤               │             │         │
   │             │           │  [ReconciliationResult, ...]  │             │         │
   │             │           │               │               │             │         │
   │             │           │ save_results(results)         │             │         │
   │             │           ├──────────────────────────────►│             │         │
   │             │           │               │               │ INSERT N rows         │
   │             │           │               │               ├────────────────────►  │
   │             │           │               │               │             │         │
   │             │           │ update_run(COMPLETED)         │             │         │
   │             │           ├──────────────────────────────►│             │         │
   │             │           │               │               │ UPDATE run  │         │
   │             │           │               │               ├────────────────────►  │
   │             │           │               │               │             │         │
   │             │           │ append(RUN_COMPLETED)         │             │         │
   │             │           ├─────────────────────────────────────────────►│        │
   │             │           │               │               │             │ INSERT  │
   │             │           │               │               │             │─────────►│
   │             │           │               │               │             │         │
   │             │ run summary               │               │             │         │
   │◄────────────┤           │               │               │             │         │
   │  201 Created│           │               │               │             │         │
   │  {run_id, counts}       │               │               │             │         │
```

---

## Flow 5 — Reconciliation Run Failure & Recovery

**Precondition**: Run starts but fails mid-execution (e.g., DB write error during result persistence).

```
Operator      ReconSvc       DB            AuditRepo
   │              │            │               │
   │  POST run    │            │               │
   ├─────────────►│            │               │
   │              │ run created│               │
   │              ├───────────►│               │
   │              │            │ status=RUNNING│
   │              │            │               │
   │              │ ... processing ...         │
   │              │            │               │
   │              │ save_results() ← DB ERROR  │
   │              │◄───────────┤               │
   │              │  exception  │               │
   │              │            │               │
   │              │ update_run(FAILED)          │
   │              ├───────────►│               │
   │              │            │               │
   │              │ append(RUN_FAILED)         │
   │              ├───────────────────────────►│
   │              │            │               │
   │  500 with    │            │               │
   │◄─────────────┤            │               │
   │  run_id +    │            │               │
   │  status=FAILED            │               │
   │              │            │               │
   │  [later]     │            │               │
   │  POST /recon-runs (new run, same scope)   │
   ├─────────────►│            │               │
   │              │ ← entirely new run_id      │
   │              │   previous run untouched   │
```

**Key principle**: The failed run is immutable. A new run is created over the same scope. Partial results from the failed run are never consulted, never merged.

---

## Flow 6 — Querying Results (Operator Investigating a Mismatch)

```
Operator      Gateway      ReconSvc        DB
   │              │             │            │
   │ GET /recon/{run_id}/results?classification=MISMATCHED&page=1
   ├─────────────►│             │            │
   │              │ validate    │            │
   │              ├────────────►│            │
   │              │             │ query results
   │              │             ├───────────►│
   │              │             │            │ SELECT WHERE run_id=X
   │              │             │            │   AND classification='MISMATCHED'
   │              │             │            │   LIMIT 20 OFFSET 0
   │              │             │◄───────────┤
   │              │             │  [result rows]
   │              │             │            │
   │◄─────────────┤◄────────────┤            │
   │  200 OK      │             │            │
   │  {           │             │            │
   │    results: [...],         │            │
   │    page: 1,  │             │            │
   │    total: N, │             │            │
   │    has_next: true          │            │
   │  }           │             │            │
```

**Note**: Results are always paginated. The API never returns an unbounded list.

---

## Flow 7 — Database Unavailable (Failure Handling)

```
Client        Gateway      Service       DB
   │              │            │           │
   │ POST /txns   │            │           │
   ├─────────────►│            │           │ ← DB is down
   │              │ validate   │           │
   │              ├───────────►│           │
   │              │            │ lookup(K) │
   │              │            ├──────────►│
   │              │            │           │ CONNECTION ERROR
   │              │            │◄──────────┤
   │              │            │           │
   │              │            │ (exception propagates up)
   │              │◄───────────┤           │
   │              │  503 Service Unavailable
   │◄─────────────┤            │           │
   │  {           │            │           │
   │   error: "DB_UNAVAILABLE",│           │
   │   message: "...",         │           │
   │   retry_after: 5          │           │
   │  }           │            │           │
```

**ReconCore does not implement retry logic internally.** It surfaces the failure cleanly to the caller, who is responsible for retry (with the same idempotency key, per the design). Retrying is always safe because the idempotency guarantee handles the key having been partially processed.
