# VERITY Enterprise milestone traceability

OMEGA public baseline `3d6fe5f`. The original product specification stays byte-identical. This matrix covers the enterprise delta. [Enterprise requirements](ENTERPRISE_PRD.md)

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
| V23 availability | Synchronous standby, manual fence, interrupted worker, two replacement workers | [Same-host promotion and rebuild](evidence/2026-12-12-recovery-drill.md) passed. Stale-node controls and wider failure matrix remain open. |
| V24 recovery | Physical backup, continuous WAL archive, named restore point and corrupt-copy check | [Local PITR](evidence/2026-12-12-recovery-drill.md) passed. Retention enforcement and off-host recovery remain open. |
| V25–V29 | Enterprise gates specified | Pending prerequisite verification. |

V20 passed under the owner-approved scope on December 10, 2026. [Closure evidence](evidence/2026-12-10-enterprise-v20-closure.md) · [Expanded workflow evidence](evidence/2026-12-10-enterprise-v20-expanded.md)
