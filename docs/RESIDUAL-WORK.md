# Enterprise qualification register

Application 5debe80. Infrastructure through ba84ba7. This register groups work by acceptance test. Each row has one disposition. Advisory IDs are child findings of the listed review, counted once at workstream level. VERIFIED_COMPLETE applies only to the named scope. Earlier status entries, including the original V13 matrix and superseded V20 UI gaps, are historical.

Use the [original scope](MASTER_PRD.md), [baseline controls](REQUIREMENTS-MATRIX.md), [Enterprise delta](ENTERPRISE_PRD.md), [traceability](ENTERPRISE-TRACEABILITY.md), [decision records](adr/), [scorecard](QUALITY-SCORECARD.md) and [candidate manifest](RELEASE-CANDIDATE.md) together. The review inventoried 46 Java application files, 23 migrations, six test source files, 14 ADRs and 12 design documents. A case-insensitive scan of tracked files outside historical evidence found no TODO or FIXME markers at ba84ba7. Related terms including pending, partial and deferred occurred in 79 files, including runtime statuses and old reports. This inventory is not an exhaustive semantic review of every line.

| ID | Disposition | Requirement and evidence or condition for closure |
|---|---|---|
| CORE | VERIFIED_COMPLETE | Supported synthetic INR posting, input provenance, idempotency, competing decisions, journal balancing and tenant isolation within the [fixture matrix](evidence/golden-matrix.md) and [current regression](evidence/5debe80-local.json). |
| V20 | VERIFIED_COMPLETE | [Console](design/enterprise-console.md) governance, recommendation, release, reversal, long investigation histories, keyboard path and CSV. The 25-row defect is corrected. |
| V20-A | AI_EXECUTABLE | Complete the route-by-route API and keyboard accessibility matrix. Include narrow-screen, cancellation, expired session and error recovery cases outside the current scripted journeys. |
| V21 | VERIFIED_COMPLETE | [Staging](evidence/5debe80-local.json) covers two local APIs, PKCE, MFA, TLS, shared session, logout, grant changes and producer key handling. Supersedes the old online provisioning gap. |
| V22 | VERIFIED_COMPLETE | [Local build, signature and rollback](RELEASE-CANDIDATE.md). The ephemeral signer only demonstrates mechanics. |
| V22-A | AI_EXECUTABLE | [Debian](evidence/debian-advisory-disposition.json) has 133 residual matches. Map each source to shipped functionality and reachable configuration, cover PGDG separately and verify removal or fixed builds where available. |
| V22-B | AI_EXECUTABLE | [Monitoring](evidence/monitoring-advisory-disposition.json) has one uncertain Grafana range and six Go matches. Check exact linked symbols and installed plugin configuration. Test remediation against the monitoring fixture. |
| V22-C | AI_EXECUTABLE | Complete advisory and license attribution for identity, build, browser, Python, Actions and omitted OS components. Reconcile [inventory](evidence/5debe80-bom.json) with runtime artifacts. |
| V22-D | AI_EXECUTABLE | Verify a portable, digest-checked local installation path using both patched derivatives. Stock Compose still selects upstream images. Verify clean installation and rollback without retained local caches. |
| V22-H | AUTHORIZATION_REQUIRED | Hosted controls, branch and environment protection, deployment approval, trusted key provisioning and CI dispatch require [owner actions](EXTERNAL-REPRODUCTION.md#owner-actions-before-any-public-update). |
| V23 | VERIFIED_COMPLETE | [Same-host drill](evidence/5debe80-recovery.log) covers fencing, controller death, promotion, blocked sync commit, standby rebuild and financial posting. |
| V24 | VERIFIED_COMPLETE | Physical backup validation, WAL, PITR, corruption and cross-timeline cases in the same drill. Logical restore and index comparison in [database compatibility](evidence/2026-12-13-postgres-candidate.json). |
| V24-A | VERIFIED_COMPLETE | [Read-only rotation](OPERATIONS-RUNBOOK.md#read-only-rotation-review) retains two distinct manifests and all WAL. Synthetic checks block holds, missing dependencies and degraded redundancy. Requires accurate operator attestations. |
| V24-H | RESOURCE_BLOCKED | A physically independent host and secured backup custody are unavailable. Execute the [transfer worksheet](EXTERNAL-REPRODUCTION.md) and measure lost acknowledgments, RPO and RTO with a second machine. |
| V25 | VERIFIED_COMPLETE | [Signed bank contract](design/contracts.md) and [offline currency arithmetic](adr/0014-cross-currency-review.md) are bounded to their stated fixtures. |
| V25-A | AI_EXECUTABLE | Extend independent scenario assertions for historical governance transitions beyond the existing hand calculations, browser and SQL checks. Mutate reversal linkage and cutoff visibility. |
| V25-X | OUTSIDE_AUTHORIZED_SCOPE | Live non-INR, real customer funds, banking credentials and expanded FX posting require a new approved policy and review. |
| V26 | VERIFIED_COMPLETE | [Matched lower pace](RESEARCH.md#matched-lower-pace), replay, worker loss and storage outage. The 100k historical measurement belongs to 1d6311b. No starvation or production capacity claim. |
| V26-A | AI_EXECUTABLE | Exercise bounded pool saturation, explicit retry signals and queue growth. Check exact identities and complete oracle agreement after recovery. Establish policy before changing the scheduler or acceptance transaction. |
| V26-X | DEFERRED_WITH_TECHNICAL_JUSTIFICATION | Million-payment stretch lacks verified memory, WAL, temp-file and duration headroom. Optional broker lacks a demonstrated need. |
| V27 | VERIFIED_COMPLETE | [Operational signals](OPERATIONS-RUNBOOK.md#recovery-health-and-retention), alert fixtures and [dashboard provisioning](evidence/2026-12-13-monitoring-images.json) verified locally. |
| V27-A | AI_EXECUTABLE | Complete bounded operational telemetry and local alert evaluation for admission failures, quarantine, backup age, replication, storage and financial discrepancies. The recovery probes currently run during drills. |
| V27-H | AUTHORIZATION_REQUIRED | Real incident delivery, credentials, on-call ownership and production observation windows need an operator-controlled deployment. |
| V28 | EXTERNAL_HUMAN_VALIDATION_REQUIRED | Independent installation, engineering, security, accounting, accessibility and usability review require named people and actual worksheets. [Reviewer materials](EXTERNAL-REPRODUCTION.md). |
| V29-M | VERIFIED_COMPLETE | [Six bounded models](../verify/formal/README.md) and six named counterexamples cover the modeled protocols including release and reacquisition. |
| V29-O | EXTERNAL_HUMAN_VALIDATION_REQUIRED | Owner explains and diagnoses a failure, traces a journal, interprets the two rates and defends the design. [Exercises](LEARNING.md) and [interview guide](../learning/VERITY-INTERVIEW-GUIDE.md). |
| V29-A | AI_EXECUTABLE | Finish cross-module semantic review, reconcile outstanding work and freeze only after applicable local gates pass. Rebuild changed artifacts and rerun affected checks. Publication of a checkpoint does not confer acceptance. |

Use the acceptance conditions above to update a row only when its evidence changes. Hosted validation, independent attestation and production use are separate from local execution.
