# Evidence scorecard

| Dimension | Observed baseline | Gap |
| --- | --- | --- |
| Enterprise recovery | [Local physical recovery and manually fenced promotion](evidence/2026-12-12-recovery-drill.md) passed on synthetic captures. | Off-host recovery, repeated failures, independent review and hosted release protection remain open. |
| Backend / API / database | Hosted V13 passed 6 Java unit and 32 PostgreSQL integration tests. The V16 local gate passed 6 unit and 43 integration tests with zero failures or skips. | Hosted verification of the updated workflow remains pending. |
| Accounting / correctness | V13 smoke checked 73 events, four payouts, 49 journals, and eight zero-count SQL checks. | Independent report and ownership-transition comparisons. |
| Governance and compensation | V15 PostgreSQL tests cover interrupted release, populated V17 backfill, competing worker processes, cutoff ownership and exact shortfall reversal. Independent fixtures verify the financial state. | The approved reversal policy covers shortfall write-offs. |
| Concurrency / reliability | Worker and backend termination, restart, replay and a two-approval race exercised. | New reporting concurrency and governance transitions. |
| Performance / scalability | Current V17 passed 1k, 10k and 100k with independently verified financial state. Updated disk-backed collection passed 10k and a two-tenant 1k. Four matched claim trials retain the negative result. | 1M deferred based on the measured resource preflight. |
| Security | PostgreSQL-backed tests verify tenant/source-bound signing, tamper and replay rejection, rotation/revocation and signed-only admission. | Dependency and operational audit review. |
| Formal methods | Movement-ownership TLC found 98 distinct states and detected a deliberate exclusivity fault. | Ownership-release protocol and broader state-space bounds. |
| DevOps / observability | Patched local Compose smoke verified 14 completions, one adjustment, eight Grafana panels and scoped scraping. Separate-cluster restore preserved 27 table digests and served a completed receipt with restricted runtime credentials. | Hosted verification of updated workflow, comprehensive container OS advisory review and off-host recovery. |
| Reproducibility / research / learning | Versioned workloads, exact commands, model configs, annotated claims and an interview guide. | No independent reviewer result or owner learning completion recorded. |

[Baseline evidence](evidence/2026-12-04-v13-release.md) · [Hosted result](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)
