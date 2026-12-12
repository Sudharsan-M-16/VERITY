# Release gates

| Gate | Evidence required |
| --- | --- |
| V14 | Historical reports exclude later receipts, processing and decisions. PostgreSQL tests verify read snapshots, tenant scope, response bounds and exports. Scoped runs require durable identity, pinned policy, bounded execution and recovery. |
| V15 | PostgreSQL verifies payment review, manual release, shortfall reversal, populated schema V17 backfill and automatic reacquisition by independent workers. Independent fixtures and earlier model mutations cover the scoped accounting and ownership controls. [Evidence](STATUS.md) |
| V16 | Local signed single-event intake verifies raw signatures, nonce concurrency, revocation, rotation, role boundaries and safe unsupported-currency rejection. Current supported currency is INR. FX requires a separate accounting policy gate. [Evidence](STATUS.md) |
| V17 | Match oracle output across each measured release workload, preserve negative results and report actual resources and variance. Bounded formal checks require a deliberate mutation. |
| V18 | Verify disposable backup/restore, security role constraints, bounded metrics, Compose and CI-equivalent tests. Hosted execution requires authorization and zero additional cost. |
| V19 | Audit every mandatory requirement against reproducible evidence and publish only with authorization. Retain original PRD bytes and explicitly track deferred optional work. |
| Enterprise V22–V24 | [Local release and recovery evidence](evidence/2026-12-12-recovery-drill.md) covers compatible rollback, manual promotion and physical restore. Hosted approval, broader failover scenarios and backup custody remain open. |
| Enterprise V25 | [Signed statement](design/contracts.md#synthetic-bank-credit-csv-v1) passed for INR. Require independent currency, FX, rounding and compensation fixtures before expanding financial policy. |
| Enterprise V26 | [1k and 10k profiles](RESEARCH.md) passed. Controlled repetitions, skewed tenants, overload, failure under load and final 100k remain open. |
| Enterprise V27 | [Local rules and scrape failure](OPERATIONS-RUNBOOK.md#prometheus-triage) passed. Alert delivery, backup freshness, replication telemetry, security review and service objectives remain open. |
| Enterprise V28–V29 | [Independent review](EXTERNAL-REPRODUCTION.md) pending. No final Enterprise release while mandatory gates remain open. |

At every checkpoint reconcile the matrix, scorecard, status and claims with actual test counts and exact commands. Commit locally with the PRD byte hash unchanged. Record the tested revision and state any execution gaps.
