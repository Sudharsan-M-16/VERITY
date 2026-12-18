# VERITY · Financial integrity and reconciliation

A merchant records a ₹1,000 sale. The processor sends ₹980 to the bank. Is ₹20 missing, or was there a fee? VERITY follows the order, capture, fee and settlement back to their source receipts. When the records disagree, an investigator can show the evidence and a second operator can review the decision.

**[Open the interactive demo](https://sudharsan-m-16.github.io/VERITY/)** · [Walkthrough video](docs/product/walkthrough.webm) · [Evaluation guide](docs/EXTERNAL-REPRODUCTION.md#start-here) · [Source release notes](docs/source-release/README.md) · [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md)

**Start with SET-101.** Two bank lines of ₹620 and ₹360 account for ₹980. After a ₹20 fee the sale reconciles. Search for `bank-104-a` and inspect SET-104. Ambiguous ownership leaves the bank amount unknown. Export the report and check that the amount stays blank. A balanced journal alone cannot resolve that uncertainty.

The [offline demo](demo/index.html) opens from disk after extracting the entire folder. **Guide** walks through three synthetic INR snapshots. No upload, account or live banking connection is involved. The video shows an [earlier console](docs/product/REFERENCES.md). For source verification run `python -B scripts/check-portable.py` in a clean Git clone with Python 3.12 and Node 24. [Database checks and persistent installation](docs/EXTERNAL-REPRODUCTION.md#start-here) have separate prerequisites.

**[Apache-2.0](LICENSE) · Source only.** See [notices](NOTICE). The latest application JAR is unsigned. Earlier signed deployments qualify only their own images. Production use remains unauthorized.

## Published engineering evidence

[PR #7](https://github.com/Sudharsan-M-16/VERITY/pull/7) merged identical trees for [branch 1d760e8](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922) ([job 154941831735](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922/job/154941831735)) and [main 304adad](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661) ([job 154944066083](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661/job/154944066083)). Each passed **242 tests** (12 Java unit, 68 PostgreSQL, 148 Python, 14 Node) with zero failures, errors or skips. All **51 generated financial comparisons** and corresponding cutoff reports matched across 12 distinct histories, nine shapes and 16 tenant executions.

**Earlier V2.1 qualification.** The [clean-clone checks](docs/v21/qualification.json) recorded 231 passing tests, with no failures or skips. Four generated histories ran for both tenants. All 24 PostgreSQL comparisons passed. In a [closed-loop comparison](docs/v21/PERFORMANCE.md), tenant limits shortened completion for the small tenant and slowed the dominant sender. Offered rates varied by policy. [Populated upgrade, compatible rollback and isolated recovery](docs/v21/operations.json) used the signed test installation.

[Earlier hosted checks on V2.1 main](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50129586939) passed all 231 tests at `eab9fd7`. The [follow-up review](docs/review-closure/RESULTS.md) records the subsequent qualification. See the [acceptance register](docs/v21/ACCEPTANCE.md) and [release holds](docs/RESIDUAL-WORK.md#v21-release-holds) before deployment or redistribution. Binary distribution and production authorization remain on hold. The [V2 evidence](docs/v2/qualification.json), screenshots, tour and historical scale results retain their own revisions.

## Earlier commercial console

[Try the guided case](docs/DEMO.md) · [Watch the 42-second tour](docs/product/walkthrough.webm) · [Inspect the evidence](docs/product/verification.md) · [Review the release](docs/RESIDUAL-WORK.md)

![VERITY auditor overview with posted INR balances, daily captures and bank receipts, reconciliation counts and recent settlements](docs/product/screens/overview-1440.png)

*Captured from the signed local application `a963029` with synthetic INR data. The account balances include several batches. The tour shows the preceding build `c89f720` before the final dialog keyboard correction.*

## Product demonstration

Watch VERITY's 42-second financial operations console walkthrough.

https://github.com/user-attachments/assets/ccfe6cbe-6879-4432-b45e-14b558973be1

[Watch or download the original recording](https://raw.githubusercontent.com/Sudharsan-M-16/VERITY/main/docs/product/walkthrough.webm) · [Explore the complete screenshot gallery](docs/product/DESIGN.md)

*Walkthrough recorded on revision `c89f720`. Screenshots represent the qualified application `a963029`.*

## Commercial engineering highlights

These results describe the earlier commercial build linked below.

| Metric | Verified result |
|---|---:|
| Financial operations workspaces | 12 |
| API operations | 63 |
| Local automated tests passed | 190 |
| Hosted automated tests passed | 176 |
| Bounded formal verification models | 6 |
| Browser workflows verified | 13 |
| Accessibility evaluations | 83 |
| Historical synthetic payment benchmark | 100,000 |
| Product screenshots | 56 |

[Historical commercial CI](https://github.com/Sudharsan-M-16/VERITY/actions/runs/49597807692) · [Merged commercial pull request](https://github.com/Sudharsan-M-16/VERITY/pull/2) · [Full engineering scorecard](docs/QUALITY-SCORECARD.md)

## What to try

| Operator question | Follow the evidence |
|---|---|
| Did the processor capture the full order? | Filter [Transactions](docs/product/screens/transactions-1440.png) for `TXN-80405`. Inspect the ₹250 difference, then follow a capture to the [ledger](docs/product/screens/journal-evidence-1440.png). A balanced journal alone cannot prove an order was fulfilled. |
| Can two bank credits pay one settlement? | [Inspect STL-7407](docs/product/screens/split-settlement-1440.png). Both credits have supporting evidence. Compare it with [two ambiguous payouts](docs/product/screens/reconciliation-1440.png) where no observed amount can safely be selected. |
| What can an investigator change? | Open a [shortfall](docs/product/screens/investigation-detail-1440.png), review the history and distinguish a classification from a posting. An approved correction requires its own evidence. A reversal retains the original journal. |
| Can a reviewer reproduce the decision? | Set a cutoff in [Reports](docs/product/screens/reports-1440.png), export the CSV and compare its fingerprint. Inspect the receipt and operator histories. |

[All 12 workspaces and their access rules](docs/product/ROUTES.md) · [Screens from phone to desktop](docs/product/DESIGN.md) · [API contracts](specs/openapi.json) · [Developer and reviewer guide](docs/EXTERNAL-REPRODUCTION.md)

## Persistent local deployment

The [operator guide](docs/PERSISTENT-DEPLOYMENT.md) covers a named Windows and Fedora WSL installation, including verified images, browser trust, MFA, signed synthetic intake, monitoring, shutdown and restart. Two APIs share sessions. A worker reconciles accepted records. Production-mode Keycloak and the financial engine use separate PostgreSQL clusters. The checkout does not contain private site material or trusted production signing credentials.

To inspect the supplied evidence without starting services, use Python 3.12 or newer in the repository root.

```powershell
python -B -m verify.review_demo docs/v2/lifecycle-observed.json
python -B -m verify.api_matrix
python -B -m verify.financial_reproduction
```

Expect agreement at three PostgreSQL boundaries and 63 mapped operations. The original gallery checker belongs to the commercial checkout. The third command independently recomputes an [earlier recorded run](docs/EXTERNAL-REPRODUCTION.md#offline-financial-check) with 20 payments, 49 journals and a ₹1.50 receivable. It requires no live banking connection.

## Commercial application qualification

| Evidence | Observed result | Limit |
|---|---|---|
| [Application and regression](docs/product/verification.md) | [190 tests](docs/product/evidence/a963029-clean.json) passed in a clean source clone, with zero failures or skips. Six bounded models passed and six deliberate faults were detected. | Windows and signed Linux JARs had 340 matching files. Archive bytes differed. |
| [Signed synthetic batch](docs/product/evidence/a963029-site.json) | 186 events plus 186 verified replays. The independent comparison checked 109 journals and 218 lines. | One fixture, 36 payments and 36 payouts. |
| [Browser interaction](docs/product/DESIGN.md) | 13 workflows, 149 layout observations at eight widths and 83 axe checks with no reported violations. | Accessibility and usability need human review. |
| [Continuity](docs/product/verification.md) | The same cutoff survived peer interruption and restart. A separate signed upgrade, rollback and return preserved historical results. | Single host. [Four earlier paired restore drills](docs/evidence/persistent-site.md) used the prior image pair. |
| [Measured performance](docs/product/performance.md) | 144 ms warm p95 largest contentful paint, 0.052 maximum layout shift, slowest measured action p95 63.5 ms. | Local lab with a small tenant. [Historical capacity](#verified-workloads) belongs to its own builds. |

**Release status.** Source checks passed on the [review closure](docs/review-closure/RESULTS.md). Unconditional V29 acceptance and production deployment remain withheld. [Supplier findings, review and authorization](docs/RESIDUAL-WORK.md) remain open. [Prior hosted evidence](docs/evidence/owner-9535cbb.md) concerns an earlier publication.

Explore the [63-operation HTTP matrix](docs/API-COVERAGE.md), [storage outage case study](docs/RESEARCH.md#active-storage-outage) and [tenant timing experiment](docs/RESEARCH.md#prerequisite-timing).

## How it works

Java 21 and Spring Boot serve the console and API. PostgreSQL stores source evidence, worker claims, decisions, governance history and journals. Workers reconcile asynchronously. A Python reference implementation checks the financial outcome independently of the Java processor. [Security boundaries](docs/design/security-and-boundaries.md) · [Engineering decisions](docs/adr/) · [Quality scorecard](docs/QUALITY-SCORECARD.md)

**Scope** is limited to synthetic data. Authoritative posting is INR-only. [FX valuation exercises](docs/adr/0014-cross-currency-review.md) are offline. Local verification covers specific failure models. Independent security assessment, off-host recovery, hosted Enterprise approval and production operation remain unverified.

### Architecture at a glance

```mermaid
flowchart LR
    S[Synthetic sources] --> A[Spring Boot API]
    C[Operations console] --> A
    I[OIDC provider] --> C
    A --> D[(PostgreSQL)]
    D --> W[Ledger and reconciliation workers]
    W --> D
    D --> V[Independent Python verification]
    A --> M[Prometheus and Grafana]
```

See the [architecture and workflow diagrams](docs/design/enterprise-console.md) for runtime and trust boundaries. The API commits a receipt and work item together. Workers claim work and post financial effects transactionally. Reviewers approve decisions against pinned evidence. Ownership changes leave journals untouched. Corrections use separate linked entries.

For current behavior see [source contracts](docs/design/contracts.md), [operator identity](docs/design/enterprise-oidc.md), [matching](docs/design/recommendations.md), [reporting](docs/design/integrity-reporting.md) and [staging](docs/design/enterprise-staging.md). The original ReconCore proposal in ARCHITECTURE.md is historical.

## Local verification on Windows

Use PowerShell 7, Java 21, Python 3.12 or newer and Docker Compose in Fedora WSL. The [scoped financial regression](docs/EXTERNAL-REPRODUCTION.md#scoped-financial-regression) runs from a fresh archive to preserve earlier Maven reports. It checks populated migrations, competing workers, interrupted reconciliation, exact financial results and restart. For V2, use the [local checkout procedure](docs/EXTERNAL-REPRODUCTION.md#v2-local-checkout). For the earlier Edge, Node.js and dashboard verification use the [recorded commercial commands](docs/product/evidence/a963029-regression.json). The [earlier browser run](docs/EXTERNAL-REPRODUCTION.md#business-browser-and-monitoring) remains reproducible separately.

The existing full local integration entry point is `pwsh -NoProfile -File scripts/verify-local.ps1 -Distro FedoraLinux-42 -DbPort 55432 -Durability`. Use it only for a full regression in a separate checkout. A direct Maven invocation without the integration database URL can report skipped tests. Always read the counts and native exit code.

## Local Compose demo

For the new workspaces, prefer the [persistent walkthrough](docs/DEMO.md#persistent-walkthrough). The following is the older `3630245` compatibility demo.

Open [Walkthrough setup](docs/DEMO.md#walkthrough-setup) in Fedora WSL. The commands select one committed app image for migration, API and worker, start a fresh loopback project and post the three source formats. Open the printed console URL and follow [the five-minute tour](docs/DEMO.md#five-minute-walkthrough). Finish with [stop and resume](docs/DEMO.md#stop-and-resume-the-same-demo) to compare receipt IDs on the same volume.

## Enterprise operations console

The Enterprise console uses the existing API for investigations, manual allocation and release, independently approved shortfall reversals, reporting and administration. Start a disposable browser-to-PostgreSQL verification with the [console runbook](docs/design/enterprise-console.md). [Enterprise requirements](docs/ENTERPRISE_PRD.md) and [traceability](docs/ENTERPRISE-TRACEABILITY.md) show the current scope.

The demo verifies a 100,000 paise capture, a 2,000 paise fee, a 98,000 paise settlement, and a replay that returns the original receipt. See [STATUS](docs/STATUS.md) for the verified scope. The [master specification](docs/MASTER_PRD.md) governs VERITY. The historical ReconCore design remains in [docs/architecture](docs/architecture).

The [OpenAPI document](specs/openapi.json) and [event schema](specs/events.schema.json) describe the local endpoints and canonical input.

The [local monitoring verifier](docs/design/observability.md) checks the optional Prometheus and Grafana setup.

The [payout governance walkthrough](docs/design/payout-governance.md) covers rule preview, publication, historical replay and two-person review of payout cases.

The [accounting policy](docs/adr/0008-confirmed-payout-shortfall.md) explains the V11 compensating journal. The [trust-boundary diagram](docs/design/security-and-boundaries.md) shows how source identities, maker-checker roles and ledger writes relate.

V13 adds [maker-checker approval and exclusive payout movement ownership](docs/design/recommendations.md). A reviewer can approve an exact split when all scoped evidence agrees. PostgreSQL rejects competing claims, and a repeated approval returns the original result. The [technical interview guide](learning/VERITY-INTERVIEW-GUIDE.md) contains a walkthrough and 75 exercises with separate model answers.

The [release gates](docs/RELEASE-GATES.md) distinguish focused local checks from complete regression and hosted verification. Publication and hosted execution each require owner authorization.

## Verified workloads

On Enterprise revision `1d6311b`, the [100,000-payment trial](docs/RESEARCH.md#enterprise-100k-qualification--2026-12-12) verified 365,000 completed receipts, 20,000 payouts and 245,000 journals. Admission averaged 1,455.985 events/s, while durable completion averaged 228.961 events/s. The p95 time from last payout receipt to final decision was 1,285.192 seconds. This was one synthetic workload with substantial backlog. [Paced tenant experiments](docs/RESEARCH.md#paced-tenant-trials) measure how that distinction affects smaller tenants and recovery after worker loss.

The separate historical OMEGA workload used an independent software oracle at 100,000 synthetic payments across 365,000 source events, 20,000 payouts, and 245,000 journals. The later disk-backed admission and observed-state collector passed at 10,000 payments and in a separate two-tenant regression. See the [100k application benchmark](docs/evidence/2026-12-08-v17-100k.md), [collector evidence](docs/evidence/2026-12-08-bounded-collection.md), and [release manifest](docs/RELEASE-CANDIDATE.md).

The [research report](docs/RESEARCH.md) documents the backlog experiment, allocation and execution guarantees, and the limits of the measurements. [Portfolio claims](docs/CLAIMS.md) link each claim to its evidence.
