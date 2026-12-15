# VERITY | Financial integrity and reconciliation

Follow a synthetic payment from a merchant order to its processor capture, bank settlement and double-entry journal. VERITY records disagreements, shows the evidence behind each decision and separates the person proposing a correction from the reviewer authorizing it.

[Five-minute demo](docs/DEMO.md) · [Run the console](docs/design/enterprise-console.md) · [API](specs/openapi.json) · [Release evidence](docs/RELEASE-CANDIDATE.md) · [Reproduce the experiments](docs/RESEARCH.md)

## Persistent local deployment

Use the [operator guide](docs/PERSISTENT-DEPLOYMENT.md) to install a named Windows and Fedora WSL site, open the console and Grafana, and stop or resume it. It runs two APIs, a worker, production-mode Keycloak and two separate PostgreSQL clusters. The site retains synthetic financial data, identities and monitoring history on the same host. A checkout contains neither private site material nor production trust.

The [persistent-site verification](docs/evidence/persistent-site.md) covers the signed application, real Firefox sessions, service recreation, paired recovery, credential rotation and compatible rollback. The [owner's earlier hosted run](docs/evidence/owner-9535cbb.md) covers the published checkpoint only. The persistent deployment is local. [Release approval and supplier evidence](docs/RESIDUAL-WORK.md) remain open.

## Local Enterprise qualification

From the repository root run `python -m verify.financial_reproduction` with Python 3.12 or newer. This [offline check](docs/EXTERNAL-REPRODUCTION.md#offline-financial-check) explains a ₹1.50 open receivable by reproducing 49 journal entries and comparing all 20 payment projections with a recorded PostgreSQL run.

**The [application](docs/RELEASE-CANDIDATE.md) passed 158 tests in its original qualification. The expanded local suite passed 177, including the deployment checks. Full V29 acceptance remains open.** Try the [14-event walkthrough](docs/DEMO.md#walkthrough-setup) to see a matched payment, a split settlement, an ambiguous recommendation and a shortfall. The example uses synthetic INR on one host.

| Question | Evidence |
|---|---|
| Can an operator trust the amount and export on screen? | [Edge and PostgreSQL](docs/evidence/fa79a57-financial.json) showed a one-paise difference beyond JavaScript's safe integer range, took both review queues from 26 to 25, and withheld a CSV whose totals differed from the preview. |
| Does committed work survive interruption? | [Financial fixtures](docs/EXTERNAL-REPRODUCTION.md#scoped-financial-regression) covered 7 unit and 24 integration tests on fa79a57. The full candidate run passed 12 unit and 45 integration tests. The independent oracle matched 49 journals for 73 receipts, 20 payments and four payouts. |
| Can we roll back a populated application? | [Restore exercise](docs/EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough) compared 44 tables, then posted through both application versions without changing earlier journals. |
| Where are the limits? | [Open assessments](docs/RESIDUAL-WORK.md) include vendor dependency updates, independent reproduction and off-host recovery. [Historical capacity](#verified-workloads) belongs to its own builds. |

Explore the [63-operation HTTP matrix](docs/API-COVERAGE.md), [storage outage case study](docs/RESEARCH.md#active-storage-outage) and [tenant timing experiment](docs/RESEARCH.md#prerequisite-timing).

## What to try

| Workflow | What to check |
|---|---|
| [Investigate a discrepancy](docs/design/enterprise-console.md) | Trace receipts, compare source and recorded times, add evidence and request independent review. |
| [Allocate a split payout](docs/DEMO.md#allocate-a-split-payment-and-release-ownership) | Match 40 + 60 against 100, inspect ambiguity, approve a unique allocation and release it without moving money. |
| [Correct a shortfall](docs/DEMO.md#reverse-a-synthetic-shortfall) | Compare ledger exports before and after a linked compensating journal. |
| [Recover from a failure](docs/OPERATIONS-RUNBOOK.md) | Check accepted receipts and postings after worker loss, database restart or same-host recovery. |

## How it works

Java 21 and Spring Boot serve the console and API. PostgreSQL stores source evidence, worker claims, decisions, governance history and journals. Workers reconcile asynchronously. A Python reference implementation checks the financial outcome independently of the Java processor. [Security boundaries](docs/design/security-and-boundaries.md) · [Engineering decisions](docs/adr/) · [Quality scorecard](docs/QUALITY-SCORECARD.md)

**Scope** - Synthetic data only. Authoritative posting is INR-only. [FX valuation exercises](docs/adr/0014-cross-currency-review.md) are offline. Local verification covers specific failure models. Independent security assessment, off-host recovery, hosted Enterprise approval and production operation remain unverified.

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

The API commits a receipt and work item together. Workers claim work and post financial effects transactionally. Reviewers approve decisions against pinned evidence. Ownership changes leave journals untouched. Corrections use separate linked entries.

For current behavior see [source contracts](docs/design/contracts.md), [operator identity](docs/design/enterprise-oidc.md), [matching](docs/design/recommendations.md), [reporting](docs/design/integrity-reporting.md) and [staging](docs/design/enterprise-staging.md). The original ReconCore proposal in ARCHITECTURE.md is historical.

## Local verification on Windows

Use PowerShell 7, Java 21, Python 3.12 or newer and Docker Compose in Fedora WSL. The [scoped financial regression](docs/EXTERNAL-REPRODUCTION.md#scoped-financial-regression) runs from a fresh archive to preserve earlier Maven reports. It checks populated migrations, competing workers, interrupted reconciliation, exact financial results and restart. The [business browser run](docs/EXTERNAL-REPRODUCTION.md#business-browser-and-monitoring) adds Edge, Node.js and the provisioned dashboard.

The existing full local integration entry point is `pwsh -NoProfile -File scripts/verify-local.ps1 -Distro FedoraLinux-42 -DbPort 55432 -Durability`. Use it only for a full regression in a separate checkout. A direct Maven invocation without the integration database URL can report skipped tests. Always read the counts and native exit code.

## Local Compose demo

Open [Walkthrough setup](docs/DEMO.md#walkthrough-setup) in Fedora WSL. The commands select one committed app image for migration, API and worker, start a fresh loopback project and post the three source formats. Open the printed console URL and follow [the five-minute tour](docs/DEMO.md#five-minute-walkthrough). Finish with [stop and resume](docs/DEMO.md#stop-and-resume-the-same-demo) to compare receipt IDs on the same volume.

## Enterprise operations console

The opt-in Enterprise console uses the existing API for investigations, manual allocation and release, independently approved shortfall reversals, reporting and administration. Start a disposable browser-to-PostgreSQL verification with the [console runbook](docs/design/enterprise-console.md). [Enterprise requirements](docs/ENTERPRISE_PRD.md) and [traceability](docs/ENTERPRISE-TRACEABILITY.md) show the current scope.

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
