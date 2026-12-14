## 1dc04c9 local qualification

Use the prerequisite setup below. Recorded local commands require Fedora WSL Docker, JDK 21, the seed 52 fixture and retained immutable images. Substitute inspected IDs for independent rebuilds and report differences. Reserve free networks and ports. Run sequentially, checking each exit. Substitute the new workload directory for collection. Start only the disposable console database from the new browser run for the final restore command and stop that same source afterwards. Use the matching container name. Never restore over a retained source.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
wsl.exe -d FedoraLinux-42 -- sh scripts/build-local-release.sh 1dc04c93800aaf9acc27e25399e3cf56ea79acbc
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.186.0/24 -DbPort 55686 -HttpPort 58486 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local-provenance.ps1 -Revision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.188.0/24 -HttpPort 58488 -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.189.0/24 -HttpPort 58502 -OidcPort 58503 -PeerPort 58504 -Staging -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/check-models.ps1
wsl.exe -d FedoraLinux-42 -- python3 -u verify/recovery_drill.py 1dc04c93800aaf9acc27e25399e3cf56ea79acbc sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 10.96.191.0/24 sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.190.0/24 -HttpPort 58490 -Workers 2 -Clients 16 -WorkerBatch 8 -HttpBatch 1 -PoolPressure -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
wsl.exe -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-4c4789cc0b-workload .local/enterprise-dominant-1k
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.193.0/24 -ApiPort 58493 -GrafanaPort 53193 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:7fba35fb105d2e0124f0cc0a8e413794ca7bb626a2db688c5c053c046d5e1642 -GrafanaImage sha256:1d085cd22dc2165426e2f444c8be6149f4d45e5fa6d06b27d931227494d15c1d
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.194.0/24 -ApiPort 58494 -GrafanaPort 53194 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59 -GrafanaImage sha256:ba79aed8212af653590cc7dde1beece7cf475c4c1fc8051c0fffe772b7a8d0c5
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-postgres-restore.ps1 -Container verity-console-dd9091a914-db-1 -OffCluster -NetworkSubnet 10.96.192.0/24 -HttpPort 58492 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443
python -m unittest discover -s verify -p "test_*.py"
python -m verify.api_matrix
python -m verify.governance_mutations docs/evidence/2026-12-14-governance
node --test verify/test-console-pagination.cjs
```

Compare to [expected results](RELEASE-CANDIDATE.md). Independent reproduction remains pending.

# External reproduction

### Reviewer tasks for tenant scheduling and policy usability

Follow [the tenant experiment](RESEARCH.md) using clean inputs. Record the raw workload checksums, number of worker processes, completion gaps, workload order, per-tenant digests and all deviations. Compare one worker, two workers and the worker-loss case without assuming a particular ordering. Explain how changes in receipt arrival times affect fairness conclusions.

Using synthetic data, ask an administrator to preview limit 9, edit to 10 and explain which version could be published. Ask a separate reviewer to locate the evidence supporting a decision, inspect the audit trail and export the report. Record task completion time, assistance needed, mistakes, inaccessible controls and proposed corrections. Preserve disagreement and consented notes without recording credentials. No participant results have been recorded.

## Enterprise recovery and bank evidence worksheet

Record reviewer identity, review date, source SHA, image IDs, available storage and independent expected results before running. Keep credentials, raw backups and signer private keys out of reports. Leave review pending until a second person records their own findings.

1. Rebuild the two pinned revisions using the [recovery commands](evidence/2026-12-12-recovery-drill.md). Compare archive hashes before interpreting image differences. Repeat the release policy and provenance checks. Explain why accepting a disposable signer cannot authorize a release.
2. Predict journal totals from the capture inputs before running the recovery harness. Record fork LSN, history, chosen timestamp, excluded receipt, duplicate count, failover and restore times. Confirm negative restores exited with the expected class of error. Compare raw output against the [reference run](evidence/2026-12-12-timeline.log).
3. For a genuine off-host trial, use two separately authorized physical hosts. On the first host preserve a verified base, both WAL directories with history, the selected cutoff, independent expected IDs and amounts, checksums, role inventory and required historical keys. Encrypt backups, transfer over an approved private channel and keep decryption credentials separate. Verify the manifest and pg_verifybackup on the second host while isolated from the first. Start timing at declared service loss. Reuse the restore settings from verify/recovery_drill.py with a fresh destination, writing only to copies. Fence the original before enabling any new writer. Confirm target, privileges, authorized reads, exact journal lines, all SQL invariants, replay and a new synthetic posting. Stop timing at verified service recovery. Report every missing acknowledged ID separately from deliberate exclusions. Do not connect divergent branches.
4. Run the [bank fixture](design/contracts.md#synthetic-bank-credit-csv-v1). Independently derive both journal lines per record. Record disagreements, unexpected permissions, setup obstacles and any corrections needed. Record a separate verdict per test with artifacts, assumptions and residual risks.

Off-host execution, independent engineering review and accounting sign-off remain pending.

Use a clean local copy, Windows PowerShell 7, Java 21, Python 3.12, and Fedora WSL with working Docker Compose. Commands operate on synthetic data and create uniquely named disposable projects. Select unused loopback ports and Docker subnets if the documented defaults are occupied.

## Reproduce the base gate

```powershell
java -version
python --version
wsl -d FedoraLinux-42 -- docker compose version
git rev-parse HEAD
Get-FileHash docs/MASTER_PRD.md
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json > $null
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.28.0/24 -DbPort 55484 -HttpPort 58146 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
```

Set `JAVA_HOME` to the Java 21 installation before executing the PowerShell verifier. The signed-ingestion release at `a15250b` passed 49 Java tests, and 14 Python tests were observed after the V17 verifier additions. Maven must execute the PostgreSQL integration tests. Inspect the reported skipped count. The complete smoke should verify 73 source events, four payouts, and 49 journals, with eight zero-count SQL checks.

## Verify the financial controls independently

```powershell
python verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
```

Check that payout release left the original journal export byte-for-byte equivalent at the line level. The reversal fixture should restore zero processor receivable and shortfall expense while retaining 100 minor units of cash and the linked original journal. The historical run fixture should retain the original policy and evidence after late input.

## Reproduce scale evidence

Follow the [1,000-payment](evidence/2026-12-07-v17-1k.md) and [10,000-payment](evidence/2026-12-07-v17-10k.md) commands. Preserve input hashes, exact worker settings, durability settings, and measured revision. Compare canonical digests before interpreting performance. Verify the observed `canonical.json` independently with `verify/disk_workload_oracle.py` and verify all exact-reference rows with `verify/compare_payments.py`. Both disk-backed checks need scratch storage in the evidence directory. Timings vary with hardware and instrumentation.

## Formal negative controls

Follow the [TLC instructions](../verify/formal/README.md). Check the allocation-release, shortfall-reversal, and versioned-review configurations, then run their deliberate mutations. The expected mutation exit is 12, accompanied by the named invariant violation. A successful normal run records the generated and distinct state counts.

## Troubleshooting and reviewer record

Check Docker health and available host storage before large tests. A passing unit-only Maven build does not establish database correctness. If a port or subnet is occupied, select another unused value and record it. Keep any failed test logs and workload reports. Treat partial admission, partial drain, a checksum discrepancy or any nonzero invariant as a failed scale gate.

An external reviewer should record the revision, command, environment, counts, checksums, and any failures. Independent human reproduction and the project owner's interview exercises remain pending.

### Candidate evaluation handoff

1. Owner supplies a read-only local Git bundle containing the [candidate and evidence](RELEASE-CANDIDATE.md) to an authorized reviewer. Verify the full application SHA, master checksum and archive input hash. Use fresh synthetic credentials and a disposable cluster. Retain the actual image ID, inventory differences, logs and every failed assertion. Do not reuse the fixture signing identity.
2. For a separately authorized hosted rehearsal the repository administrator must protect main, restrict verity-release to protected branches, require an independent reviewer and prevent self-review. Record redacted rules and the protected head SHA. The previous environment lookup returned 404. Confirm effective permissions and zero additional cost before any dispatch. A separate approver checks the exact revision and artifacts. Abort if the branch moved. Record URL, approver role, tested SHA and result. A workflow check alone does not deploy anything.
3. A qualified independent assessor records scope and exclusions, checks current advisories against the inventory and reviews tenant boundaries, key custody, browser sessions, authorization, replay and restore privileges using synthetic fixtures. Record control, test identity, expected and actual behavior, redacted evidence, severity, owner and retest. Preserve dissent. No external evaluation has been recorded here.
4. A separate operator performs the off-host procedure above. A representative user follows the [reversal exercise](DEMO.md#reverse-a-synthetic-shortfall) without assistance. Record task time, errors and any assistance separately. External reproduction, usability and owner defence remain pending.

## Owner actions before any public update

1. Record the exact local candidate and evidence HEAD. Run git remote get-url verity and git ls-remote verity refs/heads/main. Expect Sudharsan-M-16/VERITY. Avoid origin. Fetch main from verity, require git merge-base --is-ancestor verity/main HEAD to exit zero and inspect every outgoing commit. Verify the master checksum and run python verify/release_tree.py on each outgoing revision. Review generated files and diffs manually. Stop on divergence or exposure.
2. In repository settings restrict main against force updates and deletions. Require independent review and the verified check name after observing an authorized run. Existing ci.yml is callable or manual. A required check without a matching PR trigger can block merges. Confirm the check is available for the exact revision before enforcing it. Configure verity-release for protected branches with a distinct required reviewer and prevent self-review. Record the actual rule responses and any unavailable features.
3. Check workflow triggers, runner, quota and spending limits. Require separate authorization for publication and hosted execution. If authorized and permitted by protections, use only a fast-forward to main through verity or the required reviewed merge process. Compare the resulting SHA with a separate git ls-remote lookup. Do not bypass reviews. Keep execution local whenever incremental cost is uncertain.
4. For an authorized approval rehearsal, dispatch release.yml on protected main. Capture URL, exact SHA, reviewer, job exits, artifacts and elapsed time. It records approval only. Deployment requires separate authorization, a trusted signer, protected credentials, independent signature verification and the [rollback procedure](design/enterprise-staging.md).
5. Assign independent people to the engineering, accounting, security and usability worksheets above. Schedule an independent host and record the restore result. The owner demonstrates a failure diagnosis and defends the transaction boundaries without assistance. None of these steps is attested by this checklist.

## Rebuild the patched service pair

Use a clean LF checkout, Linux amd64, Fedora WSL with Docker BuildKit, network access to the pinned registries and signed apt repositories, and the release application built per [candidate](RELEASE-CANDIDATE.md). The wrappers require PowerShell 7. Do not use a retained cluster. Run the following from the repository root in WSL.

```sh
sh scripts/build-service-pair.sh
sh scripts/check-alerts.sh
```

Keep the printed .local/service-pair directory. Both builds use --pull and --no-cache. Base manifests use SHA-256 and apt verifies signed release metadata. The database uses live Debian security with exact pins, so missing packages must stop the build. Grafana uses the dated Ubuntu snapshot. Review changes to base digest, keyrings, repository date and full package lists before changing the [expected inventories](evidence/2026-12-14-service-pair/). Columns are binary, binary version, source and source version. A new local Docker ID can differ even for an identical list. Do not trust a checksum shipped alongside a directory from an unknown party. Review the source revision first.

In PowerShell replace the directory and reviewed application image ID with the local results. Use unused ports. Check each exit.

```powershell
$pair='.local/service-pair.vko6CYTF'
$db=(Get-Content "$pair/postgres.id" -Raw).Trim()
$grafana=(Get-Content "$pair/grafana.id" -Raw).Trim()
pwsh -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.127.0/24 -ApiPort 58427 -GrafanaPort 53427 -ApplicationImage sha256:da2b4c9cbf4f0e841825d455de80bdfd23b91405bcc53f49490dfb278286f54b -DatabaseImage $db -GrafanaImage $grafana
```

The wrapper pins each image by ID, uses never-pull for these services, checks actual running identities and stops the isolated project. Expect 14 completions, one adjustment, eight panels, auditor denial and eight zero SQL counts. Inspect images.txt, metric-samples.txt and sql-invariants.txt locally. Keep monitor-password private. A missing required series or changed image identity fails the fixture.

Build the 59b7160 rollback image too before running the recovery command from the candidate document with the newly inspected database ID. Use an unused recovery subnet. For service rollback rerun the smoke on a fresh project using the previously reviewed pair of IDs. For populated recovery first fence writers, preserve the original data and verify a compatible restore on an isolated volume with receipt and posting checks. Never point a downgraded image at a retained volume. Neither script publishes images. Redistribution needs license and notice review.

### Audit the unpublished range

Start in a clean checkout. Compare `git remote get-url verity` with https://github.com/Sudharsan-M-16/VERITY.git and `git ls-remote verity refs/heads/main` with the approved baseline. Run `python -m verify.outgoing 95b0fe217d06039aeedec70bf1d1c5210360ea2e` while that remains the published SHA. A changed base requires renewed ancestry and range review. This checks every included Git tree for the patterns and structural limits in verify/release_tree.py plus relative inline Markdown file targets in the checkout. It does not check external URLs, fragments, commit messages or all personal data. Privately review findings by tree position. Never publish flagged material.

Reproduce the [rebuilt application](RELEASE-CANDIDATE.md#v29-decision-for-build-c562bde) from a checkout containing the later test harness. Verify its metadata against [the BOM](evidence/c562bde-bom.json) and preserve outputs separately. References to 5debe80 elsewhere describe the earlier controls.
