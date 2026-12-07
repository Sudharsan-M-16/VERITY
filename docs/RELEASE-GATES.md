# Release gates

| Gate | Evidence required |
| --- | --- |
| V14 | Historical reports exclude later receipts, processing and decisions. PostgreSQL tests verify read snapshots, tenant scope, response bounds and exports. Scoped runs require durable identity, pinned policy, bounded execution and recovery. |
| V15 | Payment review, manual release, and shortfall reversal have scoped PostgreSQL and model evidence. Before closure, verify automatic reacquisition with actual competing workers and backfill from populated V17 manual ownership. [Evidence](STATUS.md) |
| V16 | Verify key identity, revocation, byte-level signatures, nonce concurrency and tenant/source bounds. Supported currency accounting requires independent balance and rounding tests. |
| V17 | Match oracle output across each measured release workload, preserve negative results and report actual resources and variance. Bounded formal checks require a deliberate mutation. |
| V18 | Verify disposable backup/restore, security role constraints, bounded metrics, Compose and CI-equivalent tests. Hosted execution requires authorization and zero additional cost. |
| V19 | Audit every mandatory requirement against reproducible evidence and publish only with authorization. Retain original PRD bytes and explicitly track deferred optional work. |

At every checkpoint reconcile the matrix, scorecard, status and claims with actual test counts and exact commands. Commit locally with the PRD byte hash unchanged. Record the tested revision and state any execution gaps.
