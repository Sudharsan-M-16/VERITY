# VERITY V2.1 handoff

**V2.1 was published at [`eab9fd7`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50129586939).** The [candidate record](RELEASE-CANDIDATE.md#v21-local-evaluation) identifies the tested builds. The [published review follow-up](review-closure/RESULTS.md) on `codex/verity-review-closure` adds admission, retry and verification changes. PR #7 merged at `304adad`. Both hosted runs passed 242 tests and 51 comparisons. The latest JAR remains unsigned. See [source licensing and release status](source-release/README.md). Production authorization remains open.

- Open `demo/index.html` from disk or [verify a fresh copy](EXTERNAL-REPRODUCTION.md#v21-local-checkout). Leave all sites stopped for offline review.
- For live synthetic data follow [the Maple guide](PERSISTENT-DEPLOYMENT.md#v21-on-the-qualified-host). Maple, Cedar and recovery containers were stopped with data retained. Never overlap Maple with Willow.
- Review [the scope](v21/ACCEPTANCE.md), [measured comparison](v21/PERFORMANCE.md), [resumption record](v21/CHECKPOINT.md) and [external decisions](RESIDUAL-WORK.md#v21-release-holds). Preserve evidence and use a new target for any future rehearsal.

## Earlier V2 handoff

**Local evaluation complete.** Branch `codex/verity-v2` in the dedicated `VERITY-v2` checkout starts at `592048054b42455322231d1e7dc6c21722f4af31`. No further engineering or publication is requested in this handoff. No V2 release has been published. Unconditional V29 acceptance and production authorization remain withheld.

- **Open the demo** from the checkout root with `Start-Process (Resolve-Path .\demo\index.html).Path`. Keep the four files together. The [walkthrough](v2/engineering.md#try-the-offline-review) covers the split, missing bank evidence, overlapping debits, linked returns and CSV semantics.
- **Use the existing signed installation** only when needed. [Ash and Willow](PERSISTENT-DEPLOYMENT.md#v2-rehearsal) were both stopped and disarmed after testing. Leave them stopped for offline review. Retain both databases, monitoring history, trust records and backups.
- **Verify the result.** Application `f474653`, site scripts `acefe38`, offline replay `c7f8315` and evidence `6b91728` are separate identities. [223 applicable tests](v2/qualification.json) passed. The [decision record](v2/engineering.md) explains evidence reuse and failed attempts. Use `git log -1 --format=%H -- docs/STATUS.md` for this handoff revision.
- **Inspect the outgoing range** from the clean worktree with `python -B -m verify.outgoing 592048054b42455322231d1e7dc6c21722f4af31`. This checks tracked trees and local Markdown targets only. See [remaining decisions](RESIDUAL-WORK.md) before considering any change of scope.

## Earlier commercial product handoff

[Commercial run and revisions](product/verification.md) · [Resume record](product/CHECKPOINT.md) · [Scope and results](product/ACCEPTANCE_MATRIX.md) · [Operator guide](PERSISTENT-DEPLOYMENT.md) · [Decisions still open](RESIDUAL-WORK.md)

Use `codex/commercial-product` in the dedicated `VERITY-product` worktree, with published parent `eb001ec7a5958740f5b260e0be0432352d35ad1c`. The commercial application is `a963029569ceab2876c5d3e03f8fcd8d977dca9e` with site configuration `89f63627739f155520755a23fcf69dff6849a9af`. The retained rehearsal site is **Larch**. Both commercial qualification sites are stopped. No changes to owner sites, publication, hosted jobs or production settings are authorized.

**LOCALLY_COMPLETE** for the commercial branch on a single host with synthetic INR. The [clean build](product/verification.md#clean-source-and-package-comparison) passed 190 tests with zero failures or skips. The [matrix](product/ACCEPTANCE_MATRIX.md) retains two protected rows, 39 verified locally and five groups with [15 outstanding decisions](RESIDUAL-WORK.md). No mandatory local implementation remains. V29 release acceptance and production permission are withheld. Use `git rev-parse HEAD` for the handoff commit and [start Larch](PERSISTENT-DEPLOYMENT.md) only for a supervised rehearsal.

## Historical record

The dated entries below are original statements for their named revisions. Their previous next actions, site selectors, hosted baseline and test counts are superseded for the commercial branch.

## Persistent site handoff

Published parent `9535cbb582b8d3bba8c9a818fcb6e25d89958be6`. Local worktree `VERITY-persistent`, branch `codex/persistent`. Controller and verification `c9bb9a51159b74878fd0024fb9bcfbb78991e22a`. The application remains `3630245de3f773c0ed251a48c5421bb66f04a205`. Resolve this documentation commit with `git log -1 --format=%H -- docs/STATUS.md`. The original working tree retains the owner's staged record and seven untracked files. Master PRD SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

[Persistent local qualification passed](evidence/persistent-site.md). Two installations, three paired backups, four same-host restore drills, signed image rollback and return, real Firefox, local alarms and 177 distinct regression tests. Both sites are stopped with data intact. Read the [operating guide](PERSISTENT-DEPLOYMENT.md) before running `.\scripts\site.ps1 verity-spruce serve -Rehearsal`. No new hosted execution, publication or expenditure. Full V29 remains on hold for [supplier and external gates](RESIDUAL-WORK.md#persistent-deployment-decision). Audit the clean branch with `python -B -m verify.outgoing 9535cbb582b8d3bba8c9a818fcb6e25d89958be6` while that is the published reference.

The [owner's hosted, financial and monitoring evidence](evidence/owner-9535cbb.md) applies to the earlier published revision. Prior next steps, former publication baselines and superseded qualification counts below are historical.

## Integrated regression through 62a8f5e

Started at a76affe08f26bb9053b3e46e92a7033d3538bcee on codex/verity-core. [Candidate and evidence](RELEASE-CANDIDATE.md) pin application and infrastructure 3630245, verification 6d41529 and observations 62a8f5e. The integrated regression passed. V29 and publication remain withheld for the [open conditions](RESIDUAL-WORK.md). The earlier scoped decisions below are historical.

The first pressure collection rejected a dirty workspace. Only the clean 5444388 run contributes measurements. A clean checkout then exposed the dashboard CRLF observation mismatch. afc9d65 reconstructed that exact encoding. Logical restore first matched all 44 tables but failed on rollback because both versions now supply a CSV hash. The verifier compared that extra field with a digest-free reference. 6d41529 checks the fingerprint separately, requiring it on modern targets. A fresh destination passed. The original failed trials and source volumes remain local.

Keep the staged owner record and seven untracked assessment files separate. To audit the final committed tree, clone locally into an unused directory and run `python -B -m verify.outgoing 95b0fe217d06039aeedec70bf1d1c5210360ea2e` there. Resolve the documentation SHA with `git log -1 --format=%H -- docs/STATUS.md`. No push or hosted workflow has been requested for this candidate. Next supplier refresh starts with `sh verify/debian_candidates.sh` in Fedora WSL after reviewing its prerequisites and the [identity and monitoring records](RESIDUAL-WORK.md#program-requirements).

## Local financial qualification on fa79a57

Started at `0b11d3d775b340a517a60f0af9fcb800100391b7` on `codex/verity-core`. Cached `verity/main` is `95b0fe217d06039aeedec70bf1d1c5210360ea2e`. No publication, hosted run or additional expenditure. The original [master PRD](MASTER_PRD.md) has SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Resolve the latest local checkpoint with `git log -1 --format=%H -- docs/STATUS.md`. Older next steps below belong to their original revisions.

[Scoped results](evidence/fa79a57-financial.json) distinguish the owner's 143 tests on 0b11d3d from the rebuilt application `fa79a57903805060b926f9da59424b091baf7d2f` on infrastructure dbb7240. The financial harness at e648696 ran 7 unit and 24 PostgreSQL tests, including upgrades, concurrent posting and interrupted work. The seed 81 oracle matched 73 receipts, 49 journals, 20 payments and four payouts. The browser fixture at 19c1e34 checked both populated approval lists, long histories, exact paise, reversal parents, historical exports and an interrupted dashboard. A clean portable demo at 1b6b676 retained 14 events across stop and start. Six checks of database state, including three recovery stages, each returned eight zero counts. In the [walkthrough restore](EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough) at f570aaa all 44 table counts and row digests matched, and each of 16 journals survived or was verified on posting. The earlier trial reused a filename for two results. The retained rerun uses separate files and verifies both manifests again before passing. The 63-route matrix was refreshed after the reporting changes.

Evidence commit `89362ac5a02f8582d63cc50314dacca0534f1d1e` was reproduced from a full Git archive in `.local/replay-5d743b7b1c/`. Windows and Fedora WSL returned the same digest with `python -m verify.financial_reproduction` (use `python3` in Fedora). Windows also passed `python -m verify.api_matrix` and the [10 selected Python checks](EXTERNAL-REPRODUCTION.md#scoped-financial-regression) without skips. A preliminary partial archive omitted `compose.yml` and could not load the recovery tests. Use the complete tree for offline verification. The smaller archive in the Maven instructions is for the build and its own fixtures only.

Retain the original staged manual record and seven separate assessment files. Local evidence directories include `.local/manual-qualification-0b11d3d/`, `.local/nonsecurity-0b11d3d-1214/`, `.local/verity-business-0d832f8e46/` and `.local/verity-demo-wWamE0rc/`. The restore rerun is in `.local/verity-report-8d13bc708b/`. Keep raw artifacts private. No owner Git identity was configured. The owner record remains staged and the seven assessment files remain untracked. V29 stays open. Next, after separate assessment is authorized, resolve the outstanding V20-A and V22 conditions before [combined qualification](RELEASE-GATES.md). [Acceptance register](RESIDUAL-WORK.md) · [Release manifest](RELEASE-CANDIDATE.md)

## Historical checkpoint after e8bc0c1

Start 8da788345574f3a86f0d827eb0b83904d8b42824. Branch codex/verity-core. Published verity/main 95b0fe217d06039aeedec70bf1d1c5210360ea2e. [Candidate 1dc04c9](RELEASE-CANDIDATE.md) supersedes earlier checkpoints below. V29 open. No publication. Resolve the checkpoint commit with `git log -1 --format=%H -- docs/STATUS.md`. Original PRD SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378.

Authenticated POST probes caught missing run and redrive headers returning 403 at 89dbb39. Fixed in c9e123d. Five affected Maven plugin versions were replaced at 1dc04c9. [Build review](design/security-and-boundaries.md#build-plugin-remediation-at-1dc04c9). Browser and identity passed. The sequential runner stopped with code 31 before models when only 1,627,144 KiB were available. The lowest observed staging sample was 712,248 KiB. Fresh preflight found 16 logical CPUs, 8,958,208 KiB Windows available, 170 GB free on C, 15,038 MiB WSL available, 798 GiB WSL disk free. Resumed at models and completed remaining drills separately. Do not start the million-payment run.

[Five open workstreams](RESIDUAL-WORK.md). Next test OIDC-only operator list, grant and revoke invalid UUIDs, malformed bodies and duplicate grants with active CSRF using verify/operator-oidc-browser.cjs. Assert grant state unchanged. Run `python -m verify.api_matrix` then the staging command in [reproduction](EXTERNAL-REPRODUCTION.md) with fresh ports and headroom. No need to repeat unchanged pressure or recovery tests for harness-only changes.

## Qualification checkpoint after f426a8d

Start 8da788345574f3a86f0d827eb0b83904d8b42824. Branch codex/verity-core, published verity/main 95b0fe217d06039aeedec70bf1d1c5210360ea2e. Candidate and service pins below. Recovery harness a313455. Release exports 23ba0d4, additional pagination 4d3ad8d, identity assessment f426a8d. Preserve all prior images and volumes. Local only.

Python 74, Java unit 8, PostgreSQL 45, Node pagination 6 passed, no failure or skip. Both governance exports and ten mutation controls passed. [Pressure and recovery](RESEARCH.md#89dbb39-recovery-and-pressure-harness-a313455), [manifest](RELEASE-CANDIDATE.md), [image limitations](design/security-and-boundaries.md) and [register](RESIDUAL-WORK.md). V29 remains open. Five workstreams contain unfinished tasks. The earlier continuation commands are historical. For populated approval and key pages, trial 171 needed two visible proposal records, 175 caught a UTF-8 edit error, 176 and 172 passed with the correct exact heading and 24 zero-violation SQL checks. Windows available memory reached 970,480 KiB during staging. Recheck headroom. Use fresh resources.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.176.0/24 -HttpPort 58476 -ReleaseRevision 89dbb39551211d5c6b99b4054922266e779512c7 -ReleaseImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.172.0/24 -HttpPort 58472 -OidcPort 58473 -PeerPort 58474 -Staging -ReleaseRevision 89dbb39551211d5c6b99b4054922266e779512c7 -ReleaseImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
python -m verify.governance_mutations docs/evidence/2026-12-14-governance
python -m verify.outgoing 95b0fe217d06039aeedec70bf1d1c5210360ea2e
```

Next V20-A test authenticated malformed writes and missing Idempotency-Key at ScopedRunController. Check that request binding fails before durable effects. Keep the expanded browser fixture. Rerun only impacted gates.

## V29 continuation from 8da7883 on codex/verity-core

Local candidate 89dbb39551211d5c6b99b4054922266e779512c7 on infrastructure dbb72405a6164b1e4e033ebb43e70819df429c07. Keep c562bde for rollback. Entries below for earlier builds are historical. No publication or hosted execution.

Trial 143 below exposed HTTP 403 on authenticated overflow. The scoped fix f429cd5 passed trial 144. Wider checks in trial 159 reproduced six more 403 errors on malformed typed inputs outside that scope. Shared binding advice now returns a sanitized 400 and leaves security and transaction handling separate. [Trial 160](evidence/89dbb39-browser.json) passed 55 tenant and input checks including 15 invalid inputs, nine pagination paths, access checks, browser governance and eight SQL invariants. Python 63/63, Node pagination 6/6 and API matrix 63 matched. Fresh preflight before build found 16 logical CPUs, 6,542,500 KiB available Windows memory, 175,640,272,896 free bytes on C and 15,044 MiB available in Fedora WSL with 804 GiB free and no active containers. Recheck before each demanding run.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
python -m verify.api_matrix
python -m unittest discover -s verify -p "test_*.py"
node --test verify/test-console-pagination.cjs
wsl.exe -d FedoraLinux-42 -- sh scripts/build-local-release.sh 89dbb39551211d5c6b99b4054922266e779512c7
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.160.0/24 -HttpPort 58460 -ReleaseRevision 89dbb39551211d5c6b99b4054922266e779512c7 -ReleaseImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.161.0/24 -DbPort 55661 -HttpPort 58461 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.162.0/24 -HttpPort 58462 -OidcPort 58463 -PeerPort 58464 -Staging -ReleaseRevision 89dbb39551211d5c6b99b4054922266e779512c7 -ReleaseImage sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
```

Run sequentially with unused ports and subnets. Verify the actual build ID before using these local pins.

## Continuation after ffdca2c

Same branch, published base, service pins and c562bde build as below. Local code and evidence only. OpenAPI and [matrix](API-COVERAGE.md) now declare the observed access denials and typed pagination errors. [PGDG verification](evidence/pgdg-review.json), [Debian OSV](evidence/debian-crosscheck.json) and [action fingerprints](evidence/action-bundle-review.json) supersede earlier gaps only as described in the [security record](design/security-and-boundaries.md). Remaining five AI_EXECUTABLE groups are in the [register](RESIDUAL-WORK.md).

Latest offline results were 63 matched operations, 57 Python tests, ten detected governance mutations and five Node harness tests including four faults. New pagination probes are pending live execution. WSL was stopped and physical memory available fluctuated from about 1.1 to 2.1 GiB before startup. Earlier staging reached 566,996 KiB free. Preserve user workloads and wait for headroom. After a fresh preflight use a free subnet and port, JDK 21 and the verified service images.

```powershell
node --test verify/test-console-pagination.cjs
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.143.0/24 -HttpPort 58443 -ReleaseRevision c562bde245b452cac729c389105601f32b953547 -ReleaseImage sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
if ($LASTEXITCODE) { throw "Check browser evidence" }
```

Inspect browser.json pagination for nine results, six continuation checks and six foreign-tenant checks. Preserve the first failure and independently confirm status and response shape before changing any expectation. Recheck the full range using verify.outgoing after each commit. The checkpoint SHA is `git log -1 --format=%H -- docs/STATUS.md`.

## Local V29 continuation from d923f045adc6829ff7f09c4b8adec9c21daaeaf2

Branch codex/verity-core. Resolve this checkpoint with `git log -1 --format=%H -- docs/STATUS.md`. Published verity/main verified at 95b0fe217d06039aeedec70bf1d1c5210360ea2e. No publication, hosted execution, spending or PRD change. [Build c562bde](RELEASE-CANDIDATE.md) supersedes the prior artifact. Service pair a55b680. Evidence fe2bb44 plus [monitoring](evidence/c562bde-monitoring.json). Java 8 unit and 45 PostgreSQL integration, Python 53, zero failures or skips. Browser and two-node staging passed. 40 zero SQL counts including repeats. Six models, six detected faults, eight policy scenarios, 219 components and ephemeral signature controls passed. Windows available memory reached 566,996 KiB during staging. Million-payment stretch deferred.

Recheck with `python -m verify.api_matrix`, `python -m unittest discover -s verify -p "test_*.py"`, `python -m verify.governance_mutations docs/evidence/2026-12-14-governance` and `python -m verify.outgoing 95b0fe217d06039aeedec70bf1d1c5210360ea2e`. Initial audit through fe2bb44 covered 18 outgoing trees, no pattern findings. Recheck after every commit. See [gate commands](RELEASE-CANDIDATE.md) and [monitoring](OPERATIONS-RUNBOOK.md#monitoring-replay-for-c562bde).

Five [workstreams](RESIDUAL-WORK.md) remain AI_EXECUTABLE. Next run `python -m verify.api_matrix` and extend verify/console-browser.cjs with per-route authorized tenant and invalid pagination assertions against docs/API-COVERAGE.md. Replay browser 140 on a fresh project. V22-A still needs individual Debian path and PGDG common-package review, V22-B Go call paths and plugin activation, V22-C missing dependency provenance, license and bundled-code review. V29-A needs cross-module reconciliation and pending rebuilt-artifact drills. Prior performance and HA evidence remains tied to the recorded revisions.

### Historical checkpoints

## Local qualification from 95b0fe217d06039aeedec70bf1d1c5210360ea2e

Branch codex/verity-core. No push, hosted workflow, external deployment, spending or PRD changes. Resolve this evidence checkpoint with `git log -1 --format=%H -- docs/STATUS.md`. Release image 5debe80 unchanged. Infrastructure a55b680, browser and formal evidence cf816e1. [Candidate](RELEASE-CANDIDATE.md) and [register](RESIDUAL-WORK.md) supersede older counts. V29 open.

V26-A pressure, V25-A governance, V22-D portable service pair and V27-A local alerts passed within recorded limits. [Trial 123](RESEARCH.md#bounded-connection-pressure-at-d6a88b6) and [regression](evidence/2026-12-14-regression.json) preserve controls. 8 Java unit, 45 PostgreSQL integration and 45 Python tests passed. Across pressure, regression, two monitoring stacks, recovery, browser and identity there were 8 + 8 + 16 + 96 + 8 + 16 = 152 zero-violation checks including repeated invariants. Six bounded models, six negative controls, eight release policy scenarios and ephemeral signing passed. [Recovery](evidence/2026-12-14-service-pair/recovery.txt) took 13.824 s through new posting on one host.

Host preflight recorded 6,439,976 KiB available, 177,622,097,920 bytes free on C, WSL 16 processors, 14,951 MiB available and 813 GiB free. Windows available memory dropped to 801,872 KiB during regression. Do not schedule a million-payment run without measured peak spool, temporary, WAL and OS headroom. No stacks were intentionally overlapped. Parallel review workers hit their usage limit. The primary run continued verification directly.

Five AI_EXECUTABLE groups remain. V22-A package applicability and PGDG, V22-B monitoring remediation, V22-C other component licenses and advisory coverage, V20-A route-level dynamic evidence and idle expiry, V29-A full semantic audit and release freeze. First recheck `python -m verify.api_matrix` and `python -m unittest discover -s verify -p 'test_*.py'`. Next reconcile the 133 residual records in docs/evidence/debian-advisory-disposition.json with docs/evidence/2026-12-14-service-pair/postgres.tsv, starting with the six PGDG binary rows separately. Preserve the current approved pins until tested replacements exist. Do not rerun trial 123 solely because this documentation changed.

### Earlier checkpoints

## Qualification checkpoint from 8b99f0b on codex/verity-core

Application 5debe80 and infrastructure ba84ba7. See [candidate](RELEASE-CANDIDATE.md) for artifact identities and [remaining work](RESIDUAL-WORK.md) for acceptance boundaries. Main was 5b315bb at preflight. Compare `git ls-remote verity refs/heads/main` with `git rev-parse HEAD` for publication status. PRD unchanged.

The lower-pace 10k trial, long-history browser correction, recovery sampler and advisory dispositions are recorded below or in the candidate manifest. Python discovery passed 42 tests. Release regression passed 8 unit and 45 integration tests, 32 SQL checks, browser, identity, six models and six negative controls. Recovery separately passed 96 SQL checks. No hosted execution. V29 remains open.

Evidence 02f8d6bb8812214b94bb8a534d1c69d52301afb7. V24-A passed read-only planner tests, 44 Python tests total with no failures or skips. Nine AI_EXECUTABLE groups remain. Next run `python -m unittest discover -s verify -p 'test_tenant_pacing.py'` and extend bench/multitenant.py with a bounded pool saturation and retry control (V26-A). Compare durable receipt identities and financial digests after drainage. Older entries below are historical.

## Recovery health verified

Gate 116 passed on 5debe80, using the 59b7160 rollback image. Next reconcile the full regression, current inventory and advisory registers.

## Case history corrected

Gate 114 passed. Build the committed image with sh scripts/build-local-release.sh HEAD in Fedora WSL and recheck its identity, signatures and the browser journey before release.

## Trial 113 verified

The matched lower-rate run below passed at 8b99f0b. [Comparison](RESEARCH.md#matched-lower-pace). Next verify the console at the case history boundary.

# Trial 112 verified

From clean 06f2773 on codex/verity-core via d954e5e, ed21667, 89527d9, 8a8d69a and 624353e. Resolve ending evidence with git log -1 --format=%H -- docs/evidence/2026-12-13-dominant-10k.json. Application candidate 59b7160 unchanged. Published verity/main 5b315bb. No push, hosted actions, payments or expenditure. Historical 100k remains at 1d6311b. PRD unchanged. V29 open. See [pilot and constraints](RESEARCH.md#sustained-dominant-workload-at-10k), [security](design/security-and-boundaries.md#monitoring-image-review) and [external actions](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update).

Trial 112 and WSL python3 -m bench.tenant_evidence .local/verity-check-804bfeb5da-workload .local/enterprise-dominant-10k both exited zero. Full Python discovery passed 40 tests. Keep this volume. Next matched lower target after checking available Windows and WSL memory, Docker idle, subnet and port. Use the same hashed input, no other heavy processes. Recheck the new stopped project in Fedora WSL with the same command substituting its evidence directory.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-10k -NetworkSubnet 10.96.113.0/24 -HttpPort 58416 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 600 -EventsPerSecond 100 -ReplayPercent 0 *> .local/pilot113.log; exit $LASTEXITCODE
```

# Sustained pilot prepared

From 8a8d69a. 40 Python tests passed, including 9 pacing tests. Generated the 10k fixture below. Only the specified two-tenant dominant control shape is admitted at 25?300 events/s. Next run from the clean harness revision after memory check, then recheck the stopped trial via python3 -m bench.tenant_evidence inside Fedora WSL. Require complete progress for both tenants, measure smaller-tenant progress during dominant arrivals, and report tails and backlog separately. No starvation-freedom claim.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-10k -NetworkSubnet 10.96.112.0/24 -HttpPort 58415 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 600 -EventsPerSecond 250 -ReplayPercent 0 *> .local/pilot112.log; exit $LASTEXITCODE
```

# Outgoing tree checks

Clean baseline 06f2773, changes d954e5e, ed21667 and 89527d9. Use git log -1 --format=%H -- verify/release_tree.py for this increment. Branch codex/verity-core, application 59b7160 unchanged. PRD SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378. Confirmed verity/main 5b315bb and ancestry. No push, hosted work or cost. [Audit](RELEASE-GATES.md#outgoing-tree-inspection). Final V29 still open.

Next inspect the 1k-only bounds in bench/multitenant.py, bench/tenant_evidence.py, scripts/run-container-workload.ps1 and verify/test_tenant_pacing.py. Preserve rejection of mislabeled populations. Generate the controlled input with python bench/generate.py .local/enterprise-dominant-10k --payments 10000 --seed 52 --batch-size 5 --tenant-topology dominant. Keep large runs gated on memory.

# Batch admission

From ed21667, application unchanged. Eight pacing tests passed. [Gate 111](RELEASE-GATES.md#batch-gate-111) passed on the derivative. Next inspect verify/release_tree.py for environment variants and backup formats, test via python -m unittest discover -s verify -p test_release_tree.py, then audit outgoing trees.

# Monitoring checkpoint

From d954e5e on codex/verity-core. Resolve this checkpoint with git log -1 --format=%H -- docs/evidence/2026-12-13-monitoring-images.json. [Results and reproduction](design/security-and-boundaries.md#monitoring-image-review). Python discovery 39/39. Windows available memory dipped to about 1.8 GiB during recovery, then recovered. Check again before workloads. Local commits only, no hosted execution, no cost. Existing human, independent-host, hosted and signing gates remain open.

Next run python -m unittest discover -s verify -p test_tenant_pacing.py then inspect bench/multitenant.py and EventController.java for mixed-validity batch rollback and record-size coverage. Keep previous workload reports readable.

# PostgreSQL candidate verified locally

Started clean at 06f2773 on codex/verity-core. Application 59b7160 unchanged. Resolve this increment with git log -1 --format=%H -- docs/evidence/2026-12-13-postgres-candidate.json. [Results](RELEASE-GATES.md#database-package-regression-13-december-2026) and [commands](design/security-and-boundaries.md#gate-103-database-candidate). No default change, push, hosted execution or spend. V29 remains open. Next inspect compose.observability.yml and verify/ubuntu_notices.py for Grafana Noble coverage.

# Database advisory follow-up

Local codex/verity-core from 98c547e. Candidate 59b7160, gate evidence df54363. Resolve this checkpoint with git log -1 --format=%H -- docs/evidence/2026-12-13-postgres-osv.json. No push or hosted dispatch. Through df54363 the scan examined 12 outgoing trees, tip 435 entries with zero pattern findings, plus 352 local document link targets across ten guides. Heuristic coverage only. No running Docker containers on post-gate inspection. [Database findings](design/security-and-boundaries.md#gate-102-database-image) supersede the pending inventory. Original PRD unchanged.

Next evaluate a signed Debian snapshot for the 11 proposed versions listed in docs/evidence/2026-12-13-postgres-osv.json in a disposable derived image. Check collation versions and restoration before any database default change. No production or externally approved release.

# Candidate 59b7160 - 2026-12-13

From clean 98c547e on codex/verity-core. ece87ae identity and Maven, 4dd99bd tenant timing analysis, 9637722 half-rate verification, 59b7160 runtime packages. Exact evidence revision via git log -1 --format=%H -- docs/evidence/2026-12-13-59b7160-local.json. Remote verity/main confirmed 5b315bb. No remote changes. MASTER_PRD SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378 unchanged. [Manifest and commands](RELEASE-CANDIDATE.md), [notice register](design/security-and-boundaries.md#runtime-recheck-on-59b7160), [trial 97](RESEARCH.md#half-rate-check), [owner actions](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update). Prior entries below historical.

Gates 100-102 exited 0. Both release browser profiles checked actual container image IDs. 51 Java and 39 Python passed, 32 zero SQL counts, six formal passes and six detected mutations. Tests and release inventory remain local. Retain stopped volumes and ignored logs. No million-payment attempt. Admission controls, sustained overload beyond finite trials, other service advisory coverage, external reviews, off-host validation and protected approval remain open.

Next inspect the database image actually used by gate 102 with wsl -d FedoraLinux-42 -- docker inspect --format '{{.Image}}' verity-check-2ee771d738-db-1. Use docker run --rm --pull=never --network none --read-only --entrypoint cat with that local image ID and /etc/os-release to identify its distribution. Select matching vendor notices and inventory packages before proposing any image change. Do not apply the Ubuntu-specific comparator to other distributions.

# Runtime update awaiting requalification

From 9637722. Docker fixture built with 22 pinned Ubuntu package upgrades. Python discovery 39 passed. Next run sh scripts/build-local-release.sh HEAD in Fedora, verify the generated image with scripts/verify-local-provenance.ps1 and repeat notice and browser checks. The preliminary image verity-check:resolute96 has no verified source label.

# Trial 97 complete

4dd99bd matched trial 89 financial and ownership results. See RESEARCH.md. Next verify runtime USN version matches against the candidate inventory and rerun the staging checks after any image change.

# Tenant timing analysis

From ece87ae using the retained trials. See RESEARCH.md for the next 25/s hypothesis and measure both raw and adjusted p95. Use the trial 89 command with fresh subnet and port 97/58399.

# Identity gate 96 passed

Clean 98c547e, unchanged e876d26 app. See RELEASE-CANDIDATE.md for results. Next decompose tenant tail delays from retained volumes 88 and 89 using bench/tenant_evidence.py before changing scheduling. Earlier staging deferral below superseded.

# Local recovery candidate - 2026-12-13

Clean start 940eab5 on codex/verity-core. Low-rate pair 8072c90, outage harness 0718d8a, corrected application e876d26ffb79999236b3c86bc48c643606b9af78. Resolve the evidence commit with git log -1 --format=%H -- docs/evidence/2026-12-13-e876d26-local.json. Published reference unchanged locally at verity/main 5b315bb. No push or hosted job. [Candidate](RELEASE-CANDIDATE.md), [trial and failure](RESEARCH.md#active-storage-outage), [filtered logs](evidence/2026-12-13-e876d26-local.json). No live FX changes. Earlier continuation entries below are historical.

All 50 Java and 38 Python tests passed, six TLC passes and six mutations detected. Successful workloads 88, 89 and 91, packaged gate 94 and basic browser 95 returned 40 zero SQL counts total. Control outer shell caveat in RESEARCH. Retain .local logs and stopped projects. Browser headroom fell to 673,632 KiB with one instance. Trial 91 reached 615,892 KiB. Avoid concurrent load, larger workloads and two-instance staging until sufficient headroom for another JVM and Keycloak beyond the measured single-instance footprint. Check Windows free memory, WSL free -m and df -h /, Docker ps, subnet and ports. Next run in a fresh child shell with unused ports.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.96.0/24 -HttpPort 58396 -OidcPort 58397 -PeerPort 58398 -Staging *> .local/console96.log; exit $LASTEXITCODE
```

Require native exit zero, both API instances, OIDC, MFA, session sharing and revocation, logout, rewrap and all 16 SQL counts zero. Save sanitized evidence. Long soak, queue admission policy, advisory scans, independent review, protected hosting and off-host DR remain open.

# Outage remediation

Trial 90 at 0718d8a failed after a planned stop during insert. API logs showed SQLSTATE 57P01 and TransactionSystemException during JDBC rollback masking DataAccessResourceFailureException. Client saw 403 then WinError 32 while cleaning the open NDJSON stream. Retain .local/replay-90.log and stopped verity-check-c2d77c5e5d. Targeted Maven test reproduced unhandled failure, then caught invalid multiline batch fixture (400). With valid NDJSON both endpoints return sanitized 503. See .local/storage-failure-{red,green,green2}.log. Python 37 passed. Next repeat below with 91 substituted for 90.

# Paced outage harness

From 8072c90. Seven focused and 37 total Python tests passed, PowerShell syntax checked. Live trial pending. Run in a child shell on a free subnet after preflight.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.90.0/24 -HttpPort 58390 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 1 -DatabaseOutage -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 *> .local/replay-90.log; exit $LASTEXITCODE
```

# Low-rate replay pair

940eab5, trials 88/89 checked independently. See [measurement and wrapper caveat](RESEARCH.md#lower-rate-paired-replay-trial). Next qualify database outage under active paced admission. For Windows PowerShell child commands always end with explicit exit $LASTEXITCODE after native redirection.

# Replay and restart checkpoint - 2026-12-13

Local codex/verity-core from published 5b315bb through fb80887 and 62a759e. Resolve this follow-up with git log -1 --format=%H -- scripts/verify-local-provenance.ps1. [Restart and inventory evidence](RELEASE-GATES.md#replay-restart-and-release-exit-codes). No product changes, remote actions or hosted checks. Docker ps empty on final recheck. Retain stopped volumes and .local logs. Prior entries below are historical.

Next check Windows free RAM, WSL disk, Docker networks and ports. After memory recovers run a longer low-rate comparison against a matched zero-replay control on a fresh subnet/port (89/58389). Compare small-tenant progress and inter-completion gaps with bench.tenant_evidence. Keep resource-sensitive larger runs deferred. This finite test will not establish long-run starvation freedom. Active database interruption during paced traffic, admission limits, broader security coverage, off-host recovery, hosted protection and human review remain open.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.88.0/24 -HttpPort 58388 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 50 *> .local/replay-88.log; if ($LASTEXITCODE) {exit $LASTEXITCODE}
```

# Replay milestone - 2026-12-13

Clean trial revision fb80887 from published 5b315bb. [Results and commands](RESEARCH.md#replay-and-congestion-under-skewed-admission). Logs .local/replay-80.log through replay-86.log, rechecks .local/review-80.json through review-86.json. Seven stopped deployments, 56 zero SQL counts, 36 Python tests passed, no skips or failures. Next rerun packaged PostgreSQL restart to verify identity preservation with current harness. Keep larger benchmarks deferred due to sampled free memory below 1 GiB. No remote changes.

# Replay qualification from 5b315bb - 2026-12-13

Recovered the uncommitted harness and review notes. Five pacing tests and all 35 Python tests passed. Next run the matched dominant 1k control and 5, 50 and 200 additional deliveries per 100 original events with a 350 unique event/s target, then 200 with worker loss. Evaluate smaller-tenant completion at 5/10 seconds, maximum inter-completion gap, receipt-to-completion p95, peak sampled age and drain tail. Count post-drain rejections outside throughput. Keep changes local.

# Enterprise allocation and workload checkpoint

Start 1c4b144. Application 018b591. Paced harness 3d58718. Branch codex/verity-core. [Browser evidence](RELEASE-GATES.md#allocation-browser-verification) and [four clean paced trials](RESEARCH.md#paced-tenant-trials) passed. [Release record](RELEASE-CANDIDATE.md). Java financial logic and schema unchanged. No Enterprise hosted workflow requested. Full candidate 02475ae64975fa99773b3c68d4dcae6e0efa3501. Gate logs in .local include enterprise-gate-75.log, rc-stage-76.log, rc-tlc-02475ae.log, rc-02475ae.log and rc-02475ae-repeat.log. The combined wrapper returned 1 despite PASS. The isolated native policy and signature check returned 0 with the same inventory. [Exact qualification](RELEASE-CANDIDATE.md). Original master SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378 unchanged. Resolve the latest evidence commit with git log -1 --format=%H -- docs/STATUS.md. Next inspect bench/multitenant.py and verify/test_tenant_pacing.py, add a bounded duplicate replay fraction distinct from new economic events, then run python -m unittest verify.test_tenant_pacing before a matched dominant replay trial. Long soaks, external approvals and human review remain pending. Previous candidate entries below are historical.

# Enterprise candidate checkpoint - 2026-12-12

Local codex/verity-core from clean 4903fae4f96bd15ace99fabf4b647bd80dbd249f. Application 0ac8f83bcad33696c72f3026d118906ef7be1c21. Resolve the evidence revision with `git log -1 --format=%H -- docs/STATUS.md`. Master b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378 unchanged. No remote action. Disposable stacks stopped, no running Docker containers seen after checks. Retained .local evidence, images and volumes consume storage. Recheck capacity before new runs. No million-payment attempt.

[Commands, results and open gates](RELEASE-CANDIDATE.md). Local logs reversal-65.log, enterprise-gate-66.log, rc-stage-67.log, rc-tlc-0ac8f83.log and rc-0ac8f83.log. Inventory .local/provenance-TNyhgrWW. 49 Java, 30 Python passed with no failures or skips. Six models and six mutation checks passed. Run 65 Edge, 66 packaged restart and 67 identity passed 8+8+16 SQL checks. Scanner fixture init failure corrected, 398 candidate entries checked. Hosted release protection, trusted signer, security review, human reproduction and off-host restore remain external. No score or production claim.

Next inspect `git grep -n -E 'Mapping|record' -- src/main/java/com/verity/api/PayoutRecommendationController.java src/main/java/com/verity/api/PayoutReleaseController.java`. Extend verify/console-browser.cjs with a uniquely eligible synthetic recommendation and an ambiguous abstention before wiring analyst and reviewer controls in console.js. Preserve the five-journal reversal fixture. Recheck resource availability then run PowerShell 7 `./scripts/verify-console.ps1 -NetworkSubnet 10.96.68.0/24 -HttpPort 58370` if free. The 100k run remains scoped to 1d6311b.

# VERITY checkpoint · 2026-12-04

## Continuation from 4903fae · 2026-12-12

1aab103 recovered trial 62 and verified 63. [Spill and comparison](RESEARCH.md#reverse-order-and-spill-diagnosis). Offline [settlement review](adr/0014-cross-currency-review.md) tested via `python -m unittest discover -s verify -p 'test_*.py'` (29 passed, zero failures/skips). No live exchange accounting. 5fedd4d recorded the offline settlement checks. [Console reversal and keyboard workflow](RELEASE-GATES.md#shortfall-reversal-browser-gate) passed in runs 64 and 65. Packaged checks are recorded above.

## Enterprise checkpoint · 2026-12-12 · started at 927090a31456dcc53a487d02f0701acaa40c7d65

Branch `codex/verity-core`. Clean start. Master SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378` unchanged. Local only. Resolve this record's ending revision with `git log -1 --format=%H -- docs/STATUS.md`.

- c67b072 recorded [balanced and dominant 1k trials](RESEARCH.md) on 927090a. Four tenant histories passed the independent disk oracle, projection comparison and progress recheck from isolated volume copies. Monetary validation now precedes deduplication in both benchmark oracles.
- 3ab1153 fixed stale console policy publication, held WSL alive through verification and checked six TLC models plus six specific mutation failures. [Commands and results](RELEASE-GATES.md) include 49 Java tests, packaged database interruption and 20-payment oracle, Edge console and hardened two-instance identity checks. Run 54 failed after losing PostgreSQL. Fresh run 55 passed. No migrations or Java application code changed.
- 2bf2f8b recorded both one-worker controls, added the controlled worker-loss option and tested [proposed FX arithmetic](adr/0014-cross-currency-review.md) in PostgreSQL and Python. 26 Python tests passed, no failures or skips. INR only for live intake.
- 1d6311b retained the [worker interruption](RESEARCH.md#worker-interruption-under-backlog) and release scorecard. Five tenant runs passed all 40 SQL checks and each compared the full scoped financial state. The finite tests do not establish a starvation bound.

Enterprise 100k passed on clean 1d6311b, `.local/verity-check-511e665054-workload`, log `.local/enterprise-100k-59.log`. [Measurements, digest, repeat verification and plans](RESEARCH.md#enterprise-100k-qualification--2026-12-12). 365,000 completed, 245,000 journals, 20,000 payouts, 100,000 payment projections, eight SQL checks with zero violations. PowerShell invocation with temporary process execution request:

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.96.59.0/24 -HttpPort 58359 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
```

c15daa6 recorded the 100k audit and monitoring spill profile. 4958a36 added an opt-in collector probe. [Matched 10k trials](RESEARCH.md#matched-collector-trials) passed with identical financial digests and 16 zero SQL results. Python regression 26 passed with no skips. 4903fae control 62 recovered and probe 63 completed. [Reverse comparison and spill evidence](RESEARCH.md#reverse-order-and-spill-diagnosis) passed, 16 additional zero SQL results. Throughput direction reversed. Four hash batches reproduced the 100k monitoring spill. No default changes. Protected release approval, off-host recovery and independent human review remain external.

## Enterprise verification · 2026-12-12 · from 2f2951a

Branch `codex/verity-core`, clean at start. Master SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378` unchanged. Local only. Use `git log -1 --format=%H -- docs/STATUS.md` to resolve this evidence checkpoint. No Java application or database migrations changed. Java, browser and TLC suites were not rerun here.

- `4f1ee04` [V22–24](evidence/2026-12-12-recovery-drill.md) passed the same-host child archive, promotion controller loss, stale copy, degraded synchronous replication, timestamp and named PITR, missing history, missing/truncated WAL and compatible rollback drill. 96 SQL checks passed. 13.706 s through new posting. Ephemeral inventory signing verified. Hosted protection, actual off-host restore, retention automation and general fencing remain open.
- `878e0e4` [V25](design/contracts.md#synthetic-bank-credit-csv-v1) real signed statement, 401/409, replay and exact two-journal outcomes verified. Eight SQL checks passed. 20 Python tests passed with no failures or skips. Eight local release policy cases passed. No FX policy or live feeds.
- `8a5ab3f` [V27](OPERATIONS-RUNBOOK.md#prometheus-triage) four rules and nine assertions passed. Isolated scrape failure fired on poll 15. External paging and independently measured objectives pending. [V28 worksheet](EXTERNAL-REPRODUCTION.md) ready, human review pending. V29 open.
- `8299d08` and `2492125` record [V26 profile evidence and qualification limits](RESEARCH.md). All five workload runs verified. 100k needs a longer execution window, and 1M lacks a successful preflight. Original OMEGA benchmarks remain historical. No default configuration changes.

The new drill and workload containers stopped. Retain isolated local volumes, logs and generated inputs under restricted access. No hosted action, deployment or portal change. Previously observed GitHub environment and main protection gaps remain external.

Next execute the balanced 1k two-tenant check in PowerShell 7 after checking host memory, Docker and port availability. Use an unused subnet and a fresh directory. Repeat with dominant topology and distinct resources after inspecting the first tenant projections. The single-tenant evidence tool deliberately rejects mixed-tenant manifests.

```powershell
python bench/generate.py .local/enterprise-balanced-1k --payments 1000 --seed 52 --batch-size 5 --tenant-topology balanced
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-balanced-1k -NetworkSubnet 10.96.48.0/24 -HttpPort 58348 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 600
```

## Enterprise recovery drills · 2026-12-12

Started clean at `10ee703ccc9f69dfe5d3585052eb41d255f17327`. Master PRD SHA-256 `B3519CC7BB9BB69EB42DBFE6A3CE625CABE6865EEA39EC69E177C73038E94378`. The archive build, physical recovery, compatible rollback, interrupted worker failover and damaged backup check passed locally. Run 33 exposed image tag movement and run 34 verified the fix. Run 35 passed 48 SQL checks across six states. The drill containers stopped. Local release policy passed eight cases. GitHub lists zero environments and unprotected main. V22 remains open. V23 and V24 have isolated experimental evidence. V25–V29 remain pending. [Commands, measurements, limitations and owner actions](evidence/2026-12-12-recovery-drill.md)

Run 36 exposed a directory ownership defect. Run 37 verified promotion, synchronous standby rebuild and all eight SQL checks at seven checkpoints. Both nodes held five expected journals. Python regression passed 16 tests. Next, enable a separate WAL archive after promotion and prove a second recovery through the new timeline. Run `python3 -u verify/recovery_drill.py 10ee703ccc9f69dfe5d3585052eb41d255f17327 verity-v22-rollback:3008a33 10.96.38.0/24` in Fedora WSL.

## Enterprise V22 secure staging rerun · 2026-12-12

An isolated repeat reproduced the browser sign-in timeout while the Docker daemon shut down. The staging verifier now keeps a WSL process attached throughout the run. The patched two-instance HTTPS/OIDC gate exited 0 with 16 SQL checks at zero violations. Compose rejected a deliberately missing database password before startup. The independent Python suite passed 16 tests and the local release policy accepted one valid fixture and rejected four invalid fixtures. GitHub still returned 404 for the release environment. V22 remains open and V23 remains gated. The next release check is `gh api repos/Sudharsan-M-16/VERITY/environments/verity-release --jq '.name'` after the owner confirms the environment and its protections. [Exact commands and evidence](design/enterprise-staging.md)

## Enterprise V22 local checkpoint · 2026-12-11

One hardened staging run verified HTTPS, OIDC, shared sessions and file-backed credential delivery across both API instances. The final browser rerun timed out at sign-in with the identity endpoint unavailable. The previous V21 image recovered an isolated restored cluster. The Docker-network regression passed 49 Java tests, and the independent model passed 16 Python tests. The Windows-to-WSL regression path lost database connectivity. GitHub returned 404 for the release environment. Repeatable browser qualification and hosted approval remain open, so V23 has not started. [Staging and rollback evidence](design/enterprise-staging.md)

## Enterprise V22 started · 2026-12-11

After V21 passed at `3008a335bee6fd3cc02b46390a642c24e44f9446`, isolated staging ran the migrator, API, and worker with nonroot identities, read-only root filesystems, no capabilities, and no privilege elevation. The browser fixture passed with four journals, a 10-paise write-off, and eight SQL checks at zero violations. V22 remains open. Reproduce with `.\scripts\verify-console.ps1 -Staging -NetworkSubnet 10.93.88.0/24 -HttpPort 58196`. Next, run hardened staging with the V21 HTTPS and OIDC topology, extending the same controls check to the peer API. [Staging runbook and evidence](design/enterprise-staging.md)

## Enterprise V21 gate passed locally · 2026-12-11

The two-instance HTTPS browser gate verified Keycloak OTP for privileged roles, rejection at lower assurance, shared PostgreSQL sessions, federated logout, live revocation, and audited wrapping-key rotation. All 16 browser fixture SQL checks returned zero violations. The complete regression passed 49 Java and 16 Python tests. Packaged recovery and independent verification passed for the 20-payment smoke. The original PRD checksum matches the baseline. [Commands, evidence, and limits](evidence/2026-12-11-enterprise-v21-assurance.md)

## Enterprise V21 local OIDC · 2026-12-11

Local Keycloak sign-in, PostgreSQL-scoped operator grants, same-tenant reviewer approval, live grant revocation, managed HMAC source provisioning, and overlap rotation passed in Edge. The PostgreSQL fixture passed eight financial and six identity and key checks. Enterprise V21 remains open for privileged MFA and production session and deployment security. Next, add a local MFA fixture with positive and negative privilege checks before retiring the development identity configuration. [Commands and evidence](evidence/2026-12-11-enterprise-v21-oidc.md)

## Enterprise V21 started · 2026-12-10

The API checks `Origin` and `Sec-Fetch-Site` on unsafe methods. Five authenticated negative requests returned 403 and produced zero PostgreSQL receipts. The same-origin Edge workflow still passed with four journals and all eight SQL invariant counts at zero. Next, integrate a local OIDC provider and verify issuer, authenticated subject, tenant mapping, and reviewer grants before wiring sessions into the console. [Browser write boundary](design/enterprise-browser-writes.md) · [Verification](evidence/2026-12-10-enterprise-v21-browser-writes.md)

## Enterprise V20 closed · 2026-12-10

The owner moved live user administration, source provisioning, and key rotation to V21. The V20 browser workflow, Maven regression (49 tests), Python suite (16 tests), and packaged recovery and 20-payment smoke passed. Each PostgreSQL gate reported zero violations across all eight SQL checks. The V20 application remains at the verified `07cfaa1` code and the original PRD is unchanged. [Closure commands and evidence](evidence/2026-12-10-enterprise-v20-closure.md)

## Enterprise V20 expanded workflow · 2026-12-10

The expanded Edge-to-PostgreSQL gate passed payout approval and posting, recorded review and recomputation, paused-worker cancellation, recovery from a permanent run failure, policy publication, operator audit, tenant queue, scoped principal inventory, key revocation and CSV export. Four journals matched the fixture and all eight SQL checks were zero. The full local regression passed 49 Java and 16 Python tests. Restart and the 20-payment independent smoke passed. [Exact commands and evidence](evidence/2026-12-10-enterprise-v20-expanded.md)

Payment and payout detail now show paginated evidence timelines. The expanded browser gate passed again with timeline checks. The full V20 gate remains open for the documented identity-dependent scope of live user administration, source provisioning, and rotation. Scope agreement is required before closing V20 with those capabilities assigned to V21. V21 has not started. Reproduce with `.\scripts\verify-console.ps1 -NetworkSubnet 10.93.66.0/24 -HttpPort 58170`. [Enterprise traceability](ENTERPRISE-TRACEABILITY.md)

## Enterprise V20 checkpoint · 2026-12-10

The local branch fast-forwarded to OMEGA `3d6fe5f` before Enterprise work. GitHub confirmed its historical hosted workflow passed. Enterprise changes remain local. The original PRD retains SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

The opt-in console passed its Edge-to-PostgreSQL workflow with a 10-paise discrepancy, one 90-paise journal, independent analyst and reviewer identities, and eight zero-count SQL checks. It exercised browser intake, evidence, proposal and approval history, reference-scoped historical review, receipt audit, and CSV export. [Commands, output and prior test failures](evidence/2026-12-10-enterprise-v20.md)

The V20 gate is open. Run `.\scripts\verify-console.ps1 -NetworkSubnet 10.93.55.0/24 -HttpPort 58167` to reproduce the current slice. Extend the fixture with a payout and verify payout review, policy preview and publication, and run cancellation and recovery through the browser. [Enterprise traceability](ENTERPRISE-TRACEABILITY.md) records the remaining console requirements and identity dependencies. V21 and later infrastructure milestones have not started. [Owner exercise](design/enterprise-console.md#owner-exercise)

## OMEGA publication audit · 2026-12-08

The initial private-only publication audit stopped when GitHub reported public visibility. The owner subsequently authorized publication to the existing public repository. GitHub confirmed its identity, public visibility and default branch `main`.

The audited local candidate is `5d0088a86f076b77992667782a0167a3e44c853c`. The tree was clean before this documentation update. Both `git ls-remote verity refs/heads/main` and the GitHub ref API returned `f9772f67d469cffbdc1d1156d1245d9c936edd09`. Ancestry was fast-forward at the time of the check, with zero remote-only commits and 23 candidate-only commits. The original PRD SHA-256 remains `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

The local history audit inspected 542 unique Git blobs and historical filenames for common token, private-key, credential URL, database archive and literal-secret patterns. It found no matching credential or database signatures. The only relevant filename hits were the empty-value environment template and a tracked synthetic-run process-metrics file. The largest blob was 523,216 bytes. This is a pattern and artifact review, with full image package advisory correlation still pending.

Local evidence supports 6 Java unit and 43 PostgreSQL integration passes with zero failures or skips. The 16 Python tests passed again during this audit. The 100k result covers the application and independent export checks. The updated disk-backed admission and observed-state collector passed at 10k. Separate-cluster restoration matched all 27 table digests. [Candidate manifest](RELEASE-CANDIDATE.md)

The public-release history review covered all 24 commits from the V13 remote tip through `32dc607`. It checked 186 new Git blobs, historical filenames and Git author metadata. No active credential, private key, confidential fixture, generated database, or unintended bulk artifact was found. The historical workspace path was already present in remote V13. The current document now uses a portable path. The master specification is unchanged.

Published OMEGA as `370e1a0a75ef8ecb91fa8e9e53319c2d1acf2c9a` by non-forced fast-forward to public `main`. The GitHub ref API confirmed the exact SHA after the push. The diff from the verified candidate is documentation only. This follow-up records the publication and marks the start of maintenance. [Published release commit](https://github.com/Sudharsan-M-16/VERITY/commit/370e1a0a75ef8ecb91fa8e9e53319c2d1acf2c9a)

Hosted execution remains pending. GitHub lists the standard public `ubuntu-24.04` runner as free. The existing workflow also uses Maven cache and uploads test artifacts. The authenticated billing usage call returned HTTP 404 with the required credential scope unavailable, so storage allowance and spending controls remain unconfirmed. [GitHub billing terms](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

## OMEGA local release checkpoint · 2026-12-08

The local release-equivalent gate reproduced 6 Java unit and 43 PostgreSQL integration passes, with zero failures, errors or skips. Independent tests passed 16 of 16. The packaged smoke verified database interruption, recovery of a scoped run, receipt replay and full projections for 20 synthetic payments, 73 new events, 4 payouts and 49 new journals. Allocation, reversal and historical Python fixtures passed. OpenAPI and event schema parsed.

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.41.0/24 -DbPort 55489 -HttpPort 58160 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py'
python verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
python -m json.tool specs/openapi.json
python -m json.tool specs/events.schema.json
```

Release gate log `.local/omega-finish-release-gate.log` and disposable artifact `.local/verity-check-d174e808d2/`. [Bounded collection and scale preflight](evidence/2026-12-08-bounded-collection.md) · [Separate-cluster restore](evidence/2026-12-08-off-cluster-restore.md) · [Grafana patch and advisory review](evidence/2026-12-08-container-advisories.md)

The verified candidate is `5d0088a86f076b77992667782a0167a3e44c853c`. The [release manifest](RELEASE-CANDIDATE.md) traces the evidence to tested revisions. Independent review, full image package advisory correlation and owner learning remain pending. The 1M stretch is deferred.

## OMEGA V17 scale and V18 operations checkpoint · 2026-12-08

Seed-52 application artifact from `a15250b` passed 10,000-payment verification. The original oracle and the new disk-backed expected-state oracle agree on 36,500 events, 2,000 payouts and 24,500 journals. Eight SQL invariant counts were zero. The new oracle validates source identities and label checksums on disk, then hashes sorted expected results with one payout group of at most 2,048 events in memory. Fourteen Python tests passed, including detection of a rehashed false label. [Measured results and commands](evidence/2026-12-07-v17-10k.md)

The legacy intake and observed-state collector still hold aggregate maps in memory.

### Verified 100,000-payment run

The measured application source is `346ead5`, recorded by the runner before the evidence-only commits. Verified both seed-52 input hashes against the existing manifest. Preflight observed 201,300,217,856 bytes free on Windows, about 4,174,112 KiB free physical memory on the host, and 13,390 MiB available inside WSL. The previous benchmark crossed 7.681 GB of WAL and 2.442 GB sampled PostgreSQL working memory. This run uses the previously tested V11 configuration for comparison. The current 10k trial used a different configuration, so those timings do not isolate a scale effect.

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.93.31.0/24 -HttpPort 58149 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600 -RecoveryReplay
Get-Content .local/omega-v17-100k.log -Tail 25
```

Runner project `verity-check-45ac4bb8a6`. The **100,000-payment scale gate passed**, with 365,000 events, 20,000 payouts, 245,000 journals, 100,000 payment projections, and eight zero-count SQL invariants. Both oracle paths reproduced the historical digest. Durable completion throughput was 224.165 events/s and last-receipt payout p95 was 1,349.021 s. [Reproduction commands, profiles and comparison limits](evidence/2026-12-08-v17-100k.md)

The four-arm V17 claim comparison passed. Although keyed reduced cumulative claim SQL, joined had higher durable throughput in both 1,000-payment runs. No default was changed. [Commands, variance and negative result](evidence/2026-12-08-v17-claim-control.md)

Balanced and dominant two-tenant runs verified the complete per-tenant results for 1,000 payments per topology. Each checked 3,650 events, 200 payouts, 2,450 journals, and eight zero-count SQL invariants. [Configuration, manifests and results](evidence/2026-12-08-v17-tenant-topology.md)

Next V17 engineering gate: replace whole-workload maps in `bench/run.py` and `bench/database_state.py` with a bounded receipt and actual-state spool before considering 1M. Preserve duplicate detection, exact latency percentiles and replay identities. First reproduce the existing verification baseline with `python -m unittest discover -s verify -p 'test_*.py'` (14 passed at this checkpoint) and the retained 100k replay commands in the scale evidence. Use the seed-52 1k command from the claim comparison for the first end-to-end regression after the collector change.

The independent V18 logical restore drill passed on retained synthetic smoke state. It verified 27 tables, including 78 receipts, 52 journals, 40 active ownership rows and payout evidence, plus preserved journal ACLs. It briefly shared the host with the V17 backlog drain. [Evidence, commands and limitations](evidence/2026-12-08-logical-restore.md)

A second logical restore preserved a populated manual release and automatic reacquisition history. CI now pins checkout v7.0.1, setup-java v6.3.0 and upload-artifact v7.0.2 using upstream commit IDs and Node 24 action metadata. The workflow remains manual and retains read-only repository permissions. YAML parsing, pin checks, 14 Python tests, independent fixture commands, and API/event schema parsing passed locally. The Java contract was last verified by the V16 packaged gate with 6 unit and 43 PostgreSQL integration tests, zero failures or skips. Hosted verification of the updated workflow is pending. Container advisory review, additional alerting and off-cluster recovery remain open.

A packaged dependency inventory mapped all 66 runtime JARs and found zero OSV advisories on December 8. Container OS packages and non-runtime build dependencies remain open. [Exact command and artifact provenance](evidence/2026-12-08-packaged-advisory-check.md)

The current Compose observability smoke passed on `9fae181` application ancestry. It verified fourteen queue completions, one adjustment, eight provisioned Grafana panels, auditor scrape denial, successful allocation approval and eight zero-count SQL invariants. Reproduce with `.\scripts\verify-observability.ps1 -NetworkSubnet 10.93.32.0/24 -ApiPort 58150 -GrafanaPort 53150`. Logs: `.local/omega-v18-observability.log` and `.local/verity-observe-8a56fd1a49/`.

## OMEGA V17 1,000-payment checkpoint · 2026-12-07

Application baseline `a15250b`. The profiled, checksum-verified seed-52 workload passed on PostgreSQL 18.7. The oracle checked 1,000 payments, 3,650 events, 200 payouts, and 2,450 journals, with eight zero-count SQL checks. Added a disk-backed exact-reference payment projection comparator with lossless integer arithmetic and streaming inputs. The retained 1,000-payment export and 13 Python tests passed. The pure payout/journal oracle still holds aggregate state in memory. [Exact commands and metrics](evidence/2026-12-07-v17-1k.md)

During development, the Windows SQLite spool exposed an open cursor on a mismatched row. Explicitly closing both read cursors before spool cleanup fixed the cause. Regression cases reject missing, duplicate, and altered projection rows and transport/economic identity conflicts.

Next scale step: repeat seed 52 with 10,000 payments and verify its full financial digest before authorizing the 100,000-payment run. No million-payment claim.

## OMEGA V16 signed ingestion · 2026-12-07

Parent `f4af48f`. Database schema V20 adds append-only nonce and revocation evidence. The signed route enforces HMAC over tenant, source, timestamp, nonce and exact bytes. Scoped keys can overlap during rotation. Revocation is persistent and ordered against admissions. Signed-only mode disables both Basic-auth write routes. Authenticated unsupported currency returns 422 with no receipt or work item. [Signing protocol and trust model](adr/0013-signed-ingestion.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.28.0/24 -DbPort 55484 -HttpPort 58146 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Six Java unit and 43 real PostgreSQL integration tests passed with zero failures or skips. Real API tests covered altered bytes, expiry, wrong tenant and source, two simultaneous same-nonce requests, persistent revocation after restart, rotating to a second key, denied Basic intake, and the INR-only boundary. Raw log: `.local/omega-v16-gate.log`.

The packaged restart and independent financial smoke also passed. The oracle verified 20 payments, 73 events, four payouts, and 49 journals. All eight SQL checks were zero. Twelve Python tests and the independent release/reversal fixtures passed. Packaged evidence is in `.local/verity-check-0af21f299e-durability/`.

The scoped V16 gate covers local single-event signing and existing INR accounting. Non-INR/FX posting is deferred pending an authorized, independently verified accounting policy. Signed bulk ingestion and online key provisioning remain outside this gate. Next executable action: verify the fixed-seed 1,000-payment workload, then take the next capacity-gated scale step.

## OMEGA V15 closure · 2026-12-07

Parent `da055f1`. A populated database at **schema V17** preserved the original four manual ownership rows on upgrade to **schema V19**. In the test, a late receipt waited on the release's payout lock, then two independent worker JVMs waited on the tenant lock while claiming pending work. Once released, the workers produced one exclusive current automatic allocation. The match feed showed manual, released, and automatic states at the respective cutoffs. The independent checker verified the original journal projection was identical across release and that the returned and replacement bank receipts preserved 100 cash and zero receivable. [ADR](adr/0012-allocation-release-and-shortfall-reversal.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.26.0/24 -DbPort 55482 -HttpPort 58145 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
```

Maven passed six unit and 42 PostgreSQL integration tests, with zero failures or skips. Earlier full disposition and reversal model evidence remains linked below. Raw regression: `.local/omega-v15-close.log`. Worker logs: `target/worker-reacquire-a.log` and `target/worker-reacquire-b.log`. Next: verify signed-only intake, nonce races, rotation/revocation and the unsupported-currency boundary.

## OMEGA V15 allocation release and compensating reversal · 2026-12-07

Parent `ed1da42`. Schema V18 adds immutable release proposals, current-evidence review, archived movement claims, and historical ownership intervals. Schema V19 adds a separate maker-checker workflow for reversing one original payout shortfall write-off. The reversal posts an exact linked inverse while preserving the original journal and approval. [Accounting and ownership decisions](adr/0012-allocation-release-and-shortfall-reversal.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.23.0/24 -DbPort 55479 -HttpPort 58143 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Formal checks use the repository's Java 21 and TLC 1.8.0 instructions. From `verify/formal`, run `AllocationRelease` and `CompensatingReversal` with their default configs, then `-config StaleActiveClaim AllocationRelease` and `-config MissingReversalCredit CompensatingReversal`. TLC visited 11 distinct release states and three reversal states, exiting 0 for both. Both mutants exited 12. They exposed dual ownership and an unbalanced compensating journal. Raw formal logs are `.local/tlc-allocation-release*.log` and `.local/tlc-shortfall-reversal*.log`.

The first packaged V18 run revealed a 403 on a reconciliation read during database reconnection. The underlying exception was `CannotCreateTransactionException`. The API now returns 503 for that condition. The durability harness asserts 503 while PostgreSQL is down and accepts only bounded 503 retries during recovery. Failed logs are `.local/omega-v15-release.log` and `.local/omega-v15-governance.log`, which also preserves the initial test variable compilation failure.

Remaining V15 work: exercise automatic reacquisition of released movements under an actual competing-worker schedule and verify a populated V17 backfill of existing manual approvals. The verified reversal scope covers shortfall write-offs. A general operator reversal for other journal origins remains outside that tested policy. V16 remains gated.

Final run passed six unit and 41 real PostgreSQL integration tests, 12 Python tests and both independent fixture checks. No failures or skips. The release fixture observed one success among competing reviewers, a stale proposal rejected after receipt of late evidence, immutable historical ownership, loss of the database session mid-release with full rollback, successful retry, and unchanged journal counts. The reversal fixture checked rollback after a journal-line failure, one successful competing approval, original journal retention, and the exact compensating 10-minor-unit debit and credit. A deliberate missing-credit fixture failed the independent verifier. Packaged PostgreSQL restart and smoke verification passed on 20 payments, 73 events, four payouts, and 49 journals with all eight SQL checks zero. Evidence: `.local/omega-v15-final.log`, `.local/verity-check-ae883cbec1-durability/`, and `target/shortfall-reversal-fixture.json`.

## OMEGA V15 payment investigation checkpoint · 2026-12-07

V14 gate commit `0995d5e`. V15 adds append-only payment notes, versioned proposals, independent verdicts, and automatic reopening when a later decision remains unresolved. The PostgreSQL fixture verified that two competing reviewer requests yielded one approval, stale proposals conflict after a newer decision, old verdicts replay, and the approval left the journal count unchanged. Notes remained attached to historical evidence and the runtime delete was denied with SQLSTATE `42501`. [Investigation contract](design/payment-investigations.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.19.0/24 -DbPort 55475
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
Push-Location verify/formal
& "$env:JAVA_HOME/bin/java.exe" -XX:+UseParallelGC -cp ../../.local/tla2tools-1.8.0.jar tlc2.TLC -workers 2 -metadir ../../.local/tlc-omega-payment-review PayoutReview
& "$env:JAVA_HOME/bin/java.exe" -XX:+UseParallelGC -cp ../../.local/tla2tools-1.8.0.jar tlc2.TLC -workers 2 -metadir ../../.local/tlc-omega-payment-stale -config StalePayoutReview PayoutReview
Pop-Location
```

Passed 6 unit, 41 PostgreSQL integration and 12 Python tests with zero failures, errors or skips. Independent report and window fixtures passed again. TLC checked 62 distinct states out of 70 generated, at depth 6. The stale-review mutation exited 12 on `ReviewWasCurrent`. TLC checks the bounded review protocol. Raw logs are `.local/omega-v15-payment-review.log`, `.local/tlc-omega-payment-review.log`, and `.local/tlc-omega-payment-stale.log`. The initial notes test failed because it asserted against the outer JDBC wrapper message. The PostgreSQL cause already reported permission denial. The regression now checks the exact SQLSTATE, and the full rerun passed. Initial log: `.local/omega-v15-notes.log`.

Next executable action: add an append-only allocation-release proposal and verdict bound to the original approval, current evidence and policy. Release must atomically clear only active ownership, preserve historical ownership evidence in cutoff reports, and leave all journals unchanged. Then verify races with automatic allocation and introduce a separate economic-reversal workflow with linked compensating postings. V15 remains open. V16–V19 remain gated.

## OMEGA V14 gate · 2026-12-07

The requested V14 recovery, reporting and recomputation gate passed on Java 21 and PostgreSQL 18.7. Schema V15 adds bounded append-only attempts, backoff, terminal exhaustion, and administrator redrive from the original snapshot. Cancellation, execution and redrive share the request lock where they contend. Raw runs accept a bounded occurrence window. Tests exercised same-key recovery, nonretryable failure, poison-run isolation, both specified cancellation races, a report paused across journal and payout commit, and a populated V14 upgrade. The pre-existing process-death and PostgreSQL restart checks passed again.

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.16.0/24 -DbPort 55472 -HttpPort 58139 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Passed 6 unit, 39 PostgreSQL integration, and 12 Python tests with zero failures or skips. The independent historical checker verified the three window payouts and redrive provenance. The smoke verifier checked 20 payments, 73 events, four payouts and 49 journals. Eight SQL checks reported zero. The canonical digest matched the prior seed-81 check. Raw evidence: `.local/omega-v14-gate.log` and `.local/verity-check-51f43f6e36-durability/`. This checkpoint's parent is `53b132c`.

An interrupted transaction cannot leave a committed attempt; recovery retains the accepted snapshot. Each report has its own database snapshot; no cross-request snapshot token is provided. Next executable action: add immutable payment investigation notes bound to a decision and its evidence, followed by versioned proposals and maker-checker controls.

## OMEGA V14 recomputation and recovery · 2026-12-07

Starting commit `5bfe45b`. Added separate, version-pinned raw-evidence recomputation for one payment or payout reference, historical manual ownership in the match feed, and scoped-run fault tests. [Run semantics](adr/0011-scoped-reconciliation-runs.md) · [Historical reporting](design/integrity-reporting.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.14.0/24 -DbPort 55470 -HttpPort 58138 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Next executable work: add a forward-only run-attempt migration and test repeated outcome-write failure under a savepoint. Keep at most a fixed number of attempts per run, make exhaustion terminal, and make administrator recovery a new linked run reusing the immutable snapshot. Add a cancellation-versus-completion race and extend raw mode to bounded windows before claiming V14 complete. V15–V19 remain gated on V14.

Retained failed trial evidence: `.local/omega-v14-final.log` reports a packaged JAR rename blocked by the active durability test. The harness now copies the JAR before starting any JVM. `.local/omega-v14-release.log` captures a Windows versus WSL clock boundary error. Cutoff validation now reads PostgreSQL's clock, which also timestamps receipts and decisions.

The final Maven regression passed 6 Java unit and 37 real PostgreSQL integration tests with zero failures, errors or skips, including fresh V14 and populated V13 upgrade. The independent fixture checker verified two historical snapshots and one raw run, and rejected a one-minor-unit balance mutation. The concurrent report test blocked the payout query, admitted a receipt, and committed a payout decision while the report was in flight. The first report kept its original snapshot. A new request at the same cutoff saw the now-visible backdated decision. Concurrent ledger writes still need a dedicated regression.

Python passed 12 tests. The packaging gate preserved an accepted run across real PostgreSQL shutdown and restart, and replacement workers completed it. The fixed-seed smoke independently verified 20 payments, 73 events, four payouts, 49 journals and eight zero-count SQL checks. Admission was 12.458 events/s, receipt p95 95.414 ms over 73 samples and last-receipt payout p95 57.778 ms over four payouts. These figures apply to the single-client smoke configuration. The canonical SHA-256 was `869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108`.

Raw evidence: `.local/omega-v14-verified.log`, `.local/verity-check-39f71cb00a-durability/restarted-run.json` and `.local/verity-check-39f71cb00a-durability/oracle/`. The checkpoint revision is the commit containing this entry, with parent `5bfe45b`.

## OMEGA V14 scoped runs · 2026-12-07

Scoped runs now pin the recorded decisions visible at acceptance and materialize an immutable paginated result. Supports payment/payout references and bounded occurrence windows, UUID idempotency per tenant, cancellation, and one terminal outcome. This mode summarizes recorded decisions. Raw-evidence recomputation, configurable policy selection, bounded persistent failure history, and run-specific forced worker termination and database restart remain open.

Next: add a deterministic PostgreSQL failure test that holds the run outcome write, terminates the claimed worker, and verifies another worker finishes the accepted run. Then complete historical manual-match evidence, concurrent report verification and the independent report oracle before V15.

[Scoped-run transaction semantics](adr/0011-scoped-reconciliation-runs.md)

Verification on PostgreSQL 18.7 and Java 21 passed 6 unit and 34 integration tests with zero failures, errors or skips. Python passed 12 tests. Fresh install and populated V13 upgrade passed. The scoped-run fixture verifies concurrent HTTP retries, conflicting reuse, competing claims, API restart, tenant isolation, result pagination, late-evidence stability and cancellation. The initial integration run exposed HTTP 403 for a scope conflict. Registering the controller with the reconciliation exception handler restored HTTP 409 and the complete rerun passed.

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.9.0/24 -DbPort 55465
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Raw logs: `.local/omega-runs-verify.log` and `.local/omega-runs-final.log`.

## OMEGA V14 reporting checkpoint · 2026-12-07

Verified the first reporting slice on PostgreSQL 18.7 with Temurin 21.0.13.1. Maven passed 6 unit and 33 integration tests with zero failures, errors or skips. Python passed 12 tests. The worked fixture pins receipt, processing and decision cutoffs, checks cash of 100 and receivable of zero, and verifies stable results after a late receipt. [Report contract](design/integrity-reporting.md) · [Requirements matrix](REQUIREMENTS-MATRIX.md) · [Release gates](RELEASE-GATES.md)

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.6.0/24 -DbPort 55462
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json
```

Raw log: `.local/omega-report-verify.log`. MASTER_PRD SHA-256 remains `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Next implementation: add a V14 Flyway migration for durable idempotent dry-run requests with scoped references and pinned payout policy, then exercise claim and recovery against disposable PostgreSQL. Reporting still needs an explicit concurrent-writer regression, independent report verification, and a match listing for manual allocations.

## V13 final release

- **Implemented** · PostgreSQL-enforced exclusive payout movement ownership, active automatic ownership backfill, immutable maker-checker approval, historical replay, and HTTP read and approval contracts.
- **Verified locally** · Fresh V13, populated V12 upgrade, atomicity, late and competing recommendations, tenant-scoped reads, a fixed-seed financial oracle, the Compose demonstration, and a bounded TLA+ model with a deliberate failure. [Commands and results](evidence/2026-12-04-v13-release.md)
- **Deferred** · The 1,000,000-payment run due to Windows host disk capacity. The V11 100,000-payment run remains the latest full-scale financial verification. V13 performance at that scale remains unmeasured. The historical V11 HTTP 503 has no confirmed root cause.
- **Published** · Private `Sudharsan-M-16/VERITY` advanced by fast-forward from `5b3cdd4` to `f9772f67d469cffbdc1d1156d1245d9c936edd09`. A separate remote ref lookup confirmed the exact release SHA. [Release commit](https://github.com/Sudharsan-M-16/VERITY/commit/f9772f67d469cffbdc1d1156d1245d9c936edd09)
- **Hosted V13 verified** · The existing manual run completed successfully against the exact release SHA. Logs report 6 Java unit, 32 PostgreSQL integration and 12 Python tests. No new hosted run was dispatched during OMEGA work. [Hosted run](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)
- **Outside this release** · Releasing an existing manual allocation or revoking it after late evidence requires a separate controlled workflow.

Next executable action for local reproduction from the V13 commit:

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.2.0/24 -DbPort 55458 -HttpPort 58133 -Durability -SmokePayments 20 -SmokeSeed 81 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
```

## V12 flagship checkpoint

V12 durably records read-only payout recommendations with immutable evidence and rule settings, overlap detection, stale evidence and historical replay. The PostgreSQL suite verified fresh schema installation, upgrade from V11, tenant isolation, ledger immutability and the worked split workload. The final test counts are 36 Java and 12 Python. [Verification](evidence/2026-12-04-v12-recommendations.md)

The V11 100k remains the latest full-scale result. Raw NDJSON parsing streams, the financial verifier holds state in memory, and available disk remains below the preliminary 1M database-only estimate. The original V11 HTTP 503 remains unexplained. The successful retry saw zero live HTTP 503 retries. Hosted CI and remote publication remain pending.

V12 ended before recommendation approval. This command reproduced its baseline before the V13 implementation:

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.252.0/24 -DbPort 55455
```

## V11 advanced checkpoint

The latest local schema is V11. The adjustment feature is in local commit `bb727bf`. The private release checkpoint remains `5b3cdd4`.

| Gate | Observed state |
| --- | --- |
| Polling | Both V10 orders and idle costs verified. Keep the 100 ms default. [Evidence](evidence/2026-12-04-v10-reverse-polling.md) |
| Adjustments | One reviewer-approved INR shortfall policy verified with stale and concurrent approvals, restricted privileges, and a forced journal-line rollback. [Accounting policy](adr/0008-confirmed-payout-shortfall.md) · [Regression](evidence/2026-12-04-v11-adjustment-regression.txt) |
| Matching | Production retains versioned exact references and explicit splits. The offline bounded subset preview verified three unique suggestions and seven abstentions in ten independent synthetic cases. Production allocation with the preview remains open. [Evidence](evidence/2026-12-04-matching-preview.md) |
| Multi-tenant | Six verified runs with balanced and dominant traffic and 1, 2, 4 workers. Distinct HTTP credentials and independent tenant oracles. [Results](evidence/2026-12-04-multi-tenant.md) |
| Correctness | The final local gate passed 33 Java and 12 Python tests, with zero failures or skips. It included the added tenant-ingestor isolation test. TLC reached 29 distinct states and the deliberately partial posting failed the invariant. [Formal evidence](evidence/2026-12-04-shortfall-tlc.txt) |
| 100k | V11 passed the complete 100k gate with 365,000 receipts and eight SQL checks. The initial HTTP 503 failure and its volume are retained. [Exact command and results](evidence/2026-12-04-v11-100k.md) |
| 1M | Deferred. Host free disk space is about 25 GB, below the preliminary database-only estimate. Raw NDJSON hashing now streams, and financial maps still grow with the workload. |
| Observability | Live Compose verification observed nine completed inputs and one adjustment in Prometheus, eight Grafana panels, and auditor denial at the scrape endpoint. [Observed metrics](evidence/2026-12-04-v11-monitoring.txt) |

Raw V11 100k evidence is in `.local/verity-check-0a45260e8e-workload`. The initial failed volume is `verity-check-697ea69b03`. The final adjustment regression used `verify-local.ps1 -NetworkSubnet 10.92.238.0/24 -DbPort 55451` from the adjustment worktree. The observability gate used `verify-observability.ps1 -NetworkSubnet 10.92.241.0/24 -ApiPort 58119 -GrafanaPort 53004`.

## V10 historical checkpoint

Workspace VERITY, branch `codex/verity-core`, PostgreSQL schema V10. This release descends from GitHub checkpoint `5c86ffe`. Product code and the matched benchmark are in local revisions `0e3912a` and `72fa564`. The original Recon checkout is preserved. The authoritative `MASTER_PRD.md` has SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

| Milestone | Verified scope and gaps |
| --- | --- |
| M0 | Fresh PostgreSQL migration, V5-to-V8 upgrade and payment-projection backfill, local worker/API startup, and pinned Compose deployment verified. |
| M1 | Durable intake and raw evidence, idempotency, scoped authorization, exact ledger arithmetic, refund caps, immutable records and linked reversals passed. The NDJSON path validates every event and tenant before using the same per-event receipt transaction. |
| M2 | Verified durable payment and payout cases, exact references, source cutoffs, late resolution and reopening, safe ambiguity, and normalized allocation. V10 adds version-pinned manual payout review with append-only evidence. Payment review, compensating adjustment posting, broader matching, and unsupported-currency cases remain open. |
| M3 | Verified worker death, backend termination, unavailable storage, bounded retries, replay, rollback, concurrent approvals, and progress by one tenant while another held an advisory lock. Tenant serialization remains part of the design. |
| M4 | Four V8 100k runs verified the same complete state. The matched pair showed 241.999 versus 249.494 DONE events/s and payout p95 1,280.533 versus 1,220.751 s. HTTP admission was slower for the candidate. V10 verified two 5k polling trials and the packaged smoke. Tuning stays opt-in. |
| M5 | V10 local release-equivalent verification passed 31 Java and six Python tests, a disposable PostgreSQL restart, and a 20-payment oracle check. The API schema and policy walkthrough are updated. Hosted CI is pending authorization and cost confirmation. |
| P2/P3 | Verified immutable payout-policy versions, a bounded draft and historical replay, manual payout maker-checker, and the bounded receipt and payout review models with their mutations. The extended suite adds 128 Java explicit-split seeds. Broader matching, compensating journals, and 1M remain open. |

## Reproduction and evidence

- [Profiled V8 10k repeat](evidence/2026-12-03-v8-profiling.md). API execution samples were dominated by BCrypt. Among recorded SQL statements, the tenant advisory lock accumulated the most time, much of it waiting.
- [Equivalent seed-52 input on the batched 10k configuration](evidence/2026-12-03-batched-10k.md). Canonical financial results matched. Co-location, intake shape, worker batch and verification transport differ, so the run does not isolate a throughput effect.
- [Verified 100k run](evidence/2026-12-03-100k.md). 100,000 payments, 365,000 events, 20,000 payouts, 245,000 journals, eight zero SQL counts, and 5,704 request latency samples.
- [Backlog drain evidence](evidence/2026-12-04-backlog-drain.md), [raw profile summary](evidence/2026-12-04-backlog-drain.json), and [research report](RESEARCH.md). The joined baseline recorded 225.803 completed events/s and 83.351 s payout p95 in the 5,000-payment drain. The same-configuration staged query recorded 185.563 and 105.710 s. Both verified the same payments, payouts, receipts, journals and eight SQL invariants.
- [Keyed 100k repeat](evidence/2026-12-04-100k-repeat.md). Complete oracle and SQL verification passed. Payout p95 from the last receipt was 1,363.670 s, including observed Windows Modern Standby, versus 1,194.513 s previously. At receipt admission the repeat recorded 2,512.573 events/s, versus 1,643.599 previously. The profiled repeat confirmed correctness. Timing needs an uninterrupted matched comparison.
- [Matched awake-host pair](evidence/2026-12-04-matched-100k.md). Both oracle gates passed and both worker JARs contained identical file data.
- [V10 polling comparison](evidence/2026-12-04-v10-polling.md). Observed throughput increased 33.3%. Aggregate advisory-lock time increased 4.2×. Both results matched the independent oracle.
- [V10 release regression](evidence/2026-12-04-v10-regression.txt) and [payout review model](evidence/2026-12-04-payout-review-tlc.txt). The first V10 migration attempt exposed an implicit primary-key reference. Explicit foreign-key columns fixed it. The next regression exposed the old migration-count expectation and MVC error dispatch masking 400/409 as 403. A scoped problem handler restored the API responses.
- [Formal evidence](evidence/2026-12-04-tlc-results.txt). The good run exited `0`, generated 7,392 states and reached 1,741 distinct states at depth 17. The deliberately weakened transition exited `12` on `PostedFromTerminalEvent` at depth four. [Exact TLC commands](../verify/formal/README.md)
- [Keyed regression](evidence/2026-12-04-keyed-regression.txt) includes the concurrent refund cap fixture, real process failures, SERIALIZABLE retry and database restart. Separate runs checked the [joined control](evidence/2026-12-04-joined-regression.txt) and [batch rewriting](evidence/2026-12-04-rewrite-regression.txt). See the [transaction-mode trials](evidence/2026-12-04-transaction-modes.md), [golden case matrix](evidence/golden-matrix.md), [core gates](evidence/core-gates.md), and [observability evidence](evidence/2026-12-03-monitoring.md).

## Completed benchmark and verification commands

The exact keyed regression and completed 100k commands were:

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:VERITY_WORKER_CLAIM_LAYOUT = 'keyed'
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.219.0/24 -DbPort 55442 -HttpPort 58100 -Durability -SmokePayments 20 -SmokeSeed 66 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
Remove-Item Env:VERITY_WORKER_CLAIM_LAYOUT
python -m unittest discover -s verify -p 'test_*.py' -v
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.220.0/24 -HttpPort 58101 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout keyed -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
```

The joined verification used `VERITY_WORKER_CLAIM_LAYOUT=joined` and `.\scripts\verify-local.ps1 -NetworkSubnet 10.92.221.0/24 -DbPort 55443`. The rewrite verification used `VERITY_WORKER_CLAIM_LAYOUT=keyed`, `SPRING_APPLICATION_JSON={"spring":{"datasource":{"hikari":{"data-source-properties":{"reWriteBatchedInserts":"true"}}}}}`, and `.\scripts\verify-local.ps1 -NetworkSubnet 10.92.224.0/24 -DbPort 55444`. Both used the same local Temurin installation.

The joined and keyed-plus-rewrite commands below ran sequentially on an awake host. Those named test networks are retained with the stopped projects.

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.225.0/24 -HttpPort 58104 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout joined -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.226.0/24 -HttpPort 58105 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout keyed -WorkerPollMs 100 -RewriteBatchedInserts -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
```

The V10 Java gate ran from `.local/policy-worktree` with the same Temurin 21 distribution.

```powershell
$env:JAVA_HOME = (Get-ChildItem ../jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.230.0/24 -DbPort 55448 -HttpPort 58109 -Durability -SmokePayments 20 -SmokeSeed 76 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py' -v
```

## Completed reverse polling commands

Repeat the V10 polling comparison in reverse order, including an idle observation sample. Use a process-scoped wake request. From the repository root use the same verified input and fresh subnets:

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -NetworkSubnet 10.92.233.0/24 -HttpPort 58112 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 20
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -NetworkSubnet 10.92.234.0/24 -HttpPort 58113 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100
```

A subsequent matched V10 100k pair can test the chosen poll interval while controlling input, instrumentation, and durability. The broader matching and compensating-adjustment gates remain separate from those timing experiments.

## Next executable action

Run the bounded preview fixtures as the starting point for a persisted, read-only case recommendation. The next production gate must test overlapping candidates, proposal staleness, and tenant isolation before it permits an allocation.

```powershell
python -m unittest verify.test_match_preview -v
```

The current local release gate used the following command after the two-tenant matrix. GitHub hosted CI and publication remain pending.

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.248.0/24 -DbPort 55452 -HttpPort 58126 -Durability -SmokePayments 20 -SmokeSeed 76 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py' -v
```

From 1c4b144, [allocation gate](RELEASE-GATES.md#allocation-browser-verification) passed. Added optional bounded paced tenant admission and five-second progress reconstruction. Python discovery passed 32 tests. Next verify paced inputs against clean committed code.
