# ADR 0004 · Partial index for unfinished work

Accepted 2026-12-03.

The V6 10,000-payment run accepted all records but accumulated a substantial database queue. The controlled SQL probe used that disposable database, set the newest 100 completed rows to READY inside a transaction, and ran the same eligible-work claim three times before and after adding a candidate index. All fixture edits and candidate DDL rolled back.

Execution times were 1.967, 0.356 and 0.314 ms with existing indexes, and 0.035, 0.024 and 0.084 ms with the candidate. PostgreSQL chose the candidate partial index in all three candidate plans. This deliberately tail-heavy probe shows lookup cost for the tested snapshot. It does not isolate an effect on end-to-end throughput.

V8 adds the candidate index and the logically redundant unfinished-state predicate used by the SQL probe. Claim order, timestamp eligibility, dependency checks, row locking, and uncertain-commit handling remain the same. The alternative of replacing the single claim with multiple priority lanes could change fairness and was deferred. The index adds write cost when a row changes queue state.

[SQL probe](../../verify/queue-index-experiment.sql) · [Actual query plans](../evidence/2026-12-03-queue-index.log)
