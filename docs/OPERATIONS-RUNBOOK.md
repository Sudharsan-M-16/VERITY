# Local operations runbook

## V2 site triage

Use [V2 rehearsal](PERSISTENT-DEPLOYMENT.md#v2-rehearsal) for Ash or Willow. A 429 with `QUEUE_PRESSURE` and `Retry-After: 2` means the new delivery was refused. Preserve the original event identity and payload, wait at least two seconds and use a fresh signature for the retry. The fixture client bounds retries to five per row and 60 for the batch. Unknown outcomes require receipt reconciliation. A changed payload under the same identity can produce a conflict.

Check `queue` and service health before raising any limit. Distinguish ready or retry work, contention deferrals, and prerequisites waiting for evidence. Look at the age of the oldest work and both API metrics. A zero current queue is compatible with an earlier refusal. Repeated integrity failures require investigation before redrive. Preserve the correlation ID, ledger and receipt history. Never reset the database to clear a backlog. See [failure handling](v2/engineering.md#reproductions-and-decisions).

## Commercial console triage

Use the [site and browser procedure](PERSISTENT-DEPLOYMENT.md). The commercial rehearsal is **verity-larch**. Preserve Spruce, Orchid and all retained sites. In a terminal at the product root check the target before acting.

```powershell
.\scripts\site.ps1 verity-larch status
.\scripts\site.ps1 verity-larch logs
.\scripts\site.ps1 verity-larch evidence
.\scripts\site.ps1 verity-larch health -ProductRehearsal
```

| Observation | Check and response |
|---|---|
| Site stopped | A health failure is expected while stopped. Verify the pinned image, trust store, storage, free ports and last maintenance outcome. Resume with `serve -ProductRehearsal` in the foreground. Never recreate a volume to fix a missing mount. |
| No activity bars, balances still present | Check UTC window, dates of effective journals and posted cutoff. Compare the daily table. The retained product cohort ends on 14 December 2026. Later windows may be empty. |
| Difference remains after classification | Compare matching reason, case version, operator review and actual journals. An approved classification alone cannot alter bank cash. |
| Submission result unknown or evidence changed | Refresh the specific receipt, current proposal, decision history or run. Check audit references before attempting the operation again. A lost response does not undo a commit. |
| Empty queue or broken scrape | Check snapshot readiness and scrape timestamps first. [The storage interruption](product/evidence/a963029-regression.json) kept the API scrape at 1 while the database snapshot became 0 and the counts became unavailable. Do not treat this as a drained queue. |
| One API or the identity provider unavailable | Inspect each target and the site journal before recovery. [The peer rehearsal](product/evidence/a963029-site.json) served a pinned report on the primary. It did not move arbitrary traffic automatically. Recheck login, worker and rule status before resuming. |
| Browser trust warning or stale enrolment | Stop sign-in. Compare the live site and the independently verified CA, profile and system time. Use the dedicated profile for the current CA. Do not accept an exception. |

Record redacted status, action, revision, timing, effect and verification. Preserve failed results. Supplier review, external notification and escalation authority are separate from a green panel. The detailed procedures below apply to the named profile in each section.

## Persistent site incidents

Use the [site controller](PERSISTENT-DEPLOYMENT.md) from the checked-out worktree. Start with `status`, `logs` and `evidence` for the **named** site. Use `health` for signed release, storage, identity and dashboard checks. The controller journal in the private site directory contains only the command name, outcome, times and target revision or retry members. Keep raw service logs private. `logs` examines the last 100 lines per service. It reports counts by severity, grouping PANIC with FATAL, WARNING with WARN and LOG with INFO. OTHER includes stack continuations and lines without a recognized severity. These are line counts, not incident counts. If a command returns busy, wait for the maintenance action or first `Ready` to finish before retrying. One-time missing migration tables during first Keycloak initialization and the worked stale shortfall rejection appeared as database errors on this host. Check the time and operation before interpreting counts. Repeated errors or failed readiness require investigation.

| Signal | Operator action and criterion for resumption |
|---|---|
| WSL resumed, services missing | Verify host headroom and `status`. Run `serve` explicitly. It holds the Linux session open, validates both databases, runs migrations and checks identity before accepting readiness. No Docker member may auto-start after daemon restart. If the controller exits, inspect the reason before restarting. Never manually promote a restored clone. |
| `VerityIdentityUnavailable` | Verify identitydb health, Keycloak startup, management HTTPS on the private network, issuer metadata and certificate dates. Do not change MFA or bypass TLS. Require the issuer, `check`, two API scrapes and the identity scrape to recover. Local firing and clearing do not establish notification delivery. |
| `VerityMissingApiInstance` or `VerityScrapeUnavailable` | Verify both configured targets, host memory, the monitor secret mount and CA. Compare API health and scrape health independently. A failed scrape is not an empty queue. Resolve the cause, require both queue snapshot gauges at one, then compare a retained receipt. |
| Worker absent or oldest ready work rising | Check PostgreSQL sessions and queue age. The foreground controller retries a failed non-storage member at most three times per container. It refuses storage outages and memory exhaustion. Investigate locks, resource limits or an incomplete migration before restarting explicitly. Check receipt, decision and journal counts after drainage. |
| Backup interrupted or free space low | Suspend new admissions, inspect both Windows and Linux free space, preserve incomplete sets, verify the latest good pair, and arrange more approved space. No pruning, WAL removal or backup expiry. A missing recovery key blocks verification. Follow [paired recovery](site-backup.md). |
| Install or rotation rejected | A failed first installation may leave a private `.SITE-incomplete-*` directory. Preserve it. Confirm there is no live deployment under the name before retrying the corrected input. A conflicting repeat install or failed certificate preflight leaves active services unchanged. Check `status` and `health`. Complete any existing `rewrap` before the next wrapping rotation. |
| Material mismatch or rejected release | Keep the site stopped. Verify the intended site, signer enrollment, revocations and image IDs. For an interrupted rotation compare the private `rotation-*` set and its previous manifest. Preserve both complete generations. Recover the generation matching the database wrapping IDs and the corresponding trust anchor before restarting. Never rewrite the manifest to legitimize unknown bytes. |
| Fixed-cutoff, receipt or journal mismatch | Freeze changes and preserve both manifests, source and recovery targets. Compare the [reference fixtures](EXTERNAL-REPRODUCTION.md#offline-financial-check) and exact cutoffs. Escalate to accounting and engineering before accepting more work. |

For the original queue, pool, quarantine and discrepancy rules use [Prometheus triage](#prometheus-triage). The site adds two rules without changing the disposable dashboard and alert profile. `snapshot` uses a planned outage. Coordinate on-call expectations rather than suppressing alerts or bypassing readiness.

## Interpreting the latest recovery checks

For 3630245 compare [the monitored interruption](evidence/3630245-local.json) with [the pressure and restore drill](evidence/3630245-recovery.json). A missing queue snapshot is unknown. Check database health before retrying unchanged requests. Verify the original receipt, queue drain, report cutoff and journal invariants before resuming normal intake. During rollback compare the CSV fingerprint separately from totals. Only the original 0b11d3d rollback lacks the field. Preserve the source and stop on any other missing or changed digest.

## Worker loss and WSL lifetime

Use the [controlled tenant drill](RESEARCH.md#worker-interruption-under-backlog) only with a generated disposable profile. Inspect worker-loss.json for a confirmed non-OOM process exit. Verify individual tenant progress, unchanged economic digests, completed projections and every SQL check. A successful drain with a missing worker is degraded service. Restore the intended worker count before accepting normal capacity. If progress stalls, check locks, SyncRep and database availability before redrive. Preserve failed profiles separately.

For storage 503s during local verification, first distinguish planned outage injection from unplanned container exit. Inspect the generated database container's exit time, status and OOM flag without dumping configuration or secrets. scripts/wsl-lifetime.ps1 keeps one WSL command alive while the Windows gate runs. If that process exits unexpectedly, retain the failure and start a fresh unique run. Do not interpret a manually restarted partial suite as a release pass.

## Prometheus triage

December 12, 2026 local drill from 878e0e4 with the monitoring overlay changes. Run `sh scripts/check-alerts.sh --outage` under Fedora WSL. The pinned Prometheus 3.16.0 config validated four rules and three synthetic test groups passed nine alert assertions including suppression and resolution. A real server reported `VerityScrapeUnavailable` firing for api:8080 at poll 15 (five-second sleep per poll). Local log `.local/alert-outage-3.log`. Initial promtool storage failed under a read-only root. A 64 MiB noexec tmpfs fixed test storage. The first live mount failed because Docker could not create the password mount under a read-only directory. An intermediate mount change omitted the test fixture. The final script mounts the whole directory only during rule tests and individual files for the server.

Use `sh scripts/check-alerts.sh` from the repository root in Fedora WSL. Add `--outage` for a real isolated Prometheus without an API, no published ports and a bounded temporary data directory. This intentionally produces a firing scrape alert. No pager is configured. The thresholds below are proposed local detection policies. They do not establish a production availability or latency objective.

| Signal | Trigger | Action and recovery evidence |
| --- | --- | --- |
| VerityScrapeUnavailable | Target down or job absent for 1 minute | Check API health and target discovery. Verify the monitor role, password mount and scrape path without printing credentials. Expect up=1 and resumed samples. |
| VerityQueueSnapshotUnavailable | Healthy scrape without successful queue snapshot for 1 minute | Inspect datasource availability, grants, refresh task and pool waits. Treat queue counts as unknown. Confirm snapshot_up=1 before relying on age. |
| VerityQueueDelayed | Oldest READY or due RETRY receipt over 120 seconds for 2 minutes | Compare worker progress, database locks and SyncRep waits. Check replication before increasing worker count. Never weaken synchronous commit to drain faster. Confirm falling age, receipt completion and SQL invariants. |
| VerityQuarantinedWork | At least one quarantined item for 1 minute | Preserve failure evidence and isolate the cause. Require an authorized recovery path. Do not edit ledger rows or invent replacement identities. Verify journal counts after replay. |

If correctness is uncertain, pause new admission, preserve receipts and escalate to the database and financial owners. Reconcile before resumption. Snapshot gauges cover shared state. Alert once per job using the maximum across healthy observers. Scrape failures remain per target. On fa79a57, [queue gauges](../src/main/java/com/verity/monitoring/QueueMetrics.java) invalidate the last sample on a failed refresh. At scrape time they also expire a stalled refresh at the greater of one minute or four refresh intervals, measured from the start of the previous successful sample. The default interval is 15 seconds. Check `verity_queue_snapshot_up` and treat `NaN` as unknown. The alert has its own one-minute hold.

The [local monitoring run](evidence/fa79a57-financial.json) checked eight rules and eight dashboard panels. With PostgreSQL stopped, the API scrape stayed up, the snapshot went down and the alert was observed firing at 90.781 seconds into the interruption check. On restart it was clear 12.141 seconds into the recovery check. These poll offsets include evaluation delays. Require the original 291 completions, matching historical export and the three new journals from five fresh events before closing that drill. For a different fixture use its own pre-outage baseline and known new posting. The [other four warning rules](#admission-and-financial-warning-triage) cover admission, pool waits, retries and financial conflicts.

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

For the current local candidate, follow [restore and roll back the walkthrough](EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough) on the stopped 14-event demo. The harness starts only its database for the copy, checks for changes and stops it again. Keep the donor, archive and restored target distinct. A successful restore requires matching table inventories, counts and row digests, stable original receipt IDs, unchanged prior journals, an identical fixed-cutoff report and fresh postings. The [recorded drill](evidence/fa79a57-financial.json) compared 44 tables including 14 receipts and 10 journals. Application rollback and return used the same schema. Treat an unexpected schema change or comparison failure as a stop condition. Keep the donor and all evidence and investigate before resuming writers.

The earlier [separate-cluster drill](evidence/2026-12-08-off-cluster-restore.md) used 27 named tables. The [restore script](../scripts/verify-postgres-restore.ps1) now requires those names and includes every public table in the inventory comparison. Use `-OffCluster`, an isolated subnet and a free loopback port. The script checks the archive, starts the restored API and worker, and checks receipt continuity. The [1dc04c9 restore](evidence/1dc04c9-restore.json) covered 44 tables. The [same-cluster drill](evidence/2026-12-08-logical-restore.md) is a smaller role-preserving check.

All of these exercises share a physical host. The [historical recovery drill](evidence/2026-12-12-recovery-drill.md) separately exercised timeline changes and point-in-time recovery. Independent host loss and production recovery objectives still need their own evidence.

### A changed report during download

Record the tenant, cutoff and displayed totals. If the console withholds a changed CSV, refresh that report at the original cutoff and check the new preview against posted evidence before downloading again. A transaction that commits between requests can change what is visible even with the same cutoff. Preserve any earlier export. For a persistent mismatch retain both observations and escalate to the financial owner. See the [report contract](design/integrity-reporting.md).

## Large-workload resource exhaustion

Record Windows free disk, WSL free memory, workload checksum and observed queue state. Preserve failed work and logs. Stop adding new input if the host approaches capacity. A run qualifies only when every expected event reaches terminal status, the independent canonical digest agrees and all SQL checks are zero. Do not alter fsync or synchronous commit to obtain a passing timing.

### Collector pressure during backlog

Check PostgreSQL temporary block writes by statement and poll count before changing worker settings. [Replay procedure](RESEARCH.md#reverse-order-and-spill-diagnosis) is for a stopped synthetic volume only. Compare the root plan counter once, as nested node counters overlap. Record effective memory, hash batches, actual block size, database delta and available host memory. When memory is constrained, stop new synthetic admission and preserve the existing queue. Keep durability enabled. Drain and verify every receipt, digest, projection and invariant. Escalate incomplete or quarantined work instead of counting a negative probe as success. The optional probe still performs a final full count. No global work_mem change is authorized by this experiment.

## Active storage errors

For compatibility event intake distinguish 503 STORAGE_UNAVAILABLE from tenant denial (403), identity conflict (409) and oversize (413). Record correlation ID, client timestamps and the last acknowledged receipt. An interrupted commit has an unknown outcome. Preserve original source identity and bytes. For signed producers use a fresh nonce and signature. Check readiness and database connection failures before retrying with bounded backoff. Never generate new economic identities on retry. Batch items commit separately, so reconcile every item after an ambiguous response. Escalate changed receipt IDs or conflicting bytes immediately and suspend the affected producer.

[Measured local drill](RESEARCH.md#active-storage-outage) used at most six incremental waits of 1 to 6 seconds per request, only for the expected 503. Candidate drill objectives for the same 1k fixture and seven-second hold are readiness within 15 s from stop, a confirmed retry within 20 s of first storage rejection per tenant and zero missing acknowledged work. Measure from the same clocks. Require all work DONE, matching independent financial and ownership evidence and zero invariant counts before accepting recovery. A finite pass cannot establish an availability SLO. Avoid synchronized retries at production scale. Monitor pending age and quarantine separately from READY depth.

## Recovery health and retention

For the PostgreSQL 18 synchronous drill only, use the operator connection on the current primary. Run from Fedora WSL. Never grant server file access to an API role.

```sh
docker exec -i "$primary" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity < verify/recovery-health.sql
docker exec "$primary" df -P /var/lib/postgresql
docker exec "$primary" gosu postgres pg_verifybackup /var/lib/postgresql/backup
```

The manifest path is specific to the drill. Its modification time is a freshness hint. Verify contents separately and retain the external receipt record. A timestamp alone cannot establish restorability. The thresholds in verify/recovery_drill.py apply to this local fixture and do not initiate failover, pruning or privilege changes.

| Signal | Proposed trigger | Operator response and clear condition |
|---|---|---|
| NO_SYNC_PEER or SYNC_WAIT | No synchronous streaming peer or a sampled blocked commit | Pause producers and inspect both nodes. Avoid weakening synchronous commit. Fence before promotion. Clear after peer return, no waiting commits and receipt reconciliation. |
| REPLAY_BEHIND | Unknown replay position with a peer or gap above 16 MiB | Check replay and WAL storage. Repeat the sample before making a capacity decision. Require replay through the last recorded acknowledged LSN. |
| ARCHIVE_UNHEALTHY | Archiving disabled, latest archive action failed or oldest ready segment above 60 seconds | Inspect archiver logs, permissions and destination space. Confirm the missing segment and history files arrived intact before closing. Quiet periods do not require a segment every minute. |
| BACKUP_MISSING_OR_STALE | Missing, future or over 24-hour-old backup manifest | Halt expiry. Verify a fresh physical backup and exercise restoration through an actual posting. Keep the preceding known-good chain. |
| STORAGE_PRESSURE | At least 85% of the data filesystem in use | Stop new synthetic loads, examine WAL growth, slots, replication and archive backlog. Check the underlying host separately. Restore headroom before resuming. |

For a proposed daily rotation keep at least two independently verified restore chains. Record system identifier, timeline, start/end LSN, timestamp, archive checksum inventory, legal hold, latest restore result and external receipt checkpoint for each chain. Retain all WAL and timeline history required by either chain or any slower replica. Incomplete inventory, missing history, mismatched system identifier or failed restore blocks expiry. Never remove files from pg_wal manually. No deletion or unattended expiry is enabled. [Measured drill](evidence/5debe80-recovery.log) sampled a blocked synchronous commit and its recovery, without exercising a production pager.

### Read-only rotation review

Run `Get-Content -Raw inventory.json | python -m verify.retention` from the repository root. [Fixture and negative controls](../verify/test_retention.py) define the JSON shape. To reproduce without a cluster use

```powershell
python -c "from verify.test_retention import fixture; import time,json; print(json.dumps(fixture(int(time.time()))))" | python -m verify.retention
```

The synthetic result retains base0 and base1 and lists base2 for operator review. All WAL stays protected. Each epoch is UTC Unix seconds. Supply SHA-256 values for distinct verified backup manifests, external receipt checkpoints, required archives determined during verified recovery and independently observed archive files. Attest inventory completeness, archive health, replication health and restore results only after checking the drill outputs. The planner compares declared sets and trusts those attestations. It cannot infer missing dependencies omitted from both inventories or prove physical independence. Any hold blocks the entire proposal. Treat any error as a stop. There is no delete command or automated expiry.

### Admission and financial warning triage

Use `sh scripts/check-alerts.sh` in Fedora WSL with the pinned Prometheus image present. Local fixtures test inactive, firing and cleared states. Each warning aggregates by job, with a one-minute hold. Confirm scrape and snapshot health before interpreting a cleared condition. Missing series are not proof of recovery.

| Warning | Investigation and resolution |
|---|---|
| VerityAdmissionUnavailable | Inspect the 503 count for ingest POSTs and database readiness. Slow senders. Preserve the payload and identity after ambiguous results. Reconcile receipts and verify recovery by posting synthetic evidence. |
| VerityPoolWaiting | Check Hikari pending, active and maximum counts and transaction waits. Inspect acquisition timer sum divided by count over the same window, excluding zero-count windows. Resolve blockers before resuming pressure. Confirm no pending callers and check retry drainage. |
| VerityRetryPending | Review RETRY work, failure cause and oldest pending age. Restore the affected dependency and confirm eventual completion or explicit quarantine. Redrive only after authorized review. |
| VerityFinancialConflict | Inspect ECONOMIC_CONFLICT and INVALID_LIFECYCLE evidence under the appropriate tenant and policy. Preserve historic decisions. Escalate persistent records to financial review. Historical records can keep the warning active even after a later decision. Never delete evidence to clear an alarm. |

These warnings do not page external responders. Queue quarantine, delayed work and scrape failure retain their existing rules. Monitor backup and replica readiness separately using the recovery probes above.

[Local recovery drill 128](evidence/2026-12-14-service-pair/recovery.txt) on the fresh derivative exercised missing backup, synchronous wait and return to a healthy sample. Failover through posting took 13.824 seconds. Twelve groups of eight SQL checks passed. [Acquisition sample](evidence/2026-12-14-service-pair/metric-samples.txt) in a separate monitoring smoke recorded 62 acquisitions totaling 0.002687424 seconds (mean 0.04335 ms), maximum 0.578361 ms, zero pending at scrape. These are light-load observations. See [installation and fallback](EXTERNAL-REPRODUCTION.md#rebuild-the-patched-service-pair).

### Monitoring replay for c562bde

Use a fresh subnet, ports and the matching prebuilt images. From the repository root run these commands separately and require exit zero for each.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.142.0/24 -ApiPort 58442 -GrafanaPort 53442 -ApplicationImage sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -GrafanaImage sha256:7581712963cdbe541bc37ccfde0279f04872c5c56a0a2190f165c32536be3eb5
wsl.exe -d FedoraLinux-42 -- sh scripts/check-alerts.sh
```

[Trial 142](evidence/c562bde-monitoring.json) verified the running service IDs, 14 queue completions and one adjustment in Prometheus, eight Grafana panels, denied auditor scrape and eight SQL checks. Promtool found eight rules and the fixture passed. On mismatch verify image IDs, scrape health, grants and the configured target before diagnosing backlog. Never copy the credential file into evidence.

### Recovery and pressure replay at a313455

Use the [prerequisites and pins](STATUS.md) in an isolated checkout with the original c562bde rollback image and the seed 52 dominant fixture. Reserve unused network ranges. Run one command at a time and check each exit code. Substitute the newly generated workload directory before evidence collection. The collector requires the Linux Docker CLI. Trial 165's Windows invocation failed with WinError 2 before collection and succeeded in Fedora using the same retained database.

```powershell
wsl.exe -d FedoraLinux-42 -- python3 -u verify/recovery_drill.py 89dbb39551211d5c6b99b4054922266e779512c7 sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 10.96.166.0/24 sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.165.0/24 -HttpPort 58465 -Workers 2 -Clients 16 -WorkerBatch 8 -HttpBatch 1 -PoolPressure -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 -ReleaseRevision 89dbb39551211d5c6b99b4054922266e779512c7 -ReleaseImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
wsl.exe -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-4c3482825b-workload .local/enterprise-dominant-1k
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.168.0/24 -ApiPort 58468 -GrafanaPort 53168 -ApplicationImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:7fba35fb105d2e0124f0cc0a8e413794ca7bb626a2db688c5c053c046d5e1642 -GrafanaImage sha256:1d085cd22dc2165426e2f444c8be6149f4d45e5fa6d06b27d931227494d15c1d
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.169.0/24 -ApiPort 58469 -GrafanaPort 53169 -ApplicationImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59 -GrafanaImage sha256:ba79aed8212af653590cc7dde1beece7cf475c4c1fc8051c0fffe772b7a8d0c5
```

For a logical restore substitute a running, disposable console database from the browser trial for the recorded source. Keep its data and the restore volume.
```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-postgres-restore.ps1 -Container verity-console-8d5377d303-db-1 -OffCluster -NetworkSubnet 10.96.167.0/24 -HttpPort 58467 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -ApplicationImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618
```

If SYNC_WAIT remains after the standby returns, inspect replication state, replay gap and waiting backends. The receipt response does not establish that posting has committed. The drill polls for one synchronous peer and no waiters for at most 80 seconds plus probe execution. Treat timeout as a failed gate. Keep synchronous commits enabled and verify both copies against the expected journals before resuming.
