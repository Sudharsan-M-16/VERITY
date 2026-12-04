# ADR 0003 · Durable exact-reference cases and payout allocations

Accepted 2026-12-03.

A worker records a payment decision and its event links in the same transaction and under the same tenant lock as the applicable ledger and payout work. Existing payout case IDs stay unchanged. Exact-reference case IDs use `payment:<ref>`. A client can read the latest payment snapshot and paginate immutable case history. A current matched decision resolves an earlier discrepancy. A later incompatible or ambiguous decision reopens it.

Payment window closures are explicit zero-amount merchant or processor events keyed by the payment reference, with a timestamp at or after the opposite source record. Missing cases are created only when the absent source is declared complete for that reference. A window closure does not post a journal or override late evidence.

Payout snapshots keep their existing JSON contract. V6 materializes their allocations in SQL and constrains each amount and payout reference against the immutable source record. V7 additionally requires a supported movement type and an accepted economic fact. The payout key in the source foreign key prevents one indivisible event from being allocated across payout groups. Versions within the same payout retain their original allocations for audit. Only the latest matched snapshot counts as current.

A durable projection refresh covers existing V5 payments on upgrade and processing failures that exhaust retries after the financial savepoint rolls back. Refreshes reuse the tenant lock and append a snapshot only if its contents differ. Historical payment decisions that were never stored cannot be reconstructed from an upgrade.

The prior read-only projection avoided writes but could not establish an investigation timeline. Keeping matched decisions only would lose the proof of pending, late and reopening behavior. Per-decision links trade storage for traceability. A tenant-wide lock remains the concurrency boundary.
