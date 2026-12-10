# VERITY Enterprise milestone traceability

OMEGA public baseline `3d6fe5f`. The original product specification stays byte-identical. This matrix covers the enterprise delta. [Enterprise requirements](ENTERPRISE_PRD.md)

| Requirement | Implementation | Evidence or gap |
| --- | --- | --- |
| V20 Browser sign-in, current identity, scope | Opt-in same-origin console and server-derived demo identity | Playwright gate covers sign-in, rejected credentials, maker authorization and foreign-tenant denial. OIDC is V21. |
| V20 Intake and reconciliation | Synthetic JSON intake and receipt lookup through OMEGA APIs | Browser gate posts merchant intent and processor capture for the worked INR discrepancy. |
| V20 Overview, payments and payouts | Live health and auditor report totals, filtered and paginated reference collections | Payment filtering and exact lookup passed in Edge. Payout UI coverage and a dedicated lifecycle view remain open. |
| V20 Ledger | Accounts, balances, paginated journals with source references | Browser gate checks the single expected journal and the exact receivable. |
| V20 Investigations, approval and audit | Filtered cases, chronological evidence, notes and proposals, payment approval inbox, tenant-scoped receipt audit | Browser verified separate actors, inbox transition, decision history and received-event lookup. Payout review inbox and wider operator audit are open. |
| V20 Integrity reporting | Cutoff report, queue counts, pinned CSV export | Browser gate checks the CSV against hand-calculated fixture totals. |
| V20 Runs, rules and system operations | Console supports reference-scoped historical review, lookup, cancellation and recovery controls, policy inspection and preview/publish controls | Browser verified historical execution and policy inspection. Window/recomputation UI, cancellation/recovery and publish browser paths, plus a dedicated worker operations page remain open. |
| V20 Sources and administration | Existing environment-provisioned demo principals and HMAC source settings | Secure provisioning and operator administration depend on V21. Full V20 acceptance remains open. |
| V21–V29 | Enterprise gates specified | Pending V20 release gate. |

[Browser and regression evidence](evidence/2026-12-10-enterprise-v20.md)
