# Verity console design and interaction evidence

An operator should be able to trace a discrepancy from an amount to a decision, then to the receipt and journal that explain it. The [workspace guide](ROUTES.md) describes access and accounting scope. The [before state](before/overview-1440.png) shows why the summary, comparison and case history are separate.

## Presentation contract

| Concern | Implementation and review rule |
|---|---|
| Hierarchy | [Console CSS](../../src/main/resources/static/console/console.css) defines Inter with a system fallback, 26–34 px page titles, 17 px sections, 14 px text and tabular figures. The main gap is 20 px. A hairline and small shadow distinguish a panel. A stronger shadow marks a floating surface. |
| Meaning | Dark navy navigation, teal selection, indigo comparisons, amber uncertainty and red errors pair with text and shape. Distinguish a successful API response from a matching outcome. Matched bank evidence and resolved operator review answer different questions. |
| Context | [Shell](../../src/main/resources/static/console/shell.js) shows the active page, parent group, role and tenant. On compact screens scroll the section strip or use workspace search. Filter panels disclose secondary fields. Tables have a label, column headings and their own focusable scroll region. |
| Values | [Display helpers](../../src/main/resources/static/console/ui.js) preserve integer JSON source digits, use BigInt for paise, group rupees with Indian separators and keep exactly two decimal places. Unknown, no postings and zero have distinct states. Only INR is supported. UTC times retain machine-readable instants. |
| Charts | [Overview](../../src/main/resources/static/console/insights.js) has a daily table and navigation by date. The ring shows decision counts. The displayed match percentage rounds down to a tenth. For example, 28 of 39 displays 71.7%. A zero denominator displays no decisions. Plot coordinates never drive a financial or review action. |
| Actions | Native forms, dialogs, headings, links and buttons support keyboard access. Buttons have text or an accessible name. Focus returns to the invoking row after closing detail. Escape dismisses a dialog. The active request reports progress. Disabled controls and server conflicts prevent misleading duplicate success. |
| Recovery | [Workspace orchestration](../../src/main/resources/static/console/console.js) guards against late responses. Read failures leave a retry path. Reopen evidence after a conflict. Session loss clears the working view and requires sign-in. A second role must still decide any proposal. |

## Genuine views

Captured from the signed Larch site in Chromium 148 with application `a963029569ceab2876c5d3e03f8fcd8d977dca9e`. [Capture manifest](evidence/a963029-browser.json) at `252e9f4b525129daa13114ffc1dbc94a3df9c3be` contains 143 image hashes. 56 unedited PNGs are indexed below. Remaining images, including views with synthetic operator identifiers, stay in the private run folder. The layout count includes observations without a screenshot. A transient state shows what an operator sees during the indicated condition.

[320](screens/overview-320.png) · [360](screens/overview-360.png) · [390](screens/overview-390.png) · [768](screens/overview-768.png) · [1024](screens/overview-1024.png) · [1280](screens/overview-1280.png) · [1440](screens/overview-1440.png) · [1920](screens/overview-1920.png) CSS px. Also see the [expanded mobile filters](screens/expanded-filters-360.png) and [maker's proposed resolution](screens/maker-1440.png).

| Task | Desktop | Phone | What to check |
|---|---|---|---|
| Auditor overview | [1440](screens/overview-1440.png) | [360](screens/overview-360.png) | Balances, effective-date activity and latest payout decisions |
| Start a session | [1440](screens/sign-in-1440.png) | [360](screens/sign-in-360.png) | Provider sign-in, synthetic scope and privacy boundary |
| Transactions | [1440](screens/transactions-1440.png) | [360](screens/transactions-360.png) | Search, compare decisions and open one record |
| Payment evidence | [1440](screens/payment-evidence-1440.png) | [360](screens/payment-evidence-360.png) | Capture mismatch and related investigation |
| Reconciliation | [1440](screens/reconciliation-1440.png) | [360](screens/reconciliation-360.png) | Two ambiguous payouts with unknown observed net |
| Settlements | [1440](screens/settlements-1440.png) | [360](screens/settlements-360.png) | Compare expected and observed processor payouts |
| Split bank movement | [1440](screens/split-settlement-1440.png) | [360](screens/split-settlement-360.png) | Net components and evidence for STL-7407 |
| Investigations | [1440](screens/investigations-1440.png) | [360](screens/investigations-360.png) | Open payout shortfalls, filtered by reference |
| Case evidence | [1440](screens/investigation-detail-1440.png) | [360](screens/investigation-detail-360.png) | Expected, observed, variance and versioned history |
| Approvals | [1440](screens/reviewed-1440.png) | [360](screens/reviewed-360.png) | A recorded independent classification leaves the original evidence intact |
| Ledger | [1440](screens/ledger-1440.png) | [360](screens/ledger-360.png) | Debit and credit accounts with exact minor-unit records |
| Journal details | [1440](screens/journal-evidence-1440.png) | [360](screens/journal-evidence-360.png) | Find a balanced journal by receipt |
| Reports | [1440](screens/reports-1440.png) | [360](screens/reports-360.png) | Cumulative snapshot, fixed instant, CSV fingerprint and queue counts |
| Receipt audit | [1440](screens/receipt-audit-1440.png) | [360](screens/receipt-audit-360.png) | Processing records with links to receipt evidence |
| Operations | [1440](screens/operations-1440.png) | [360](screens/operations-360.png) | Administrator view with tenant queue and separate monitoring guidance |
| Help | [1440](screens/help-1440.png) | [360](screens/help-360.png) | Role-specific starting points |
| Empty ledger | [1440](screens/empty-overview-1440.png) | [360](screens/empty-overview-360.png) | The other tenant has no postings |
| No matching records | [1440](screens/filtered-empty-1440.png) | [360](screens/filtered-empty-360.png) | Retained filters and an explicit path to clear them |
| Invalid dates | [1440](screens/invalid-range-1440.png) | [360](screens/invalid-range-360.png) | Correct the exclusive end date |
| Delayed response | [1440](screens/pending-1440.png) | [360](screens/pending-360.png) | Visible wait while the driver holds one response |
| Disconnected | [1440](screens/offline-1440.png) | [360](screens/offline-360.png) | Navigation remains available after a simulated connection failure |
| Service failure | [1440](screens/unavailable-1440.png) | [360](screens/unavailable-360.png) | Controlled HTTP 503 without backend details |
| Expired access | [1440](screens/access-401-1440.png) | [360](screens/access-401-360.png) | Simulated HTTP 401 clears the workspace |
| Denied access | [1440](screens/access-403-1440.png) | [360](screens/access-403-360.png) | Simulated HTTP 403 clears the workspace |

## What the accessibility checks establish

- [Geometry and axe](../../verify/product/layout.cjs) observed 149 states at eight widths, including 320 CSS px. The 4,429 controls are repeated observations. There was no page overflow, uncontained cell spill, missing table heading, unnamed target or sub-24 px target under the driver's visibility rules. A hidden skip link is excluded from the size probe. Scroll within a table or compact rail is intentional.
- [Keyboard steps and positions](evidence/a963029-keyboard.json) record an agent driving Chromium through the keyboard after a genuine sign-in. At 320 × 256, open the workspace picker, cycle both ways, filter to TXN-80405, open and leave the detail, then visit Reports and Ledger using the picker. Tab into the account table and open Bank cash. Widen to 1280 × 720 and sign out. All 61 sampled positions had visible outlines and a hit on the focused node or descendant. The 320 px width exercises reflow corresponding to a 1280 px viewport at 400% zoom. It does not reproduce every OS scaling or screen reader combination.
- A prior native dialog allowed keyboard focus to leave the application at the tab boundary. [Focus regression](../../verify/product/focus.cjs) covers wrapping at both ends including hidden controls. The signed site [journey](../../verify/product/journey.cjs) also exercises filtering, Escape, pending work, focus restoration, denial and stale review.
- Across 83 axe-core 4.11.0 scans, there were zero reported violations. Forty-four scans had incomplete contrast checks with 289 node observations. The driver classified 257 as obscured, 21 as graphics and 11 as other. Recomputing relative luminance from each recorded opaque pair gives the ratios below. These values do not prove what a user sees under clipping or overlap.
- [Lighthouse 13.8.0 snapshots](evidence/a963029-accessibility.json) passed the applicable automated checks on sign-in, overview, transactions, investigations, ledger, reports and help. Ten manual audit prompts per view remain for a participant. Explicit checks for labels and [chart and control contrast](../../verify/product/contrast.test.mjs) supplement the browser pass.

| Text or fill | Background | Repeated observations | Contrast |
|---|---|---:|---:|
| `#c7d5e2` | `#102537` | 243 | 10.47 to 1 |
| `#52637a` | `#ffffff` | 23 | 6.13 to 1 |
| `#17263b` | `#ffffff` | 18 | 15.25 to 1 |
| `#174b87` | `#ffffff` | 4 | 8.78 to 1 |
| `#922435` | `#fff1f2` | 1 | 7.57 to 1 |

**Independent review remains open.** Use the [review worksheet](../EXTERNAL-REPRODUCTION.md) with real keyboard and assistive technology users. Check speech input, announced status changes, a long record, the scrolling navigation and table, high contrast, real zoom, reduced motion and task comprehension. WCAG 2.2 AA is a target. No certification is claimed.
