# Local operations runbook

Use this runbook for disposable VERITY deployments with synthetic data. Identify the project and database before restarting services or applying repair commands. Record the revision, project name, timestamps, redacted logs, observed status and evidence paths before changing state.

## Storage interruption and resume

1. Check the loopback health endpoint and inspect the named Compose database's health and recent logs. Leave other PostgreSQL listeners alone.
2. During an outage, classify HTTP 503 as unconfirmed admission. Keep the original event identity and payload. Retry compatibility intake with the same bytes. For signed ingress, sign the same event with a fresh timestamp and nonce.
3. Restart only the affected disposable PostgreSQL service. Wait for its health check and verify the application can establish a fresh connection before resuming senders.
4. Fetch known receipt IDs, confirm that they stayed stable and check that queue work reaches its expected terminal state. A received or accepted item can still be pending. Never use receipt counts as a substitute for matching or ledger verification.

The packaged durability gate exercises a real PostgreSQL stop and restart, HTTP 503 handling and an accepted reconciliation run's eventual completion. [Verification and commands](STATUS.md)

## Backlog, retries and quarantine

Inspect queue counts and oldest pending age in the authenticated [observability deployment](design/observability.md). Compare receipt and terminal rates over the same time interval. In a single hot tenant, additional workers can spend time waiting for the same tenant lock. Check database activity around advisory locks and inspect existing queue claim evidence before changing worker or batch settings.

Distinguish waiting for prerequisites, retryable storage failures and quarantined business failures. Inspect source identity, related movement, amount, currency and event chronology. Correct a producer mistake using an authorized new event and documented related reference. A fresh transport identity alone does not create a fresh economic effect. Use administrator redrive only after addressing the cause. Capture the idempotency key and original reason. Consult the API contract for the scope and current redrive endpoint.

## Investigation and adjustments

Before approving a resolution, inspect the tenant, exact decision and policy version, source evidence and affected ledger balances. Re-read after a 409. A new receipt can invalidate the proposed evidence. The maker and reviewer must use separate identities. A release changes ownership only. A shortfall reversal posts a new linked same-currency compensation. Inspect the original journal, the two new lines and both final account balances. [Governance and accounting](adr/0012-allocation-release-and-shortfall-reversal.md)

## Credentials

Use signed-only intake when exercising tenant- and source-specific authentication. Keep producer secrets out of logs, command histories and version control. Provision a separate replacement ID, move the producer, and revoke the old ID. Verify the old ID fails and the rotated producer uses the same event identities for retries. HTTP 409 for nonce reuse differs from authorization failure. An unsupported currency is rejected before receipt or posting. [Signing protocol](adr/0013-signed-ingestion.md)

## Backup and restore

Use the [separate-cluster restore drill](evidence/2026-12-08-off-cluster-restore.md) on a retained, quiescent synthetic fixture. Pass `-OffCluster`, an isolated subnet and a free loopback API port. Compose initializes a fresh cluster with replacement credentials and the checked-in role policy. The script checks the transferred archive, 27 table counts and digests, runtime TCP authorization and eight SQL invariants. It starts the API and worker against the restored database and checks an original completed receipt through the API.

The [same-cluster drill](evidence/2026-12-08-logical-restore.md) remains available for a smaller role-preserving check. Keep the archive and destination disposable and record the target project. The verified exercise uses one host and a quiescent snapshot. Point-in-time recovery, off-host redundancy and production recovery objectives still require separate evidence.

## Large-workload resource exhaustion

Record Windows free disk, WSL free memory, workload checksum and observed queue state. Preserve failed work and logs. Stop adding new input if the host approaches capacity. A run qualifies only when every expected event reaches terminal status, the independent canonical digest agrees and all SQL checks are zero. Do not alter fsync or synchronous commit to obtain a passing timing.
