# 0006. Stage queue claims behind an explicit configuration

Status: Implemented as an opt-in experiment

The queue, journal, and projections share a worker transaction. The original claim query joins a candidate to its source event before locking the queue row. Statement profiling and an execution plan under a single-tenant backlog showed that this shape does work for candidates that another worker may already hold. The source row also carries raw evidence the worker never reads.

`VERITY_WORKER_CLAIM_LAYOUT=staged` locks one eligible queue row inside a materialized query, then fetches only the source fields needed to process it. `READY` items and due `RETRY` items can enter the narrow claim directly. A `WAITING` item still checks for its prerequisite economic fact with the same tenant, source, type, and related record reference. Both layouts order by `work_id`, use `FOR UPDATE OF w SKIP LOCKED`, and reuse the same journal, audit, retry, and projection code.

The existing joined query is the default. Every layout takes the same tenant advisory lock. A finer lock would have to cover shared parent-capture refund limits, duplicate economic identities, payout allocation, and all affected projections. The scaling results quantify contention at that boundary.

The original staged prerequisite joined source and economic data inside a correlated query. Under load, PostgreSQL used a partial key and examined a broad range of economic facts. `VERITY_WORKER_CLAIM_LAYOUT=keyed` binds the source and record from the immutable source event before probing the full economic primary key. The experiment preserves the same eligibility predicate. [Execution plans and aggregate timings](../evidence/2026-12-04-backlog-drain.md)

The concurrent 100k profile observed over two million payout-evidence insert calls before all work completed. The worker already supplies JDBC batches for evidence and allocations. The follow-up experiment enables `-RewriteBatchedInserts` on the worker's pgJDBC connection and compares a keyed control with the same input and durability. Each generated row still goes through PostgreSQL constraints and its original transaction. Measure the statement shapes, oracle result and drain before recommending the driver option. [pgJDBC connection parameters](https://jdbc.postgresql.org/documentation/use/#connection-parameters)

A matched 100k pair verified the same financial state with both settings. The combined candidate improved the recorded drain rate by 3.1% and reduced evidence insert calls by 70.8%, with slower HTTP admission. Keep both tuning options opt-in until a counterbalanced repeat establishes the size and reliability of the benefit. [Matched 100k evidence](../evidence/2026-12-04-matched-100k.md)
