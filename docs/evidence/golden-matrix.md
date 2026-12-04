# Golden and recovery matrix

This checklist tracks exercised behavior against MASTER_PRD. It records capabilities and gaps rather than treating implementation as proof.

| Requirement | Evidence or current boundary |
| --- | --- |
| T01–T05 | PostgreSQL worked ledger, shortfall arithmetic, bank cutoff, late bank evidence, and case reopen. V6 adds cutoff, late evidence, and reopened ambiguity for exact-reference payments. |
| T06–T09 | Durable receipt replay, payload conflict retention, economic duplicates, and distinct equal-amount captures. Concurrent HTTP delivery is exercised with one durable receipt and one effect. |
| T10–T11 | Equal-candidate ambiguity abstains. Explicit settlement splits and normalized, immutable payout allocation checks. |
| T12–T14 | Refund under and over cap, late parent, chargeback and bank reversal links. Two PostgreSQL worker transactions competed for the same 100-minor-unit capture with refunds of 70 each. Exactly one posted. Replay left the effect unchanged and an additional refund of 30 brought the receivable to zero. [Keyed regression](2026-12-04-keyed-regression.txt) |
| T15 | Foreign currency and cross-tenant operations cannot match or post in V1. Unsupported currency returns an explicit rejection. A cross-currency discrepancy case is outside the INR-only supported event contract. |
| T16 | Fractional and overflowing minor units are rejected. Payout aggregates use exact unbounded integer arithmetic. |
| T17–T20 | Overlapping worker processes, direct partial-journal rollback, and forced death before and after commit. The process tests use a disposable SQL trigger as a barrier. |
| T21–T22 | PostgreSQL stop/start with 503 during outage, durable receipt replay, bounded poison retries, and successful processing of adjacent work. A targeted backend disconnect during journal processing rolled back its provisional effect and allowed recovery from the durable receipt. |
| T23–T24 | Reversed complete histories converge when replayed into a separate PostgreSQL database. Seeded Python properties independently exercise shuffle and transport replay. |
| T25 | Real HTTP denial for cross-tenant receipts and case history, including nonzero cursors. |
| T26 | Deferred with the maker-checker adjustment feature. The current API exposes no money-posting approval route. |
| T27–T28 | Direct incomplete journal rollback and rejection of runtime update/delete of posted records, audit, and case evidence. |
| T29 | The oracle rejects a missing journal despite the remaining journals balancing. |
| T30 | Deferred with bounded composite matching. The supported exact and explicit split policies abstain when multiple unsupported candidates exist. |

See the [core](2026-12-03-core.md) and [V5](2026-12-03-v5.log) evidence for earlier recovery and ledger runs.
