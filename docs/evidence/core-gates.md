# Core gate review

| Gate | Verified scope | Remaining work |
| --- | --- | --- |
| M0 | Clean V10 migrations, V5-to-V10 upgrade/backfill, packaged worker, real API health, documented Fedora WSL and Compose commands. | Hosted CI execution belongs to the release gate. |
| M1 | Tenant-scoped receipts, provenance, economic deduplication, whole minor units, direct SQL balance and immutability, reversal links and capped refunds. | Source-specific credential mapping and cross-currency routing are outside the current local INR contract. |
| M2 | Three adapters, deterministic exact references, durable cases, late resolution, ambiguity abstention, payout member identity, signed amount constraints, immutable payout policy publication, and manual payout maker-checker. | Broader completeness scopes, explicit unsupported-currency cases, payment review and compensating journals remain open. |
| M3 | Two worker processes, actual before/after-commit death, lost acknowledgment, restart and HTTP outage rejection, classified retries, quarantine and idempotent redrive, fresh-database replay. | An active PostgreSQL backend disconnect was exercised during journal processing. Broader role separation remains open. |
| M4 | Independent oracle, canonical digest, exact payment export and eight SQL checks cover 10k and four V8 100k runs. One matched awake-host pair evaluated the keyed claim with JDBC batch rewriting. V10 has a separate contention test for two tenants. | The 100k workload uses a single tenant and a fixed INR rule. Mixed-tenant scale, counterbalanced V10 timing, bounded-memory verification, and index sensitivity remain open. |
| M5 | Docker-local health and golden demonstration, Windows packaged regression and PostgreSQL restart, pinned runtime/database images, and prior authenticated observability checks. | The example is loopback Basic Auth. Production TLS, user provisioning, production backup/restore drills, and hosted CI verification remain open. Hosted CI is manual and requires authorization and confirmation of zero cost. |
| I1–I9 | Ledger, allocation, evidence, receipt and queue invariants have positive and negative real PostgreSQL checks. | App-runtime roles can still insert valid rows directly through SQL. The tested trust model covers API authorization and immutable/relational database constraints. |
| I10–I11 | Reversed durable replay, three groups of 128 Python seeds, exact payment and payout projection comparisons, abstention in covered ambiguous fixtures. | The oracle supports the generated one-tenant model, with separate hand-calculated and database tests for other cases. |
| I12 | Payout approval requires a distinct authorized reviewer and a current decision version. Racing approvals leave one verdict and preserve journal counts. | Compensating ledger effects, adjustment policy and authorization require a separate gate. |

[Golden matrix](golden-matrix.md) · [10k workload](2026-12-03-10k.md) · [Observability](2026-12-03-monitoring.md)

| Open PRD capability | State and dependency |
| --- | --- |
| Additional P1 reports and reconciliation runs | Not started. Current reads cover payment, payout, ledger, and cases. The scoped run and reporting endpoints require explicit cutoff semantics and role scopes. |
| Versioned rules | Verified for payout candidate count, tenant-scoped publication, preview verification, and replay of cutoff evidence. Additional strategy configuration and replay for payment policies remain open. |
| Bounded composite matching | Deferred. Existing exact references and explicit splits remain supported. A new matcher requires ambiguity and allocation proofs and comparison with the independent oracle. |
| Maker-checker | Verified for manual payout case classification. Payment review and posting an approved adjustment are separate capabilities. |
| Signed source intake and audit chains | Deferred. Current API roles, credential separation, append-only evidence and durable receipts are tested. Source-specific keys, replay nonces and verifiable checkpoint export are separate controls. |
| Formal model | Verified for the finite receipt/worker and payout review scopes. Additional monetary and authorization models remain open. |
| 1M and infrastructure extensions | Deferred pending memory/storage feasibility and a verified larger baseline. PostgreSQL remains the execution and coordination system. |
