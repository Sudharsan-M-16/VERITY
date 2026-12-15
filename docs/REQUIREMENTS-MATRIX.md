# Requirements matrix

The [commercial trace](ENTERPRISE-TRACEABILITY.md#commercial-product-trace) connects the original requirements to the [frozen product matrix](product/ACCEPTANCE_MATRIX.md). Review [recorded flows by role](product/ROUTES.md) for the delivered capabilities, [verification](product/verification.md) for the exact candidate and [residual decisions](RESIDUAL-WORK.md) for open assurance. All rows below retain their original scope. The product reads use the same 63 HTTP operations. No new source format, posting currency, accounting rule or migration is introduced.

The [persistent deployment trace](ENTERPRISE-TRACEABILITY.md#persistent-deployment) adds operational evidence to the existing Enterprise requirements. It preserves the approved synthetic INR scope and the original master specification.

## Enterprise reconciliation with the original scope

The V13 table below is the original baseline. Use the [current trace](ENTERPRISE-TRACEABILITY.md#financial-review-on-fa79a57) and [open conditions](RESIDUAL-WORK.md) to interpret its remaining-work column.

| Baseline requirement | Current evidence and disposition |
|---|---|
| G1–G3, I1–I12, M1–M3 | VERIFIED_LOCALLY within synthetic INR. The [fa79a57 record](evidence/fa79a57-financial.json) covers receipt persistence, exact postings, financial rollback, cutoff consistency, ambiguous split matching and linked reversals. [Worked governance](evidence/2026-12-14-governance/) separately covers the V13 manual ownership gap, release and automatic reacquisition. A workload digest alone cannot validate those manual transitions. |
| M0, M4–M6 | VERIFIED_LOCALLY for the [named checks](RELEASE-CANDIDATE.md). Retain the six [bounded protocols](../verify/formal/README.md) and six deliberate faults at their tested revisions. Broker adoption and the optional million-payment trial remain DEFERRED_WITH_TECHNICAL_JUSTIFICATION. |
| G8 | The [worked walkthrough](DEMO.md) and [learning materials](LEARNING.md) are available. EXTERNAL_HUMAN_VALIDATION_REQUIRED for independent installation, usability and owner defence. |
| Currency extensions | OUTSIDE_AUTHORIZED_SCOPE for live non-INR accounting. The [offline FX policy](adr/0014-cross-currency-review.md) and arithmetic examples do not enable posting. |
| Security, release and hosting | V20-A passed locally on 3630245. [Vendor dependencies, hosted execution and integrated acceptance](RESIDUAL-WORK.md#program-requirements) remain open. |

## V13 baseline

Baseline is V13 `f9772f6`. IDs refer to MASTER_PRD sections and named requirements. Rows group related requirements with common evidence. Verification applies to the stated fixture scope.

| Requirement | Priority | State | Implementation, tests and evidence | Remaining work / done criterion |
| --- | --- | --- | --- | --- |
| §4, G1, M1 identity, adapters, provenance, lifecycle, amount and currency | P0 | VERIFIED | EventCodec, Receipts, simulator and hand-calculated PostgreSQL tests in the [golden matrix](evidence/golden-matrix.md) | INR-only contract. Preserve rejection of unsupported currencies. |
| §6 I1–I5, I7–I9 journal and receipt integrity | P0 | VERIFIED | V2 constraints, LedgerWorker, PostgreSQL fixtures and [core gates](evidence/core-gates.md) | Preserve atomicity, linkage, role restrictions and balanced postings. |
| §6 I6, I10–I11 and §7 exact/payment/payout/split, cutoff, ambiguity and allocation | P0–P2 | PARTIAL | Decisions, SubsetRecommendation and V13 ownership. [V12 labels](evidence/2026-12-04-v12-recommendations.md) and [V13](evidence/2026-12-04-v13-release.md) | Extend canonical independent checks to manual ownership, release and additional adversarial cases. |
| §6 I12, §7–8 case review and adjustments | P2 | VERIFIED | Payment governance, historical ownership release, populated schema V17 migration, multi-process reacquisition, and exact compensating reversal for shortfall journals. [Evidence](STATUS.md) | The approved reversal policy covers shortfall write-offs. |
| §8 M2 ingest/status, payments/payouts, cases, ledger and health | P0 | VERIFIED | Spring API controllers and PostgreSQL integration tests. [Core gates](evidence/core-gates.md) | Keep tenant guards and stable contracts. |
| §8 integrity reports, match list and reconciliation runs | P1 | VERIFIED | Historical JSON/CSV, concurrent journal snapshots, match evidence, bounded window recomputation, attempt history, administrative redrive and crash recovery. [Evidence](STATUS.md) | Cross-request snapshot tokens and larger run-scale measurements are outside this gate. |
| §6, §9 M3 worker durability, retry and redrive | P1 | VERIFIED | LedgerWorker, real process death, lost acknowledgement, redrive and database restart. [Regression](evidence/2026-12-04-release-regression.log) | Retain evidence for all recovery classes when changing transaction boundaries. |
| §9 security | P1–P2 | PARTIAL | Loopback authorization, source-bound HMAC, durable concurrent nonce rejection, rotation/revocation, restricted runtime and append-only evidence. [Signing ADR](adr/0013-signed-ingestion.md) | V21 verified online key provisioning locally. Operational advisory review remains open. |
| §10–11 G5–G6 M4 oracle, properties and research | P1–P3 | VERIFIED IN SCOPE | [100k on the application](evidence/2026-12-08-v17-100k.md), [claim trials](evidence/2026-12-08-v17-claim-control.md) and [disk-backed single- and two-tenant verification](evidence/2026-12-08-bounded-collection.md) | The current collector ran at up to 10k. Broader lifecycle research remains optional. |
| §11 scalability stretch | P2 | DEFERRED WITH JUSTIFICATION | [V17 100k preflight and scale evidence](evidence/2026-12-08-v17-100k.md) | Bound admission and observed-state collection, then preflight disk, WAL, time and memory at the larger size. |
| §12–14 M0/M5 migrations, deployment, observability and CI | P0–P2 | VERIFIED LOCALLY | Compose, populated schema migration, [separate-cluster restore](evidence/2026-12-08-off-cluster-restore.md), [Grafana patch and smoke](evidence/2026-12-08-container-advisories.md), packaged Maven review and local CI-equivalent gate. | Full operating-system package correlation, hosted execution and independent human reproduction remain pending. |
| §12 M6 formal modeling and optional broker | P3 | PARTIAL | [TLC models and mutations](../verify/formal/README.md) | AllocationRelease covers release and reacquisition. Broker deferred pending measured need. |
| §15 G8 learning, demo and portfolio | P1–P3 | PARTIAL | [Learning guide](../learning/VERITY-INTERVIEW-GUIDE.md), [demo](DEMO.md), [claims](CLAIMS.md) | Owner exercises and an external reproduction have no recorded result. |
| §4 multi-currency/FX and §17 controlled extensions | P2 | NOT IMPLEMENTED | Currency-bearing INR journals and type restrictions | Specify rounding, balancing and independent FX ground truth before enabling conversions. |

Sections 0, 1, 3, 5, 16 and 17 also govern project operation, architecture and evidence. [Release gates](RELEASE-GATES.md) track their procedural requirements. This grouped baseline is not an atomic requirement count.

## OMEGA controls exercised on disposable PostgreSQL

| Control | Test or command | Observed scope and limit |
| --- | --- | --- |
| Historical visibility | `reportKeepsItsSnapshotWhenARecordedDecisionCommitsMidRequest` | Concurrent receipt, journal and decision writes preserve the report snapshot. A new request may see commits that became visible later. |
| Scoped run recovery | `processDeathDuringScopedOutcomeLeavesRunForAnotherProcess`, packaged restart gate | Real worker interruption and database restart preserve accepted work and a single terminal outcome. |
| Retry, cancellation and redrive | `runBackoffExhaustionAndIdempotentRecoveryPreserveWindowSnapshot`, `cancellationWaitsForInFlightCompletionAndCannotOverwriteIt` | Bounded retries, stale keys, terminal races and immutable redrive provenance. |
| Case review | `independentPaymentReviewIsVersionedAndReopensOnLateEvidence` | Distinct maker and checker, stale evidence conflict, one durable verdict, old verdict retained on reopening. |
| Ownership release | `competingRecommendationApprovalsAreAtomicAndReplayAfterRestart` | Rollback on lost session, late receipt conflict, one accepted release, preserved historical claims. |
| Ownership migration and reacquisition | `migratedManualOwnershipIsReleasedAndReacquiredByIndependentWorkers`, `check_allocation_fixture.py` | Populated schema V17 upgrade, receipt serialized with release, two worker processes, exact balances and three historical ownership cutoffs. |
| Compensating reversal | `shortfallApprovalIsAtomicProtectedAndReplayable`, `check_reversal_fixture.py` | Exact linked inverse of a shortfall write-off. The original journal and cash balance remain intact. |
| Ingress security | `signedSourceIngressRejectsTamperingAndConcurrentReplayAndEnforcesRevocation` | Raw-byte authentication, source/tenant isolation, nonce race, persistent revocation and safe unsupported-currency rejection. |
| Backup and restore | `verify-postgres-restore.ps1 -OffCluster`, `ec396b7` | Separate cluster recreates roles, matches 27 table digests and serves a completed historical receipt. PITR and off-host disaster recovery remain unverified. |
| Bounded comparison | `test_disk_payment_projection`, `test_disk_workload_oracle`, `test_observation_spool`, `23766e0` | Captured missing, repeated, changed, out-of-order and cross-tenant inputs with deterministic outputs at tested workloads. |

Java cases are in [VerityPostgresIT](../src/test/java/com/verity/VerityPostgresIT.java). [Execution evidence and commands](STATUS.md).

### Enterprise local candidate 0ac8f83

[Reproduction and gate results](RELEASE-CANDIDATE.md) cover V20 reversal, V21 two-instance identity, V22 local artifact and policy checks, V27 inventory and V29 local regression. [V25 fixture limits](adr/0014-cross-currency-review.md), [V26 reverse-order results](RESEARCH.md#reverse-order-and-spill-diagnosis) and [external gates](EXTERNAL-REPRODUCTION.md#candidate-evaluation-handoff) remain separately qualified. No hosted or off-host release claim.

[Current Enterprise qualification](RESIDUAL-WORK.md) records V22-D, V25-A, V26-A and V27-A local evidence. [API coverage](API-COVERAGE.md) distinguishes declared responses from dynamic tests. The master PRD remains unchanged.

### Follow-up qualification

[Rebuild evidence](evidence/c562bde-regression.json) supplements the earlier acceptance rows for outage response, identity, route denials and financial restart. The [register](RESIDUAL-WORK.md) controls unverified contract cases and outstanding dependency assessment.
