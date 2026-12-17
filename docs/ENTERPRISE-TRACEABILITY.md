# VERITY Enterprise milestone traceability

## V2.1 engineering trace

[Acceptance IDs and revisions](v21/ACCEPTANCE.md) govern the local V2.1 evaluation. F1, W1, O1 and V1 connect financial writes, isolation and negative controls to [executable results](v21/qualification.json). Q1 and P1 cover [persistent limits and measured contention](v21/PERFORMANCE.md). A1, B1 and C1 cover compiled boundaries, rebuilds and CI configuration. R1, S1 and U1 cover [site transitions, access and browser observations](v21/operations.json) and [the review](v21/REVIEW.md). D1 and L1 cover [reproduction and the demo](EXTERNAL-REPRODUCTION.md#v21-local-checkout). H1 and the [release holds](RESIDUAL-WORK.md#v21-release-holds) require separate evidence. No change to the master requirements, ledger policy or schema was needed.

## Commercial product trace

Scope was frozen before implementation in the [46-row matrix](product/ACCEPTANCE_MATRIX.md). The [candidate identities and results](product/verification.md) apply to these rows. Earlier records retain their original revisions. The [decision record](product/DECISIONS.md) explains the need for each extension and the schema boundary.

| Existing requirement | Implementation or decision | Evidence and qualification limit |
|---|---|---|
| Original ingestion, evidence, accounting, matching and research | Delivery identity, immutable journals, worker ownership and payment rules remain protected. Commercial listing and case reads project the latest decisions. | [Live batch and governance](product/evidence/a963029-site.json), [independent fixture checks](product/evidence/a963029-regression.json). No production funds or new throughput attribution. |
| Payout ownership, policy and historical reconstruction | Projection lookup, journal source details, adjustment and reversing links extend the existing views. No change to allocation, approval or posting eligibility. | [Receipt-to-journal journey](product/ROUTES.md), [allocation and historical checks](product/verification.md). |
| V20-A operator experience, A1–C2, E1–E2 | [Console](../src/main/resources/static/console/), [read contracts](../specs/openapi.json), [design](product/DESIGN.md) and [module guide](design/enterprise-console.md#developer-guide). | 63 operations, 13 browser flows, populated queues, long histories, tablet and narrow layouts. Human accessibility and usability remain V28. |
| V21 and D2 identity, V22 and G1 provenance | The existing session, role and browser-write checks apply to the same operations. Named static resources and the administrator’s configured monitoring link are scoped. | [Identity regression](product/evidence/a963029-regression.json), [signed build](product/verification.md) and [asset inventory](product/evidence/a963029-assets.json). V22-A/B/C and G2 stay open. |
| V23–V24 continuity and H1–H3 | Signed adjacent images, persistent storage and historical report continuity. No change to migrations, backup format or financial schema. | [Larch and Maple](product/evidence/a963029-site.json). Earlier [same-host recovery](evidence/persistent-site.md) remains specifically attributed. X3 covers independent recovery. |
| V25-A and D1 financial proof | Independent calculations compare real PostgreSQL output. Financial classification and ledger effects have distinct authorization and evidence. | [Present fixtures and retained mutations](product/verification.md). External accounting review still needed. |
| V26–V27 and F1–F2 experience and monitoring | Measured authenticated reads, plans and UI timing. Separate scrape and underlying database availability. | [Lab limits](product/performance.md), [database interruption](product/evidence/a963029-regression.json), [identity interruption](product/evidence/a963029-site.json). |
| V28–V29 and I1–Z1 | [Reproduction and review](EXTERNAL-REPRODUCTION.md), [deployment](PERSISTENT-DEPLOYMENT.md), [demo](DEMO.md), [owner practice](LEARNING.md), [scorecard](QUALITY-SCORECARD.md). | Local disposition is distinct from [supplier and external approval](RESIDUAL-WORK.md). No new milestone or independent attestation. |

## Historical scope

The following sections are evidence for their stated candidates.

## Persistent deployment

The [qualification record](evidence/persistent-site.md) binds the deployment to the existing application and the [site guide](PERSISTENT-DEPLOYMENT.md) gives the operator sequence. These are additional local observations under the existing requirements.

| Acceptance condition | Source | Evidence and limit |
|---|---|---|
| Install and reuse an explicitly named project | [Lifecycle](../scripts/site.py), [profile](../scripts/site_config.py), [PowerShell](../scripts/site.ps1) | Clean install, repeat install, first migration, bootstrap mount removal, identity import, two running APIs, worker and four persistent volumes. Single-host synthetic environment. |
| V20 and V21 operator and accounting workflows | [Firefox](../verify/site-browser.cjs), [sessions](../scripts/site_check.py), [signed financial fixture](../scripts/site_finance.py), [separate operators](../scripts/site_governance.py) | OIDC, TOTP, peer session, logout, two tenant reports, grants and revocation, signed duplicates, decisions, journals, allocation and compensation. Human usability remains independent. |
| V22 artifact integrity and rotation | [Signing](../scripts/operator_sign.py), [offline tests](../verify/test_operator_sign.py) | Signed image, revision, build archive and inventory bound together. An unrecognized store stopped install. Local authority only. Unresolved supplier rows below still apply. |
| V23 and V24 continuity and restore | [Runtime](../scripts/site_runtime.py), [backup](../scripts/site_backup.py), [retention tests](../verify/test_site_backup.py) | Worker retry, full stop and recreation, 44 financial and 101 identity tables matched, exact cutoff CSV and new posting on recovered data. No failover or promotion of a drill target. |
| V27 visibility | [Scrapes](../infra/monitoring/site-prometheus.yml), [additional alerts](../infra/monitoring/site-alerts.yml), [rule tests](../infra/monitoring/site-alerts.test.yml), [checks](../verify/test_site_runtime.py) | Both APIs, Keycloak, eight dashboard panels, original timestamps across restart, identity interruption and recovery. No external incident delivery. |
| V29 integrated handoff | [Release gate](RELEASE-GATES.md), [owner record](evidence/owner-9535cbb.md) | Local profile qualified within the measured boundaries. Publication, independent evidence and production use require their own decisions. |

## Integrated trace on 3630245

Follow V20-A and V21 from [operator fixture](../verify/operator-oidc-browser.cjs) to [observations](evidence/3630245-local.json). V22-A through C map to the [supplier rows](RESIDUAL-WORK.md#program-requirements) and [inventory comparison](../verify/test_release_3630245.py). V23 through V27 retain the earlier protocol evidence. [Fresh pressure and recovery](evidence/3630245-recovery.json) add posting after failover and historical equality during [rollback](../verify/report_restore.py). V28 needs actual participants. [V29](RELEASE-CANDIDATE.md) is withheld.

OMEGA public baseline `3d6fe5f`. The original product specification stays byte-identical. This matrix covers the enterprise delta. [Enterprise requirements](ENTERPRISE_PRD.md)

## Financial review on fa79a57

For the latest [business evidence](evidence/fa79a57-financial.json), use the [scoped gate commands](EXTERNAL-REPRODUCTION.md). The table connects the original [requirements](REQUIREMENTS-MATRIX.md) to actual decisions across modules. Historical identity, deployment and research rows below keep their original test scope.

| Requirement | Implementation boundary | Check and result |
|---|---|---|
| G1, G3 · receipt and replay | `EventCodec` normalizes the payload. [Receipts.accept](../src/main/java/com/verity/ingestion/Receipts.java) persists input, work and audit together. `LedgerWorker.process` separates source delivery identity from the economic record. | Concurrent delivery, lost response, repeated demo and storage outage checks preserved IDs and effects. The duplicate response referred to the original event. |
| G2, G3 · journal and recovery | [LedgerWorker](../src/main/java/com/verity/ledger/LedgerWorker.java) claims rows, takes a tenant lock and writes posting and projection inside the work transaction. [V2](../src/main/resources/db/migration/V2__ingestion_and_ledger.sql) checks balance at commit. | The selected integration suite exercised late parents, competing refunds, a disconnected writer, worker death, whole-batch rollback and serializable retry. The [SQL verifier](../verify/invariants.sql) checks the source and related record of bank and chargeback reversals. |
| V20, V25 · resolution and ownership | `Decisions`, `SubsetRecommendation`, `PayoutRecommendations`, `PayoutReleases`, `PayoutResolutions` and `ShortfallReversals` use versioned evidence and retained movement history. V13 and V18 govern allocation. V19 adds linked compensation. | The split demo reserved four movements. A competing approval returned 409 and late evidence produced ambiguity. A populated V17 migration exercised release and reacquisition. The browser matched both journal directions for the 10-paise reversal. The prior [governance oracle](evidence/2026-12-14-governance/) checks three ownership cutoffs. |
| V20 · operators, decisions and evidence | [Console](../src/main/resources/static/console/console.js) and [scoped runs](../src/main/java/com/verity/api/ScopedRuns.java) distinguish recorded review from recomputation. | The browser traversed 50 and 51 outcomes by ordinal, both approval inboxes, lifecycle and audit lists. Delayed selections were discarded. The real database tests recovered interrupted review and recomputation. |
| V20 · financial reports | [IntegrityReportController](../src/main/java/com/verity/api/IntegrityReportController.java) computes a CSV fingerprint inside the materialized report. JSON and CSV can see different committed rows at one cutoff. | A concurrent PostgreSQL case checked the two snapshots. A separate browser case withheld a mismatched download and accepted the refreshed export. An idle restart preserved the same cutoff and fingerprint. |
| V23, V24, V27 · stable operations | `QueueMetrics`, the Prometheus rules, [startup guard](../scripts/verify-local.ps1) and [restore drill](../verify/report_restore.py) | Stalled samples expired. A live stop showed unknown counts and a firing alert. The restored cluster matched all 44 table digests and kept earlier journals after each version change. Fencing and PITR measurements remain historical. |
| V26, V28, V29 · evidence | [Fresh workload and observed state](../verify/financial_reproduction.py), [demo](DEMO.md) and [release decision](RELEASE-CANDIDATE.md) | The recorded seed reproduced offline from a complete archive. The 100k result remains at 1d6311b. Human reproduction, technical defence, separate security assessments and final integrated acceptance remain open. |

## Historical milestone evidence

| Requirement | Implementation | Evidence or gap |
| --- | --- | --- |
| V20 Browser sign-in, current identity, scope | Opt-in same-origin console and server-derived demo identity | Playwright gate covers sign-in, rejected credentials, maker authorization and foreign-tenant denial. OIDC is V21. |
| V20 Intake and reconciliation | Synthetic JSON intake and receipt lookup through OMEGA APIs | Browser gate posts merchant intent and processor capture for the worked INR discrepancy. |
| V20 Overview, payments and payouts | Live health and auditor report totals, filtered reference collections, and paginated evidence lifecycle | Edge verified payment filtering, payout amounts, linked evidence versus allocated movements, and receipt transitions in both timelines. |
| V20 Ledger | Accounts, balances, paginated journals with source references | Browser gate checks four expected journals, including one 10-paise write-off, and the exact receivable and bank balances. |
| V20 Investigations, approval and audit | Filtered cases, chronological evidence, notes and proposals, payment and payout approval inboxes, receipt and operator audit | Edge verified payment classification, independent payout write-off approval, evidence, and operator trail. |
| V20 Integrity reporting | Cutoff report, queue counts, pinned CSV export | Browser gate checks the CSV against hand-calculated fixture totals. |
| V20 Runs, rules and system operations | Recorded review, raw-evidence window recomputation, cancellation, recovery, policy preview/publication, live tenant queue | Edge and PostgreSQL verified the workflow and the pinned replacement scope. Worker liveness and replica status are outside the queue view. |
| V20 Sources and administration | Tenant-filtered local principal list, signing key metadata, persistent signing-key revocation | Edge and PostgreSQL verified metadata isolation and revocation. The owner moved live user administration, source provisioning, and key rotation to V21. |
| V21 Identity and access | Local OIDC with privileged OTP, HTTPS and shared PostgreSQL sessions, federated logout, tenant grants and revocation, encrypted producer provisioning, producer and wrapping-key rotation | Local gate passed on two API instances. Production PKI, external identity provider policy, and multi-host deployment remain outside the fixture. [Assurance evidence](evidence/2026-12-11-enterprise-v21-assurance.md) |
| V22 Staging | Hardened two-API HTTPS/OIDC staging, read-only API credential mounts, release approval workflow and previous-version restore | Secure browser and SQL rerun, missing-credential check, local release policy, and earlier rollback rehearsal passed. GitHub returned HTTP 404 on December 12, so protected hosted execution remains open. [Staging evidence](design/enterprise-staging.md) |
| V22 release | Committed archive, image manifests and protected main checks | [Compatible rollback and policy checks](evidence/2026-12-12-recovery-drill.md) passed locally. Hosted approval remains blocked. |
| V23 availability | SyncRep stall, network isolation, controller exit, stale copy exclusion, worker replacement | [4f1ee04 same-host drill](evidence/2026-12-12-timeline.log) passed. Operator fencing required. Multi-host failover and automated routing remain open. |
| V24 recovery | Child WAL archive, named and timestamp recovery from parent backup, missing and damaged inputs | [4f1ee04 local PITR](evidence/2026-12-12-recovery-drill.md) passed. Automatic retention and independent off-host recovery remain open. |
| V25 integration | Bounded signed INR credit import, checksummed preflight, replay | [878e0e4 bank contract](design/contracts.md#synthetic-bank-credit-csv-v1) verified locally. [FX review vectors](adr/0014-cross-currency-review.md) are offline only. Whole-lot realized gain, loss and exact correction fixtures passed offline. General FX, new currency policies and external integrations remain open. |
| V26 capacity | [Concurrent Enterprise trials](RESEARCH.md) through 1d6311b | 1k, 10k and 100k single tenant plus 1k balanced, dominant and worker loss verified. [10k collector comparison](RESEARCH.md#matched-collector-trials) verified on 4958a36. Sustained fairness, overload and independent reproduction remain open. |
| V27 operations | [Queue and scrape triage](OPERATIONS-RUNBOOK.md) | Local rule evaluation only. Production paging and objectives pending. |
| V28 review | [Recovery worksheet](EXTERNAL-REPRODUCTION.md) | Independent human execution pending. |
| V29 qualification | [Evidence scorecard](QUALITY-SCORECARD.md) | Blocked on earlier gates and external review. |

V20 passed under the owner-approved scope on December 10, 2026. [Closure evidence](evidence/2026-12-10-enterprise-v20-closure.md) · [Expanded workflow evidence](evidence/2026-12-10-enterprise-v20-expanded.md)

V20 extension on 5fedd4d plus [shortfall console changes](RELEASE-GATES.md#shortfall-reversal-browser-gate) verified in Edge. Manual proposal ID handoff. The allocation update below subsequently verified recommendation approval and release.

### Enterprise local candidate 0ac8f83

[Reproduction and gate results](RELEASE-CANDIDATE.md) cover V20 reversal, V21 two-instance identity, V22 local artifact and policy checks, V27 inventory and V29 local regression. [V25 fixture limits](adr/0014-cross-currency-review.md), [V26 reverse-order results](RESEARCH.md#reverse-order-and-spill-diagnosis) and [external gates](EXTERNAL-REPRODUCTION.md#candidate-evaluation-handoff) remain separately qualified. No hosted or off-host release claim.

V20 [allocation workflow](RELEASE-GATES.md#allocation-browser-verification) verified with local roles. Manual ID handoff and representative accessibility and usability review remain open.

### Allocation and pacing update

[Browser allocation and release](RELEASE-GATES.md#allocation-browser-verification) at 018b591 and [four paced workloads](RESEARCH.md#paced-tenant-trials) at 3d58718 are VERIFIED_LOCALLY. Manual review requires ID handoff. The finite trials establish progress and drain under the tested conditions. Long-duration overload, admission controls, independent review and off-host resilience remain open.

### V26 replay qualification at fb80887

[Seven finite replay trials](RESEARCH.md#replay-and-congestion-under-skewed-admission) VERIFIED_LOCALLY with bench/multitenant.py, bench/tenant_evidence.py and bench/compare_replay.py. Fourteen tenant histories matched. The tests reject changed receipt identities, financial or ownership digests, missing controls and incorrect transport counts. Long-duration fairness and server overload protection remain open.

V26 [50/s paired evidence](RESEARCH.md#lower-rate-paired-replay-trial) at 940eab5. Two independently verified finite trials, 16 zero invariant counts. Control outer shell exit anomaly retained. Long soak pending.

V26/V27/V29 local evidence at [e876d26](RELEASE-CANDIDATE.md#enterprise-storage-recovery-candidate). [Active storage outage](RESEARCH.md#active-storage-outage) recovered 3650 receipts with eight zero checks after 22 storage rejections. Six size-limit checks passed. Remaining limits include sustained overload, queue admission policy, external security review and host loss.

V21/V22/V27 VERIFIED_LOCALLY for [two-instance gate 96](RELEASE-CANDIDATE.md#two-instance-staging-follow-up) on 98c547e with e876d26 application inputs. Sixteen zero counts, three invalid signed claim cases rejected separately. Maven OSV 79 mapped, zero matches. External assessment pending.

V26 [dependency timing](RESEARCH.md#prerequisite-timing) VERIFIED_LOCALLY for retained trials 88, 89 and 91. Arrival gaps explain both low-rate smaller-tenant tails. No inference of starvation freedom.

V26 [trial 97](RESEARCH.md#half-rate-check) VERIFIED_LOCALLY at 4dd99bd. Half-rate timing prediction held, 3650 completed and eight zero counts. No sustained overload guarantee.

## Candidate 59b7160

[Reproduction and artifact identity](RELEASE-CANDIDATE.md#enterprise-local-qualification-candidate-59b7160) and [gate extracts](evidence/2026-12-13-59b7160-local.json) supersede older counts for this candidate. VERIFIED_LOCALLY for V20/V21 financial and identity browser paths with immutable image ID checks, 51 Java and 39 Python tests, 32 zero SQL results, six formal passes and six detected faults. V22/V27 package triage checked 149 predicates, 22 installed package updates and no remaining matches in that scope. V29 remains partial. Other service images, long-duration overload safeguards and broader security coverage remain open. External reviews, protected hosted approval, true host loss and owner defence remain unverified.

V27 [database triage](design/security-and-boundaries.md#gate-102-database-image) on gate 102. 95 source versions queried, 160 potential matches. Eleven simulated updates remain uninstalled. PGDG and remediation open.

V22–V24 and V27 were VERIFIED_LOCALLY for [database candidate compatibility](design/security-and-boundaries.md#gate-103-database-candidate) only. See infra/postgres/Dockerfile, verify/postgres_compat.py and verify/recovery_drill.py. Off-host recovery and trusted distribution remain BLOCKED.

V22, V24 and V27 were VERIFIED_LOCALLY for the [monitoring subset](RELEASE-GATES.md#monitoring-regression) via scripts/verify-observability.ps1 and infra/monitoring/alerts.test.yml. Pending Go and Grafana applicability review.

V26 - [NDJSON admission](design/contracts.md#ndjson-acceptance-and-ambiguous-retries) VERIFIED_LOCALLY for the three VerityPostgresIT ndjson cases. EventController validates the request, Receipts commits per row.

V27 and V29 [repository inspection](RELEASE-GATES.md#outgoing-tree-inspection) VERIFIED_LOCALLY through 89527d9. No hosted enforcement inferred.

V26 - 10k dominant paced control IMPLEMENTED via scripts/run-container-workload.ps1 and bench/tenant_evidence.py. See STATUS for exact configuration.

V26 - [10k sustained evidence](evidence/2026-12-13-dominant-10k.json) VERIFIED_LOCALLY for finite progress, queue age, drainage, ownership and posting. Does not establish tenant SLOs.

V26 - [Matched comparison](../bench/compare_sustained.py) VERIFIED_COMPLETE within the defined finite profile, including seven rejected evidence mutations.

V20 - Gate 114 supersedes the earlier approval and release UI gap and fixes long histories. See [case pagination](RELEASE-GATES.md#case-history-pagination).

V23-V24/V27 - [drill 116](evidence/5debe80-recovery.log) links verify/recovery-health.sql to the same-host primary, replica and rebuilt standby. Host loss remains untested.

V20–V29 status and original requirements are reconciled in the [residual register](RESIDUAL-WORK.md). [Candidate 5debe80](RELEASE-CANDIDATE.md) supersedes earlier local application revisions without transferring benchmark claims.

V24-A links the [read-only retention check](../verify/retention.py) to [positive and refusal fixtures](../verify/test_retention.py). The runbook documents its dependency on complete operator attestations.

V26-A connects scripts/run-container-workload.ps1 -PoolPressure to bench/tenant_evidence.py and verify/test_tenant_pacing.py. The [trial](evidence/2026-12-14-pressure-123.json) retains both tenant digests and timings.

V25-A at 1bb5c42 uses VerityPostgresIT exports and verify/governance_mutations.py. V20-A [controller coverage](API-COVERAGE.md) is static. Check it with python -m verify.api_matrix.

V22-D and V27-A map scripts/build-service-pair.sh, scripts/verify-observability.ps1, scripts/check-alerts.sh and verify/recovery_drill.py to the [local qualification record](RELEASE-CANDIDATE.md#fresh-derivative-evidence).

V20-A pairs the static [API matrix](API-COVERAGE.md) with [dynamic access results](evidence/route-session-checks.json) from verify/console-browser.cjs and verify/operator-oidc-browser.cjs. The remaining gap is explicit in the register.

V22-C ties verify/identity_inventory.py, verify/action_inventory.py, verify/local_toolchain.py and verify/component_review.py to [individual dispositions](evidence/component-dispositions.json). verify/test_component_review.py checks the frozen origins and version exclusions.

## Rebuild evidence

V20-A and V29-A map to [63 routes, session checks and regression](evidence/c562bde-regression.json). V22-A through C map to the [distribution review](evidence/distribution-review.json), [monitoring refresh](evidence/monitoring-refresh.json), [component dispositions](evidence/component-dispositions.json) and [wrapper pin](evidence/maven-3.10.3-toolchain.json). Scope limits remain in the [register](RESIDUAL-WORK.md).

V20-A binds the 63 routes to recorded HTTP access responses in verify/test_component_review.py. The new verify/console-pagination.cjs probe has separate harness controls and awaits the [real deployment gate](STATUS.md). V22-A and C provenance deltas are indexed in [security](design/security-and-boundaries.md).

V20-A connects ApiInputProblems and verify/tenant-reads.cjs to [trial 160](evidence/89dbb39-browser.json). V24 and V26-A connect verify/recovery_drill.py and bench/tenant_evidence.py to [trial 166](evidence/89dbb39-recovery.txt) and [trial 165](evidence/89dbb39-pressure.json). verify/test_release_recovery.py checks both release generations. V22-A/B use verify/test_image_scope.py for evidence boundaries.

### 1dc04c9 update

V20-A links ApiInputProblems, VerityPostgresIT and verify/write-boundaries.cjs to [24 rejections and 21 unchanged table snapshots](evidence/1dc04c9-regression.json). V22-C links pom.xml and verify/build_downloads.py to [five removed versions](evidence/1dc04c9-build.json). V23 through V27 and V29 evidence is indexed by the [candidate manifest](RELEASE-CANDIDATE.md).
