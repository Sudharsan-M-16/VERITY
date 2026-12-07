# Integrity reporting

The auditor can read `/api/v1/reports/integrity` or download `/api/v1/reports/integrity.csv`. Both use one read-only REPEATABLE READ transaction. Optional `asOf` defaults to the server clock. All money uses exact minor units grouped by currency.

Receipt counts use server receipt time. Historical processing uses the last qualifying audit transition at the cutoff. Payout aggregates use the last recorded decision at that cutoff. Ledger totals require the journal to be both effective and posted by the cutoff. For example, a backdated capture that posts tomorrow contributes nothing to today's historical report.

The payout absolute delta aggregates known differences for unmatched decisions. Pending cases with missing amount evidence have unknown exposure. This value is an operational discrepancy measure and does not represent a booked loss. The adjustment totals are reported separately. Source completeness currently counts payout decisions with an explicit closed bank window.

`/api/v1/matches` returns automatic matched payout decisions with allocated event IDs. Pass an explicit `asOf`, keep it fixed between pages, and use the last payout reference as `after`. Concurrent commits with timestamps before a requested cutoff can become visible after the first request. A database snapshot covers one request. Export writes bounded aggregate rows, quotes fields, and prefixes spreadsheet formula markers on text values.

The service uses the current INR contract. The match listing returns manually owned payouts from approval through the instant before release, with their recommendation ID and original claimed evidence. After release it uses the automatic decision valid at the cutoff. Strict cross-request snapshot tokens remain open.
