# VERITY | Financial integrity and reconciliation

Follow a synthetic payment from a merchant order to its processor capture, bank settlement and double-entry journal. VERITY records disagreements, shows the evidence behind each decision and separates the person proposing a correction from the reviewer authorizing it.

[Five-minute demo](docs/DEMO.md) · [Run the console](docs/design/enterprise-console.md) · [API](specs/openapi.json) · [Release evidence](docs/RELEASE-CANDIDATE.md) · [Reproduce the experiments](docs/RESEARCH.md)

## Local Enterprise qualification

The [connection-pressure trial](docs/RESEARCH.md#bounded-connection-pressure-at-d6a88b6) verified 3,650 events and 2,450 journals after ten temporary admission failures. Explore the [HTTP matrix](docs/API-COVERAGE.md) or [rebuild the patched database and Grafana images](docs/EXTERNAL-REPRODUCTION.md#rebuild-the-patched-service-pair).

[Candidate 5debe80](docs/RELEASE-CANDIDATE.md) passed real PostgreSQL, browser, identity and same-host recovery tests. [Open qualifications](docs/RESIDUAL-WORK.md) include dependency review, independent reproduction and hosted controls. In [two matched 10,000-payment trials](docs/RESEARCH.md#matched-lower-pace), the lower offered rate finished sooner. The comparison shows how admission pressure affected queue age and tail latency.

The [release manifest](docs/RELEASE-CANDIDATE.md) identifies the image used for browser and identity tests. Read the [storage outage case study](docs/RESEARCH.md#active-storage-outage) to see how a failed JDBC rollback surfaced as a permission error. The [tenant timing experiment](docs/RESEARCH.md#prerequisite-timing) separates time waiting for financial evidence from work after it arrives. The historical 100,000-payment result belongs to `1d6311b`.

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

Use Java 21, Fedora WSL with Docker Compose, and Python 3.12 or newer. This starts a uniquely named PostgreSQL project on Windows loopback, generates credentials, runs the Maven tests, exercises database restart, and stops the disposable database. The test volume and logs are retained.

```powershell
.\scripts\verify-local.ps1 -Distro FedoraLinux-42 -DbPort 55432 -Durability
```

If a separate disposable PostgreSQL project is already running, set `VERITY_IT_ADMIN_JDBC_URL` to its `postgres` database. Supply `VERITY_BOOTSTRAP_PASSWORD`, `VERITY_MIGRATION_PASSWORD`, and `VERITY_DB_PASSWORD` and run `sh mvnw -B -ntp verify` on Linux or `mvnw.cmd -B -ntp verify` on Windows. The integration suite reports skips when the admin URL is absent. With the URL set, the suite creates a fresh test database.

## Local Compose demo

Create a local `.env` from `.env.example` with distinct nonempty passwords for the required roles, then export the ingestion and audit passwords to the shell executing the Python demo. Compose keeps PostgreSQL on its internal network and publishes the API on host loopback. Use a fresh project for the worked example.

```sh
docker compose -p verity-demo up -d --build
python3 simulator/golden.py .local/golden
python3 scripts/demo.py .local/golden
docker compose -p verity-demo stop
```

## Enterprise operations console

The opt-in Enterprise console uses the existing API for investigations, manual allocation and release, independently approved shortfall reversals, reporting and administration. Start a disposable browser-to-PostgreSQL verification with the [console runbook](docs/design/enterprise-console.md). [Enterprise requirements](docs/ENTERPRISE_PRD.md) and [traceability](docs/ENTERPRISE-TRACEABILITY.md) show the current scope.

The demo verifies a 100,000 paise capture, a 2,000 paise fee, a 98,000 paise settlement, and a replay that returns the original receipt. See [STATUS](docs/STATUS.md) for the verified scope. The [master specification](docs/MASTER_PRD.md) governs VERITY. The historical ReconCore design remains in [docs/architecture](docs/architecture).

The [OpenAPI document](specs/openapi.json) and [event schema](specs/events.schema.json) describe the local endpoints and canonical input.

The [local monitoring verifier](docs/design/observability.md) checks the optional Prometheus and Grafana setup.

The [payout governance walkthrough](docs/design/payout-governance.md) covers rule preview, publication, historical replay and two-person review of payout cases.

The [accounting policy](docs/adr/0008-confirmed-payout-shortfall.md) explains the V11 compensating journal. The [trust-boundary diagram](docs/design/security-and-boundaries.md) shows how source identities, maker-checker roles and ledger writes relate.

V13 adds [maker-checker approval and exclusive payout movement ownership](docs/design/recommendations.md). A reviewer can approve an exact split when all scoped evidence agrees. PostgreSQL rejects competing claims, and a repeated approval returns the original result. The [technical interview guide](learning/VERITY-INTERVIEW-GUIDE.md) contains a walkthrough and 75 exercises with separate model answers.

For a short walkthrough, follow the [technical demo](docs/DEMO.md). GitHub verification uses manual dispatch. Run the local command above for CI-equivalent checks without dispatching a hosted run.

## Verified workloads

On Enterprise revision `1d6311b`, the [100,000-payment trial](docs/RESEARCH.md#enterprise-100k-qualification--2026-12-12) verified 365,000 completed receipts, 20,000 payouts and 245,000 journals. Admission averaged 1,455.985 events/s, while durable completion averaged 228.961 events/s. The p95 time from last payout receipt to final decision was 1,285.192 seconds. This was one synthetic workload with substantial backlog. [Paced tenant experiments](docs/RESEARCH.md#paced-tenant-trials) measure how that distinction affects smaller tenants and recovery after worker loss.

OMEGA independently verified the application at 100,000 synthetic payments across 365,000 source events, 20,000 payouts, and 245,000 journals. The later disk-backed admission and observed-state collector passed at 10,000 payments and in a separate two-tenant regression. See the [100k application benchmark](docs/evidence/2026-12-08-v17-100k.md), [collector evidence](docs/evidence/2026-12-08-bounded-collection.md), and [release manifest](docs/RELEASE-CANDIDATE.md).

The [research report](docs/RESEARCH.md) documents the backlog experiment, allocation and execution guarantees, and the limits of the measurements. [Portfolio claims](docs/CLAIMS.md) link each claim to its evidence.
