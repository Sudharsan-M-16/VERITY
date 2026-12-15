# Operator route inventory

## Working with the commercial console

Open `/console/index.html`. Choose a workspace from the sidebar or search by workspace name. Open your account for the operator, current tenant, roles and sign-out. Navigation and filters live in the tab. Closing an inspector returns to the list. A reload starts a fresh view. The application checks permissions on every request. A financial reader here means analyst, reviewer or auditor. An administrator does not automatically have financial access.

The following traces apply to application `a963029569ceab2876c5d3e03f8fcd8d977dca9e`. Read [the journey results](evidence/a963029-browser.json) for role and viewport checks, [persistent site results](evidence/a963029-site.json) for signed fixtures and [regression](evidence/a963029-regression.json) for compatibility, governance and identity flows. [Browse the screens](DESIGN.md). API paths omit `/api/v1/`. For detailed permission rules see the [operation matrix](../API-COVERAGE.md). A permitted action still requires a current record in the appropriate state.

| ID and workspace | Access and starting evidence | Task and interpretation | Execution evidence |
|---|---|---|---|
| B1 Overview | Auditor, `reports/integrity` and `console/payouts` | Inspect the four balances, expand source definitions and daily data, change the activity window, inspect a recent settlement. Other roles see relevant tasks and, where permitted, up to five open cases. | Journey 2 and 8 |
| B2 Transactions | Financial reader, `console/payments`, `payments/{ref}`, lifecycle | Filter by reference prefix, state and decision date. From is inclusive and Before exclusive at midnight UTC. Page in either reference order or by newest decision. Inspect receipts and return to the filtered list. An auditor can follow a receipt into the ledger. | Journey 3, business-qa |
| B3 Reconciliation | Financial reader, payment and payout projections, lifecycle, recommendations and ownership | Switch between decisions, inspect the reason and open evidence. Compare pending, ambiguous and mismatched outcomes. Only the auditor sees the ownership report. In Allocations, an analyst proposes and a different reviewer approves eligible evidence or release. | Journey 4, signed governance, business-qa |
| B4 Settlements | Financial reader, `console/payouts` and `payouts/{ref}` | Compare gross, fees, refunds, chargebacks and reversals with expected, declared and observed net. Inspect split receipts. Missing evidence stays unknown. Follow the case for adjustments. | Journey 4, signed demonstration |
| B5 Investigations | Financial reader, `cases` and case detail | Focus open cases on shortfall, excess, unknown or ambiguous differences. Check version, reasons and evidence. Analyst records a note and proposes a resolution. Reviewers act on current proposals. A stale version requires a new read. | Journeys 9–11, business-qa |
| B6 Approvals | Reviewer, `console/payment-approvals` and `console/payout-approvals` | Inspect the original evidence, maker and impact. Confirm an eligible verdict. Distinguish a classification from a posted shortfall. A reversal needs its own evidence and decision. | Journey 11, business-qa, signed governance |
| B7 Ledger | Auditor, `ledger/accounts`, balances and journals | Compare normal sides, dated entries and server totals. Inspect the originating receipt, adjustment or linked reversal. No client-side repairs. | Journey 3, signed governance, invariant checks |
| B8 Reports | Auditor, `reports/integrity` and CSV | Set an explicit instant, preview, note cutoff and fingerprint, then export the same report. Editing input invalidates the preview. Compare the hash against the saved file. | Journey 5, business-qa, site mark |
| B9 Receipt audit and Operator audit | Auditor, `console/audit` and `console/operator-audit` | Follow a receipt in ascending audit order and review operator decisions or access changes newest first. For run and worker activity use Reconciliation runs or Operations. These sources have different clocks. | Journey 5, basic-qa |
| B10 Administration, Sources and Policies | Administrator, principals, signing keys, operator grants and payout policies. Auditor may read policies. | Inspect current assignments before changing a grant. Review policy previews and key state. Identity enrolment and wrapping-key custody stay with the provider and site operator. | Journey 12, staging-qa, signed site checks |
| B11 Operations and Reconciliation runs | Administrator, `console/admin/queue`, health and configured Grafana link. Analyst and auditor can also read runs. | Inspect service response and work progress. Analyst starts or cancels eligible runs. Admin recovers failed runs. Use site health and Grafana to confirm the provider, worker and monitoring. | Journey 12, site interruption and business-qa |
| B12 Help | Every signed-in role, local guidance | Follow the role-specific links, glossary and recovery instructions. Compatibility Intake is for an ingestor. Persistent synthetic intake uses the signed site command. | Journeys 1 and 5, site product-demo |

## Reading the overview

The four INR balances come from a single tenant snapshot. Effective and posting times must both be at or before its cutoff. Captured uses `SALES_REVENUE` credits, Bank cash uses the `BANK_CASH` balance after reversals, Processing fees uses `PROCESSING_FEE_EXPENSE` and Receivable uses `PROCESSOR_RECEIVABLE`. These are cumulative account balances. No posting and a posted zero are different. Receivable includes movements beyond open exceptions.

The 7, 14 or 30 day bars show gross sales credits and gross bank debits by effective UTC day at the same cutoff. The last day can be partial. Reversals are excluded. Captures and settlements can fall on different dates. Changing the window checks the snapshot fingerprint. The table supplies exact amounts.

The ring counts latest payout decisions at the cutoff. Matched and pending have their own segments. All other recorded outcomes count as exceptions, including discrepant evidence that a human has since resolved. The match share rounds down to tenths of a percent so a remaining exception can never round up to 100%. For example, 28 of 39 displays as 71.7%. A resolved case does not rewrite the matching result. The separate recent list shows five live decisions and can advance beyond that cutoff. Refresh a live list after changes. It uses a cursor and does not freeze history across clicks.

## Original route inventory and observed gaps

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
