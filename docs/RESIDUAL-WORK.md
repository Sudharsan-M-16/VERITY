# Enterprise qualification register

## V2.1 release holds

The [V2.1 register](v21/ACCEPTANCE.md) closes the bounded local work against the [identified builds](RELEASE-CANDIDATE.md#v21-local-evaluation). **No mandatory local engineering change remains in this assignment.** V22-A, V22-B, V22-C and unconditional V29 acceptance remain open. The corrected [benchmark](v21/PERFORMANCE.md) retains the excluded TCP timeout. The [qualification record](v21/qualification.json) preserves the missing parent exit status. Neither result supplies a production guarantee. A repeat failure warrants retaining the exact command, timestamps, service health, listener and workload state before diagnosis.

Use these decisions for V2.1. The older registers below retain the state at the time of those handoffs. A new supplier candidate, authorization or independently reported defect is a reason to revisit the affected gate.

| Requirement | Classification | Who can close it and what to supply |
|---|---|---|
| G2.a · V22-A database | UPSTREAM_BLOCKED | Distribution maintainers and the release reviewer must resolve or formally disposition [161 open records, one undetermined record, 32 missing tracker sources and incomplete PGDG branch assurance](v21/postgres/review.json). Require signed package evidence, then repeat affected database, migration, finance and restore gates. |
| G2.b · V22-B monitoring | UPSTREAM_BLOCKED | Prometheus supplier and release reviewer need supported build evidence covering the [six Go records](evidence/fa79a57-monitoring-review.json). Compare the [pinned release](v21/supplier-pins.json) and revalidate scrapes, alerts and recovery for any replacement. |
| G2.c · V22-C identity and automation | UPSTREAM_BLOCKED | Identity vendor must address the [OpenTelemetry overlap and archive attribution gaps](v21/identity.json). Action suppliers must establish the actual shipped dependency mapping for [eleven Undici overlaps and three uncorroborated lock rows](product/evidence/a963029-suppliers.json). Review the supported distributions, then repeat applicable identity, upgrade and authorized CI checks. |
| X1.a · publication, licensing and hosted checks | OWNER_REQUIRED | Owner confirms [rights and terms](v21/LICENSING-DECISION.md), accepts the proposed artifacts and authorizes any distribution and cost-free hosted check on the exact revision. No V2.1 push, website, release or hosted result exists in this qualification. |
| X1.b · technical defence | OWNER_REQUIRED | Owner demonstrates the workflow, explains the accounting, gate behavior and recovery choices, and diagnoses a failure without assistance. Record observed outcomes against [the exercises](LEARNING.md). |
| X2.a · independent release decision | INDEPENDENT_REVIEW_REQUIRED | Repository administrator and separate eligible approver verify effective protections and record an independent decision on this exact artifact. Historical solo publication is insufficient. |
| X2.b · engineering | INDEPENDENT_REVIEW_REQUIRED | Independent developer follows the [clean reproduction](EXTERNAL-REPRODUCTION.md#v21-local-checkout), returns the build and fixture identities, timings and discrepancies. |
| X2.c · accounting | INDEPENDENT_REVIEW_REQUIRED | An accountant derives expected postings, exposure, evidence ownership, release and reversal history independently. Record and resolve any discrepancies with the [V2.1 cases](v21/REVIEW.md). |
| X2.d · security | INDEPENDENT_REVIEW_REQUIRED | Authorized assessor tests the declared boundaries under agreed scope and documents residual risk. No independent penetration test, certification or legal assurance is claimed. |
| X2.e · user experience and accessibility | INDEPENDENT_REVIEW_REQUIRED | Operators and accessibility reviewers examine the 44 incomplete contrast groups, keyboard, zoom, assistive technology and error recovery using the [worksheet](EXTERNAL-REPRODUCTION.md#participant-and-reviewer-worksheet). Return actual task results. |
| X3.a · off-host recovery | EXTERNAL_ENVIRONMENT_REQUIRED | Operations performs the [second-host exercise](EXTERNAL-REPRODUCTION.md#second-host-paired-recovery-exercise) with fenced writers and protected transfer. Capture loss and recovery times for finance, identity and separately preserved monitoring history. |
| X3.b · operating objectives | EXTERNAL_ENVIRONMENT_REQUIRED | Operators declare workload and service objectives, observe capacity and availability over an agreed window, prove notification delivery, acknowledgment and incident recovery. |
| X4.a · custody | OWNER_REQUIRED | Organization independently authenticates the signing identities, documents private key, backup, wrapping-key and revocation custody, and verifies approved artifacts. Rehearsal keys cannot authorize deployment. |
| X4.b · production CA | OWNER_REQUIRED | PKI owner supplies validated hostnames, certificate issuance, trust, issuer and callback configuration, renewal and recovery evidence. |
| X4.c · production authorization | OWNER_REQUIRED | Accountable authority decides permitted data, accepted supplier risk, compliance obligations, operational readiness and deployment approval. No production use or live funds are authorized. |

**Separate product decision.** Evidence of independent installation, recurring use, a confirmed commercial problem and willingness to pay still requires actual participants. No outreach, marketplace connector, customer data, pilot or adoption claim is part of this work. The [owner brief](EXTERNAL-REPRODUCTION.md#v21-independent-review-brief) is for independent assessment of this candidate.

## V2 handoff decision

The current [local V2 run](v2/engineering.md) closes the assigned offline demo, regression and evidence work. No required engineering task remains for this handoff. All release decisions below still need their own evidence for **V2**. Prior commercial publication and hosted CI cannot authorize this revision. No V2 push, hosted job, distribution or licensing decision is part of this handoff.

- **Supplier evidence** remains open under G2.a–c. The application component list was checked against the prior inventory. Matching hashes do not resolve an advisory.
- **Owner and independent review** remain open under X1, X2 and X4. Include the new overlapping-debit policy, contention and admission tests, the difference between missing and zero amounts, and the contrast observations from the [browser checks](v2/engineering.md#browser-coverage).
- **External infrastructure** remains open under X3. The two V2 rehearsal recoveries used distinct destinations on one host. No off-host recovery, representative sustained capacity, production uptime or incident delivery has been established.
- **Product validation** remains owner-led and outside release qualification. No independent user adoption or representative provider and bank export formats have been established. The replay accepts no uploads. A real-data pilot, adapter development and any distribution terms require a separate decision.

The commercial register below describes its own historical baseline. For V2, use the [current reproduction steps](EXTERNAL-REPRODUCTION.md#v2-local-checkout) for X2.b and substitute the [V2 identities](RELEASE-CANDIDATE.md#v2-local-evaluation) in all requests for review.

## Commercial decision register

Use this section for the commercial branch. [Exact source and results](product/verification.md) and the [frozen acceptance matrix](product/ACCEPTANCE_MATRIX.md) supersede the historical next steps below. V20-A has scoped local evidence across the 63 mapped operations, commercial role journeys and populated financial and administrative continuation. V22-A, V22-B and V22-C remain open. V29-A depends on these and on decisions outside the local run. There is no release approval.

**Zero mandatory local engineering items remain in the frozen scope.** Local V29 checks are complete for the [specified artifacts](RELEASE-CANDIDATE.md).

**Five grouped holds** in the matrix cover **15 decisions** below. The suffixes enumerate who can close each part of the same requirements. Count a group or its decisions, never both. The [supplier record](product/REFERENCES.md) preserves exact versions, evidence limits and commands. The [review package](EXTERNAL-REPRODUCTION.md#independent-acceptance-package) specifies expected evidence and acceptance worksheets.

| Matrix ID | Remaining requirement | Classification | Blocker, responsible party and next evidence |
|---|---|---|---|
| G2.a | V22-A database distribution | UPSTREAM_BLOCKED | Debian and PGDG maintainers or vendor must supply applicable supported evidence. [Comparison](product/evidence/a963029-database.json) covers 142 Debian binary candidates plus six separate PGDG rows. 159 tracker records open, two undetermined and 32 absent sources. Repeat [package comparison](product/REFERENCES.md#supplier-review-for-the-commercial-product) on change. Require migrations, collation, finance and recovery before replacement. |
| G2.b | V22-B monitoring | UPSTREAM_BLOCKED | Six [Go records](evidence/fa79a57-monitoring-review.json) lack a verified complete supplier resolution. Compare a supported publisher build and its actual component versions. Repeat the monitored interruption and dashboard gates. Prior Grafana classifications remain scoped to their pins. |
| G2.c | V22-C identity and automation | UPSTREAM_BLOCKED | The [supplier comparison](product/evidence/a963029-suppliers.json) retains the affected OpenTelemetry API and Guava version ranges in Keycloak 26.8.2 and eleven Undici overlaps plus three uncorroborated action lock records. Require supported distributions and bundle attribution, then repeat identity staging, upgrade and relevant approved hosted gates. |
| X1.a | Publication and hosted verification | OWNER_REQUIRED | The owner must identify the exact range and approve publication and a free hosted check. [Previous main](product/DISCREPANCIES.md) does not cover this branch. Record the protected target SHA and run outcome. No push authorized. |
| X1.b | Technical defence | OWNER_REQUIRED | The owner must perform the [demonstration](DEMO.md) and [exercises](LEARNING.md), diagnose an interrupted operation and explain remaining risk without assistance. Record observed results. |
| X2.a | Independent release decision | INDEPENDENT_REVIEW_REQUIRED | Repository administrator and a distinct eligible approver verify effective release rules and no self-review. Record the independent decision for this exact artifact. Prior solo publication cannot satisfy this. |
| X2.b | Engineering reproduction | INDEPENDENT_REVIEW_REQUIRED | An independent engineer performs [clean reproduction](EXTERNAL-REPRODUCTION.md#commercial-checkout), including roles, query cost and failure behavior. Return the SHA, environment, results and differences. |
| X2.c | Accounting | INDEPENDENT_REVIEW_REQUIRED | An accountant independently derives synthetic postings, ownership, review and reversal history. Compare the [worked cases](LEARNING.md) and record disagreements and disposition. |
| X2.d | Security assurance | INDEPENDENT_REVIEW_REQUIRED | An independent authorized assessor reviews identity and tenant boundaries, supplied components, assurance limits and trust custody. Require a signed scope and decision on every unresolved material issue. |
| X2.e | Accessibility and usability | INDEPENDENT_REVIEW_REQUIRED | Participants and an accessibility reviewer use the [worksheet](EXTERNAL-REPRODUCTION.md#participant-and-reviewer-worksheet). Record screen reader, keyboard, zoom, error recovery, hints, defects and retest results. |
| X3.a | Independent host recovery | EXTERNAL_ENVIRONMENT_REQUIRED | Operations needs a second physical host, protected transfers, writer fencing and separately preserved monitoring data. Run the [paired exercise](EXTERNAL-REPRODUCTION.md#second-host-paired-recovery-exercise) and WAL procedure. Record data loss, timings and monitoring recovery separately. |
| X3.b | Availability and incident response | EXTERNAL_ENVIRONMENT_REQUIRED | An authorized operations team must set objectives and measure them over a declared window. Require observation, incident routing, actual receipt, acknowledgment and recovery evidence. |
| X4.a | Organizational signing and custody | OWNER_REQUIRED | The trust custodian must authenticate and enrol signing identities independently, preserve revocations, protect recovery keys, verify release provenance and document risk ownership. [Local signatures](operator-signing.md) are rehearsal only. |
| X4.b | Production certificate authority | OWNER_REQUIRED | The PKI owner must issue and validate the approved hostnames, exact issuer, redirects, renewal and recovery procedure. Local loopback certificates do not satisfy organizational PKI approval. |
| X4.c | Operational and production authorization | OWNER_REQUIRED | The accountable organization must decide permitted scope, supplier risk, legal or regulatory obligations and operating readiness. No production, real staff data, funds or public deployment are authorized. |

### Explicit limits

The million-payment experiment is optional. No new capacity question justifies its WAL, disk, time and memory cost in this UI qualification. The [existing study](RESEARCH.md) retains its original scale attribution. Live banking, multi-currency posting, production certification, a new broker and automatic failover are outside the approved product. A change in supplier artifacts, application writes, migrations or trust assumptions invalidates the corresponding evidence and requires the affected gates before any approval.

## Prior decisions by release

The records below apply to their original builds. Earlier instructions for publication, test sites and supplier snapshots are historical.

## Persistent deployment decision

**VERIFIED_LOCALLY for the synthetic, single-host deployment.** The [recorded runs](evidence/persistent-site.md), [checksums](evidence/persistent-site.json) and [trace](ENTERPRISE-TRACEABILITY.md#persistent-deployment) cover two fresh named sites, repeat installation, readiness, service recreation, signed INR posting, OIDC, key transitions, Firefox, telemetry, paired backups, isolated restores and compatible application rollback. That earlier run used Spruce. The [operator guide](PERSISTENT-DEPLOYMENT.md) now targets the separate Larch site. Its local test authority cannot approve a protected release.

| Remaining decision or evidence | Disposition | Responsible party and completion condition |
|---|---|---|
| V22-A, B, C and dependent V29-A | UPSTREAM_BLOCKED | Maintain the supplier holds described below. Maintainer verifies supported distributions, attribution, applicable version and configuration coverage, then repeats affected gates. Keep unresolved applicability visible. |
| Local profile publication and hosted checks | OWNER_REQUIRED | Owner authorizes an exact reviewed SHA, verifies history, rules and free quota, then uses the [approved workflow](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update). The prior hosted run does not cover this branch. |
| Protected release decision | INDEPENDENT_REVIEW_REQUIRED | Repository administrator appoints a distinct approver, prevents self-review and verifies effective rules. Approver reviews the exact artifacts and records a decision. |
| Organizational signing, PKI and operator enrollment | OWNER_REQUIRED | Key and PKI custodians enroll independently authenticated public keys and issued certificates, separate staff factors and recovery custody, and rehearse replacement and revocation. Requalify changed hosts and trust configuration. Never promote fixture credentials. |
| Independent disaster recovery and service operation | EXTERNAL_ENVIRONMENT_REQUIRED | Operations supplies an independent host, protected backup transfer, fencing, credentials, operational alert route and observation window. Record recovery through posting, acknowledged data comparison, RPO, RTO and actual alert receipt. |
| External engineering, accounting, security, usability and accessibility | INDEPENDENT_REVIEW_REQUIRED | Independent reviewers execute the [worksheets](EXTERNAL-REPRODUCTION.md), preserve dissent and sign their findings. Browser checks are automated. |
| Owner defence and production authorization | OWNER_REQUIRED | Owner performs [exercises](LEARNING.md). Deployment, real service objectives and organizational or regulatory signoff require separate authorization and evidence. Only synthetic INR is supported here. |

No unimplemented local action was identified for the defined persistent profile at `c9bb9a5`. This is a scope decision, separate from the open V29 gate. No real deployment, off-host recovery, external paging, release publication or independent validation occurred.

## Scope and release decision

[Integrated local evidence](RELEASE-CANDIDATE.md) for 3630245 supersedes the earlier non-security scope. The financial rows below retain their original fa79a57 attribution. The [owner record](evidence/owner-9535cbb.md) summarizes observations by the operator of the published checkpoint. The original staged and untracked files remain in their original checkout.

**Local regression passed. V29 acceptance is withheld.** V20-A has a local result. V22-A, V22-B and V22-C require upstream changes or stronger supplier evidence. V29-A depends on them. Review these four open rows separately from the owner, independent and infrastructure gates. A blocked update does not resolve an advisory.

| Workstream and acceptance condition | Disposition for this scope | Implementation, check and limitation |
|---|---|---|
| V20-A ordinary business collections and histories | VERIFIED_LOCALLY | [Edge fixture](../verify/business-console.cjs) checked the payment and payout lists, cases, both populated review queues, lifecycle, ledger, two audit lists and 50/51-result runs. A stale proposal stayed unavailable after 26 decisions. Real keyboard actions and 390 px checks cover the exercised paths. |
| V20-A monetary display and reporting | VERIFIED_LOCALLY | Exact one-paise differences above 2^53, evidence-bound review, linked compensation and a cutoff-matched export passed. The console withheld a changed response. Human usability is V28. |
| V29-A financial semantics and restart | VERIFIED_LOCALLY | [Financial fixtures](../scripts/verify-financial-fixtures.ps1) exercise replay, migration, concurrency, recovery and historical reads. [Independent replay](../verify/financial_reproduction.py) agrees on 20 payments, 49 journals and four payouts. The seed-81 workload covers automatic decisions. V25-A supplies separate manual transition evidence. |
| V29-A operations and reproducibility | VERIFIED_LOCALLY | The [alert](OPERATIONS-RUNBOOK.md#prometheus-triage) fired and cleared during an actual stop. A [separate cluster](../verify/report_restore.py) matched 44 tables and retained the original postings across application rollback. No multi-host or continuous-monitoring claim. |
| V29-A semantic review and documentation | VERIFIED_LOCALLY | [Traceability](ENTERPRISE-TRACEABILITY.md#financial-review-on-fa79a57) connects the changed modules, expected behavior, actual tests and evidence boundaries. The scoped decision leaves the combined gate below open. |

## Program requirements

Each program row retains its own scope. Historical claims below apply to the named builds. Child findings count once at workstream level. VERIFIED_COMPLETE applies only to the named acceptance condition. Earlier status entries, including the V13 baseline and superseded console gaps, are historical.

Use the [original scope](MASTER_PRD.md), [baseline controls](REQUIREMENTS-MATRIX.md), [Enterprise delta](ENTERPRISE_PRD.md), [traceability](ENTERPRISE-TRACEABILITY.md), [decision records](adr/), [scorecard](QUALITY-SCORECARD.md) and [candidate manifest](RELEASE-CANDIDATE.md) together. The review inventoried 46 Java application files, 23 migrations, six test source files, 14 ADRs and 12 design documents. A case-insensitive scan of tracked files outside historical evidence found no TODO or FIXME markers at ba84ba7. Related terms including pending, partial and deferred occurred in 79 files, including runtime statuses and old reports. This inventory is not an exhaustive semantic review of every line.

| ID | Disposition | Requirement and evidence or condition for closure |
|---|---|---|
| CORE | VERIFIED_COMPLETE | Supported synthetic INR posting, input provenance, idempotency, competing decisions, journal balancing and tenant isolation within the [fixture matrix](evidence/golden-matrix.md) and [5debe80 regression](evidence/5debe80-local.json). |
| V20 | VERIFIED_COMPLETE | [Console](design/enterprise-console.md) governance, recommendation, release, reversal, long investigation histories, keyboard path and CSV. The 25-row defect is corrected. |
| V20-A | VERIFIED_LOCALLY | [Contract and operator results](evidence/3630245-local.json) cover all 63 mapped operations, paired tenant reads, rejected writes, duplicate grants, simultaneous grant outcomes, repeated revocation, idle sessions and shared login. Business queues and the three-row key listing exercise continuation. This evidence covers the defined cases. It does not test every possible input combination or substitute for V28. |
| V21 | VERIFIED_COMPLETE | [Staging](evidence/5debe80-local.json) covers two local APIs, PKCE, MFA, TLS, shared session, logout, grant changes and producer key handling. Supersedes the old online provisioning gap. |
| V22 | VERIFIED_COMPLETE | [Local build, signature and rollback](RELEASE-CANDIDATE.md). The ephemeral signer only demonstrates mechanics. |
| V22-A | UPSTREAM_BLOCKED | [Signed repository comparison](evidence/fa79a57-database-review.json) applies to the same PostgreSQL image. The 150 source records have no trixie fix threshold in the snapshot. The original breakdown conflated package sources. The comparison covered 142 native rows and six PGDG rows separately. See the commercial register for the newer snapshot. Recheck the policy and tracker when updated, then qualify any changed image through migration, posting and recovery. Unknown applicability remains open. |
| V22-B | UPSTREAM_BLOCKED | [Vendor review](evidence/fa79a57-monitoring-review.json) and [patched image checks](evidence/3630245-local.json) resolve the Grafana range and six manifest identities. Six Go records remain for the pinned Prometheus binary. Wait for a supported publisher build, repeat the version comparison and run the monitored interruption before replacing it. |
| V22-C | UPSTREAM_BLOCKED | [Component evidence](evidence/3630245-components.json) and [identity review](evidence/fa79a57-identity-review.json) retain affected bundled libraries and unresolved action records. Require supported vendor distributions and refreshed hashes, attribution and applicable workflow or staging checks. Component presence alone cannot establish execution. See coverage limits below. |
| V22-D | VERIFIED_COMPLETE | [Portable procedure](EXTERNAL-REPRODUCTION.md#rebuild-the-patched-service-pair) and [image evidence](evidence/2026-12-14-service-pair/). No-cache fresh builds, empty project migrations, dashboard and financial smoke, backup and restore, application rollback, fresh-project fallback pair. Same host, upstream defaults unchanged. No in-place downgrade or external reproduction claim. |
| V22-H | OWNER_REQUIRED | [Run 49458725369, protected main and protected-branch deployment policy](evidence/owner-9535cbb.md) apply to the published checkpoint. This branch needs separate publication and CI authorization, an independent reviewer, protected release approval and trusted key provisioning. Follow the [owner checklist](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update). |
| V23 | VERIFIED_COMPLETE | [Same-host drill](evidence/5debe80-recovery.log) covers fencing, controller death, promotion, blocked sync commit, standby rebuild and financial posting. |
| V24 | VERIFIED_COMPLETE | Physical backup validation, WAL, PITR, corruption and cross-timeline cases in the same drill. Logical restore and index comparison in [database compatibility](evidence/2026-12-13-postgres-candidate.json). |
| V24-A | VERIFIED_COMPLETE | [Read-only rotation](OPERATIONS-RUNBOOK.md#read-only-rotation-review) retains two distinct manifests and all WAL. Synthetic checks block holds, missing dependencies and degraded redundancy. Requires accurate operator attestations. |
| V24-H | RESOURCE_BLOCKED | A physically independent host and secured backup custody are unavailable. Execute the [transfer worksheet](EXTERNAL-REPRODUCTION.md) and measure lost acknowledgments, RPO and RTO with a second machine. |
| V25 | VERIFIED_COMPLETE | [Signed bank contract](design/contracts.md) and [offline currency arithmetic](adr/0014-cross-currency-review.md) are bounded to their stated fixtures. |
| V25-A | VERIFIED_COMPLETE | [Worked governance exports](evidence/2026-12-14-governance/) from 1bb5c42. Three cutoffs, original approval, released gap, automatic owner, linked reversal and balances independently checked. Ten faults rejected. Stale and racing decisions remain covered by PostgreSQL integration scenarios. |
| V25-X | OUTSIDE_AUTHORIZED_SCOPE | Live non-INR, real customer funds, banking credentials and expanded FX posting require a new approved policy and review. |
| V26 | VERIFIED_COMPLETE | [Matched lower pace](RESEARCH.md#matched-lower-pace), replay, worker loss and storage outage. The 100k historical measurement belongs to 1d6311b. No starvation or production capacity claim. |
| V26-A | VERIFIED_COMPLETE | [Stock pool saturation](RESEARCH.md#bounded-connection-pressure-at-d6a88b6) at d6a88b6. Six blocked writers, ten storage rejections, ten exact recovery replays, complete financial and ownership agreement. Failed acquisition measured at HTTP boundary. Successful acquisition telemetry remains in V27-A. |
| V26-X | DEFERRED_WITH_TECHNICAL_JUSTIFICATION | Million-payment stretch lacks verified memory, WAL, temp-file and duration headroom. Optional broker lacks a demonstrated need. |
| V27 | VERIFIED_COMPLETE | [Operational signals](OPERATIONS-RUNBOOK.md#recovery-health-and-retention), alert fixtures and [dashboard provisioning](evidence/2026-12-13-monitoring-images.json) verified locally. |
| V27-A | VERIFIED_COMPLETE | Local scope only. [Eight Prometheus rules](../infra/monitoring/alerts.yml) and fixtures passed. [Bounded series](evidence/2026-12-14-service-pair/metric-samples.txt) include acquisition timers. [Recovery probes](evidence/2026-12-14-service-pair/recovery.txt) and synthetic threshold checks cover storage, backup, WAL and replication. Recovery probes are drill-time checks. No continuous host monitoring or incident delivery claim. |
| V27-H | AUTHORIZATION_REQUIRED | Real incident delivery, credentials, on-call ownership and production observation windows need an operator-controlled deployment. |
| V28 | EXTERNAL_HUMAN_VALIDATION_REQUIRED | Independent installation, engineering, security, accounting, accessibility and usability review require named people and actual worksheets. [Reviewer materials](EXTERNAL-REPRODUCTION.md). |
| V29-M | VERIFIED_COMPLETE | [Six bounded models](../verify/formal/README.md) and six named counterexamples cover the modeled protocols including release and reacquisition. |
| V29-O | EXTERNAL_HUMAN_VALIDATION_REQUIRED | Owner explains and diagnoses a failure, traces a journal, interprets the two rates and defends the design. [Exercises](LEARNING.md) and [interview guide](../learning/VERITY-INTERVIEW-GUIDE.md). |
| V29-A | UPSTREAM_BLOCKED | [Combined decision](RELEASE-CANDIDATE.md) records local regression and recovery. The three V22 dependencies prevent unconditional acceptance. Reassess changed distributions, rerun impacted gates and review outstanding uncertainty before release. Hosted and independent gates remain separate. |

Use the acceptance conditions above to update a row only when its evidence changes. Hosted validation, independent attestation and production use are separate from local execution.

### Limits of the local assessment

- Database status is conditional on the recorded repository snapshot. The 148 open and two undetermined source records are not 150 demonstrated application defects. The tracker lacks 32 sources and entries for the PostgreSQL 19 client branch in the recorded scope. Installed-only versions can compare equal. Review [the distribution record](evidence/fa79a57-database-review.json) before changing the pin.
- Monitoring preinstallation and automatic update checks remain disabled. Three built-in and three alpha manifests match the patched image. The Grafana invitation range exclusion follows the supplier and CNA evidence. The six Go records retain runtime uncertainty.
- The identity image includes affected Guava and OpenTelemetry versions. Fixes to individual libraries do not establish support for a modified vendor image. Action lockfiles and bundle overlap cannot establish hosted execution. The [component record](evidence/3630245-components.json) identifies coverage gaps. Obtain supplier build or attribution records for generated classes, unrepresented native packages and transitive license gaps before redistribution. Independent review and permission to run hosted jobs are separate gates.
- A new upstream candidate requires a fresh comparison and rerun of affected [release gates](RELEASE-GATES.md). No claim of exhaustive dependency coverage or independent validation follows from local testing.

### Historical follow-up to 8da7883

[Trial 143 and 144](evidence/f429cd5-browser.json) resolve the V20-A pagination harness item. An authorized overflow was mapped to 403 on c562bde. At f429cd5 the console controller participates in the existing problem handler. Nine overflow denials, six malformed cursors, six continuations and six foreign empty pages passed alongside 63 route access checks and eight SQL counts. Approval queues were empty and keys had one row. Those were open at f429cd5. Larger business populations are now covered above. At that point the remaining protected-operation cases were open. The later `3630245` V20-A evidence above supersedes that status.

[Drill 146](evidence/f429cd5-recovery.txt) requalifies same-host V23 and physical V24 on the successor with rollback to c562bde. The prior failed controller interleaving is retained. Unknown errors, continued recovery and a missing fence fail closed. Logical restore and physical host loss are separate gates.
