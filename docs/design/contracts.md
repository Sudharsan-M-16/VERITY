
# Core contracts

The API and workers use separate profiles. The loopback demo supports synthetic tenant-scoped Basic authentication with an ingestor and auditor. The optional second auditor maps to a different tenant. Migration credentials are separate. Runtime table privileges protect posted evidence from mutation. Application authorization scopes all supported routes to the authenticated tenant.

Canonical event schema v1 uses ASCII stable references up to 128 characters, INR integer minor units, normalized UTC instants at up to microsecond precision, and an optional object of bounded string attributes. Bank reversal amounts are negative. Fees, refunds, chargeback debits and chargeback reversals use positive magnitudes. Raw receipt bytes, canonical bytes, and a SHA-256 digest are stored separately.

`POST /api/v1/events` returns 202 on a committed receipt, 200 on an exact duplicate, and 409 on a durable identity conflict. It rejects malformed payloads, unsupported semantics, and cross-tenant requests. `GET /api/v1/events/{id}` returns the receipt and processing disposition. Ledger accounts, balances, journals, payment and payout views, and payout case history are read routes restricted to the auditor.

Payment and payout views expose the latest committed decisions. A legacy payment without a snapshot uses the migration-compatible read path until its refresh completes. Evidence newly accepted into the queue can appear on the next decision. Each decision retains a tenant-scoped set of evidence and whole-event allocations. Historical allocations remain for audit. Only the current matched decision is eligible as a financial reconciliation outcome. Source window completeness is explicitly scoped to the bank and the given payout reference.

The optional administrator reads tenant-scoped dead letters and can redrive only transient work that exhausted retries. The Idempotency-Key header is scoped to the original event. A redrive requeues the same work row, starts a new retry cycle, and preserves the attempt and request histories.
## Synthetic bank credit CSV v1

Run from the repository root. This strict importer is separate from the legacy simulator fixture. Use UTF-8 and this exact header.

```csv
statement_line,processor_batch,credit,currency,value_at
line-1,pay-1,12.34,INR,2026-01-01T00:00:00Z
line-2,pay-1,0.01,INR,2026-01-01T00:00:01Z
```

```sh
python3 -m scripts.import_bank statement.csv demo-merchant-01
python3 -m scripts.import_bank statement.csv demo-merchant-01 --key-id fixture --sha256 "$REVIEWED_SHA256"
```

Before submission compare the first command's hash, tenant, row count and total with the approved file. Set REVIEWED_SHA256 from that review. Supply VERITY_EVENT_SIGNING_SECRET as described in [ADR 0013](../adr/0013-signed-ingestion.md). Only use synthetic files and loopback endpoints. Never commit the secret. Keep the original file and import log together in restricted storage. The service stores normalized event evidence. The client hash detects file changes and does not establish bank authenticity.

The tenant's BANK feed must supply globally stable unique statement_line identifiers across files, never row numbers reset each day. Same source identity as the existing adapter. Only positive INR credits with two decimal places up to 92233720368547758.07 and UTC seconds in 1900–2199 are supported. Reject ambiguous identifiers, duplicate lines, unknown currency, malformed rows and excess precision before any network call. No conversion or implied rate. Limits are 1 MiB and 1,000 credits per file.

The client validates all rows then submits each independently with a fresh nonce. A 202 acknowledges durable admission. A 200 identifies a previously admitted identical event. On an interrupted response replay the identical reviewed file. Earlier valid receipts remain committed. A 409 requires investigation, never invent another reference to bypass it. Check processing status separately. A bank credit debits BANK_CASH and credits PROCESSOR_RECEIVABLE. It does not by itself establish payout agreement.

### Local verification

From 4f1ee04 with importer changes, run `python3 -m verify.bank_drill verity-local:10ee703 10.96.42.0/24` in Fedora WSL with a free subnet. Run 41 passed before checksum enforcement. Run 42 (verity-drill-d8d31a7925, same image as [run 40](../evidence/2026-12-12-timeline.log)) rejected a modified hash, an unsupported second row and a cross-tenant signature (401) with zero receipts. Prefix replay returned the same ID. A changed amount returned 409 with one conflict. Two exact journals (1,234 + 1 minor units per side) and eight zero-count SQL checks passed. `python3 -m unittest discover -s verify -p 'test_*.py'` passed 20 tests including four CSV contract tests. The disposable fixture stops its containers and retains volumes. Docker administrators can inspect synthetic credentials. No external provider, general FX, durable bulk cursor or cross-file atomicity claim.

## NDJSON acceptance and ambiguous retries

POST /api/v1/events/batch with application/x-ndjson accepts up to 64 events, 65,536 bytes per record and 1,048,576 bytes total including delimiters. One trailing newline is permitted. The controller validates framing, all decoded records and tenant authorization before accepting the first record. A validation failure leaves the whole input unaccepted.

Each receipt then commits individually. On a temporary storage error or lost response, preserve the exact payload and identities, back off and retry the batch. A committed prefix can already have financial effects. Inspect each returned disposition and retain original receipt IDs. Never assign fresh identities to work around a conflict. An HTTP 200 batch response alone does not establish posting. Check the receipts through completion and reconcile effects.
