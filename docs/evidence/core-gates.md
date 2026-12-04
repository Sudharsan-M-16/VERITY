# Core gate review

| Gate | Verified scope | Remaining work |
| --- | --- | --- |
| M0 | Clean migrations, V5 upgrade/backfill, packaged worker, real API health, documented Fedora WSL and Compose commands. | Hosted CI execution belongs to the release gate. |
| M1 | Tenant-scoped receipts, provenance, economic deduplication, whole minor units, direct SQL balance and immutability, reversal links and capped refunds. | Source-specific credential mapping and cross-currency routing are outside the current local INR contract. |
| M2 | Three adapters, deterministic exact references, durable payment and payout investigations, missing-to-late resolution, ambiguity abstention, payout member identity and signed amount constraints. | Broader completeness scopes, explicit unsupported-currency case routing and the operator maker-checker workflow remain open. |
| M3 | Two worker processes, actual before/after-commit death, lost acknowledgment, restart and HTTP outage rejection, classified retries, quarantine and idempotent redrive, fresh-database replay. | An active PostgreSQL backend disconnect was exercised during journal processing. Broader role separation remains open. |
| M4 | Independent oracle, canonical digest, exact payment export and eight SQL checks cover 10k and both 100k runs. Ten isolated 5k profiles cover one, two, and four workers, repeated joined and keyed controls, a polling change, and JDBC batch rewriting. | The generator's performance dataset uses a single tenant and one fixed INR rule set. Mixed-tenant scale, matched timing at 100k, streaming verification at larger sizes, and index sensitivity at 100k require further measurement. |
| M5 | Docker-local health and golden demonstration, Windows packaged regression and PostgreSQL restart, pinned runtime/database images, and prior authenticated observability checks. | The example is loopback Basic Auth. Production TLS, user provisioning, production backup/restore drills, and hosted CI verification remain open. Hosted CI is manual and requires authorization and confirmation of zero cost. |
| I1–I9 | Ledger, allocation, evidence, receipt and queue invariants have positive and negative real PostgreSQL checks. | App-runtime roles can still insert valid rows directly through SQL. The tested trust model covers API authorization and immutable/relational database constraints. |
| I10–I11 | Reversed durable replay, three groups of 128 Python seeds, exact payment and payout projection comparisons, abstention in covered ambiguous fixtures. | The oracle supports the generated one-tenant model, with separate hand-calculated and database tests for other cases. |
| I12 | No API route allows a user to post adjustment effects through case approval. | Approval authorization, stale versions and maker-checker races are deferred with the approval capability. |

[Golden matrix](golden-matrix.md) · [10k workload](2026-12-03-10k.md) · [Observability](2026-12-03-monitoring.md)

| Open PRD capability | State and dependency |
| --- | --- |
| Additional P1 reports and reconciliation runs | Not started. Current reads cover payment, payout, ledger, and cases. The scoped run and reporting endpoints require explicit cutoff semantics and role scopes. |
| Versioned rules | Not started. Stored decisions carry version `1`. Immutable publication, replay by version, validation and dry-run still need a complete workflow. |
| Bounded composite matching | Deferred. Existing exact references and explicit splits remain supported. A new matcher requires ambiguity and allocation proofs and comparison with the independent oracle. |
| Maker-checker | Not started. Proposal and approval transitions, distinct actors and stale-version protection require their own concurrency tests before adjustment effects can be exposed. |
| Signed source intake and audit chains | Deferred. Current API roles, credential separation, append-only evidence and durable receipts are tested. Source-specific keys, replay nonces and verifiable checkpoint export are separate controls. |
| Formal model | Verified for the finite receipt and worker scope. Monetary and authorization models remain open. |
| 1M and infrastructure extensions | Deferred pending memory/storage feasibility and a verified larger baseline. PostgreSQL remains the execution and coordination system. |
