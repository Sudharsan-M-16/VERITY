
# ADR 0002 · Accounting and transaction boundaries

Accepted 2026-12-03.

The ingest transaction inserts receipt, queue row, and audit together. Transport identity is tenant, source, and event ID. Economic identity is tenant, source, event type, and source record ID. Bytewise canonical equality controls transport replay. A changed financial claim under the same economic identity is held for review.

A worker claims a work row with `FOR UPDATE SKIP LOCKED`. Under READ COMMITTED it takes a tenant-scoped transaction advisory lock before reading or writing economic facts. Journal, payout decision, linked evidence, audit, and queue status commit together. A tenant-wide lock covers cross-reference operations simply, at the cost of serializing a hot tenant.

The processing savepoint rolls back provisional writes after a classified SQL failure while retaining the queue claim. Bounded jittered retries record their SQLSTATE and default to five failures. The database can be unreachable during retry bookkeeping. After an uncertain commit the worker rereads durable state and idempotent keys constrain financial effects. Abrupt process death can lose operational attempt counts. Integration tests install fault triggers in disposable test databases.

The two-line journal is checked for balance and distinct accounts by a PostgreSQL constraint trigger. Composite foreign keys check tenant and currency. The runtime cannot edit or delete the journal, source evidence, or audit. The database administrator and migration owner are trusted.

| Event | Debit | Credit |
| --- | --- | --- |
| Capture | Processor receivable | Sales revenue |
| Fee | Processing fee expense | Processor receivable |
| Refund | Sales returns | Processor receivable |
| Chargeback debit | Chargeback expense | Processor receivable |
| Chargeback reversal | Processor receivable | Chargeback expense |
| Bank settlement | Bank cash | Processor receivable |
| Bank reversal | Processor receivable | Bank cash |

Orders, authorizations, failed captures, declarations, and cutoffs have no journal. Bank observations with explicit payout references can post independently of matching. A refund or reversal cannot exceed its linked parent within its supported policy. Conflicting or oversubscribed histories can depend on which event was initially accepted, so deterministic permutation claims cover complete valid histories.

Payout matching requires eligible captures, an explicit declaration, and exact agreement of the member and observed bank nets. Explicit split lines must reference the same declaration. Case history comes from append-only payout decisions. Late exact evidence resolves a case, and later contradictory evidence can reopen it.

Transient exhaustion can be redriven by the optional tenant administrator. The original work row is locked and requeued, its retry cycle advances, and the immutable attempt and request records stay available. Request replay uses an event-scoped idempotency key. Events quarantined for financial conflicts require investigation.
