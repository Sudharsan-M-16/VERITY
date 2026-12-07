# ADR 0011 · Scoped reconciliation runs

A run reviews the last recorded decision for each selected payment or payout visible at acceptance and recorded by the requested cutoff. The cutoff filters decision recording time. A window filters source occurrence time for evidence received by the cutoff. It selects references, then returns each reference's complete selected decision. The stored version and evidence snapshot remain stable even if earlier-recorded transactions commit later. This mode summarizes recorded decisions under their original policies and does not recompute raw evidence under a hypothetical policy.

Acceptance inserts an immutable request and its bounded snapshot. The same tenant and UUID identify the same canonical scope. Concurrent conflicting scope reuse returns 409. Workers lock one accepted run with SKIP LOCKED and append its terminal summary in the same transaction. Until that commit, the run remains accepted. Failure or process death rolls back the claim. Cancellation uses the same row lock and appends a terminal cancelled outcome if no result committed. Result reads use the persisted snapshot and ordinal keyset pagination. The run worker does not invoke ledger or ownership writers.

## Raw evidence recomputation

The default `REVIEW` mode retains the recorded-decision semantics above. `RECOMPUTE` requires one payment or payout reference, rule version 1, and an explicit policy version. Payment uses policy 1. Payout uses the requested immutable tenant policy. Acceptance selects eligible receipt and processing history in one statement, bounds inputs to 2,000 records, evaluates pure matching functions, and stores the normalized inputs and hypothetical outcome. The async worker publishes the stored result. Allocated event IDs in this mode are hypothetical and create no ownership.

An identical request reuses the accepted snapshot, including after late evidence. A distinct request can intentionally evaluate a newer set of committed evidence, even at the same cutoff if an earlier transaction committed late. Window-based raw recomputation remains open.
