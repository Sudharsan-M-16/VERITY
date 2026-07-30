# ReconCore — Transaction Reconciliation & Idempotency Engine
## Engineering Specification (v1.0)

**Status**: Pre-implementation — Approved for Sprint 0
**Document type**: Architecture & Engineering Specification (single source of truth)
**Applies to**: All engineers, architects, QA, and future contributors joining this project

---

## 0. How to read this document

This document exists so that no engineer joining this project has to ask "why does it work this way" in a standup. If you find yourself about to make an architectural decision that contradicts something written here, that's not a sign to quietly diverge — it's a sign this document needs a revision, with the trade-off written down for the next person. Treat silence in code review as agreement with this document, not as permission to skip it.

Sections are ordered so that reading top-to-bottom builds context progressively: *why this exists* → *what it is* → *how it behaves* → *how it fails and recovers* → *how it's tested, deployed, and grown*. A new engineer should be able to stop reading at any section boundary and already understand everything decided so far.

---

## 1. Product Vision

ReconCore is a system that answers one question with certainty, under adversarial network conditions: **"Did this financial event happen exactly once, and do our two records of the world agree with each other?"**

That single question sounds simple. It is not. Every payments company, bank, and fintech platform eventually discovers that the hard part of financial software is not moving money — it's proving, after the fact, that money moved *correctly, exactly once, and consistently across every system that recorded it.* ReconCore is built to be the component of a larger financial platform whose entire job is answering that question reliably, even when networks retry, clients time out, and two independent systems drift out of sync.

The long-term vision is a standalone service that any transaction-processing system can sit in front of or alongside — accepting write requests with strict duplicate-protection guarantees, and separately, on a schedule or on demand, comparing any two sources of transactional truth and surfacing exactly where and how they disagree. The first implementation deliberately narrows this scope (see §6, Non-Goals) without narrowing the *architecture* — every early decision is made so that the system can grow into the fuller vision without a rewrite.

---

## 2. Problem Statement & Business Motivation

### 2.1 Why this problem is real, not academic

In any distributed system where a client sends a request over a network, three outcomes are indistinguishable to the client when a response doesn't arrive in time:

1. The request never reached the server.
2. The request reached the server, was processed, but the response was lost on the way back.
3. The request is still being processed and simply hasn't finished.

A naive client's only reasonable action under uncertainty is to retry. This is correct client behavior — and it is precisely what creates the duplicate-processing problem. A payment platform that does not solve this problem will, at scale, occasionally charge a customer twice for one purchase, or credit a merchant twice for one transaction. This is not a hypothetical edge case; it is a statistical certainty in any system that processes enough volume over an unreliable network, which is to say, every real network.

Separately, even a system that never double-processes a single request can still drift: two independently-maintained records of the same set of financial events (a payment processor's ledger and a bank's settlement file, for example) will diverge over time due to timing differences, partial failures, manual corrections, and integration bugs. Detecting *that* divergence — and precisely characterizing it — is a distinct problem from preventing duplicates, and both problems are commonly (and confusingly) discussed under the single word "reconciliation." This specification treats them as two related but separable concerns, and the architecture reflects that separation (see §9, Bounded Contexts).

### 2.2 Why this system is worth building deliberately, not organically

Both problems above are usually first discovered in production, after an incident, and are then patched reactively — a unique index added here, a nightly comparison script bolted on there. Systems built this way accumulate inconsistent guarantees: one endpoint is idempotent, another isn't; one reconciliation job is thorough, another silently ignores an entire failure category. ReconCore exists so that idempotency and reconciliation are first-class, designed-in guarantees from the beginning, applied uniformly, rather than a patchwork retrofitted after the first incident.

---

## 3. Engineering Philosophy & Guiding Principles

These principles are the lens every subsequent design decision in this document was passed through. When a future decision seems to conflict with an earlier one, re-derive it from these principles rather than from precedent alone.

| Principle | What it means in practice |
|---|---|
| **Correctness before speed** | A slow, correct reconciliation run is acceptable. A fast, incorrect one is not. Every performance optimization in this system is evaluated only after correctness is established, never before. |
| **Explicit over implicit** | A transaction's identity, state, and history should always be derivable from stored data alone — never inferred from timing, ordering, or absence of a record. |
| **Assume the network lies** | Every external interaction (a client request, an upstream data source) is designed assuming it may arrive twice, arrive out of order, or never arrive at all. |
| **Auditable by default** | Nothing in this system silently overwrites history. If a value changes, the old value is not lost — it's superseded and recorded as superseded. |
| **Small, correct core; extensible shell** | The matching and idempotency logic at the center of this system is kept deliberately small and heavily scrutinized. Everything around it (transport, storage backend, deployment target) is treated as replaceable infrastructure. |
| **Design for the v3 you won't build yet, implement only the v1 you need now** | Every component's interface is designed as if Kafka, multi-region deployment, and horizontal sharding already existed — but none of that is built until the scope genuinely requires it (see §29, Architectural Evolution). |

---

## 4. Scope

### 4.1 In scope (v1)

- Accepting transaction submissions with duplicate-request protection (idempotency).
- Comparing two independent datasets representing the same underlying transactions, and classifying each transaction as matched, mismatched (with a specific mismatch reason), or missing from one side.
- Persisting an immutable record of every reconciliation run's results.
- Exposing results via a queryable API.

### 4.2 Explicitly out of scope (v1) — see §6 for full non-goals

- Actually moving money or integrating with a real payment processor.
- Multi-currency handling beyond simple decimal amounts (no FX conversion logic).
- Real-time streaming ingestion (v1 operates on discrete batch submissions and discrete reconciliation runs, not a continuous event stream).
- Multi-tenant isolation (v1 assumes a single logical owner of all data).

---

## 5. Assumptions & Constraints

**Assumptions this design relies on** (if any of these stop being true, revisit the affected sections before proceeding):

- Transaction identity is externally supplied and unique per logical event — this system does not generate transaction identity, it only enforces uniqueness against identity it's given.
- The two data sources being reconciled represent the *same* logical domain of transactions (this system detects disagreement between two views of one reality; it does not detect that the two sources are describing fundamentally different things).
- Clock skew between any two components in v1's deployment is small enough to be ignored (single-region, single-process-family deployment). This assumption is explicitly revisited in §29 before any multi-region evolution.

**Constraints**:

- v1 is built and operated by a single engineer under significant time constraints, which directly shapes the deployment philosophy (§24) and testing philosophy (§21) — both are designed to give maximum correctness confidence per hour invested, not maximum coverage in the abstract.
- No real financial data, real customer data, or production payment credentials are used at any stage — all data is synthetic, by design (see §6.2).

---

## 6. Non-Goals

Stating what this system deliberately does *not* try to be is as important as stating what it is — most scope creep in systems like this comes from an unstated assumption that "since it's a financial system, it should eventually do X."

- **This is not a payment processor.** It never initiates a transfer of funds. It only reasons about records of transactions that occurred elsewhere.
- **This is not a fraud detection system.** Reconciliation mismatches are not a fraud signal in this system's model — they are a data-integrity signal, and conflating the two would corrupt the meaning of a "mismatch."
- **This is not a general-purpose ETL or data-pipeline tool.** It is intentionally narrow: two sources, one identity scheme, one comparison philosophy. Generalizing it into a configurable N-source data-diffing platform is a legitimate *future* direction (§29) but is explicitly rejected as a v1 goal, because generality before correctness inverts principle #1 in §3.
- **This is not a real-time system in v1.** It reasons about discrete submissions and discrete reconciliation runs. Streaming is a deliberate future extension, not an accidental omission.

---

## 7. Personas & User Journeys

Even though v1 has no real end users in the traditional sense, designing against concrete personas prevents the API and data model from silently drifting toward "whatever was easiest to build."

### 7.1 Personas

| Persona | Role | What they need from ReconCore |
|---|---|---|
| **Integrating Service** | An upstream system submitting transactions | A guarantee that retrying a failed request never causes double-processing, with minimal integration burden (one header, one field) |
| **Reconciliation Operator** | A human (ops/finance analyst role, even if simulated in v1) | A trustworthy, explainable report of exactly which transactions disagree between two sources and why — never a black-box "these don't match" |
| **Auditor** | A reviewer who needs historical certainty, not current state | An immutable trail proving what the system believed at any point in time, not just what it believes now |
| **Future Engineer** | Anyone extending this system later | An architecture and domain model that doesn't have to be reverse-engineered from code — this document, plus consistent code structure |

### 7.2 Representative user journeys

**Journey A — Duplicate-safe submission**
1. Integrating Service sends a transaction with a client-supplied idempotency key.
2. Network fails after the server processes it but before the response arrives.
3. Integrating Service, per standard retry behavior, resends the identical request with the same key.
4. ReconCore recognizes the key, does *not* reprocess, and returns the original result.
5. Integrating Service proceeds as if it received the first response — from its perspective, retrying was completely safe.

**Journey B — Reconciliation run and mismatch investigation**
1. Reconciliation Operator triggers (or a schedule triggers) a reconciliation run between Source A and Source B for a given period.
2. ReconCore compares every transaction and classifies each as matched, mismatched (amount/date/missing), and persists the full report.
3. Operator queries the report, drills into a specific mismatched transaction, and sees exactly which field disagreed and by how much.
4. Operator resolves the discrepancy externally (out of scope for this system) — ReconCore's job ends at *surfacing* the disagreement precisely, not resolving it.

---

## 8. Terminology

Precise language matters disproportionately in a system whose entire purpose is precision. These terms are used with these exact meanings throughout this document and the codebase — do not use them interchangeably.

| Term | Definition |
|---|---|
| **Transaction** | A single logical financial event, uniquely identified, submitted to or observed by the system. |
| **Idempotency Key** | A client-supplied identifier representing "this exact intended operation." Two requests with the same key are, by definition, the same intended operation, regardless of when they arrive. |
| **Duplicate Request** | A request whose idempotency key has already been seen. Not necessarily a mistake — expected and safe by design. |
| **Ledger** | An append-only record of transactions as recorded by one specific source of truth. |
| **Reconciliation Run** | A single, bounded execution that compares two ledgers over a defined scope and produces an immutable report. |
| **Match** | A transaction present in both ledgers within defined tolerance. |
| **Mismatch** | A transaction present in both ledgers but disagreeing on a compared field beyond tolerance. |
| **Orphan** | A transaction present in exactly one ledger and absent from the other. |
| **Tolerance Window** | An explicitly configured allowable difference (e.g., ±0.01 currency units, ±N hours) below which two values are still considered a match, not a mismatch. |

---

## 9. Domain Model & Bounded Contexts

### 9.1 Why bounded contexts, at this scale

It would be easy to dismiss formal bounded-context separation as over-engineering for a system this size. The justification for keeping it anyway is specifically principle #5 in §3: the *core* (idempotency + matching) must stay small and provably correct, and the way to guarantee that is to draw a hard line around it so that unrelated concerns (reporting formatting, audit storage, API transport) cannot leak into it and quietly increase its complexity over time.

```mermaid
graph TB
    subgraph "Ingestion Context"
        A[Transaction Intake]
        B[Idempotency Enforcement]
    end
    subgraph "Ledger Context"
        C[Ledger A Store]
        D[Ledger B Store]
    end
    subgraph "Reconciliation Context"
        E[Matching Engine]
        F[Tolerance Evaluation]
    end
    subgraph "Audit Context"
        G[Immutable Event Log]
    end
    subgraph "Reporting Context"
        H[Reconciliation Report API]
    end

    A --> B
    B --> C
    B --> G
    C --> E
    D --> E
    E --> F
    F --> G
    F --> H
```

### 9.2 Context responsibilities

| Context | Owns | Does NOT own |
|---|---|---|
| Ingestion | Accepting a transaction, enforcing exactly-once processing per idempotency key | Deciding whether a transaction reconciles against another ledger |
| Ledger | The durable, source-of-truth record of transactions as submitted | Comparison logic between two ledgers |
| Reconciliation | Comparing two ledgers, classifying outcomes, applying tolerance rules | Storage of the raw transaction data itself |
| Audit | Immutable history of everything the system has decided, and when | Interpreting or summarizing that history for humans |
| Reporting | Presenting reconciliation results in a queryable, human-consumable form | Generating new reconciliation decisions |

This separation is why, in §29, adding a new reconciliation strategy (e.g., three-way reconciliation) touches only the Reconciliation context, and why swapping the idempotency storage backend (SQLite → Redis) touches only the Ingestion context — neither change should ever require touching Audit or Reporting.

---

## 10. High-Level Architecture

```mermaid
graph LR
    Client[Integrating Service / Operator] -->|Submit / Query| API[API Layer]
    API --> Idem[Idempotency Enforcement]
    Idem -->|new| Ledger[(Ledger Store)]
    Idem -->|duplicate| Cache[Cached Response Return]
    Ledger --> Recon[Reconciliation Engine]
    Recon --> Tolerance[Tolerance Evaluation]
    Tolerance --> Report[(Reconciliation Report Store)]
    Idem --> Audit[(Immutable Audit Log)]
    Tolerance --> Audit
    Report --> API
```

**Design rationale for this shape**: every write path passes through the Idempotency Enforcement component before touching the Ledger Store — there is no code path that writes to the ledger without first checking for duplication. This is a deliberate architectural invariant, not just a convention, and it is the single most important structural property of this system (see §12).

### 10.1 v1 Physical Deployment

For v1, this logical architecture is deployed as a single process: a FastAPI application, a SQLite file for the Ledger Store and Idempotency Store, and a SQLite-backed Report Store. This is a conscious simplification, not a shortcut taken out of laziness — see §29.1 for the explicit reasoning on why SQLite is the *correct* v1 choice, and the precise trigger conditions for migrating to PostgreSQL + Redis.

---

## 11. Component Responsibilities

| Component | Responsibility | Explicitly not responsible for |
|---|---|---|
| API Layer | Request/response translation, input validation, HTTP semantics | Business logic of any kind |
| Idempotency Enforcement | Given a key, deterministically answer "new" or "duplicate," and store/retrieve the associated result | Deciding what a duplicate *means* to the caller — that's the caller's concern |
| Ledger Store | Durable persistence of accepted transactions | Comparing transactions against another ledger |
| Reconciliation Engine | Pairing transactions across two ledgers by identity | Deciding whether a paired transaction is a match — that's Tolerance Evaluation's job |
| Tolerance Evaluation | Given a paired transaction, classify it as match/mismatch and, if mismatch, precisely why | Persisting the classification — that's Report Store's job |
| Audit Log | Append-only record of every state transition this system makes | Being queried for routine operational reporting — that's what the Report Store is for; Audit is for historical/compliance-grade certainty, not day-to-day use |

---

## 12. The Idempotency Guarantee — Design Philosophy

### 12.1 What guarantee is actually being made

Precisely stated: **for any two requests bearing the same idempotency key, the system guarantees that the underlying transaction is processed at most once, and both requests receive a response representing that single processing outcome.**

This is deliberately narrower than "the system prevents all duplicate transactions." ReconCore cannot know that two *different* idempotency keys represent the same real-world intent (e.g., a client bug that generates a new key for what should have been a retry) — that failure mode belongs to the client's design, not this system's. ReconCore's guarantee is specifically and only about *key-level* duplication, and this document is explicit about that boundary so no future engineer over-promises this system's guarantees to an integrating team.

### 12.2 Why a unique constraint, not application-level locking

Three approaches were considered for enforcing "process this key at most once":

| Approach | How it works | Why rejected / accepted |
|---|---|---|
| Application-level check-then-act (`SELECT` for existence, then `INSERT` if absent) | Read, decide, write, as separate steps | **Rejected.** This has a race window: two concurrent requests with the same key can both pass the `SELECT` before either completes the `INSERT`, defeating the entire guarantee. This is the single most common idempotency bug in real systems, and it is explicitly designed out of ReconCore rather than risked. |
| Database-enforced uniqueness constraint, insert-and-catch-violation | Attempt the `INSERT` directly; treat a constraint violation as "this is a duplicate" | **Accepted for v1.** The database itself serializes concurrent inserts on the same key — there is no race window, because uniqueness is enforced atomically at the storage layer, not reasoned about in application code. |
| Distributed lock (e.g., Redis `SET NX`) around a check-then-act sequence | Acquire a lock keyed by the idempotency key before the check-then-act sequence | **Accepted as the v2 evolution** (see §29.2), once the system needs to scale beyond a single SQLite file — Redis's `SET NX EX` gives the same atomicity guarantee as a database unique constraint, with the added benefit of built-in expiry for key retention policy (§12.4), at the cost of introducing an additional infrastructure dependency, which is not justified for v1's scale. |

The through-line: **the guarantee comes from the storage layer's atomicity, never from application-level sequencing.** This is a principle, not just an implementation detail — any future change to this component must preserve this property.

### 12.3 Handling the "in-flight" duplicate

A subtler case: what happens when a duplicate request arrives *while the first request is still being processed* — not after it completed? Version 1's answer: the second request's `INSERT` attempt will also violate the uniqueness constraint (the first request's row exists the moment its insert commits, not after full processing completes), so the second request correctly observes "duplicate" — but v1 does not yet return the *result* of the first request in this specific race, only an acknowledgment that it's a duplicate now being processed. A future revision (tracked in §29.3) introduces a proper request-state machine (`pending` → `completed`) so that an in-flight duplicate can be told "still processing, poll again" rather than receiving an ambiguous response. This is a known, deliberately scoped limitation of v1, not an oversight — it is written down here precisely so it isn't rediscovered as a surprise later.

### 12.4 Key retention — a decision explicitly deferred, not ignored

How long should an idempotency key be remembered? Forever is the safest answer and the simplest to implement, but it is not free — unbounded retention means unbounded storage growth. v1 makes no automatic expiry decision and documents this as an open question (§30) rather than picking an arbitrary TTL without justification; real systems (Stripe, notably) use a 24-hour retention window based on the observation that retries beyond that window are vanishingly rare and the operational cost of unbounded retention outweighs the residual risk. This is the leading candidate for v2, contingent on validating that assumption against ReconCore's own usage pattern rather than copying the number uncritically.

---

## 13. The Reconciliation Guarantee — Design Philosophy

### 13.1 What "matching" actually means here

A naive reconciliation system compares two lists for exact equality. This is almost never the right model for real financial data, because "the same transaction" recorded in two independent systems is *expected* to differ slightly — a settlement timestamp a few hours apart, a rounding difference of a cent, a description field with different formatting. A reconciliation engine that treats every such difference as a hard mismatch produces so much noise that operators learn to ignore its output entirely, which is a worse outcome than not having reconciliation at all.

ReconCore's matching philosophy is therefore **tolerance-based classification, not binary equality**: every compared field has an explicitly defined tolerance, and only differences exceeding that tolerance are classified as mismatches. This is a design philosophy with a real cost — every tolerance window is itself a decision that can hide a real discrepancy if set too loosely, or generate false-positive noise if set too tightly. §13.3 makes this trade-off explicit rather than letting a tolerance value be chosen silently.

### 13.2 The three-way outcome model

Every transaction identity present in either ledger resolves to exactly one of these classifications — there is no fourth, ambiguous outcome:

```mermaid
stateDiagram-v2
    [*] --> Identified: Transaction ID seen in at least one ledger
    Identified --> PresentBoth: ID found in both ledgers
    Identified --> Orphan: ID found in exactly one ledger
    PresentBoth --> Matched: All fields within tolerance
    PresentBoth --> Mismatched: At least one field outside tolerance
    Mismatched --> [*]: Reported with specific field-level reason
    Matched --> [*]: Reported as confirmed
    Orphan --> [*]: Reported with which side it's missing from
```

### 13.3 Tolerance is a stated assumption, not a hidden default

Every tolerance value used by the Matching Engine is treated as a first-class, documented configuration decision, not a magic number buried in code. v1's initial tolerances (amount: a small fixed epsilon to account for floating-point-adjacent rounding *from upstream sources*, not from ReconCore's own arithmetic — see §13.4; date: a small window to account for timezone/settlement-timing differences) are starting assumptions explicitly open for revision once real usage patterns are observed, and any change to a tolerance value should be treated as a decision worth a one-line audit note explaining why, not a silent tweak.

### 13.4 Why exact decimal arithmetic internally, tolerance only at the boundary

It is tempting to conflate "we allow small differences between sources" with "we can be loose about arithmetic internally." These are unrelated concerns and must not be merged. Internally, ReconCore performs all monetary arithmetic using exact decimal representation — never binary floating-point — specifically because floating-point representation error is a *systematic* source of false mismatches that has nothing to do with genuine data disagreement between two sources; it's an artifact of how the number `0.1` cannot be represented exactly in binary. Using exact decimal arithmetic internally, combined with an explicit, deliberately-chosen tolerance window for genuine cross-source disagreement, ensures that every mismatch this system reports reflects a real disagreement between two sources of truth, never a self-inflicted rounding artifact. Conflating these two would mean ReconCore's own arithmetic could quietly hide behind its tolerance window — which would make the tolerance window mask internal bugs, not just represent genuine acceptable variance.

---

## 14. Sequence Diagrams — Core Workflows

### 14.1 Duplicate-safe transaction submission

```mermaid
sequenceDiagram
    participant C as Integrating Service
    participant A as API Layer
    participant I as Idempotency Enforcement
    participant L as Ledger Store
    participant AU as Audit Log

    C->>A: POST /transactions (Idempotency-Key: K)
    A->>I: Attempt insert with key K
    alt Key K not seen before
        I->>L: Persist transaction
        L-->>I: Persisted
        I->>AU: Record "K processed" event
        I-->>A: New result
        A-->>C: 201 Created, result R
    else Key K already exists
        I-->>A: Existing cached result
        A-->>C: 200 OK, result R (identical to original)
    end
```

### 14.2 Reconciliation run

```mermaid
sequenceDiagram
    participant Op as Operator / Scheduler
    participant A as API Layer
    participant R as Reconciliation Engine
    participant LA as Ledger A
    participant LB as Ledger B
    participant T as Tolerance Evaluation
    participant Rep as Report Store
    participant AU as Audit Log

    Op->>A: POST /reconciliation-runs (scope: period X)
    A->>R: Initiate run
    R->>LA: Fetch transactions in scope
    R->>LB: Fetch transactions in scope
    R->>R: Pair transactions by identity
    loop For each identity
        R->>T: Evaluate pair (or orphan)
        T-->>R: Classification + reason
    end
    R->>Rep: Persist full report
    R->>AU: Record run completion event
    R-->>A: Run summary
    A-->>Op: 201 Created, run ID + summary
```

---

## 15. State Machines — Lifecycle Definitions

### 15.1 Transaction lifecycle

```mermaid
stateDiagram-v2
    [*] --> Received: Submission accepted by API
    Received --> IdempotencyChecked
    IdempotencyChecked --> Duplicate: Key already exists
    IdempotencyChecked --> Persisted: Key is new
    Duplicate --> [*]: Cached result returned
    Persisted --> AwaitingReconciliation
    AwaitingReconciliation --> Reconciled: Included in a reconciliation run
    Reconciled --> [*]
```

### 15.2 Reconciliation run lifecycle

```mermaid
stateDiagram-v2
    [*] --> Scheduled
    Scheduled --> Running
    Running --> Completed: All pairs evaluated successfully
    Running --> Failed: Unrecoverable error mid-run
    Failed --> Scheduled: Retried as a new run (failed runs are never resumed in place)
    Completed --> Reported
    Reported --> Archived: Retention policy applied (see §30)
```

**Why a failed run is retried as a *new* run, never resumed in place**: resuming a partially-completed reconciliation run in place would require the run itself to be idempotent at a sub-run granularity — tracking exactly which pairs were already evaluated and safely skipping them. v1 deliberately avoids this complexity by treating a reconciliation run as an atomic, all-or-nothing unit: a failed run produces no partial report, and the correct recovery is a fresh run over the same scope. This trades some wasted recomputation for a dramatically simpler correctness argument, consistent with principle #1 in §3.

---

## 16. Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | The system SHALL accept a transaction submission bearing a client-supplied idempotency key. |
| FR-2 | The system SHALL guarantee that two submissions bearing the same idempotency key result in exactly one persisted transaction. |
| FR-3 | The system SHALL return an identical result to both an original and a duplicate submission of the same idempotency key. |
| FR-4 | The system SHALL support initiating a reconciliation run over two ledgers for a specified scope. |
| FR-5 | The system SHALL classify every transaction identity present in either ledger as Matched, Mismatched, or Orphan. |
| FR-6 | For every Mismatched classification, the system SHALL report the specific field(s) that disagreed and by what magnitude. |
| FR-7 | The system SHALL persist every reconciliation run's full report immutably. |
| FR-8 | The system SHALL expose reconciliation results via a queryable API, filterable at minimum by run ID and classification. |
| FR-9 | The system SHALL record an audit event for every idempotency decision and every reconciliation run completion. |

---

## 17. Non-Functional Requirements & Quality Attributes

| Attribute | Requirement | Rationale |
|---|---|---|
| **Correctness** | Zero tolerance for a false "Matched" classification of genuinely differing transactions | This is the system's entire reason for existing; a false negative here is the worst possible failure mode |
| **Idempotency correctness under concurrency** | The at-most-once guarantee (§12) must hold under concurrent duplicate submissions, not just sequential ones | Real network retries are inherently concurrent with the original in-flight request |
| **Auditability** | Every classification decision must be traceable to the exact data that produced it | A reconciliation system that can't explain itself is not trustworthy for financial use |
| **Explainability** | Every mismatch report must be understandable by a non-engineer operator without reading source code | Directly supports the Reconciliation Operator persona (§7.1) |
| **Availability (v1)** | Best-effort; no formal SLA in v1 given single-process deployment | Honest about v1's actual operating envelope rather than overstating it (see §24) |
| **Data integrity over performance** | Where a trade-off exists, correctness wins (principle #1, §3) | Explicit statement to prevent future "just make it faster" changes from silently weakening a guarantee |

---

## 18. Data Model Overview

```mermaid
erDiagram
    TRANSACTION {
        string transaction_id PK
        string idempotency_key
        decimal amount
        date transaction_date
        string description
        string source_ledger
        timestamp received_at
    }
    IDEMPOTENCY_RECORD {
        string idempotency_key PK
        string transaction_id FK
        timestamp created_at
    }
    RECONCILIATION_RUN {
        string run_id PK
        string scope_description
        string status
        timestamp started_at
        timestamp completed_at
    }
    RECONCILIATION_RESULT {
        string result_id PK
        string run_id FK
        string transaction_id FK
        string classification
        string mismatch_reason
    }
    AUDIT_EVENT {
        string event_id PK
        string event_type
        string related_entity_id
        timestamp occurred_at
        string detail
    }

    TRANSACTION ||--o| IDEMPOTENCY_RECORD : "protected by"
    RECONCILIATION_RUN ||--o{ RECONCILIATION_RESULT : "produces"
    TRANSACTION ||--o{ RECONCILIATION_RESULT : "appears in"
    TRANSACTION ||--o{ AUDIT_EVENT : "generates"
    RECONCILIATION_RUN ||--o{ AUDIT_EVENT : "generates"
```

**Why `IDEMPOTENCY_RECORD` is a separate entity from `TRANSACTION`, not a column on it**: this separation exists so that the uniqueness constraint enforcing the idempotency guarantee (§12.2) is scoped to exactly the field it needs to protect, and so that a future evolution (e.g., allowing a transaction to be reachable by multiple historical idempotency keys, or expiring keys independently of the transactions they created — §12.4) doesn't require restructuring the core `TRANSACTION` entity. Keeping these concerns in separate tables is a direct reflection of the Ingestion/Ledger bounded-context separation established in §9.

---

## 19. API Design Philosophy

This section defines conventions, not a full endpoint-by-endpoint contract (that belongs in a separate, implementation-adjacent API reference that will be generated from the actual FastAPI schema and kept in sync with code — this document defines the *rules* that reference must follow).

- **Idempotency key transport**: supplied as a request header (`Idempotency-Key`), not a body field — this keeps the concern orthogonal to the payload shape and matches the convention established by Stripe and widely adopted since, which integrating teams are likely already familiar with.
- **Duplicate responses are indistinguishable in shape from original responses**, differing only in HTTP status (`201` for newly created, `200` for a returned duplicate) — this is deliberate so that a naive client that doesn't branch on status code still receives a correct, usable body either way.
- **Errors follow a single consistent shape** across every endpoint (a machine-readable error code, a human-readable message, and where applicable, the specific field that failed validation) — consistency here is what makes client-side error handling maintainable, and inconsistency is one of the most common sources of integration friction in real APIs.
- **Reconciliation results are paginated by default**, never returned as an unbounded list — a reconciliation run over real volume can produce a large result set, and an API that doesn't paginate from day one tends to never retrofit it cleanly later.

---

## 20. Security Philosophy

Even though v1 handles only synthetic data (§5), the system is designed as though it will eventually handle real financial data, per the product vision (§1) — retrofitting security posture later is one of the most expensive kinds of technical debt.

- **No secrets in code or configuration committed to version control** — connection strings, any future API keys, are supplied via environment variables from day one, even in v1's single-process deployment, so this habit is never something introduced "later."
- **Least-privilege data access** — the API layer never has broader database privileges than the specific operations each endpoint requires; this is straightforward to enforce even on SQLite via careful connection-scoping and becomes directly portable to Postgres role-based access in v2.
- **Immutable audit trail as a security property, not just an operational one** (§9.2, §15) — an append-only audit log is also the primary defense against a compromised or buggy component silently corrupting history without detection.
- **Input validation at the boundary, not trusted from upstream** — every field arriving through the API layer is validated against explicit type and range constraints before it reaches any business logic, regardless of how trusted the calling system is assumed to be.

---

## 21. Testing Philosophy

Given the correctness-first principle (§3), testing strategy is not uniform across the system — different components warrant different rigor.

| Component | Testing approach | Why this level of rigor |
|---|---|---|
| Idempotency Enforcement | Property-based / concurrency testing (deliberately firing concurrent duplicate requests at the same key and asserting exactly one persisted result) | This is the component where a subtle bug is most damaging and least likely to be caught by example-based tests alone (§12.2's rejected race-condition approach is exactly the kind of bug concurrency testing catches that sequential tests miss) |
| Tolerance Evaluation | Exhaustive example-based testing across boundary conditions (exactly at tolerance, just inside, just outside, for every compared field) | Off-by-one-style boundary errors here directly produce false matches or false mismatches — the system's core value proposition |
| Reconciliation Engine pairing logic | Example-based testing with deliberately constructed fixture ledgers containing every classification outcome (§13.2) | Ensures every branch of the three-way outcome model is exercised, not just the happy "everything matches" path |
| API Layer | Contract/integration testing against the running application | Confirms the documented conventions in §19 actually hold, not just that handlers return *a* response |
| Audit Log | Assertion that every state-changing operation in the above components produces a corresponding audit event | The audit trail's value is entirely dependent on completeness — an audit log with silent gaps is worse than no audit log, because it creates false confidence |

**On test data**: all test fixtures are synthetic and version-controlled alongside the tests that use them, deliberately including known-tricky cases (transactions differing by exactly the tolerance boundary, duplicate keys submitted concurrently) rather than only "normal" generated data — the goal of the test suite is to make the system's edge-case behavior a designed, verified property, not an emergent accident.

---

## 22. Observability Philosophy

Even in a v1 without a dedicated operations team, the system is built to be observable rather than opaque, because the alternative — debugging a financial-integrity system purely by reading code after an incident — directly contradicts the auditability principle in §3.

- **The Audit Log (§9.2) is the primary observability mechanism for business-level events** (what did the system decide, and when) — this is distinct from and complements technical logging.
- **Technical logs are structured, not free-text**, from the first implementation, so that a future migration to a proper log-aggregation platform requires no retrofitting of log statements themselves.
- **Every reconciliation run produces a summary metric set** (counts per classification, run duration) persisted alongside the report — this is the seed of what would become a proper metrics/dashboard layer in a later evolution, without requiring a new instrumentation pass to add it then.

---

## 23. Failure & Recovery Philosophy

- **Partial writes are never left ambiguous.** Any operation that writes to more than one store (e.g., persisting a transaction and recording its audit event) is ordered so that the audit event is written only after the primary write is confirmed — an audit entry for something that didn't actually happen is a worse failure mode than a rare missing audit entry for something that did (which is itself treated as a bug to fix, not an accepted risk, but the ordering is chosen deliberately for this asymmetry).
- **The system fails loudly, not silently.** An unclassifiable transaction (one that doesn't cleanly resolve to Matched/Mismatched/Orphan) is treated as a defect to surface immediately, never silently dropped from a report — a reconciliation report with silently missing entries is actively dangerous, because it produces false confidence.
- **Recovery favors simplicity over cleverness** (§15.2's "retry as a new run" decision is the canonical example) — every recovery mechanism is evaluated against whether its own correctness is easy to reason about, since a complicated recovery path that itself has bugs is a net negative for a system whose entire purpose is trustworthiness.

---

## 24. Deployment Philosophy

v1's deployment target is intentionally minimal: a single containerized process, a single SQLite file for all persistence, deployed to a single free-tier host. This is stated as a deliberate architectural choice with an explicit trigger for change, not an oversight to be silently corrected later — see §29.1 for the precise conditions under which this changes.

The deployment philosophy going forward: **infrastructure complexity is added only when a specific, named requirement demands it** (a concurrency requirement demands Redis; a data-volume requirement demands Postgres; a throughput requirement demands horizontal scaling of the API layer) — never added speculatively, because speculative infrastructure is exactly the kind of complexity that principle #6 in §3 warns against introducing before it's earned.

---

## 25. Scalability Philosophy

This system's scalability story is deliberately staged, not designed for hypothetical scale from day one (principle #6, §3):

- **v1 scale target**: single-digit-to-low-hundreds of transactions per reconciliation run, single concurrent user. SQLite's single-writer model is not a limitation at this scale — it's a correct, low-complexity match for the actual requirement.
- **First scaling pressure point**: concurrent write throughput on the Idempotency Enforcement component. This is precisely why §12.2 already identifies Redis `SET NX EX` as the accepted v2 evolution — the scaling path for this specific component is pre-decided, not left as an open question to solve under pressure later.
- **Second scaling pressure point**: reconciliation run size (very large ledgers). The Reconciliation Engine's pairing algorithm is designed as a streaming comparison over sorted identity keys (conceptually similar to a merge-join) rather than a full in-memory cross-product from the start — this is an algorithmic choice made early specifically because it's expensive to retrofit later, even though v1's actual data volume wouldn't currently require it.

---

## 26. Maintainability & Extensibility Philosophy

The bounded-context separation (§9) is the primary maintainability mechanism: a new engineer should be able to hold exactly one context in their head to make a correct change, not the entire system. Concretely, this means:

- Adding a new tolerance rule touches only Tolerance Evaluation.
- Adding a new idempotency storage backend touches only Idempotency Enforcement, behind a stable interface.
- Adding a new report output format touches only Reporting, never Reconciliation logic itself.

Any proposed change that requires touching more than one bounded context to accomplish something conceptually local to one of them is a signal that the boundary was drawn incorrectly somewhere, and that signal should be raised and discussed, not worked around.

---

## 27. Engineering Risks & Trade-off Analysis

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Idempotency race condition reintroduced by a future contributor unaware of §12.2's reasoning | Medium (this is the single easiest correctness property to accidentally regress) | High | This document, plus a concurrency test (§21) that fails loudly if the guarantee regresses |
| Tolerance windows chosen without real data, producing either noise or blind spots | Medium | Medium | §13.3 explicitly frames tolerances as provisional and revisitable, not fixed |
| SQLite outgrowing v1's assumptions before the v2 trigger conditions are formally checked | Low at intended scale | Medium | §29.1 states explicit, observable trigger conditions rather than a vague "when it gets slow" |
| Audit log becoming incomplete due to a missed instrumentation point in a new feature | Medium as the system grows | High (directly undermines the auditability principle) | §21's requirement that every state-changing operation have a corresponding audit-completeness test |

---

## 28. Project Risks

| Risk | Mitigation |
|---|---|
| Scope creep toward "real payment processor" territory, given the production-inspired framing | §6 (Non-Goals) exists specifically to be re-read whenever a new feature request arrives |
| Single-contributor bus factor | This document itself is the primary mitigation — a new contributor should be productive from reading it, without requiring the original author |
| Time pressure leading to a quietly weakened idempotency guarantee "just to ship faster" | §3's principle #1 and §17's explicit "correctness over performance" NFR exist to be cited when this pressure arises |

---

## 29. Future Roadmap & Architectural Evolution

### 29.1 v1 → v2: Storage backend evolution (SQLite → PostgreSQL + Redis)

**Explicit trigger conditions** (not a vague "eventually"):
- Idempotency Enforcement needs to serve genuinely concurrent traffic (multiple simultaneous writers), which is where SQLite's single-writer model becomes a real constraint rather than a theoretical one.
- Ledger data volume grows large enough that SQLite's lack of native replication/backup tooling becomes an operational risk worth addressing.

**What changes**: the Idempotency Enforcement and Ledger Store components swap their storage backend behind their existing interfaces (§26). Redis's `SET NX EX` replaces the SQLite unique-constraint mechanism, gaining built-in key expiry (directly resolving the open question in §12.4) at the cost of introducing a second infrastructure dependency and a genuinely distributed-systems consideration (Redis availability becomes a dependency of the core guarantee) that v1 deliberately avoided taking on before it was necessary.

### 29.2 v2 → v3: Streaming ingestion

Once discrete-batch submission (§4.2) becomes a genuine limitation, transaction ingestion evolves from direct API submission to a message-queue-backed model (Kafka being the natural choice given the domain). This is explicitly *not* a v1 or v2 concern — introducing it earlier would mean carrying the operational weight of a distributed log before the throughput requirement exists to justify it, directly violating principle #6 (§3).

### 29.3 In-flight duplicate handling

As flagged in §12.3, a proper `pending`/`completed` request-state machine for the Idempotency Enforcement component is a near-term refinement, independent of the storage-backend evolution in §29.1 — it can be implemented on either SQLite or Redis and should be treated as its own scoped piece of work.

### 29.4 Generalizing beyond two-source reconciliation

The domain model (§18) and bounded-context separation (§9) are deliberately shaped so that three-or-more-source reconciliation is an extension of the Reconciliation context alone, not a redesign — this is named here as a plausible future direction specifically to demonstrate that the current two-source design isn't accidentally over-fit to exactly two sources, even though v1 only implements two.

---

## 30. Open Questions (deliberately unresolved, tracked here rather than guessed at)

- Final idempotency key retention/expiry policy (§12.4) — pending real usage data before committing to a specific TTL.
- Exact tolerance values for amount and date comparison (§13.3) — provisional defaults, explicitly flagged for revisit.
- Reconciliation report retention/archival policy (§15.2's "Archived" state) — the state exists in the lifecycle model, but the specific retention duration is not yet decided.

---

## 31. Glossary

*(Consolidated from §8, repeated here for reference convenience as the document's final section, per standard specification convention — this is the same terminology, not a second, potentially divergent definition set.)*

See §8 for full definitions of: Transaction, Idempotency Key, Duplicate Request, Ledger, Reconciliation Run, Match, Mismatch, Orphan, Tolerance Window.

---

## 32. References

- Stripe Engineering, "Idempotency Keys" — the primary external reference for the idempotency design philosophy in §12, and the source of the 24-hour retention precedent discussed in §12.4.
- Kleppmann, *Designing Data-Intensive Applications*, Chapter 8 ("The Trouble with Distributed Systems") — the primary conceptual reference for the at-least-once/exactly-once framing in §2.1.

---

## Appendix A — Document Change Philosophy

This document is expected to change as the system evolves — it is not a static artifact frozen at Sprint 0. Any change to an architectural decision recorded here should be made as an explicit revision with the superseded reasoning preserved (consistent with §3's "auditable by default" principle applied to the document itself, not just the system) rather than silently edited away. A specification that can't show its own history of changed minds is exactly the kind of hidden-state problem this entire system is designed to prevent in its domain — it would be a strange inconsistency to allow it in the document describing that system.
