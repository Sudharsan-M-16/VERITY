# Evidence scorecard

### Enterprise qualification

Status applies only to the acceptance check in each row. Historical baselines below retain their original scope. No numerical rating is inferred.

| Dimension and criterion | Implementation and revision | Method, result and evidence | Status and remaining limit |
| --- | --- | --- | --- |
| Distributed execution and concurrency, preserve acknowledged IDs | verify/recovery_drill.py 4f1ee04 | [Run 40](evidence/2026-12-12-timeline.log) interrupted a worker and promotion controller. Four pre-fault IDs survived including one unfinished posting. | VERIFIED_LOCALLY with operator fence, no automatic election |
| Database and disaster recovery, target selection across timelines | verify/recovery_drill.py 4f1ee04 | [Timestamp and named recovery](evidence/2026-12-12-recovery-drill.md) both yielded five exact journals. Missing history and damaged WAL failed closed. | VERIFIED_LOCALLY on one host. Off-host BLOCKED on hardware |
| Release inventory, identity and mutation detection | verify/release_inventory.py 4f1ee04 | [OpenSSH verification](evidence/2026-12-12-recovery-drill.md) accepted fixture and rejected two negatives | VERIFIED_LOCALLY. Protected release BLOCKED on independent approval and remote configuration |
| Integration, provenance and financial correctness, stable signed credits | scripts/import_bank.py 878e0e4 | [Real PostgreSQL fixture](design/contracts.md#synthetic-bank-credit-csv-v1) checked two events, exact accounts, 409 and replay | VERIFIED_LOCALLY for synthetic INR credits only. FX DEFERRED pending policy |
| Enterprise performance, single-tenant baseline | bench/ and scripts/run-container-workload.ps1 at 8a5ab3f | [1k and 10k concurrent profiles](RESEARCH.md) matched the oracle with 16 zero-count SQL checks. | VERIFIED_LOCALLY for these two samples. Fairness and final Enterprise 100k remain open |
| Operational detection | infra/monitoring/alerts.yml | [Four rule tests and isolated scrape outage](OPERATIONS-RUNBOOK.md#prometheus-triage) | VERIFIED_LOCALLY for evaluation. No external notification or availability guarantee |
| Independent validation and ownership | [Worksheet](EXTERNAL-REPRODUCTION.md) and [owner lab](LEARNING.md) | No external participant or owner results recorded | BLOCKED on human execution |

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
