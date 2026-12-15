# Release gates

[Commercial evidence](product/verification.md) is separate from the original persistent profile. Independent human review, supplier outcomes and production authority remain [open](RESIDUAL-WORK.md).

## Commercial application gate

Use the [frozen acceptance conditions](product/ACCEPTANCE_MATRIX.md) and [command ledger](product/verification.md). Bind each result to the application, image, site configuration and verification checkout separately.

1. In a fresh copy run the [portable and PostgreSQL procedures](EXTERNAL-REPRODUCTION.md#commercial-checkout). Confirm the master digest, 63 operations, test counts with no unexpected skips, independent fixture results and expected model counterexamples. Preserve test output before another run.
2. Require artifact, archive, BOM and nested library identity with an explicitly enrolled key. Compare the font and static asset hashes. The rehearsal key is ineligible for production authorization.
3. Use an isolated site for the [signed case](DEMO.md#persistent-walkthrough), browser journeys, role-specific decisions, exact receipt identities, cutoff fingerprints, layout, access and [performance checks](product/performance.md). Retain any failures and corrections. A simulated browser response establishes only the display path.
4. Verify service health and continuity through restart, application interruption and both signed version steps. Treat changed schema, backup format, database image or recovery compatibility as a trigger for restoration drills. [Earlier paired restores](evidence/persistent-site.md) have only the unchanged scope documented in the [verification ledger](product/verification.md).
5. Run `python -B verify/product/check_evidence.py` and `python -B -m verify.outgoing eb001ec7a5958740f5b260e0be0432352d35ad1c` on the clean branch while that is the reviewed publication base. A changed upstream revision requires a new comparison. An outgoing check confers no publication authority.
6. Hold unconditional V29 pending [remaining decisions](RESIDUAL-WORK.md). Earlier deployments, supplier checks, solo publication and local signatures cannot provide external review or new hosted results.

The persistent gate below describes the original full installation and maintenance cycle. Apply its affected checks on a change. Preserve all historical runs.

## Persistent deployment gate

Start at [installation](PERSISTENT-DEPLOYMENT.md) with a previously unused name and address block and separate trusted artifacts. Require every command to return zero unless a rejection is the expected outcome. Use a private Linux directory for records. First verify that an empty enrollment cannot deploy the application and that missing mandatory material prevents startup in the new fixture. Do not alter credentials on a populated deployment for this check.

1. Require `install` and `validate`, then `serve` and `health`. Verify the images, two TLS APIs, migration exit, worker session, dashboards and actual scrapes.
2. Execute `smoke`, `governance`, `qualify` and `audit`. Record a `mark` while quiescent. Check `history` after `stop` and `serve`, then after `recreate`. Require identical receipts, decisions, identities, files, grants, volume metadata and three original scrape timestamps. Exercise `alert-drill` during a planned interruption and confirm recovery.
3. Verify a paired `snapshot`. Stop the original site. Follow [combined restoration](site-backup.md) into a different project. Require exact table summaries, fresh journals and another successful auditor session on restored data. Return to the source and compare the original mark.
4. Use `plan` and the two signed targets for compatible application rollback and upgrade. Recheck `history`, `smoke` and `audit`. Test monitor, wrapping and local TLS replacement. Check the old monitor credential and superseded trust root are rejected. Take another checkpoint after these deliberate changes. Keep the earlier backup and all prior key generations.
5. Record `status`, `logs`, `evidence` and the results of the [regression commands](EXTERNAL-REPRODUCTION.md). Use `stop`, verify no target is running and check the outgoing history from the actual published reference. Review the [executed observations](evidence/persistent-site.md) before drawing conclusions.

Run the [Firefox workflow](PERSISTENT-DEPLOYMENT.md#optional-browser-qualification) after `smoke` while the original references are on the first page. The following Fedora check uses the pinned local Prometheus executable and no service network. It retains the exited helper. Require SUCCESS for both rule suites.

```bash
image=$(python3 -c 'import json;print(json.load(open("docs/evidence/3630245-local.json"))["images"]["prometheus"])')
docker run --name "verity-rules-$(date +%s)" --pull=never --network=none --read-only \
  --cap-drop=ALL --memory=256m --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777 \
  -v "$PWD/infra/monitoring:/etc/prometheus:ro" -w /etc/prometheus \
  --entrypoint /bin/promtool "$image" test rules alerts.test.yml site-alerts.test.yml
```

This gate does not authorize hosted deployment, set up an independent approver or replace upstream remediation.

## Integrated gate on 3630245

[Regression and recovery](RELEASE-CANDIDATE.md) passed locally. Keep release approval on hold for the [supplier dispositions](RESIDUAL-WORK.md) and independent gates. Follow the [current reproduction sequence](EXTERNAL-REPRODUCTION.md#integrated-candidate-checks). Earlier sections describe their named artifacts only.

## Financial qualification on fa79a57

The [manifest](RELEASE-CANDIDATE.md) records the tested image, verification tree and local decision. The [reproduction procedure](EXTERNAL-REPRODUCTION.md) separates four checks so a reviewer can distinguish new observations from archived results.

1. From the full evidence tree, run `python -m verify.financial_reproduction` without Docker. Require exact inputs, allocations, balances, projections, receipt samples and the recorded digest. This checks synthetic exports against the oracle.
2. Use a fresh archive for `-FinancialFixturesOnly -Durability -DatabaseVerify`. Require all 24 named database methods, positive unit counts, zero skips, exact seed 81 state and eight zero counts. The original full launcher remains mandatory for a combined release.
3. Run the business browser and monitoring fixture. Require the same cutoff and CSV fingerprint across restart, the unavailable snapshot alert during interruption, successful new posting and all eight SQL results.
4. Run the portable demo and its logical rollback drill on separate fresh projects. Require identical table manifests before application startup, original receipts and historical totals throughout, and new matching financial effects through both transitions.

**Global gate pending.** Reconcile the [excluded conditions](RESIDUAL-WORK.md) first. Then run the combined release procedures with the final artifacts, including full suites, identity staging, dependency review, image inventory, signing, exposure review and any recovery checks invalidated by a change. Each native command must succeed. A failed, skipped or missing required check keeps its gate open. Historical hosted and production limitations remain.

## December 12 Enterprise requalification

From 927090a with policy preview and harness changes, using PowerShell 7 and the local Windows Java 21 toolchain. [Tenant results](RESEARCH.md) and stricter oracle checks were committed in c67b072. Windows logs under .local stay untracked.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
./scripts/verify-console.ps1 -NetworkSubnet 10.96.50.0/24 -HttpPort 58350
./scripts/verify-console.ps1 -NetworkSubnet 10.96.51.0/24 -HttpPort 58351 -OidcPort 58352 -PeerPort 58353 -Staging
./scripts/check-models.ps1
$env:JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2'
./scripts/verify-local.ps1 -NetworkSubnet 10.96.55.0/24 -DbPort 55555 -HttpPort 58355 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
```

* Edge passed the policy regression in verity-console-02d83d94ab. Edits, invalid limit 101, an earlier response delivered across an edit and a simulated HTTP 503 all invalidated the publish action. PostgreSQL retained version 1 until a fresh preview published version 2 with limit 10. Maker 403, foreign lookup 404, five denied writes, CSV and eight SQL checks passed. Log brow-50.log.
* Run 54 used the same local command with subnet 10.96.54.0/24 and ports 55554 and 58354. Six unit tests passed. The disposable database exited cleanly during Maven, without an OOM kill. After manual restart, integration ended with 9 failures and 12 errors among 43 tests. Retain reg-54.log. The runner had no WSL lifetime guard. Run 55 held a dedicated process through all Windows stages without external keepalive. All 6 unit and 43 PostgreSQL tests passed with no failures, errors or skips. The packaged gate observed outage 503 and stable receipts after restart. It verified 73 events, 20 payments, 4 payouts, 49 journals and eight zero-count SQL checks. Logs reg-55.log and verity-check-516f4a15fc. Python passed 23 tests before the FX fixture extension.
* TLC 1.8.0 matched the pinned jar hash. ReceiptWorker, ShortfallPosting, PayoutReview, MovementOwnership, AllocationRelease and CompensatingReversal passed with 1741, 29, 62, 98, 11 and 3 distinct states respectively. Six corresponding mutations each returned 12 with their designated invariant violation. Logs models-a1f95e7690. These bounded results apply to the existing abstractions in verify/formal, without claims about browser state or FX.
* Hardened Edge fixture verity-console-dcedc7925b passed. Both APIs verified read-only mounts and absent credential environment variables. The four app containers passed runtime checks. The browser verified privileged MFA, certificate, cross-instance sessions and logout, maker and CSRF denial (403), tenant denial (404), grant revocation, retired key denial (401) and two key rewraps. All 16 SQL counts were zero. Log brow-51.log. Local fixture PKI and identity provider only.

| Gate | Evidence required |
| --- | --- |
| V14 | Historical reports exclude later receipts, processing and decisions. PostgreSQL tests verify read snapshots, tenant scope, response bounds and exports. Scoped runs require durable identity, pinned policy, bounded execution and recovery. |
| V15 | PostgreSQL verifies payment review, manual release, shortfall reversal, populated schema V17 backfill and automatic reacquisition by independent workers. Independent fixtures and earlier model mutations cover the scoped accounting and ownership controls. [Evidence](STATUS.md) |
| V16 | Local signed single-event intake verifies raw signatures, nonce concurrency, revocation, rotation, role boundaries and safe unsupported-currency rejection. Current supported currency is INR. FX requires a separate accounting policy gate. [Evidence](STATUS.md) |
| V17 | Match oracle output across each measured release workload, preserve negative results and report actual resources and variance. Bounded formal checks require a deliberate mutation. |
| V18 | Verify disposable backup/restore, security role constraints, bounded metrics, Compose and CI-equivalent tests. Hosted execution requires authorization and zero additional cost. |
| V19 | Audit every mandatory requirement against reproducible evidence and publish only with authorization. Retain original PRD bytes and explicitly track deferred optional work. |
| Enterprise V22–V24 | [Local release and recovery evidence](evidence/2026-12-12-recovery-drill.md) covers compatible rollback, manual promotion and physical restore. Hosted approval, broader failover scenarios and backup custody remain open. |
| Enterprise V25 | [Signed statement](design/contracts.md#synthetic-bank-credit-csv-v1) passed for INR. Require independent currency, FX, rounding and compensation fixtures before expanding financial policy. |
| Enterprise V26 | [1k, 10k and 100k profiles, skewed tenants and worker loss](RESEARCH.md) passed. Repetitions under sustained skew, overload and backpressure remain open. |
| Enterprise V27 | [Local rules and scrape failure](OPERATIONS-RUNBOOK.md#prometheus-triage) passed. Alert delivery, backup freshness, replication telemetry, security review and service objectives remain open. |
| Enterprise V28–V29 | [Independent review](EXTERNAL-REPRODUCTION.md) pending. No final Enterprise release while mandatory gates remain open. |

At every checkpoint reconcile the matrix, scorecard, status and claims with actual test counts and exact commands. Commit locally with the PRD byte hash unchanged. Record the tested revision and state any execution gaps.

### Shortfall reversal browser gate

On 5fedd4d plus the console changes run PowerShell 7 `./scripts/verify-console.ps1 -NetworkSubnet 10.96.65.0/24 -HttpPort 58365`. [Edge and PostgreSQL evidence](evidence/2026-12-12-reversal.json) from verity-console-ed900a9107. Run 64 passed the initial reversal. Run 65 added direct API denial, replay and post-reversal CSV checks. Both passed eight SQL invariants each. Case entry by Enter focuses the case heading. Independent analyst and reviewer posted one linked 10 paise reversal, debit receivable and credit expense. Original four journals plus one reversal after retry. Receivable 90 to 100, expense 10 to 0, bank 90 unchanged. Maker 403, foreign read 404 and same approval retry 200. The original CSV assertions remain. Synthetic Basic fixture only for this new flow.

### Enterprise local candidate 0ac8f83

[Reproduction and gate results](RELEASE-CANDIDATE.md) cover V20 reversal, V21 two-instance identity, V22 local artifact and policy checks, V27 inventory and V29 local regression. [V25 fixture limits](adr/0014-cross-currency-review.md), [V26 reverse-order results](RESEARCH.md#reverse-order-and-spill-diagnosis) and [external gates](EXTERNAL-REPRODUCTION.md#candidate-evaluation-handoff) remain separately qualified. No hosted or off-host release claim.

### Allocation browser verification

PowerShell 7 `./scripts/verify-console.ps1 -NetworkSubnet 10.96.68.0/24 -HttpPort 58370` on 1c4b144 plus console changes, fixture verity-console-8b8d359d9b. [Real Edge and PostgreSQL results](evidence/2026-12-12-allocations.json). A 40+60 split matched 100. A second eligible solution forced ambiguity. Stale, ambiguous and competing approvals each returned 409. Both ownership actions rejected maker-role writes and foreign reads and accepted reviewer replay. The entire journal and line digest stayed unchanged before and after each ownership action. After reversal of one bank receipt, replacement and closure, historical reads returned MANUAL, no ownership and AUTOMATIC. The five journals refer to the separate shortfall test before additional ingestion. Eight zero SQL counts. These browser checks exercise serialized conflicts. The Java suite separately covers races.

### V26 replay qualification at fb80887

[Seven finite replay trials](RESEARCH.md#replay-and-congestion-under-skewed-admission) VERIFIED_LOCALLY with bench/multitenant.py, bench/tenant_evidence.py and bench/compare_replay.py. Fourteen tenant histories matched. The tests reject changed receipt identities, financial or ownership digests, missing controls and incorrect transport counts. Long-duration fairness and server overload protection remain open.

## Replay restart and release exit codes

2026-12-13, application inputs at 62a759e unchanged from 02475ae. PowerShell 7, Java 21, PostgreSQL 18.7 with fsync and synchronous commit on. From repository root in Windows PowerShell run in a child shell (last line exits).

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
$env:JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2'
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.87.0/24 -DbPort 55587 -HttpPort 58387 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify *> .local/enterprise-gate-87.log; exit $LASTEXITCODE
```

Exit 0, .local/enterprise-gate-87.log. Six unit and 43 PostgreSQL tests with zero errors, failures or skips. Outage retry returned 503 STORAGE_UNAVAILABLE. Accepted scoped run completed after restart and persistent receipt identities and financial effects survived. Separate smoke verified 73 receipts, 20 projections, four payouts, 49 journals, eight zero counts, digest 869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108. This is separate from the seven paced trials in RESEARCH.

The earlier combined wrapper exit 1 remains unexplained. A new checked PowerShell entry point verifies matching workflow and verifier inputs and checks each WSL process exit independently. Run .local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local-provenance.ps1 -Revision 02475ae against the retained local image. Exit 0, two policy accepts, six rejections, ephemeral signature and reproducibility checks passed including stranger and modified inventory rejection. 219 components including 79 nested jars. BOM SHA-256 e6537c978bf26bd071a368d8e5040e431796a38ff9aeaa5b9d35eadb2568471f at .local/provenance-EjwIrl0K/bom.json. Same command with 62a759e intentionally missing image exited 1 after policy passed. Logs .local/policy-02475ae.log and .local/policy-62a759e.log. No new image built or trusted signer established.

Offline comparison previously accepted four isolated edits to aggregate rate, invariant output, done count and duplicate count. All four now rejected. The seven saved reports passed the comparison command in RESEARCH. Python discovery passed all 36 tests with no skips. Consistency checks cannot detect all coordinated edits.

V26 [50/s paired evidence](RESEARCH.md#lower-rate-paired-replay-trial) at 940eab5. Two independently verified finite trials, 16 zero invariant counts. Control outer shell exit anomaly retained. Long soak pending.

V26/V27/V29 local evidence at [e876d26](RELEASE-CANDIDATE.md#enterprise-storage-recovery-candidate). [Active storage outage](RESEARCH.md#active-storage-outage) recovered 3650 receipts with eight zero checks after 22 storage rejections. Six size-limit checks passed. Remaining limits include sustained overload, queue admission policy, external security review and host loss.

V21/V22/V27 VERIFIED_LOCALLY for [two-instance gate 96](RELEASE-CANDIDATE.md#two-instance-staging-follow-up) on 98c547e with e876d26 application inputs. Sixteen zero counts, three invalid signed claim cases rejected separately. Maven OSV 79 mapped, zero matches. External assessment pending.

V26 [dependency timing](RESEARCH.md#prerequisite-timing) VERIFIED_LOCALLY for retained trials 88, 89 and 91. Arrival gaps explain both low-rate smaller-tenant tails. No inference of starvation freedom.

V26 [trial 97](RESEARCH.md#half-rate-check) VERIFIED_LOCALLY at 4dd99bd. Half-rate timing prediction held, 3650 completed and eight zero counts. No sustained overload guarantee.

## Candidate 59b7160

[Reproduction and artifact identity](RELEASE-CANDIDATE.md#enterprise-local-qualification-candidate-59b7160) and [gate extracts](evidence/2026-12-13-59b7160-local.json) supersede older counts for this candidate. VERIFIED_LOCALLY for V20/V21 financial and identity browser paths with immutable image ID checks, 51 Java and 39 Python tests, 32 zero SQL results, six formal passes and six detected faults. V22/V27 package triage checked 149 predicates, 22 installed package updates and no remaining matches in that scope. V29 remains partial. Other service images, long-duration overload safeguards and broader security coverage remain open. External reviews, protected hosted approval, true host loss and owner defence remain unverified.

V27 [database triage](design/security-and-boundaries.md#gate-102-database-image) on gate 102. 95 source versions queried, 160 potential matches. Eleven simulated updates remain uninstalled. PGDG and remediation open.

## Database package regression, 13 December 2026

[Candidate and reproduction](design/security-and-boundaries.md#gate-103-database-candidate) on application 59b7160. Gate 103 exited zero with 8 unit and 43 integration tests, zero failures, errors or skips, restart and 73 accepted events, 49 journals, 4 payouts and 20 payment projections matching the original seed 81 digest. Gates 104 and 106 passed financial governance and two-instance identity with release IDs checked. SQL checks returned zero violations in all 32 application checks, 32 physical/logical comparison checks and 96 recovery checks. These include repeated checks of the same properties. Recovery 105 passed fencing, replacement standby, interrupted controller, timeline and damage tests, rollback and new posting in the same-host topology. Failover through posting took 14.625 s in this trial. Historical 13.706 s remains separate.

## Monitoring regression

[107?110](design/security-and-boundaries.md#monitoring-image-review) retained one failed poll and three subsequent successful runs. Each success verified 14 DONE events, one adjustment, eight Grafana panels, auditor scrape denial and eight zero-violation SQL checks. Promtool fixtures passed on both versions. Application 59b7160 Resolute triage reproduced the original report exactly. Python discovery passed 39 tests.

## Batch gate 111

On ed21667 plus the VerityPostgresIT additions committed with this entry, verity-check-268de76aae used the [database candidate](evidence/2026-12-13-postgres-candidate.json). With JDK 21 and MAVEN_ARGS set to -Dit.test=VerityPostgresIT#ndjson* in a separate process, scripts/verify-local.ps1 -NetworkSubnet 10.96.111.0/24 -DbPort 55611 -DatabaseImage $db exited zero. Eight units and three selected integration tests passed without skips, including two new cases. A 64-row 1 MiB batch with a 64 KiB first row produced 64 journals. One extra byte at either boundary and invalid monetary forms were rejected before any prefix receipt. A second-row SQLSTATE 40001 injected by trigger returned 503. The first committed receipt posted once. Exact retry preserved its ID and posted only the missing effect. This simulates a transaction failure, separate from the historical live shutdown.

## Outgoing tree inspection

At 89527d9 the expanded verify/release_tree.py scan covered all 16 commits after 5b315bb, including 441 tip entries. Zero findings. The original scanner found eight of 17 synthetic markers. Added environment variants, backups, database headers, JWT forms and literal service credentials. The initial service pattern crossed lines between blank assignments in .env.example. Restricting it to horizontal whitespace and testing both blank values and CRLF credentials fixed that false positive. All 39 Python tests passed. This is a heuristic tree scan, excluding untracked data, commit messages and semantic identification of personal information.

V26 pilot harness from 8a8d69a - PowerShell parsed and 40 Python tests passed including malformed pilot profiles. Require real database evidence before acceptance.

[Pilot 112](RESEARCH.md#sustained-dominant-workload-at-10k) passed independent recheck and financial integrity at 624353e. Collector changes passed Python discovery 40/40 and the WSL recheck. The 250/s target was not sustained.

Gate 113 at 8b99f0b passed 36,500 events, both oracles, eight SQL checks and stopped-volume recheck. Python discovery passed 41 tests with zero failures or skips. [Details](RESEARCH.md#matched-lower-pace).

## Case history pagination

Gate 114, verity-console-4abd7cdc73, on the console changes in this commit. scripts/verify-console.ps1 -NetworkSubnet 10.96.114.0/24 -HttpPort 58417 exited zero, Edge workflow passed and eight SQL checks returned zero. Previously 25 decisions hid notes and proposals indefinitely, and a subsequent page did not update reversal evidence. The console requests one lookahead record and renders at most 25 per page. It waits for the final page before enabling evidence-bound writes. verify/console-browser.cjs built a real case through ingestion, verified 24, 25 and 26 rows, activated More history by keyboard and checked the version of the resulting saved note. No API or accounting change.

[Recovery 116](evidence/5debe80-recovery.log) on 5debe80 and the patched PostgreSQL derivative verified the 59b7160 rollback path, 12 sets of eight SQL invariants, 14.111 seconds through posting and three successful PITR paths. The read-only monitor observed a missing backup, peer loss and a waiting synchronous commit. Both healthy samples reported zero replay gap. The fault observation itself adds time to the standby interruption.

Gates 115?120 on application 5debe80 passed. [Exact commands and evidence](RELEASE-CANDIDATE.md) cover signed inventory, 8 release policies, 8 Java unit and 45 PostgreSQL integration tests, restart with durable replay, 20 independent projections, 49 journals, 4 payouts, long case history, identity staging, 32 SQL checks and six TLC models with six detected faults. Recovery 116 added 96 SQL checks. All wrappers exited zero. No hosted workflow was dispatched.

V24-A passed synthetic retention tests in the 44-test Python discovery run after evidence commit 02f8d6b. No automatic archive expiry is permitted. See [runbook](OPERATIONS-RUNBOOK.md#read-only-rotation-review).

V26-A passed the bounded stock-pool fault and stopped-database recheck at d6a88b6. See [trial 123](RESEARCH.md#bounded-connection-pressure-at-d6a88b6).

V25-A passed both fixture checks and ten mutation checks on 1bb5c42. Reproduction is in [candidate](RELEASE-CANDIDATE.md). Run the independent verifier only on fresh exports or the preserved pair.

V27-A local rule fixture passed with eight rules on the pinned Prometheus image using `sh scripts/check-alerts.sh`. Live observation of all alert inputs remains open.

V22-D and V27-A [local evidence](evidence/2026-12-14-service-pair/) includes fresh and fallback service IDs, package checksums, successful scrape and same-host recovery. V22 advisory coverage remains open.

V20-A gates 134 and 135 passed on 5debe80 and the service-pair database. [Output](evidence/route-session-checks.json) includes 24 zero SQL counts. Stage 134 changed only one isolated session's timestamps to simulate 901 seconds of inactivity after verifying the configured 900-second interval. Both nodes returned HTTP 401 with independent cookie snapshots. This was not a 15-minute wall-clock soak. Gate 135 verified access at all 63 declared operations. Two are intentionally public in the fixture, one requires producer signing and one accepts all authenticated roles. All 59 remaining operations also denied a disallowed role. These tests use synthetic absent IDs and empty JSON, so they do not establish business validation or ownership on every route.

## Rebuild c562bde

See [gate commands and results](RELEASE-CANDIDATE.md#v29-decision-for-build-c562bde). Browser and identity qualify the rebuilt image within the recorded fixture. Deployment approval remains withheld pending [residual review](RESIDUAL-WORK.md).

The pagination extension must produce nine live rows before its acceptance. Use [the continuation command](STATUS.md). A green Node harness test alone cannot satisfy this condition.

### Local checkpoint 89dbb39

See [candidate](RELEASE-CANDIDATE.md), [expanded browser and identity](evidence/89dbb39-pagination.json) and [remaining gates](RESIDUAL-WORK.md). Automated checks passed in their stated configurations. V29 release approval is withheld pending remaining local work. External review, off-host restore, hosted protection and trusted signing remain separate.
