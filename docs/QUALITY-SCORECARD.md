# Evidence scorecard

| Dimension | Observed baseline | Gap |
| --- | --- | --- |
| Backend / API / database | Hosted V13 passed 6 Java unit and 32 PostgreSQL integration tests. The latest local gate passed 6 unit and 41 integration tests including run recovery, historical reports and payment investigation. | Ownership release and compensating reversal. |
| Accounting / correctness | V13 smoke checked 73 events, four payouts, 49 journals, and eight zero-count SQL checks. | Independent report and ownership-transition comparisons. |
| Governance and compensation | V15 PostgreSQL tests cover interrupted release, populated V17 backfill, competing worker processes, cutoff ownership and exact shortfall reversal. Independent fixtures verify the financial state. | The approved reversal policy covers shortfall write-offs. |
| Concurrency / reliability | Worker and backend termination, restart, replay and a two-approval race exercised. | New reporting concurrency and governance transitions. |
| Performance / scalability | Current V17 passed 1k, 10k and 100k with independently verified financial state and recorded SQL, timing, runtime and WAL evidence. | Repeated controlled contention experiments and bounded end-to-end collection before 1M. |
| Security | PostgreSQL-backed tests verify tenant/source-bound signing, tamper and replay rejection, rotation/revocation and signed-only admission. | Dependency and operational audit review. |
| Formal methods | Movement-ownership TLC found 98 distinct states and detected a deliberate exclusivity fault. | Ownership-release protocol and broader state-space bounds. |
| DevOps / observability | V13 hosted job succeeded. Local dashboard provisioned eight panels. | Backup/restore and modernized CI verification. |
| Reproducibility / research / learning | Versioned workloads, exact commands, model configs, annotated claims and an interview guide. | No independent reviewer result or owner learning completion recorded. |

[Baseline evidence](evidence/2026-12-04-v13-release.md) · [Hosted result](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)
