# Integrity reporting

The auditor can read `/api/v1/reports/integrity` or download `/api/v1/reports/integrity.csv`. Each request uses its own read-only REPEATABLE READ transaction. In fa79a57 the JSON response includes `csvSha256`, the SHA-256 of the UTF-8 CSV bytes produced from those materialized totals. Supply the returned `asOf` when requesting CSV and compare the raw download before converting line endings. If another transaction commits qualifying evidence between the reads, the result can change despite the same cutoff. The console withholds that file and requests another preview. This fingerprint checks correspondence between two views. It supplies no independent attestation. Optional `asOf` defaults to the server clock. All money uses exact minor units grouped by currency.

Receipt counts use server receipt time. Historical processing uses the last qualifying audit transition at the cutoff. Payout aggregates use the last recorded decision at that cutoff. Ledger totals require the journal to be both effective and posted by the cutoff. For example, a backdated capture that posts tomorrow contributes nothing to today's historical report.

The payout absolute delta aggregates known differences for unmatched decisions. Pending cases with missing amount evidence have unknown exposure. This value is an operational discrepancy measure and does not represent a booked loss. The adjustment totals are reported separately. Source completeness currently counts payout decisions with an explicit closed bank window.

`/api/v1/matches` returns automatic matched payout decisions with allocated event IDs. Pass an explicit `asOf`, keep it fixed between pages, and use the last payout reference as `after`. Concurrent commits with timestamps before a requested cutoff can become visible after the first request. A database snapshot covers one request. Export writes bounded aggregate rows, quotes fields, and prefixes spreadsheet formula markers on text values.

The service uses the current INR contract. The match listing returns manually owned payouts from approval through the instant before release, with their recommendation ID and original claimed evidence. After release it uses the automatic decision valid at the cutoff. Strict cross-request snapshot tokens remain open.

## Commercial overview

The auditor can request `activityDays=7`, `14` or `30` in the JSON preview. Omission preserves the previous response shape. Other sizes are invalid. [The controller](../../src/main/java/com/verity/api/IntegrityReportController.java) generates a row for each UTC effective date through the selected cutoff. It sums INR sales credits and bank debits separately, with the same effective and posted visibility limits. A null series value represents no corresponding posting. Never infer a settlement gap by subtracting bars for the same day. The cumulative cash balance includes reversals and can differ from gross receipt activity.

Activity points are supplemental and do not change the CSV. On changing the activity window, [the browser](../../src/main/resources/static/console/insights.js) reuses the original cutoff and compares fingerprints before replacing the chart. If the check fails, the previous chart remains with an explicit refresh instruction. [Workspace definitions](../product/ROUTES.md#reading-the-overview) explain exactly which values are live.
