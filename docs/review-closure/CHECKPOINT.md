# Final V2.1 review closure

Baseline eab9fd7726ae032352e1ec24fe73a2306450eb65.
Branch codex/verity-review-closure, isolated VERITY-review checkout.
No publication, license decision or production release.

| ID | Acceptance | State |
|---|---|---|
| A | Managed new-tenant defaults, unbounded warnings, existing policy preservation, bootstrap/restart/upgrade coverage | Pending |
| G | Retain identical-reference fixture and compare varied independent histories against PostgreSQL | Pending |
| M | Detect idempotency, tenant predicate, maker separation and admission mutations | Pending |
| J | Bounded jitter guidance and eligible retry protection | Pending |
| T | Inspect allocation/release/reversal/policy tenant tests and fill consequential gaps | Pending |
| E | Correct prior history counts and hosted status, clarify offered load and test both gates binding | Pending |
| F | Final affected regression, exact revisions, clean candidate and outgoing audit | Pending |

Next action is to reproduce admission gaps with focused SQL and controller tests. Preserve the baseline fixtures and historical evidence. No heavy services started.
