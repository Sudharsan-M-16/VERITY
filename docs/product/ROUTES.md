# Operator route inventory

Baseline `eb001ec7a5958740f5b260e0be0432352d35ad1c` serves the [console](../../src/main/resources/static/console/index.html) at /console/index.html. Its views use memory, not URL parameters. [All HTTP operations and literal access rules](../API-COVERAGE.md) include non-UI producer, monitoring and administrative endpoints. Routes below omit /api/v1/. A financial reader means analyst, reviewer or auditor. No role implies another. All use the authenticated tenant.

| Surface | Role | Records and API | User action, existing limits and change needed |
|---|---|---|---|
| Session | All configured | console/login-mode, identity, logout and provider | Sign in and out. Basic prompt interferes with OIDC in Chromium. Show role and tenant, protect stale sessions. |
| Overview | All, report only for auditor | /actuator/health, reports/integrity | Read service and cutoff. Raw tables obscure totals. Separate ledger balances from decision exposure. |
| Payments | Financial reader | console/payments, payments/{ref}, console/payments/{ref}/lifecycle | Find reference, filter and review merchant and capture evidence. Missing list dates, amounts, ordering and contextual return. |
| Payouts | Financial reader | console/payouts, payouts/{ref}, lifecycle | Compare declared and observed settlements and reasons. Missing breakdown and decision links. |
| Allocations | Financial reader, writes by analyst and reviewer | payouts/{ref}/recommendations, approval, replay and allocation-releases | Inspect and propose, approve, release. Historical approval alone does not establish current ownership. Surface evidence and impact. |
| Investigations | Financial reader | cases, cases/{ref}, payment investigation notes and proposals, payout resolutions and shortfall-reversals | Read decision versions. Analyst proposes, reviewer records independent verdict. Explain stale, resolved and missing evidence. |
| Approvals | Reviewer | console/payment-approvals and payout-approvals, then case detail | Inspect both queues. Show the original evidence and accounting effect before recording review. |
| Reconciliation runs | Analyst, auditor, admin | reconciliation/runs and run lookup, cancel, redrive | Analyst starts or cancels. Admin recovers failed work. Distinguish historical review and recomputation. |
| Policies | Auditor and admin | reconciliation/payout-policies, preview and version | Inspect policy. Only admin publishes a reviewed draft. Show the preview clearly. |
| Ledger | Auditor | ledger/accounts, balance and journals | Inspect normal side, entries and receipt or correction links. Add verifiable server totals. |
| Reports | Auditor | reports/integrity, reports/integrity.csv, matches | Inspect fixed cutoff and export verified CSV. Distinguish effective-only account lookup, report cutoff and ownership. |
| Receipt audit, operator audit | Auditor | console/audit, console/operator-audit, events/{id} | Filter event lifecycle and decisions. Link related records and clarify direction of each timeline. |
| Sources, administration | Admin | console/admin/principals and signing-keys, admin/operators, signing-keys and source-keys | Inspect scoped grants, provision, rotate and revoke where supported. Provider credentials and wrapping key custody stay external. |
| Operations | Admin | console/admin/queue and /actuator/health | Read tenant progress. Distinguish observed API state from out-of-band worker, identity and monitoring readiness. |
| Intake | Compatibility ingestor | events and events/{id} | Submit a synthetic receipt only when permitted. The persistent deployment uses signed admission outside this page. |
| Help | All | No financial endpoint | Missing in baseline. Add role-specific instructions and terminology. |

The two baseline [desktop](before/overview-1440.png) and [mobile](before/payouts-390.png) captures show raw minor units, an opaque synthetic operator identifier and mobile forms consuming the first viewport. The archived PNGs are untouched browser captures. The other ten baseline images stay in the local run directory.
