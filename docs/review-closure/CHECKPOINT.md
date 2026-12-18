# Final V2.1 review closure

Baseline eab9fd7726ae032352e1ec24fe73a2306450eb65.
Branch codex/verity-review-closure, isolated VERITY-review checkout.
No publication, license decision or production release.

| ID | Acceptance | State |
|---|---|---|
| A | Managed new-tenant defaults, unbounded warnings, existing policy preservation, bootstrap/restart/upgrade coverage | SQL and controller passed, full site pending |
| G | Retain identical-reference fixture and compare varied independent histories against PostgreSQL | Pending |
| M | Detect idempotency, tenant predicate, maker separation and admission mutations | Pending |
| J | Bounded jitter guidance and eligible retry protection | Signed client passed |
| T | Inspect allocation/release/reversal/policy tenant tests and fill consequential gaps | Pending |
| E | Correct prior history counts and hosted status, clarify offered load and test both gates binding | Pending |
| F | Final affected regression, exact revisions, clean candidate and outgoing audit | Pending |

## Admission and retry checkpoint

At 3be054e the focused simultaneousApiInstancesDoNotOversubscribeOrConsumeOtherTenantCapacity test passed on PostgreSQL. It already proves both gates binding at shared 5/2 and first tenant 3/1. In the same isolated database a later tenant had zero policy rows under shared 256/128. Both the new controller and retry tests failed against the baseline. The signed client now waits 2.001–2.500 seconds only after the recognized two-second queue refusal. The test checks the request bytes, distinct signing nonces, retry budget and no HTTP 503 retry.

The working change passed `python -B -m unittest verify.test_site_runtime` (26) and the local wrapper with `-Dtest=EventCodecTest -Dit.test=AdmissionPostgresIT` (3 unit, 6 PostgreSQL, zero skips). An initial test compilation failed on the SQLWarning overload and was corrected. The isolated database retained 31/7 through restart and gave a new tenant 64/32. The database is stopped. Raw migration emitted the unbounded warning. Private logs are in `.local/review`. Next verify the managed controller on a fresh V2 rehearsal, then finish the remaining rows.
