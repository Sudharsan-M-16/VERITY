# Evidence scorecard

| Dimension | Observed baseline | Gap |
| --- | --- | --- |
| Backend / API / database | Hosted V13 passed 6 Java unit and 32 PostgreSQL integration tests. The latest local gate passed 6 unit and 41 integration tests including run recovery, historical reports and payment investigation. | Ownership release and compensating reversal. |
| Accounting / correctness | V13 smoke checked 73 events, four payouts, 49 journals, and eight zero-count SQL checks. | Independent report and ownership-transition comparisons. |
| Governance and compensation | V15 PostgreSQL tests preserved all claims after an interrupted release, verified historical evidence after successful release, and independently checked exact shortfall reversal balances. | Dedicated competing-worker reacquisition and populated V17 backfill tests. |
| Concurrency / reliability | Worker and backend termination, restart, replay and a two-approval race exercised. | New reporting concurrency and governance transitions. |
| Performance / scalability | V11 independent verification covered 100k payments. V13's smoke timings characterize only its small fixture. | Final revision measurements, resource ceilings and fair scheduling. |
| Security | Tenant, role, reviewer and database boundary tests in the V13 suite. | Source binding, replay protection, dependency and audit integrity review. |
| Formal methods | Movement-ownership TLC found 98 distinct states and detected a deliberate exclusivity fault. | Ownership-release protocol and broader state-space bounds. |
| DevOps / observability | V13 hosted job succeeded. Local dashboard provisioned eight panels. | Backup/restore and modernized CI verification. |
| Reproducibility / research / learning | Versioned workloads, exact commands, model configs, annotated claims and an interview guide. | No independent reviewer result or owner learning completion recorded. |

[Baseline evidence](evidence/2026-12-04-v13-release.md) · [Hosted result](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)
