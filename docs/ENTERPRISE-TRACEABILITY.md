# VERITY Enterprise milestone traceability

OMEGA public baseline `3d6fe5f`. The original product specification stays byte-identical. This matrix covers the enterprise delta. [Enterprise requirements](ENTERPRISE_PRD.md)

| Requirement | Implementation | Evidence or gap |
| --- | --- | --- |
| V20 Browser sign-in, current identity, scope | Opt-in same-origin console and server-derived demo identity | Playwright gate covers sign-in, rejected credentials, maker authorization and foreign-tenant denial. OIDC is V21. |
| V20 Intake and reconciliation | Synthetic JSON intake and receipt lookup through OMEGA APIs | Browser gate posts merchant intent and processor capture for the worked INR discrepancy. |
| V20 Overview, payments and payouts | Live health and auditor report totals, filtered and paginated reference collections | Edge verified payment filtering, payout amounts, and the distinction between linked evidence and allocated movements. A standalone lifecycle timeline is still open. |
| V20 Ledger | Accounts, balances, paginated journals with source references | Browser gate checks the single expected journal and the exact receivable. |
| V20 Investigations, approval and audit | Filtered cases, chronological evidence, notes and proposals, payment and payout approval inboxes, receipt and operator audit | Edge verified payment classification, independent payout write-off approval, evidence, and operator trail. |
| V20 Integrity reporting | Cutoff report, queue counts, pinned CSV export | Browser gate checks the CSV against hand-calculated fixture totals. |
| V20 Runs, rules and system operations | Recorded review, raw-evidence window recomputation, cancellation, recovery, policy preview/publication, live tenant queue | Edge and PostgreSQL verified the workflow and the pinned replacement scope. Worker liveness and replica status are outside the queue view. |
| V20 Sources and administration | Tenant-filtered local principal list, signing key metadata, persistent signing-key revocation | Edge and PostgreSQL verified metadata isolation and revocation. Secure provisioning and live operator administration depend on V21. Full V20 acceptance remains open. |
| V21–V29 | Enterprise gates specified | Pending V20 release gate. |

[Initial browser and regression evidence](evidence/2026-12-10-enterprise-v20.md) · [Expanded workflow and regressions](evidence/2026-12-10-enterprise-v20-expanded.md)
