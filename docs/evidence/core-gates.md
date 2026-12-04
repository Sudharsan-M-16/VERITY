# Core gate review

| Gate | Verified scope | Remaining work |
| --- | --- | --- |
| M0 | Clean migrations, V5 upgrade/backfill, packaged worker, real API health, documented Fedora WSL and Compose commands. | Hosted CI execution belongs to the release gate. |
| M1 | Tenant-scoped receipts, provenance, economic deduplication, whole minor units, direct SQL balance and immutability, reversal links and capped refunds. | Source-specific credential mapping and cross-currency routing are outside the current local INR contract. |
| M2 | Three adapters, deterministic exact references, durable payment and payout investigations, missing-to-late resolution, ambiguity abstention, payout member identity and signed amount constraints. | Broader completeness scopes, explicit unsupported-currency case routing and the operator maker-checker workflow remain open. |
| M3 | Two worker processes, actual before/after-commit death, lost acknowledgment, restart and HTTP outage rejection, classified retries, quarantine and idempotent redrive, fresh-database replay. | An active PostgreSQL backend disconnect was exercised during journal processing. Broader role separation remains open. |
| I1–I9 | Ledger, allocation, evidence, receipt and queue invariants have positive and negative real PostgreSQL checks. | App-runtime roles can still insert valid rows directly through SQL. The tested trust model covers API authorization and immutable/relational database constraints. |
| I10–I11 | Reversed durable replay, 64 Python shuffle/replay seeds, exact payment and payout projection comparisons, abstention in covered ambiguous fixtures. | The oracle supports the generated model, with separate hand-calculated tests for other cases. |
| I12 | No API route allows a user to post adjustment effects through case approval. | Approval authorization, stale versions and maker-checker races are deferred with the approval capability. |

[Golden matrix](golden-matrix.md) · [10k workload](2026-12-03-10k.md) · [Observability](2026-12-03-monitoring.md)
