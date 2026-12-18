# Evidence scorecard

## V2.1 evidence update

This update applies to the [qualified application, harness and clean clone](RELEASE-CANDIDATE.md#v21-local-evaluation). The [separate local review results](review-closure/RESULTS.md) close the follow-up findings. The previous scorecards retain their original scope.

| Dimension | Local observation | Limit |
|---|---|---|
| Financial correctness and audit | [four histories across 24 generated boundaries, three worked boundaries and fixed historical exports](v21/qualification.json). Three new Java faults detected. | Shared synthetic specification. Independent accounting review pending. |
| Concurrency and admission | [Twelve paced trials](v21/PERFORMANCE.md), 43,800 completed events and 144 approved probes. Median sampled peaks were 2,096 disabled and 60 combined. | Unequal offered rates and slower large-tenant drain. With two tenants the shared cutoff could not bind in combined mode. No production capacity estimate. |
| Architecture and reproducibility | [Compiled boundaries](v21/qualification.json), 231 tests, 63 API mappings and identical [cross-environment JAR](v21/REVIEW.md#artifact-metadata). | [Hosted V2.1 checks](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50129586939) passed. The JAR comparison used local builders. Independent reproduction remains open. |
| Operations and authorization | [Paired restore, 146 tables, signed pressure, populated upgrade and rollback](v21/operations.json). | Same host and rehearsal identities. [Supplier and organizational holds](RESIDUAL-WORK.md#v21-release-holds) remain. |
| Accessibility and evaluation | 13 live flows, 149 layouts and zero reported axe violations in 83 checks. Both [portable demo modes](EXTERNAL-REPRODUCTION.md#package-the-verified-demo) passed. | 44 live contrast groups incomplete. Human tasks, assistive technology, adoption and license terms outstanding. |

## V2 evidence update

The [V2 record](v2/engineering.md) updates the evidence for financial correctness, contention recovery, overload response, reproducibility and onboarding. The applicable suites passed 223 tests. The offline example requires no account, network or service installation. The signed evaluation demonstrated a populated upgrade, durable replay, bounded retries and two isolated same-host recoveries. The browser identified contrast cases requiring human inspection. These results establish no production service level, independent accounting judgment or user adoption. The commercial scorecard below retains its original measurements.

## Commercial product assessment

Assess application `a963029569ceab2876c5d3e03f8fcd8d977dca9e` and site tooling `89f63627739f155520755a23fcf69dff6849a9af`. Read these observations with the [exact run ledger](product/verification.md), [frozen matrix](product/ACCEPTANCE_MATRIX.md) and [remaining decisions](RESIDUAL-WORK.md). A status applies to the criterion in the same row. Local evidence cannot certify a participant, supplier or operating organization. The right column names the missing evidence or the limit on extrapolation. No subjective total is assigned.

### Design and engineering

| # | Dimension | Target and criterion | Status | Evidence and assessment | Limitation or dependency |
|---|---|---|---|---|---|
| 1 | Technical complexity | Integrate evidence, governance and operations with the existing system | VERIFIED_LOCALLY | [Runtime diagrams](design/enterprise-console.md) and [site checks](product/evidence/a963029-site.json) show two APIs, shared state and one engine. | One host and one identity service. |
| 2 | Software architecture | Clear ownership and failure isolation | VERIFIED_LOCALLY | [Module map](design/enterprise-console.md#developer-guide) separates delivery, projections and writes. A peer interruption preserved a cutoff. | Shared database is a common dependency. Independent design review pending. |
| 3 | Backend | Compatible, bounded reads with documented error semantics | VERIFIED_LOCALLY | [63 operations](API-COVERAGE.md) and [real integration results](product/evidence/a963029-regression.json) cover current and previous consumers. | Finite parameter and interleaving coverage. |
| 4 | Financial engineering | Reconcile every supported effect and obtain independent accounting review | INDEPENDENT_REVIEW_REQUIRED | [Signed batch](product/evidence/a963029-site.json) matched 218 lines. [Governance controls](product/verification.md) checked approval and compensation. | A separate accountant must attest to the model. Synthetic INR only. |
| 5 | Database | Preserve migrations, constraints, transaction outcomes and read cost | VERIFIED_LOCALLY | [Protected regression](product/verification.md) and [35 query variants](product/evidence/a963029-queries.json) support additive reads on the existing schema. | Larger histories may change plan selection. |
| 6 | Distributed systems | Recover from interruptions without double effect | VERIFIED_LOCALLY | [Peer recovery and replays](product/evidence/a963029-site.json), [earlier fencing trials](RESEARCH.md) cover different failure models. | No automatic failover or new independent-host drill. |
| 7 | Maintainability | Share formatting, focus, request handling and paging | VERIFIED_LOCALLY | [Display and control contracts](product/DESIGN.md) tested on common flows. | Existing write orchestration remains concentrated in `console.js`. |
| 8 | Extensibility | Extend reads without a new writer or migration | VERIFIED_LOCALLY | [Design decision 4](product/DECISIONS.md) and [OpenAPI](../specs/openapi.json) preserve defaults and return optional activity. | A new currency or posting rule is outside this extension. |
| 9 | Technical-debt management | Identify trade-offs and responsibility | VERIFIED_LOCALLY | [Decisions](product/DECISIONS.md) assign live cursors, scan cost and client state to maintainers. | No long-lived cross-request snapshot. Recheck plans on growth. |

### Operator experience

| # | Dimension | Target and criterion | Status | Evidence and assessment | Limitation or dependency |
|---|---|---|---|---|---|
| 10 | Visual design | Legible hierarchy, consistent status and amount alignment | VERIFIED_LOCALLY | [Before and current views](product/DESIGN.md) show original identity, explicit amounts and text beside visual cues. | Aesthetic preference is subjective. |
| 11 | UX | Operators complete representative tasks independently | INDEPENDENT_REVIEW_REQUIRED | [13 flows](product/evidence/a963029-browser.json) establish technical reachability. | Task completion, errors and time with participants remain unmeasured. |
| 12 | Navigation | Relevant roles, workspace search and preserved context | VERIFIED_LOCALLY | [User routes](product/ROUTES.md) and keyboard return from evidence preserve the filtered list. | State is local to the tab, not a saved cross-session query. |
| 13 | Responsiveness | No uncontrolled page overflow across requested widths | VERIFIED_LOCALLY | [149 layout checks](product/evidence/a963029-browser.json) from 320 through 1920 CSS px. | Browser emulation, not a physical device fleet. |
| 14 | Accessibility | WCAG 2.2 AA target with keyboard, AT, zoom and human evaluation | INDEPENDENT_REVIEW_REQUIRED | [83 axe checks](product/DESIGN.md), [61 focus samples](product/evidence/a963029-keyboard.json) and [seven Lighthouse views](product/evidence/a963029-accessibility.json). | Automatic passes do not resolve manual or incomplete checks. |
| 15 | Data visualization | Trace exact series, denominator and dates | VERIFIED_LOCALLY | [Source definitions](product/ROUTES.md#reading-the-overview) and daily table distinguish gross flows, cumulative balances and decision counts. | One currency. No implied comparison or future trend. |
| 16 | Workflow completeness | Every advertised workspace uses the supported backend | VERIFIED_LOCALLY | [Workflow matrix](product/ROUTES.md) connects UI, identity staging and the business fixture. | CLI-managed trust and external identity settings remain outside the console. |
| 17 | Onboarding | Make the first financial case reproducible | VERIFIED_LOCALLY | [Guided exercise](DEMO.md) and [in-product help](product/DESIGN.md) identify roles and expected data. | Unassisted first-time use needs participant evidence. |
| 18 | Error handling | Explain stale data, interruptions and rejected changes | VERIFIED_LOCALLY | [Journey](product/evidence/a963029-browser.json) covers a real stale review and controlled browser responses. [Outage](product/evidence/a963029-regression.json) preserved a real report. | Injected display states establish UI reactions only. |
| 19 | Consistency | Common money, UTC and action semantics | VERIFIED_LOCALLY | [Shared controls](design/enterprise-console.md#developer-guide) and [browser regression](product/verification.md) exercise large values and long identifiers. | Provider and Grafana have separate UIs. |

### Assurance and operations

| # | Dimension | Target and criterion | Status | Evidence and assessment | Limitation or dependency |
|---|---|---|---|---|---|
| 20 | Security engineering | Preserve protections and obtain independent assurance | INDEPENDENT_REVIEW_REQUIRED | [Trust model](design/security-and-boundaries.md) and [current observations](product/verification.md) bound the checked configuration. | Supplier holds remain. No external assessor verdict. |
| 21 | Authentication | Real provider login, second factor, shared session and logout | VERIFIED_LOCALLY | [Staging](product/evidence/a963029-regression.json) and [site results](product/evidence/a963029-site.json) exercised the identity lifecycle. | Synthetic enrolment and local certificate trust. |
| 22 | Authorization | Roles, revocation, separate review and confirmation | VERIFIED_LOCALLY | [Recorded operator contract](product/evidence/a963029-regression.json) includes simultaneous grant, denied maker review and rejections. | No independent access review. |
| 23 | Tenant isolation | Tenant-scoped reads and preserved state after rejected writes | VERIFIED_LOCALLY | [Server checks](product/evidence/a963029-regression.json) and [separate ledger](product/evidence/a963029-browser.json) show separation. | Bounded roles and fixtures. |
| 24 | Supply chain | Complete supplier evidence, supported updates or formally accepted risk | UPSTREAM_BLOCKED | [Supplier register](product/REFERENCES.md) identifies exact unclosed records and unchanged image pins. | Suppliers and organizational risk owner required. |
| 25 | DevSecOps | Reproduce and govern the exact proposed release | OWNER_REQUIRED | [BOM and policy rehearsal](product/verification.md) were local. | Prior hosted evidence is for a different tree. Protected review pending. |
| 26 | Operational infrastructure | Install, supervise, resume and stop without resetting state | VERIFIED_LOCALLY | [Site lifecycle](product/evidence/a963029-site.json) and [runbook](PERSISTENT-DEPLOYMENT.md) preserve the retained installation. | One Windows and Fedora configuration. |
| 27 | Observability | Query current health, alerts and redacted summaries | VERIFIED_LOCALLY | [Real interruption](product/evidence/a963029-regression.json) showed unavailable readings, then restored data. | No external alert delivery. |
| 28 | Disaster recovery | Prove recovery of finance, identity and monitoring on a second host | EXTERNAL_ENVIRONMENT_REQUIRED | [Earlier paired restores](evidence/persistent-site.md) compared 145 tables on the same host. | Monitoring volumes are separate. An isolated second host and protected transfers are required. |
| 29 | Availability | Show service objectives over a declared window | EXTERNAL_ENVIRONMENT_REQUIRED | [Peer trial](product/evidence/a963029-site.json) observed 17.96 seconds to readiness. | No field uptime, independent failure domains or service-level commitment. |
| 30 | Data durability | Preserve acknowledged receipts and financial history | VERIFIED_LOCALLY | [Continuity and rollback](product/evidence/a963029-site.json) preserved fingerprints across tested transitions. | Does not establish protection from losing the entire host. |
| 31 | Performance | Meet declared local lab budgets | VERIFIED_LOCALLY | [Measurements](product/performance.md) show 144 ms warm p95 LCP and 0.052 maximum CLS. | Heavier first transfer. Interaction timings are lab samples, not field INP. |
| 32 | Scalability | Describe observed capacity and bottlenecks | VERIFIED_LOCALLY | [Read plans](product/performance.md) and [earlier write experiments](RESEARCH.md) bound separate workloads. | No commercial 100k throughput claim or million-payment trial. |
| 33 | Release management | Signed transition and independently approved deployment | INDEPENDENT_REVIEW_REQUIRED | [Maple transitions](product/evidence/a963029-site.json) exercised both directions on the same schema. | Locally enrolled rehearsal key. No new protected approval. |

### Verification, learning and presentation

| # | Dimension | Target and criterion | Status | Evidence and assessment | Limitation or dependency |
|---|---|---|---|---|---|
| 34 | Testing | Retain protected suites and exercise new workflows | VERIFIED_LOCALLY | [Verification ledger](product/verification.md) distinguishes regression tests, observations, failures and corrections. | Only specified fixtures and engines. |
| 35 | Formal verification | Preserve bounded protocols and detect deliberate faults | VERIFIED_LOCALLY | [Six intact models and six counterexamples](product/evidence/a963029-regression.json). | Finite state bounds. No UI or general system proof. |
| 36 | Documentation | Support use, change and review from source | VERIFIED_LOCALLY | [Entry points](README.md), [links](product/evidence/links.json), [review worksheets](EXTERNAL-REPRODUCTION.md) and [current commands](product/verification.md). | Prior-version commands require their original artifacts. |
| 37 | Reproducibility | Clean source plus independent engineer reproduction | INDEPENDENT_REVIEW_REQUIRED | [Clean build and local comparison](product/verification.md) with a [review procedure](EXTERNAL-REPRODUCTION.md#commercial-checkout). | Local caches, images and operator trust are prerequisites. No separate engineer has attested. |
| 38 | Financial auditability | Trace receipts, journals, ownership and historical corrections | VERIFIED_LOCALLY | [Worked cases](DEMO.md) and [independent code comparisons](product/verification.md) keep corrections distinct. | A second accountant must validate policy. |
| 39 | Enterprise readiness | Satisfy every release gate | OWNER_REQUIRED | [Release decision](RELEASE-CANDIDATE.md) withholds unconditional V29. | Supplier, external infrastructure, organizational trust and independent reviews remain. |
| 40 | Portfolio presentation | Genuine screens, walkthrough and attributable results | VERIFIED_LOCALLY | [Gallery](product/DESIGN.md), [tour](product/walkthrough.webm) and [claims](CLAIMS.md). | Tour predates the keyboard-only correction. Publication is withheld. |
| 41 | Owner understanding | Defend the product and demonstrate it independently | OWNER_REQUIRED | [Three levels of practice](LEARNING.md) and [interview exercises](../learning/VERITY-INTERVIEW-GUIDE.md). | Owner has to demonstrate mastery. |
| 42 | AI-independent operation | Run procedures without an AI runtime or assistance | VERIFIED_LOCALLY | [Site commands](PERSISTENT-DEPLOYMENT.md), [demo](DEMO.md) and [incident guide](OPERATIONS-RUNBOOK.md) use normal operator tooling. | Human training and organizational custody still required. |

## Earlier scorecard records

The remaining sections apply to their named builds and do not alter the commercial assessment.

## Persistent site

The [qualification record](evidence/persistent-site.md) and [traceability](ENTERPRISE-TRACEABILITY.md#persistent-deployment) record exact candidate boundaries.

| Acceptance criterion | Observation | Disposition |
|---|---|---|
| Regression is reproducible | 114 Python and six Node tests on c9bb9a5, 12 Java unit and 45 PostgreSQL tests on identical build inputs. Two Firefox runs, 13 checks each, outside the automated total | VERIFIED_LOCALLY |
| Startup and restart retain identities and data | Eight live services, one successful migration, original grant and posting fingerprints after recreation | VERIFIED_LOCALLY |
| Financial governance and tenant reports | Signed replay, separate decisions, allocation release, compensation and historical CSV agreement. Empty second tenant stayed separate | VERIFIED_LOCALLY |
| Backup, restoration and compatible rollback | Paired table summaries matched before a fresh posting. Application moved to the previous signed image and back | VERIFIED_LOCALLY |
| Recovery visibility | Three raw scrape timestamps restored, identity alarm fired and cleared, worker resumed under bounded foreground supervision | VERIFIED_LOCALLY |
| Local signing and private material | Empty trust and absent wrapping material blocked startup. Local key and certificate transitions passed | VERIFIED_LOCALLY |
| Independent authority and deployment | No independent protected approval, production CA enrollment, human validation or off-host operation | INDEPENDENT_REVIEW_REQUIRED |

The supplier limitations in the [residual register](RESIDUAL-WORK.md) remain open.

## Current decision on 3630245

| Condition | Result | State |
|---|---|---|
| API and console preserve scope and rejected state | [63 operations, 55 tenant-read observations, 24 invalid writes, 21 unchanged tables and two idle-session denials](evidence/3630245-local.json). Concurrent grants yielded one creation and one conflict. | VERIFIED_LOCALLY |
| Rollback preserves accounting | [44 tables matched](evidence/3630245-recovery.json), ten retries verified under pool pressure and all recorded invariant counts zero. Single-host fixtures only. | VERIFIED_LOCALLY |
| Release dependencies have supported fixes | [Six OS package matches addressed](evidence/3630245-components.json). Supplier and coverage limits remain in [V22](RESIDUAL-WORK.md). | UPSTREAM_BLOCKED |
| Release approval | [Local suite passed](RELEASE-CANDIDATE.md). Supplier, independent and owner gates are separate. | UPSTREAM_BLOCKED |

## Financial engineering review on fa79a57

Read the [revision and artifact manifest](RELEASE-CANDIDATE.md) with the [machine-readable observations](evidence/fa79a57-financial.json). These are acceptance results for one local application and two named PostgreSQL images. Each row retains the limitation shown.

| Requirement and acceptance test | Implementation and procedure | Result and disposition |
|---|---|---|
| Exact INR and unambiguous ownership | [LedgerWorker](../src/main/java/com/verity/ledger/LedgerWorker.java), [invariants](../verify/invariants.sql), [replay](../verify/financial_reproduction.py) | VERIFIED_LOCALLY. The expected and observed digests matched. The 150-paise residual reconciled. Six SQL observations each returned eight zero counts. Manual ownership transitions have separate PostgreSQL and V25-A fixtures. |
| Transactions, queues and recovery | [Selected integration cases](../scripts/verify-financial-fixtures.ps1) and [restart](../scripts/verify-durability.ps1) | VERIFIED_LOCALLY. 7 unit and 24 PostgreSQL tests passed without skips. Pre-commit worker death, database disconnect, accepted-run recovery and competing workers passed. Retry during outage returned 503. |
| Product and accessibility | [Browser checks](../verify/business-console.cjs) and [API matrix](API-COVERAGE.md) | VERIFIED_LOCALLY. Selected Edge workflows passed, including keyboard paging, review evidence and delayed responses. Mapping 63 operations is a static check. Human evaluation and protected-operation tests remain separate. |
| Alert quality | [QueueMetrics](../src/main/java/com/verity/monitoring/QueueMetrics.java) and [three observations](../verify/queue_observation.py) | VERIFIED_LOCALLY. Eight rules validated. Queue readings became unknown during storage loss and recovered to 291. No production availability or incident delivery evidence. |
| Installation, rollback and reproducibility | [Demo](DEMO.md) and [walkthrough restore](EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough) | VERIFIED_LOCALLY. Fresh project and compatible version transitions matched 44 tables and all prior journals. Physically independent recovery remains RESOURCE_BLOCKED. |
| Performance and research | [Measured limits](RESEARCH.md#financial-smoke-on-fa79a57) | VERIFIED_LOCALLY for the tiny single-client smoke only. Historical comparisons retain their actual revisions. The optional million-payment run remains deferred. |
| Release and independent assurance | [Program requirements](RESIDUAL-WORK.md#program-requirements) | The full V29 decision is withheld. Owner evidence on 0b11d3d is distinct. Automated reproduction, documentation and local tests do not constitute independent acceptance. |

## Earlier scorecards

### Enterprise qualification

Status applies only to the acceptance check in each row. Historical baselines below retain their original scope. No numerical rating is inferred.

| Dimension and criterion | Implementation and revision | Method, result and evidence | Status and remaining limit |
| --- | --- | --- | --- |
| Frontend, API and governance | static/console/console.js, verify/console-browser.cjs at 3ab1153 | [Edge preview race, maker denial and SQL checks](RELEASE-GATES.md) including invalid draft, late response and HTTP failure | VERIFIED_LOCALLY for tested workflows. Accessibility audit, representative usability and complete contract coverage pending |
| Security, identity and tenant separation | scripts/verify-console.ps1 and verify/operator-oidc-browser.cjs at 3ab1153 | [Staged TLS, privileged MFA, revocation, key rotation, shared sessions and logout](RELEASE-GATES.md) with 16 zero-count SQL checks | VERIFIED_LOCALLY against fixture provider. Independent assessment, production PKI and broad abuse controls pending |
| Formal verification and test engineering | scripts/check-models.ps1 at 3ab1153 | [Six models and six targeted faults](RELEASE-GATES.md), Java 49/49, separate Python regression 26/26 through 2bf2f8b | VERIFIED_LOCALLY in bounded models and specific fixtures |
| Tenant scalability and scheduling | bench/tenant_evidence.py at c67b072 and 2bf2f8b | [Balanced and dominant 1k](RESEARCH.md), all four tenant digests repeat with one versus two workers | VERIFIED_LOCALLY for finite bursts. No starvation bound, saturation point or sustained-load objective |
| Accounting architecture | verify/fx_fixture.py and verify/fx_postgres.py at 2bf2f8b | [3,000 offline numeric comparisons](adr/0014-cross-currency-review.md) | VERIFIED_LOCALLY for proposed arithmetic only. Whole-lot review in verify/test_fx_settlement.py adds three locally passed tests. Live exchange DEFERRED pending policy |
| Maintainability and architecture | scripts/wsl-lifetime.ps1 at 3ab1153 | [Regression before and after the runner change](RELEASE-GATES.md) | VERIFIED_LOCALLY for runner lifetime. Cross-platform qualification and independent architecture review pending |
| Product usability, documentation and portfolio | [Demo](DEMO.md), [review worksheet](EXTERNAL-REPRODUCTION.md), [owner lab](LEARNING.md) | Review protocols and historical evidence available | IMPLEMENTED materials. No independent participant results, release publication or mastery claims |
| Cost efficiency and research | [Profile evidence](RESEARCH.md) | CPU, retained storage, WAL and memory samples on local infrastructure | VERIFIED_LOCALLY for observed resources only. No hosting cost model or external replication |
| Distributed execution and concurrency, preserve acknowledged IDs | verify/recovery_drill.py 4f1ee04 | [Run 40](evidence/2026-12-12-timeline.log) interrupted a worker and promotion controller. Four pre-fault IDs survived including one unfinished posting. | VERIFIED_LOCALLY with operator fence, no automatic election |
| Database and disaster recovery, target selection across timelines | verify/recovery_drill.py 4f1ee04 | [Timestamp and named recovery](evidence/2026-12-12-recovery-drill.md) both yielded five exact journals. Missing history and damaged WAL failed closed. | VERIFIED_LOCALLY on one host. Off-host BLOCKED on hardware |
| Release inventory, identity and mutation detection | verify/release_inventory.py 4f1ee04 | [OpenSSH verification](evidence/2026-12-12-recovery-drill.md) accepted fixture and rejected two negatives | VERIFIED_LOCALLY. Protected release BLOCKED on independent approval and remote configuration |
| Integration, provenance and financial correctness, stable signed credits | scripts/import_bank.py 878e0e4 | [Real PostgreSQL fixture](design/contracts.md#synthetic-bank-credit-csv-v1) checked two events, exact accounts, 409 and replay | VERIFIED_LOCALLY for synthetic INR credits only. FX DEFERRED pending policy |
| Enterprise performance, single-tenant baseline | bench/ and scripts/run-container-workload.ps1 at 8a5ab3f and 1d6311b | [1k, 10k and 100k profiles](RESEARCH.md) matched the oracle with 24 zero-count SQL checks. | VERIFIED_LOCALLY. 100k payout p95 1285.192 s. No sustained latency objective established |
| Operational detection | infra/monitoring/alerts.yml | [Four rule tests and isolated scrape outage](OPERATIONS-RUNBOOK.md#prometheus-triage) | VERIFIED_LOCALLY for evaluation. No external notification or availability guarantee |
| Independent validation and ownership | [Worksheet](EXTERNAL-REPRODUCTION.md) and [owner lab](LEARNING.md) | No external participant or owner results recorded | BLOCKED on human execution |

| Dimension | Observed baseline | Gap |
| --- | --- | --- |
| Enterprise recovery | [Local physical recovery and manually fenced promotion](evidence/2026-12-12-recovery-drill.md) passed on synthetic captures. | Off-host recovery, repeated failures, independent review and hosted release protection remain open. |
| Backend / API / database | Hosted V13 passed 6 Java unit and 32 PostgreSQL integration tests. The V16 local gate passed 6 unit and 43 integration tests with zero failures or skips. | Hosted verification of the updated workflow remains pending. |
| Accounting / correctness | V13 smoke checked 73 events, four payouts, 49 journals, and eight zero-count SQL checks. | Independent report and ownership-transition comparisons. |
| Governance and compensation | V15 PostgreSQL tests cover interrupted release, populated V17 backfill, competing worker processes, cutoff ownership and exact shortfall reversal. Independent fixtures verify the financial state. | The approved reversal policy covers shortfall write-offs. |
| Concurrency / reliability | Worker and backend termination, restart, replay and a two-approval race exercised. | New reporting concurrency and governance transitions. |
| Performance / scalability | Current V17 passed 1k, 10k and 100k with independently verified financial state. Updated disk-backed collection passed 10k and a two-tenant 1k. Four matched claim trials retain the negative result. | 1M deferred based on the measured resource preflight. |
| Security | PostgreSQL-backed tests verify tenant/source-bound signing, tamper and replay rejection, rotation/revocation and signed-only admission. | Dependency and operational audit review. |
| Formal methods | Movement-ownership TLC found 98 distinct states and detected a deliberate exclusivity fault. | Ownership-release protocol and broader state-space bounds. |
| DevOps / observability | Patched local Compose smoke verified 14 completions, one adjustment, eight Grafana panels and scoped scraping. Separate-cluster restore preserved 27 table digests and served a completed receipt with restricted runtime credentials. | Hosted verification of updated workflow, comprehensive container OS advisory review and off-host recovery. |
| Reproducibility / research / learning | Versioned workloads, exact commands, model configs, annotated claims and an interview guide. | No independent reviewer result or owner learning completion recorded. |

[Baseline evidence](evidence/2026-12-04-v13-release.md) · [Hosted result](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)

### Candidate delta · 0ac8f83

VERIFIED_LOCALLY for [reversal and traceability](evidence/2026-12-12-reversal.json), [runtime, formal checks and package verification](evidence/2026-12-12-rc.json), and [counterbalanced collector analysis](RESEARCH.md#reverse-order-and-spill-diagnosis). [Security scope and residuals](design/security-and-boundaries.md#enterprise-candidate-0ac8f83). The earlier row limitations still apply. Full console coverage, independent review, external deployment and production validation remain open.

### Allocation and pacing update

[Browser allocation and release](RELEASE-GATES.md#allocation-browser-verification) at 018b591 and [four paced workloads](RESEARCH.md#paced-tenant-trials) at 3d58718 are VERIFIED_LOCALLY. Manual review requires ID handoff. The finite trials establish progress and drain under the tested conditions. Long-duration overload, admission controls, independent review and off-host resilience remain open.

### V26 replay qualification at fb80887

[Seven finite replay trials](RESEARCH.md#replay-and-congestion-under-skewed-admission) VERIFIED_LOCALLY with bench/multitenant.py, bench/tenant_evidence.py and bench/compare_replay.py. Fourteen tenant histories matched. The tests reject changed receipt identities, financial or ownership digests, missing controls and incorrect transport counts. Long-duration fairness and server overload protection remain open.

V26/V27 local follow-up, 2026-12-13. [Restart and evidence controls](RELEASE-GATES.md#replay-restart-and-release-exit-codes) cover real outage recovery, four report mutations and missing-image failure propagation. Prior image 02475ae only. No hosted or independent qualification.

V26 [50/s paired evidence](RESEARCH.md#lower-rate-paired-replay-trial) at 940eab5. Two independently verified finite trials, 16 zero invariant counts. Control outer shell exit anomaly retained. Long soak pending.

V26/V27/V29 local evidence at [e876d26](RELEASE-CANDIDATE.md#enterprise-storage-recovery-candidate). [Active storage outage](RESEARCH.md#active-storage-outage) recovered 3650 receipts with eight zero checks after 22 storage rejections. Six size-limit checks passed. Remaining limits include sustained overload, queue admission policy, external security review and host loss.

V21/V22/V27 VERIFIED_LOCALLY for [two-instance gate 96](RELEASE-CANDIDATE.md#two-instance-staging-follow-up) on 98c547e with e876d26 application inputs. Sixteen zero counts, three invalid signed claim cases rejected separately. Maven OSV 79 mapped, zero matches. External assessment pending.

V26 [dependency timing](RESEARCH.md#prerequisite-timing) VERIFIED_LOCALLY for retained trials 88, 89 and 91. Arrival gaps explain both low-rate smaller-tenant tails. No inference of starvation freedom.

V26 [trial 97](RESEARCH.md#half-rate-check) VERIFIED_LOCALLY at 4dd99bd. Half-rate timing prediction held, 3650 completed and eight zero counts. No sustained overload guarantee.

## Candidate 59b7160

[Reproduction and artifact identity](RELEASE-CANDIDATE.md#enterprise-local-qualification-candidate-59b7160) and [gate extracts](evidence/2026-12-13-59b7160-local.json) supersede older counts for this candidate. VERIFIED_LOCALLY for V20/V21 financial and identity browser paths with immutable image ID checks, 51 Java and 39 Python tests, 32 zero SQL results, six formal passes and six detected faults. V22/V27 package triage checked 149 predicates, 22 installed package updates and no remaining matches in that scope. V29 remains partial. Other service images, long-duration overload safeguards and broader security coverage remain open. External reviews, protected hosted approval, true host loss and owner defence remain unverified.

V27 [database triage](design/security-and-boundaries.md#gate-102-database-image) on gate 102. 95 source versions queried, 160 potential matches. Eleven simulated updates remain uninstalled. PGDG and remediation open.

**Database package compatibility — VERIFIED_LOCALLY.** [Gates 103–106](RELEASE-GATES.md#database-package-regression-13-december-2026) exercised the 18.7 derivative against 59b7160, preserving financial fingerprints, index checks and recovery. Supply-chain disposition remains open for the 133 matches and PGDG exclusions.

**Monitoring integration — VERIFIED_LOCALLY.** [Gate 110](design/security-and-boundaries.md#monitoring-image-review) verifies dashboard provisioning and scrape authorization against 59b7160. Coverage excludes sustained availability, notification routing and complete dependency assurance.

**Batch admission — VERIFIED_LOCALLY.** [Gate 111](RELEASE-GATES.md#batch-gate-111) covers exact size boundaries and recovery after partial durable acceptance. Connection saturation and sustained backlog limits remain open.

**Outgoing tree checks — VERIFIED_LOCALLY.** [Scanner regression](RELEASE-GATES.md#outgoing-tree-inspection) detects 17 synthetic findings without printing their contents. Repeat at publication and review flagged content privately.

V26 sustained pilot IMPLEMENTED in bench/multitenant.py. The separate manifest constraints preserve the smaller replay envelope.

**Finite overload and drainage — VERIFIED_LOCALLY.** [Trial 112](RESEARCH.md#sustained-dominant-workload-at-10k) completed 36,500 events with both tenants advancing, but a 212 s drain limits capacity claims. A matched lower-rate run and admission policy evaluation remain open.

V26 VERIFIED_LOCALLY for [two 10k targets](RESEARCH.md#matched-lower-pace) with identical tenant outcomes. The lower target avoided a long drain in one run. No scheduler change.

V20 VERIFIED_LOCALLY for the extended case-history workflow. Gate 114 used real Edge and PostgreSQL with keyboard focus checks and version-bound note creation. Human accessibility evaluation remains separate.

V23/V24/V27 VERIFIED_LOCALLY for backup absence, peer loss, blocked commit, rejoin and successful post-failover posting on 5debe80. [Runbook](OPERATIONS-RUNBOOK.md#recovery-health-and-retention). Threshold fixtures cover archive, lag, age and storage. An external paging system was not exercised.

**Candidate 5debe80** - [new evidence](evidence/5debe80-local.json) supersedes earlier Java, browser, staging and inventory counts. See the [remaining acceptance criteria](RESIDUAL-WORK.md). The 10k controls and monitoring measurements retain their own revision labels.

V24-A VERIFIED_LOCALLY for synthetic rotation review only. Two retention tests exercise oldest-chain selection and 15 refusal cases. Physical restoration evidence remains separate in drill 116.

V22-C partial at application 5debe80. [Nested library inventory](evidence/5debe80-licenses.json) reproduced byte-for-byte with `python verify/jar_licenses.py --output .local/recheck-licenses.json`. All 79 nested hashes matched the BOM. 78 had cached POM paths. These declarations and embedded notice hashes do not settle distribution obligations.

V26-A VERIFIED_LOCALLY at d6a88b6. Stock six-slot saturation, 10 verified storage retries, all 3,650 events drained and eight zero-violation checks. [Limits](RESEARCH.md#bounded-connection-pressure-at-d6a88b6).

V25-A VERIFIED_LOCALLY at 1bb5c42. Both worked exports passed and all ten reversal, ownership, currency and visibility mutations failed verification as intended. Scope is the exported scenarios. See [candidate](RELEASE-CANDIDATE.md).

V22-D and V27-A VERIFIED_LOCALLY in the [portable fixture](EXTERNAL-REPRODUCTION.md#rebuild-the-patched-service-pair). Both pair smokes passed and all eight local alert rules passed. Recovery readiness uses separate drill probes. Human reproduction, host loss and paging remain outside this result.

V22-A/B partial at d923f04. [Reviewed inventory](evidence/distribution-review.json) includes 147 unresolved Debian rows with source and binary provenance, 6 separate PGDG packages and 68 built-in Grafana manifests. Two offline regression tests passed. Function reachability and complete plugin assessment remain unverified.

V22-C partial. [Toolchain and identity review](design/security-and-boundaries.md#toolchain-and-identity-review) records 599 queries and 21 associations including one affected version in both Maven and Keycloak. Version evidence does not establish call-path reachability. V20-A access checks and simulated expiry passed with 24 zero SQL results.

## Rebuild c562bde

VERIFIED_COMPLETE within [recorded regression](evidence/c562bde-regression.json) for the INR restart smoke, credential encoding, idle expiry and package consistency. Five broader workstreams remain AI_EXECUTABLE. See [register](RESIDUAL-WORK.md) for acceptance conditions and [security record](design/security-and-boundaries.md) for omissions.

At the STATUS continuation after ffdca2c, 57 Python and five offline Node checks passed. The Node fixtures exercise the verifier. Live pagination acceptance is pending. PGDG source history, Debian OSV reconciliation and action fingerprints narrow V22 uncertainty without completing runtime reachability assessment.

### Candidate 89dbb39

VERIFIED_LOCALLY for [API pagination](evidence/89dbb39-pagination.json), [restart, identity, formal checks and inventory](evidence/89dbb39-regression.json), [pressure](evidence/89dbb39-pressure.json), [same-host recovery](evidence/89dbb39-recovery.txt), [logical restore](evidence/89dbb39-restore.json) and [monitoring](evidence/89dbb39-monitoring.json). See [procedures](STATUS.md), [runbook](OPERATIONS-RUNBOOK.md) and [limitations](RESIDUAL-WORK.md). Two approvals per queue and three overlapping signing keys exercised populated continuations. The two additional browser/staging suites contribute 24 zero counts beyond the first 160. Accessibility checks remain automated. V22 advisory coverage and comprehensive V20/V29 review remain incomplete.

### 1dc04c9 review

VERIFIED_LOCALLY for [the recorded suites](RELEASE-CANDIDATE.md) and [build remediation](evidence/1dc04c9-build.json). verify/test_candidate_1dc04c9.py checks artifact identities and outcomes. [Five workstreams](RESIDUAL-WORK.md) still require evidence. No hosted or human assessment inferred.
