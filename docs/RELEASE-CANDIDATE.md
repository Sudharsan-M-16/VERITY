# VERITY Enterprise local release decision

## V2.1 local evaluation

V2.1 branch [`1197f1c`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50128597546) and published main [`eab9fd7`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50129586939) share tree `f53291e10ffec56b67b2738221c75d9bb973703c`. Both hosted runs passed 231 tests each. The following artifacts are for synthetic INR evaluation. The [later local review changes](review-closure/RESULTS.md) have separate evidence. No production release was authorized.

| Component | Qualified identity |
|---|---|
| Application source, existing migrations through V26 | `d08752a3392787b9a8990030877f551ee0927957` |
| Application image | `sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7` |
| Application source archive SHA-256 | `3ec089272db32d7c5606f3c58e17fe9ff73c28186361fd3d6176ef667cf13f8b` |
| Cross-host JAR SHA-256 | `e87e3baf29b47da989a584f56843b6c9e17910ae0fb9d44a4676025526aa60c1` |
| [CycloneDX inventory](v21/d08752a-bom.json) SHA-256 | `8dee7c5264ebbfb43a0387e8a4024465d5dcad55f3111245ac39179fd5d7de4b` |
| PostgreSQL image | `sha256:615d208f870793830d88c44b88fd39bf1aefc169857f373aba8cb688e8abf6b4` |
| Keycloak | `quay.io/keycloak/keycloak:26.8.3@sha256:d4b6ba7b426d96b94d4b47d631d6eaa435c86a4857785491522aec92c51bc222` |
| Last harness change, corrected benchmark | `4406f14b63f6b45c006891aadf2bc7ecbb940fe7` |
| Clean clone, regression, demo ZIP | `f3a07d6c357208981f6761da00fff013a4261f6a` |
| Consolidated [results](v21/qualification.json) and [measurements](v21/PERFORMANCE.md) | `c014bf4e964d3976808ceecec6e502ca00d7dda8` |

The [reproduction procedure](EXTERNAL-REPRODUCTION.md#v21-local-checkout) uses the exact source for each gate. The clean build matched the 35,735,735-byte signed candidate JAR. XML and portable reports establish 12 Java unit, 63 PostgreSQL integration, 142 Python and 14 Node passes, no failures, errors or skips. The parent PowerShell exit status was lost on interruption. Retained output includes `BUILD SUCCESS`, final database stop and the durable reference comparison. Follow-up comparison and portable commands exited 0. The release-policy rehearsal accepted two and rejected six scenarios. Local signing verified the enrolled key and rejected an untrusted key and altered inventory.

[Maple and Cedar](v21/operations.json) identify the separate site-controller revisions, service images, actions and outcomes. One expected incompatible rollback was refused. V2.1 can return to the adjacent V2 application on the updated service pins. Preserve pre-upgrade backups. No schema downgrade is supported. Read the [operator guide](PERSISTENT-DEPLOYMENT.md#v21-on-the-qualified-host), [acceptance register](v21/ACCEPTANCE.md) and [current holds](RESIDUAL-WORK.md#v21-release-holds). Unconditional V29 acceptance remains withheld.

## V2 local evaluation

The handoff on `codex/verity-v2` descends from `592048054b42455322231d1e7dc6c21722f4af31`. Commercial publication and hosted results below belong to earlier revisions. V2 remains local. See the [applicable test runs and failure history](v2/engineering.md), [exact inventory](v2/f474653-bom.json) and [manifest](v2/qualification.json).

| Component | Frozen identity |
|---|---|
| Application and PostgreSQL migrations through V26 | `f474653d771c37c63e9aa036ed363a9fa93afe9d` |
| Site scripts and bounded signed delivery | `acefe3880ee55813fd875183e02cab87568668e9` |
| Offline demo and final browser assertions | `c7f831512f3375a7bcbd9532317e6a34d63f9de6` |
| Reconciled evidence | `6b91728c233a525bb81efa1fbcf64deb94f6a50d` |
| Installed application image | `sha256:e630398376d45cad77816925c5715f5b841009be6db6eb2e381cea75a9367582` |
| Source archive SHA-256 | `be3299a731edb0b009029f3c940eeb6a5bd57201f29b226ccd4f67393dda7b28` |
| Linux application JAR SHA-256 | `10260d664ef7c5cd0fe5daf83d5a67a4630e4f9f2e6490d3850195de6bf80199` |
| CycloneDX inventory SHA-256 | `b51bcf56637728484657337600c0dbc82e8b9a01406d2173e56ad4a42317b4f2` |

The [V2 site](PERSISTENT-DEPLOYMENT.md#v2-rehearsal) must use its own explicitly enrolled rehearsal trust. A commercial application rollback on the migrated database is blocked. Keep the paired pre-upgrade backup and use isolated recovery. V29 and production permission remain withheld. The older candidate notes below retain the branch and publication status as recorded at the time.

## Commercial application and review branch

Branch `codex/commercial-product` starts at published `eb001ec7a5958740f5b260e0be0432352d35ad1c`. Use [the measured run](product/verification.md) for the candidate, [site operation](PERSISTENT-DEPLOYMENT.md) for the installed rehearsal and [remaining decisions](RESIDUAL-WORK.md) for approval. No change in this branch has been published.

| Item | Identity |
|---|---|
| Application and source archive revision | `a963029569ceab2876c5d3e03f8fcd8d977dca9e` |
| Image ID | `sha256:b81f10ac488aa25d6cc3139c28a7f4c40e80f02e57e1e2c792cb6cb1af861433` |
| Site configuration | `89f63627739f155520755a23fcf69dff6849a9af` |
| Compatible rollback | `3630245de3f773c0ed251a48c5421bb66f04a205` |
| Artifact ledger | `60092779693b05a0a30c587794bbd243c0355450` |
| Browser qualification | `252e9f4b525129daa13114ffc1dbc94a3df9c3be` |
| Integrated regression | `8cdbef8f0879e473892d05ec41bd96e1a2a9837b` |
| Site and test evidence | `41e4983871a6cfac7c56b6a9b1fcf5adae2a2935` |
| Supplier comparison | `7d32d9dfae7d472e10393aa095c2019aeed5d068` |
| Supplier evidence | `95f0fac6ddda53e9bed6803580954a3f30be4395` |
| Evidence consistency check | `b31c726347910050eba086d8dbc423d64fdd403f` |
| Operator and reviewer instructions | `e717468d3c7e76f987936a3cdabda02c6ecf869c` and `3b6e51b15e04d0822679d0b15364f71534cfd1c0` |
| Clean integrated build and 42-dimension assessment | `862a652551439ca2e85aaae8f00ec9417ba4c8e0` |
| Package comparison, [clean evidence](product/evidence/a963029-clean.json) and [range audit](product/verification.md#handoff-audit) | `71c33e5df0398cd8ca9ea480cca291fa7a6c0e1c` |

**LOCALLY_COMPLETE** for the frozen commercial engineering scope. This is a handoff for review. The [matrix](product/ACCEPTANCE_MATRIX.md) records 39 verified and two protected requirements. G2 and X1 through X4 remain open. No further local engineering run is required on this unchanged scope. A supplier change, new review finding or different release candidate requires reassessment of the affected evidence. Unconditional V29 acceptance and production deployment remain withheld.

Use `git rev-parse HEAD` for the checked-out review tree. Only build or select the signed application by its full pinned source revision. Verify the [archive, package and component hashes](product/verification.md#what-ran). A subsequent documentation commit cannot become a new release image by implication. The retained sites are stopped. The operational evidence permits local rehearsal only.

## Previous persistent candidate

The historical statement below describes the earlier branch before solo publication. It is not the current publication decision.

**Local persistent deployment verified. V29 and publication of this branch remain on hold.** Use the [operator procedure](PERSISTENT-DEPLOYMENT.md) and [measured results](evidence/persistent-site.md). The [published baseline](evidence/owner-9535cbb.md) has its own CI and repository controls. No hosted test or approval of the new profile is implied.

| Persistent deployment | Exact scope |
|---|---|
| Published parent | `9535cbb582b8d3bba8c9a818fcb6e25d89958be6` |
| Local infrastructure and verification | `c9bb9a51159b74878fd0024fb9bcfbb78991e22a` on `codex/persistent` |
| Current application | `3630245de3f773c0ed251a48c5421bb66f04a205`. No Java, schema, Maven or Dockerfile changes. |
| Compatible rollback | `fa79a57903805060b926f9da59424b091baf7d2f`. The supported transition retains the current schema. |
| Local regression | 177 passed, zero failures, errors or skips across the scoped runs. This total includes unchanged tests from the preceding suite. The live drills and Firefox observations are separate. |
| Decision boundary | Synthetic INR, one host, explicit local enrollment, no external issuer or off-host evidence. [Three supplier holds and external conditions](RESIDUAL-WORK.md) remain open. |

## Original application qualification

| Artifact | Commit or SHA-256 |
|---|---|
| Application and runtime infrastructure | `3630245de3f773c0ed251a48c5421bb66f04a205` |
| Verification including logical rollback | `6d415291ae3aa749f21b3a6b469a4903f22cefe5` |
| Recovery and suite evidence | `62a8f5ef72bd6b57ab444dd164bce0b85fc7765b` |
| Physical recovery harness | `a31345523148ab7c6c62387efd163bb096682aa1` |
| Master PRD | `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378` |
| Application image | `cf3cfaeba947e218490e707a97b85dc5c83f85f68e1bfb01fa5652682c6f9711` |
| JAR | `0af3bfd17762cc8f7c7ff530082643e1f018f7edd8227232f708f8c0ee4f3522` |
| [CycloneDX inventory](evidence/3630245-bom.json) | `3441456cae88f352b48ad702aede1aea32002ef5c6f8d4aaf905b0066cbbfab3` |
| Patched PostgreSQL | `12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97` |
| Patched Grafana | `00462f7b31409cd4ed040957afdf20791ab961b3b087f7366c58e4a6663dd5d9` |

## Integrated observations on 3630245

- **158 tracked tests passed, zero failed or skipped** in the final respective runs. [Java and PostgreSQL](evidence/3630245-local.json) contribute 12 and 45. The [clean checkout](evidence/3630245-recovery.json) contributes 95 Python and six Node tests. Counts exclude private workspace files, browser scenarios, six bounded models with six deliberate faults detected, ten governance mutations and eight release policy cases.
- Java, schema and model inputs tested at a76affe are unchanged. Check with `git diff --exit-code a76affe 6d41529 -- src pom.xml .mvn mvnw verify/formal`. The JAR matches fa79a57. The container OS changed, so the image-dependent gates ran again. The 5444388 pressure checkout precedes only monitoring-test and logical-restore verifier corrections. No workload code changed.
- [Browser, contract, two-instance staging and monitoring](evidence/3630245-local.json) exercised tenant separation, shared sessions, idle expiry, MFA, logout, rotation, grants, operator conflicts, populated approval queues, financial reversals and reporting. At the monitored stop the queue became unavailable and the alert fired. The original 291 completions and report fingerprint returned and five further events produced three journals.
- [Pressure, physical and logical recovery](evidence/3630245-recovery.json) include 3,650 accepted events and ten verified retries, a fenced promotion, reconstructed standby, blocked synchronous commit and cross-timeline recovery. Missing history, missing or truncated WAL and a damaged backup were rejected. The portable walkthrough preserved all 44 table fingerprints and historical totals across rollback to fa79a57 and return. The three stages contained 10, 13 and 16 journals. Across these experiments and the container gates, 40 + 8 + 96 + 24 = **168 zero-violation SQL results**. These include repeated invariants on different states.
- [Runtime and toolchain review](evidence/3630245-components.json) ties the app to 219 components and 79 nested JAR hashes. The signed Ubuntu snapshot addressed three [USN-9787-1](https://ubuntu.com/security/notices/USN-9787-1) version matches in each of the application and Grafana images. The same feeds returned zero remaining matches over 152 and 215 predicates respectively. Coverage was 67/140 and 59/115 packages. Local ephemeral signing rejected altered content and an unlisted principal. Trusted signing remains external.
- [Reproduce the gates](EXTERNAL-REPRODUCTION.md) from the local history. The [earlier research](RESEARCH.md) retains its original scope, including 100k at 1d6311b. No independent-host, production-capacity or certification claim follows.

## Earlier financial candidate on fa79a57

**Decision — scoped non-security checks passed. V29 acceptance and publication are withheld.** This candidate covers synthetic INR on one host. The [open conditions](RESIDUAL-WORK.md) still require dedicated assessments, a combined release regression and external participation.

| Identity | Revision or SHA-256 |
|---|---|
| Cached public baseline, `verity/main` | `95b0fe217d06039aeedec70bf1d1c5210360ea2e` |
| Owner-tested application and local starting point | `0b11d3d775b340a517a60f0af9fcb800100391b7` |
| Application, including rebuilt console and queue gauges | `fa79a57903805060b926f9da59424b091baf7d2f` |
| Deployment definitions | `dbb72405a6164b1e4e033ebb43e70819df429c07` |
| Earlier physical recovery harness | `a31345523148ab7c6c62387efd163bb096682aa1` |
| Verification tree through report restore | `f570aaa76040bf156f1eac5c9976a42c85e1f81d` |
| [Evidence and offline reproduction](evidence/fa79a57-financial.json) | `89362ac5a02f8582d63cc50314dacca0534f1d1e` |
| Original [master PRD](MASTER_PRD.md) | `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378` |
| Build input archive | `571a9fe6bba9af7613edcb4c9a5e42a0fb484967251614f0a193154055419b4e` |
| Running API, worker and migration image | `sha256:0b60925325408e19e6d92e79e110965f5fbc193cf90b3e60727a18c7aa478f03` |
| Container JAR | `0af3bfd17762cc8f7c7ff530082643e1f018f7edd8227232f708f8c0ee4f3522` |
| Fresh host JAR | `0c397908a3da5ab042c0e0d50541026f244db445feb04fa5b2621d510ae92d71` |

The host and container JARs have 370 identical uncompressed entries, including 79 nested JARs. The archive bytes differ. The [record](evidence/fa79a57-financial.json) lists every entry changed from the owner's image and the earlier recovery image, plus service IDs and exact harness revisions. Use `git log -1 --format=%H -- docs/STATUS.md` to resolve the documentation checkpoint. Check the actual running IDs on each reproduction.

### What was executed

| Gate on fa79a57 | Result |
|---|---|
| [Selected ordinary regressions](EXTERNAL-REPRODUCTION.md#scoped-financial-regression) | 7 Java unit, 24 real PostgreSQL integration and 10 focused Python tests passed. Zero failures or skips in that selection. Three PowerShell startup fixtures passed separately. The [63-operation matrix](API-COVERAGE.md) matches routes and source references. |
| Ledger and restart | Upgrades from populated V5, V12 and V17, exact references, late evidence, split ownership, serializable retry, rollback, competing workers, receipt replay and interrupted reconciliation passed. During the storage stop a retry returned HTTP 503. The accepted run finished after recovery. |
| [Independent comparison](../verify/financial_reproduction.py) | Seed 81 matched 73 events, 20 payments, four payouts and 49 journals. The only discrepancy was 150 paise on `bench-81-1`. The same amount remained receivable. |
| [Edge, API and PostgreSQL](../verify/business-console.cjs) | At 390 × 844, both 26-item review inboxes reduced to 25. Keyboard paging, delayed selections, 26 decisions, exact INR beyond the safe integer range, the 128-character allocation reference, linked write-off compensation, bank and chargeback reversals and report refresh passed. |
| [Operations](OPERATIONS-RUNBOOK.md#prometheus-triage) | Eight alert rules and local fixtures passed. The eight dashboard panels returned data. A database stop made the queue unavailable, triggered the alert and cleared after restart. The original 291 completions and report digest agreed. Five new events produced three journals. |
| [Portable installation](DEMO.md#walkthrough-setup) and [logical restore](EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough) | A new project using pinned PostgreSQL retained 14 events. After restore, 44 table counts and row digests matched. Rollback to 0b11d3d and return to fa79a57 preserved existing journals, report totals and receipt IDs while growing to 22 completions and 16 journals. No schema downgrade. |
| SQL checks | Eight invariant queries returned zero at each of six observations across the smoke, monitored browser, portable demo and three restore stages. These 48 results reuse the same eight checks. |

### Reproduction check

Running [the offline procedure](EXTERNAL-REPRODUCTION.md#offline-financial-check) from a complete archive of `89362ac` on Windows Python 3.12.4 and Fedora WSL Python 3.13.13 returned the same recorded digest. Both runs used the same physical machine. The API matrix and 10 selected Python checks also passed from that archive on Windows. Repeat runs count once. The source archive used for the separate Maven build lacks the historical documents required for the Python checks.

### Evidence boundaries

The owner recorded 143 passing tests on **0b11d3d** (8 Java unit, 45 PostgreSQL, 84 Python and 6 Node), 16 zero counts, 10 detected governance mutations, 8 policy scenarios, six bounded models and six named faults. Local Maven XML confirmed the Java counts. Browser, model and provenance copies matched the retained originals. Python and Node totals follow the owner's record. Both approval queues had two proposals before one review each, even though a later page observation found them empty. The owner BOM contains 219 components. The new artifact needs its own full release and provenance checks. The private manual note remains separate. No total here adds different runs or historical tests together.

The worker, matching, schema migrations and bundled libraries are unchanged from the [earlier pressure and recovery build](RESEARCH.md#1dc04c9-local-results). Those records support the unchanged mechanisms. They do not measure performance, fencing, physical backup or cross-timeline PITR on fa79a57. No formal protocol changed. The [100k benchmark](RESEARCH.md#enterprise-100k-qualification--2026-12-12) remains specific to 1d6311b. The new smoke and restore do not establish sustained service levels or off-host recovery.

## Historical decisions

Revisions, commands, limitations and publication statements below apply to their named builds.

## Decision for 1dc04c93800aaf9acc27e25399e3cf56ea79acbc

**V29 remains open.** Local synthetic INR only. Infrastructure dbb72405a6164b1e4e033ebb43e70819df429c07, recovery harness a31345523148ab7c6c62387efd163bb096682aa1. Evidence e8bc0c14127a40f65e0f6a3d47804357718673f1. Application image `sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443`, archive SHA-256 `6a49dade2f987aab7aae5c2de6d356d8735af9feb27aa72e5e2d126a817f8cac`. [BOM](evidence/1dc04c9-bom.json) SHA-256 70b1c418c33b16c0722d29defe146975a5bd276d8044782ea3005f7b4745d506. All 219 components match c562bde, including 79 nested JARs. Ephemeral signature verified and tampering and wrong signer rejected.

[Regression](evidence/1dc04c9-regression.json) covers 8 Java unit, 45 PostgreSQL integration, restart, outage 503, scoped work recovery, 20 payments, 49 journals and four payouts, browser governance, two-instance identity, six correct models, six detected faults and eight release policy outcomes. Additional 79 Python tests and six Node tests give 138 passing with zero failures or skips. Both governance exports and ten mutation controls passed. 160 zero counts across browser, identity, regression, [pressure](evidence/1dc04c9-pressure.json), [physical recovery](evidence/1dc04c9-recovery.txt), [logical restore](evidence/1dc04c9-restore.json) and [two monitoring profiles](evidence/1dc04c9-monitoring.json). Clean service build evidence from trial 153 applies to identical derivative IDs. Service installation trials used fresh databases, separate from the populated restore. [Open findings](RESIDUAL-WORK.md) prevent acceptance.

## Local evidence 23ba0d4

[Regression](evidence/89dbb39-regression.json) for 89dbb39 on dbb7240 with recovery harness a313455. Java 8 unit and 45 PostgreSQL integration passed, zero failures or skips. Restart and 503 passed, 20 payments, 49 journals and four payouts verified. Two-instance identity passed, 16 zero counts. Six models passed, six faults detected, eight policy outcomes correct. [BOM](evidence/89dbb39-bom.json) matches c562bde across 219 components including 79 nested JARs. Local signature accepted, tamper and wrong signer rejected. No trusted release signature.

[Monitoring](evidence/89dbb39-monitoring.json) used clean databases with the pair rebuilt without cache in trial 153 and the portable fallback. Both passed. [Recovery and pressure](RESEARCH.md#89dbb39-recovery-and-pressure-harness-a313455) include a failed drill before the bounded wait correction. Trials 160, 161, 162, 165, 166, 167, 168 and 169 returned 160 zero SQL counts in total. Earlier benchmark 1d6311b remains historical. Final acceptance remains open.

## V29 review for 89dbb39

**Open.** Application 89dbb39551211d5c6b99b4054922266e779512c7, infrastructure dbb72405a6164b1e4e033ebb43e70819df429c07. Image `sha256:54a29e5b6ef9f07ce92b7cb3fb7093a14b9d5d856072798bcd20d46ad5abc618`, saved archive SHA-256 `f5b955d8a1f7c8a39568afff03c87aec9b61eccd1ea9e14756058e921e3d2354`. [Live API and browser results](evidence/89dbb39-browser.json) and [reproduction](STATUS.md). Same INR and deployment scope. [Register](RESIDUAL-WORK.md) governs acceptance. Earlier builds below retain their own results.

## V29 decision for build c562bde

**Open.** Build revision `c562bde245b452cac729c389105601f32b953547` uses Maven 3.10.3. Application sources remain identical to 5debe80. Service infrastructure checkpoint `a55b680f8aae783d7994e0456ffe642ed527198f` remains unchanged. Resolve evidence with `git log -1 --format=%H -- docs/evidence/c562bde-regression.json`. Master PRD SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Supported scope remains synthetic INR on the local PostgreSQL topology.

[Run extracts](evidence/c562bde-regression.json) include image, JAR and build archive digests. [BOM](evidence/c562bde-bom.json) SHA-256 `baca3267de31e3c5a07fbc96b49aa71c0f78f8ff19207410ca741ea59371b5be`. All 219 component records equal the prior BOM. Only the classpath order index changed among 331 JAR entries. No duplicate class paths excluding module descriptors across 79 nested libraries. Ordering can affect resource lookup. Retain 5debe80 as the previous qualified reference while the [open gates](RESIDUAL-WORK.md) remain.

Regression 136 passed eight unit and 45 integration tests, including populated migrations. Restart and storage smoke returned temporary 503, preserved scoped work and matched the previous 73-event financial digest. Browser 140 passed governance and keyboard checks, 61 malformed credential denials, 59 wrong-role denials and two anonymous public routes. Attempt 137 timed out because the edited test had a misencoded UTF-8 heading separator. Restoring the original heading bytes fixed the harness. Staging 138 passed shared sessions, idle expiry, MFA, revocation and key rotation. SQL counts were 8 + 8 + 16 with zero violations, including repeats. Formal and provenance 139 passed six models, six expected counterexamples, eight policy fixtures, repeatable inventory, ephemeral signature and two rejection controls. All final wrappers exited zero. Ten governance mutations detected against **earlier** exports. Requalify recovery, pressure and installation with the rebuilt artifact before transferring those claims.

### Reproduce c562bde on the local fixture

Use JDK 21, PowerShell 7, FedoraLinux-42 and the [local service pair prerequisites](EXTERNAL-REPRODUCTION.md). Preserve retained projects. Verify free subnets and ports, memory and immutable service IDs. These are recorded local image IDs. For a separate build record its own ID and archive SHA before substituting the inspected ID. Run each gate separately and reassess resources between runs.

```powershell
wsl.exe -d FedoraLinux-42 -- sh scripts/build-local-release.sh c562bde
if ($LASTEXITCODE) { throw "Build failed" }
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.136.0/24 -DbPort 55636 -HttpPort 58436 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
if ($LASTEXITCODE) { throw "Gate failed" }
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.140.0/24 -HttpPort 58441 -ReleaseRevision c562bde245b452cac729c389105601f32b953547 -ReleaseImage sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
if ($LASTEXITCODE) { throw "Gate failed" }
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.138.0/24 -HttpPort 58438 -OidcPort 58439 -PeerPort 58440 -Staging -ReleaseRevision c562bde245b452cac729c389105601f32b953547 -ReleaseImage sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
if ($LASTEXITCODE) { throw "Gate failed" }
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/check-models.ps1
if($LASTEXITCODE){exit 1}
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local-provenance.ps1 -Revision c562bde245b452cac729c389105601f32b953547
if ($LASTEXITCODE) { throw "Gate failed" }
```
Replace the local PowerShell path with pwsh if necessary. To compare JARs copy /app/app.jar from each stopped image container to separate local paths and run `python -m verify.rebuild_compare OLD.jar NEW.jar`.

## Local follow-up to 5debe80

Production source unchanged. Test revision 1bb5c420c915c5af2d2b8763cdb7a3d41f4ae8b4 used JDK 21 and the local PostgreSQL derivative below. Regression 124 passed 8 unit and 45 PostgreSQL tests with zero failures or skips. Wrapper exit 0, outage 503, durable scoped-run restart and stable receipt replay. Smoke seed 81 verified 73 events, 20 payment projections, 49 journals and four payouts. Canonical SHA-256 `869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108`. All eight SQL violation counts were zero.

Use a fresh subnet and ports. Re-run the verifier after Maven has finished. Old exports lack the linkage and cutoff fields.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.124.0/24 -DbPort 55624 -HttpPort 58424 -DatabaseImage sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify *> .local/regression124.log
if ($LASTEXITCODE) { throw "Regression failed" }
python -m verify.governance_mutations target
python -m verify.governance_mutations docs/evidence/2026-12-14-governance
python -m verify.api_matrix
```

[Pressure evidence](RESEARCH.md#bounded-connection-pressure-at-d6a88b6) is a separate container workload. Prior release-image, browser, identity, recovery, signing and formal results below retain their original revisions.

# VERITY Enterprise local candidate 5debe80

**V29 acceptance remains open.** Application revision `5debe804e09889c3db5d6d0ac41129c817d382c9`, infrastructure and recovery checkpoint `ba84ba759cdda4ca693acc536d665a855921191a`. Resolve the evidence commit with `git log -1 --format=%H -- docs/evidence/5debe80-local.json`. Later documentation commits do not change those binaries. Original PRD SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

[Machine-readable verification](evidence/5debe80-local.json) - [Inventory](evidence/5debe80-bom.json) - [Recovery](evidence/5debe80-recovery.log) - [Disposition register](RESIDUAL-WORK.md) - [Reviewer checklist](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update)

Synthetic INR only. Deployment was local Windows with FedoraLinux-42 WSL and Docker, PostgreSQL 18.7, API and worker services, and an additional API and local OIDC provider for TLS staging. No independent failure domains. The only production-source change since 59b7160 is the investigation console. The 219 inventory entries including 79 hashed JARs were unchanged. Local signature verification used an ephemeral test key.

| Artifact | Identity |
|---|---|
| Application | `sha256:da2b4c9cbf4f0e841825d455de80bdfd23b91405bcc53f49490dfb278286f54b` |
| Git build input SHA-256 | `3db87748db4ae77117cf2cfef738d5a5d18fb61e6578e4bac78d60d5f9aaa5f2` |
| Inventory SHA-256 | `3f678ab2db1729e7a1957cbef79c88c33ca42fd48fa5e1372d5098593e768438` |
| Database derivative in gates 116?119 | `sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59` |
| Monitoring | [Gate 110](evidence/2026-12-13-monitoring-images.json) on the preceding app, Compose pins ed21667 |

Build in Fedora WSL from a local checkout with both application commits available. The same-host recovery drill requires Linux Docker and the script version at ba84ba7 or later. Reserve free networks and ports. The build produces local image IDs that may differ on rebuild. Record the actual IDs before testing. The lower-rate experiment belongs to 8b99f0b and the historical 100k result belongs to 1d6311b.

```sh
sh scripts/build-local-release.sh "$(git rev-parse 59b7160)"
sh scripts/build-local-release.sh 5debe804e09889c3db5d6d0ac41129c817d382c9
docker build -t verity-postgres:18.7-u6 infra/postgres
python3 -u verify/recovery_drill.py 5debe804e09889c3db5d6d0ac41129c817d382c9 verity-local:59b7160 10.96.116.0/24 "$(docker image inspect -f '{{.Id}}' verity-postgres:18.7-u6)"
```

Use PowerShell 7 with JDK 21, Python 3.12, Node and the [browser prerequisites](design/enterprise-console.md). Run separately and check each native exit before continuing. Use the reviewed local ID from the build manifest in place of the example if rebuilt.

```powershell
$rev = '5debe804e09889c3db5d6d0ac41129c817d382c9'
$db = (wsl -d FedoraLinux-42 -- docker image inspect -f '{{.Id}}' verity-postgres:18.7-u6).Trim()
$release = @{ReleaseRevision=$rev; ReleaseImage='sha256:da2b4c9cbf4f0e841825d455de80bdfd23b91405bcc53f49490dfb278286f54b'; DatabaseImage=$db}
./scripts/verify-local-provenance.ps1 -Revision $rev
./scripts/verify-local.ps1 -NetworkSubnet 10.96.117.0/24 -DbPort 55617 -HttpPort 58418 -DatabaseImage $db -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.118.0/24 -HttpPort 58419
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.119.0/24 -HttpPort 58420 -OidcPort 58421 -PeerPort 58422 -Staging
./scripts/check-models.ps1
python -m unittest discover -s verify -p 'test_*.py'
python verify/release_tree.py HEAD
```

The earlier reports below are historical.

# Enterprise local qualification candidate 59b7160

Application and image build revision 59b7160e16b663490e330a519c5b75d7b4d9a172 on codex/verity-core. Locate the local evidence revision with git log -1 --format=%H -- docs/evidence/2026-12-13-59b7160-local.json. Original MASTER_PRD SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378. Synthetic INR only. General FX remains offline. V29 open pending remaining assurance, no hosted Enterprise approval. Earlier entries below are historical.

[Selected gate results](evidence/2026-12-13-59b7160-local.json) | [Inventory](evidence/2026-12-13-59b7160-bom.json) | [Notice triage](design/security-and-boundaries.md#runtime-recheck-on-59b7160) | [Owner actions](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update)

Artifact | SHA-256
---|---
Source archive | c399f05943c35eb57a820e87a83323abeb4db8d6b99a295b75e473c2da613398
Docker image | aa1f03584a872a19a84be9c40c8abc15c786a08810e0a2dec73180512f55fb17
Application JAR in image | c98a19184fbc88f532f5c415260cf1bbd3a7c33e58753c22e8d1340b1ea80fdf
Inventory | 7fb404c8e7a545ef59702d9fc6e1f072b05641b466414826d911a210a77c9f7c

Run serially from the evidence checkout on Windows with FedoraLinux-42, Docker, fixture images, JDK 21, Node, Edge, Python 3.12 and PowerShell 7. Use the checked-in release harness at the evidence revision. Supply the full independently checked ID of the resulting local build. The recorded IDs identify one build, without assuming every rebuild is bit-identical. Fresh builds may require network access to the package snapshot and dependency repositories. Use fresh ports and subnets. Run commands separately and require native exit 0.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
$env:JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2'
wsl -d FedoraLinux-42 -- sh scripts/build-local-release.sh 59b7160
./scripts/verify-local-provenance.ps1 -Revision 59b7160
./scripts/verify-console.ps1 -NetworkSubnet 10.96.100.0/24 -HttpPort 58400 -OidcPort 58401 -PeerPort 58402 -Staging -ReleaseRevision 59b7160e16b663490e330a519c5b75d7b4d9a172 -ReleaseImage sha256:aa1f03584a872a19a84be9c40c8abc15c786a08810e0a2dec73180512f55fb17
./scripts/verify-console.ps1 -NetworkSubnet 10.96.101.0/24 -HttpPort 58403 -ReleaseRevision 59b7160e16b663490e330a519c5b75d7b4d9a172 -ReleaseImage sha256:aa1f03584a872a19a84be9c40c8abc15c786a08810e0a2dec73180512f55fb17
./scripts/verify-local.ps1 -NetworkSubnet 10.96.102.0/24 -DbPort 55602 -HttpPort 58404 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
./scripts/check-models.ps1
python -m unittest discover -s verify -p 'test_*.py'
python verify/release_tree.py HEAD
```

The release verification wrapper checked eight offline release cases, rebuilt the inventory and rejected both signature mutations with an ephemeral fixture signer. Logs .local/build-59b7160.log and .local/provenance-59b7160.log. All 79 nested dependency identities and hashes match e876d26. Gate 100 ran hardened API, peer, worker and migrator using the recorded image with shared sessions, fixture TLS and Keycloak. Gate 101 ran the financial browser on the same image. The harness rejected a wrong image ID before startup. See .local/console100.log, console101.log and bad-image101.log. Gate 102 uses Maven locally and containerized PostgreSQL, separate from the recorded Docker artifact. Prior 100k performance remains specific to 1d6311b. Recovery beyond the packaged restart remains historical and same-host.

Current verification exited 0 for both browser gates (16 and 8 zero counts), packaged gate 102 (eight unit, 43 PostgreSQL integration, no skips or failures), Python discovery (39 passed, no skips or failures), six TLC models and six deliberate counterexamples. Packaged smoke independently matched 20 payments, four payouts and 49 journals with digest 869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108 and eight further zero SQL checks. This is 32 SQL checks for the candidate. Trial 97 and gate 96 are separate earlier results. See .local/enterprise-gate-102.log, python-59b7160.log and tlc-59b7160.log.

## Two-instance staging follow-up

[Gate 96 and exact Maven query results](evidence/2026-12-13-identity96.json) supersede the previous staging deferral. Clean 98c547e, unchanged application inputs from e876d26. Windows free 12,616,148 KiB, CPU 3%, C free 179,093,639,168 bytes. Fedora WSL available 15,067 MiB and 824 GiB, Docker idle. Ran the STATUS.md console96 command on 10.96.96.0/24 ports 58396-58398, exit 0. Local .local/console96.log, project verity-console-b537b28555. Four runtime hardening checks, two file credential checks, real OIDC browser workflow and 16 zero SQL counts including journal, revocation and two key rewraps. Filesystem and network isolation remain same-host.

In the follow-up test tree, Java 21 ./mvnw.cmd -o -B -ntp test passed eight unit tests, no failures, errors or skips (.local/token96.log). OperatorTokenTest uses the operator registration, Spring ID token decoder and a loopback ephemeral public key endpoint. Same-key RS256 positive control succeeded and three signed negatives failed validation (issuer, audience, expiry). No API runtime change. This does not simulate provider-wide revocation of an already active session.

# Enterprise storage recovery candidate

Application e876d26ffb79999236b3c86bc48c643606b9af78 on codex/verity-core. Local, synthetic INR, single-host PostgreSQL 18.7. Original MASTER_PRD SHA-256 b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378. No hosted deployment or independent approval. This checkpoint does not close V29.

[Trial 91 and failed predecessor](RESEARCH.md#active-storage-outage) and [security scope](design/security-and-boundaries.md#admission-probes-on-e876d26). Tests include single and batch MVC rollback errors plus real interrupted single-event intake. Historical 100k remains 1d6311b only. HA and PITR evidence remains same-host historical. General FX is review-only.

From repository root with PowerShell 7 and JDK 21 as below, run the December 12 recipe with these changes. Check native exit codes separately. Preserve logs in .local.

- verify-local on subnet 10.96.94.0/24, DbPort 55594, HttpPort 58394, Durability, SmokePayments 20, SmokeSeed 81, DatabaseVerify. Exit 0, seven unit and 43 integration passed, zero failures, errors or skips. PostgreSQL 503, restart, run recovery, receipt replay and eight zero invariants. 20 projections, four payouts, 49 journals. Digest 869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108 in enterprise-gate-94.log.
- Python discovery passed 37 at the harness change and 38 including the saved outage comparison in the evidence follow-up. Six TLC models passed and all six expected counterexamples detected, tlc-e876d26.log. Application revision tree audit 422 entries with zero pattern hits. This excludes review of history, exploitability or human judgment.
- wsl -d FedoraLinux-42 -- sh scripts/build-local-release.sh e876d26 then ./scripts/verify-local-provenance.ps1 -Revision e876d26. Exit 0. Eight policy cases. Repeated inventory matched, temporary signer accepted, stranger and altered input rejected. Logs build-e876d26.log and provenance-e876d26.log. [Inventory](evidence/2026-12-13-e876d26-bom.json) has 219 components including 79 nested jars. Fixture signature and public verification material retained locally in provenance-7vodYr3K. No durable signer trust or CVE clearance.

- Basic Edge via verify-console.ps1 -NetworkSubnet 10.96.95.0/24 -HttpPort 58395 exited 0. Stale, ambiguous and competing proposals returned 409. History MANUAL, RELEASED, AUTOMATIC. Eight SQL counts zero. [Filtered gate results](evidence/2026-12-13-e876d26-local.json) from console95.log, enterprise-gate-94.log, tlc-e876d26.log and provenance-e876d26.log. First Windows PowerShell JSON formatter was stopped for excessive resource use. Extracted selected log lines in Python and checked counts. Two-instance identity remains historical due to host pressure.

Artifact | SHA-256
---|---
Git build archive | 5e06bdf59826dd74cb4d0c5e350bdfbb40d63e22864cfe43959856ade8e69e53
Docker image ID | 310ef196119e4e43785963c5a96ecfac78e7e87457cea900892f7d0d9076047d
Application JAR | 35eefa358af78c0d5b7da7d0357f4b3808c581dd08bd2bc751ab6c485fe7623c
Inventory | 86704fab0a8677039badf81b0ec074af701ed5760efc596a67cffbe6f76782ec

Earlier sections are historical evidence.

# Enterprise allocation qualification

Console source 018b591, workload source 3d58718. The [allocation extension](RELEASE-GATES.md#allocation-browser-verification) supersedes the previous UI gap below. [Paced admission and recovery](RESEARCH.md#paced-tenant-trials) cover finite bursts. The previous inventory remains specific to 0ac8f83. Hosted Enterprise verification and independent review remain open.

### Local qualification of 02475ae64975fa99773b3c68d4dcae6e0efa3501

[Gate extracts](evidence/2026-12-12-allocation-rc.json) and [image inventory](evidence/2026-12-12-allocation-bom.json). Follow the commands below with the following substitutions. Run each gate separately.

| Gate | Arguments changed from the December 12 recipe | Result |
|---|---|---|
| Edge and PostgreSQL | 10.96.68.0/24, HTTP 58370 | Allocation, release, shortfall correction and eight zero SQL counts on the same application source before commit |
| Packaged Java | 10.96.75.0/24, database 55575, HTTP 58375 | 6 unit and 43 integration tests, zero failures, errors or skips. Restart, 503 and 20-payment verification passed. Eight SQL counts zero. |
| Two-instance identity | 10.96.76.0/24, HTTP 58376, OIDC 58377, peer 58378 | Hardened runtime, MFA, CSRF, tenant denial, shared session, logout and rewrap. 16 SQL counts zero. |
| Python and models | Same commands | 32 Python tests passed with no skips. Six models passed and six expected faults detected. |
| Local build, release policy, provenance and tree scan | Replace 0ac8f83 with 02475ae | 219 inventoried components, 79 nested jars, eight offline workflow cases. 408 tree entries, zero narrow scan findings. |

The combined Windows command returned exit 1 despite the final inventory PASS output. Its redirected stream contained WSL duplicate configuration warnings and expected negative signature messages. The wrapper exit cause was not isolated. Repeated policy and provenance separately using the existing image with an explicit native exit check, which returned 0. Both inventories were byte-identical. The local fixture signer is ephemeral. The BOM is neither a vulnerability scan nor a protected release attestation. No hosted Enterprise run.

# Enterprise local candidate Â· 2026-12-12

Application source `0ac8f83bcad33696c72f3026d118906ef7be1c21` on codex/verity-core. [Filtered gate output](evidence/2026-12-12-rc.json) and [CycloneDX inventory](evidence/2026-12-12-rc-bom.json). Release qualification remains open. No Enterprise hosted run, production deployment or independent approval. The archive digest identifies build inputs. Byte-identical independent rebuilds have not been demonstrated.

From the repository root in PowerShell 7 with the existing local toolchain and cached images, confirm the listed loopback ports and Docker subnets are free. Use new disposable ranges if replaying. Run serially.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
./scripts/verify-console.ps1 -NetworkSubnet 10.96.65.0/24 -HttpPort 58365
$env:JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2'
./scripts/verify-local.ps1 -NetworkSubnet 10.96.66.0/24 -DbPort 55566 -HttpPort 58366 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
Remove-Item Env:JAVA_TOOL_OPTIONS
wsl -d FedoraLinux-42 -- bash -lc "set -e; python3 verify/check_release_policy.py; sh scripts/build-local-release.sh 0ac8f83; sh scripts/check-local-provenance.sh 0ac8f83"
./scripts/verify-console.ps1 -NetworkSubnet 10.96.67.0/24 -HttpPort 58367 -OidcPort 58368 -PeerPort 58369 -Staging
./scripts/check-models.ps1
python -m unittest discover -s verify -p 'test_*.py'
python verify/release_tree.py 0ac8f83
```

Use a disposable shell for the temporary Java settings. The final two commands use the verification tooling in the follow-up evidence commit. The [Edge reversal test](RELEASE-GATES.md#shortfall-reversal-browser-gate) ran before committing the same console files. The Java and identity gates exercised the source checkout. The inventory and ephemeral signature refer to the separately built local image. They do not prove protected deployment of that image.

- 6 unit and 43 PostgreSQL tests passed with zero failures, errors or skips. The packaged interruption returned 503 during outage and recovered the accepted run. Independent smoke verified 73 events, 20 payments, four payouts, 49 journals and eight zero SQL counts.
- Staged identity passed HTTPS, MFA, PKCE, shared sessions, revocation, logout and two key rewraps. All 16 SQL results zero. The shortfall UI was tested separately under local role credentials.
- 30 Python tests passed including one added scanner test. Six bounded models passed and six designated mutations failed as expected. Eight local workflow fixtures passed. BOM extraction was repeatable on the same image. Fixture signature accepted, stranger and altered inventory rejected.
- [Capacity](RESEARCH.md) refers to 1d6311b and [counterbalanced trials](RESEARCH.md#reverse-order-and-spill-diagnosis) to 4958a36 and 4903fae. No new Java financial code, schema or live non-INR behavior. The million-payment experiment remains deferred.

Open work includes recommendation and allocation-release UI, sustained overload and fairness, independent accessibility and security review, trusted artifact signing, protected deployment and off-host restore. See [external procedures](EXTERNAL-REPRODUCTION.md) and the [quality scorecard](QUALITY-SCORECARD.md).

# VERITY OMEGA local release candidate

Public release `370e1a0a75ef8ecb91fa8e9e53319c2d1acf2c9a` contains the verified candidate and documentation updates. Historical hosted verification passed on the later OMEGA revision 3d6fe5f. [Publication audit](STATUS.md#omega-publication-audit--2026-12-08)

| Scope | Tested revision | Local result | Evidence and remaining limits |
| --- | --- | --- | --- |
| Original financial core, V14 scoped execution and V15 governance | Java application ancestry `a15250b` | 6 Java unit and 43 PostgreSQL integration tests passed on the December 8 rerun. | [Traceability](REQUIREMENTS-MATRIX.md) Â· [Financial fixtures and exact commands](STATUS.md). Compensating reversal applies to the established shortfall policy. |
| V16 source authentication | `a15250b` | Scoped HMAC, nonce replay, rotation and revocation verified in PostgreSQL. | [Security boundaries](design/security-and-boundaries.md) Â· [Signing ADR](adr/0013-signed-ingestion.md). Supported signed contract covers single-event INR intake. General FX is deferred. |
| V17 full financial verification | `346ead5`, `ed81453`, `23766e0` | The application passed 100k. The updated disk-backed path passed 10k and a balanced two-tenant 1k. All eight SQL checks were zero. Python 16/16. | [Scale](evidence/2026-12-08-v17-100k.md) Â· [Collector and resource preflight](evidence/2026-12-08-bounded-collection.md). 1M deferred. |
| V18 deployment and restoration | `ec396b7` | Independent database cluster restored 27 table digests, eight SQL checks, restricted runtime authorization and a historical receipt through a running API. Patched monitoring smoke passed. | [Recovery](evidence/2026-12-08-off-cluster-restore.md) Â· [Operations](OPERATIONS-RUNBOOK.md) Â· [Advisory review](evidence/2026-12-08-container-advisories.md). Full OS package correlation and off-host recovery are pending. |
| V19 documentation and independent reproduction | This manifest and its links | Traceability and scorecard updated for locally exercised capabilities. | [System architecture](architecture/system-overview.md) Â· [Correctness and performance research](RESEARCH.md) Â· [Reproduction](EXTERNAL-REPRODUCTION.md) Â· [Demo](DEMO.md) Â· [Interview guide](../learning/VERITY-INTERVIEW-GUIDE.md) Â· [Portfolio claims](CLAIMS.md). External review, owner exercises, and hosted verification of the current candidate remain pending. |

The verified release candidate is `5d0088a86f076b77992667782a0167a3e44c853c`. The original product specification SHA-256 is `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Local verification uses synthetic fixtures, loopback ports and disposable Compose projects. The maintenance phase focuses on independent reproduction and owner-led technical mastery. The optional million-payment run and broker integration remain deferred.

## Local infrastructure addendum

Application 59b7160 and evidence df54363 remain the app baseline. [Database recovery](evidence/2026-12-13-postgres-candidate.json) and [monitoring regression](evidence/2026-12-13-monitoring-images.json) are separate infrastructure results. Gate 110 used both local derivatives. Stock Compose uses upstream database and Grafana images. [Residual risks](design/security-and-boundaries.md#monitoring-image-review) remain open. V29 is not signed off.

## Fresh derivative evidence

[Service pair 126 through 129](evidence/2026-12-14-service-pair/) uses application 5debe80, recovery protocol ba84ba7 and alert rules e331e33. Both patched images rebuilt without build cache at 69bde65. Their 148 PostgreSQL and 115 Grafana packages are recorded with source versions. Additional comparisons against the preserved lists were checked separately after rebuilding. The extracted inventory lists match, swapping them fails comparison. The first ad hoc shell comparison returned exit 1. The explicit directory checksum and comparison commands then exited 0.

The fresh pair and previous pair each passed separate monitoring smokes with eight zero SQL counts, 14 completions, one adjustment and eight dashboard panels. [Application rollback and recovery](evidence/2026-12-14-service-pair/recovery.txt) used the fresh PostgreSQL ID. No database downgrade. For each local image ID use the corresponding images.txt or fallback-images.txt. See [reproduction](EXTERNAL-REPRODUCTION.md#rebuild-the-patched-service-pair).

## Browser and policy requalification

[Selected output](evidence/2026-12-14-regression.json) records successful gates 124, 131, 133, 134 and 135. The financial browser and two-instance identity fixtures used the same 5debe80 application image with the new database ID from [service pair 126](evidence/2026-12-14-service-pair/postgres.id). The browser recorded keyboard navigation at 390 by 844, heading focus, loading, cancelled navigation, a synthetic HTTP 503 and successful real reload. An initial harness edit misencoded a heading separator. The original UTF-8 string was restored. The identity test initially consumed the revoked session through the API probe before checking the UI. Separate sessions now require their own 401. This covers grant revocation, not idle expiry.

With JDK 21 and the same release arguments given above, replace DatabaseImage with the inspected new ID and run separately.

```powershell
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.131.0/24 -HttpPort 58431
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.133.0/24 -HttpPort 58432 -OidcPort 58433 -PeerPort 58434 -Staging
./scripts/check-models.ps1
./scripts/verify-local-provenance.ps1 -Revision $rev
```

Each wrapper exited zero. Six bounded models passed and all six fault variants failed the intended invariant. Local ephemeral signing included rejection controls. The 219-component inventory reproduced its SHA-256. Hosted signing remains untested.
