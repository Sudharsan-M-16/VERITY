
# Core contracts

The API and workers use separate profiles. The loopback demo supports synthetic tenant-scoped Basic authentication with an ingestor and auditor. The optional second auditor maps to a different tenant. Migration credentials are separate. Runtime table privileges protect posted evidence from mutation. Application authorization scopes all supported routes to the authenticated tenant.

Canonical event schema v1 uses ASCII stable references up to 128 characters, INR integer minor units, normalized UTC instants at up to microsecond precision, and an optional object of bounded string attributes. Bank reversal amounts are negative. Fees, refunds, chargeback debits and chargeback reversals use positive magnitudes. Raw receipt bytes, canonical bytes, and a SHA-256 digest are stored separately.

`POST /api/v1/events` returns 202 on a committed receipt, 200 on an exact duplicate, and 409 on a durable identity conflict. It rejects malformed payloads, unsupported semantics, and cross-tenant requests. `GET /api/v1/events/{id}` returns the receipt and processing disposition. Ledger accounts, balances, journals, payment and payout views, and payout case history are read routes restricted to the auditor.

Payment and payout views expose the latest committed decisions. A legacy payment without a snapshot uses the migration-compatible read path until its refresh completes. Evidence newly accepted into the queue can appear on the next decision. Each decision retains a tenant-scoped set of evidence and whole-event allocations. Historical allocations remain for audit. Only the current matched decision is eligible as a financial reconciliation outcome. Source window completeness is explicitly scoped to the bank and the given payout reference.

The optional administrator reads tenant-scoped dead letters and can redrive only transient work that exhausted retries. The Idempotency-Key header is scoped to the original event. A redrive requeues the same work row, starts a new retry cycle, and preserves the attempt and request histories.
