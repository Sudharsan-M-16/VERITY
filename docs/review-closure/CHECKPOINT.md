# Final V2.1 review closure

Baseline eab9fd7726ae032352e1ec24fe73a2306450eb65.
Branch codex/verity-review-closure, isolated VERITY-review checkout.
No publication, license decision or production release.

| ID | Acceptance | State |
|---|---|---|
| A | Managed new-tenant defaults, unbounded warnings, existing policy preservation, bootstrap/restart/upgrade coverage | Passed on 119169b at database and managed site |
| G | Retain identical-reference fixture and compare varied independent histories against PostgreSQL | Passed on focused PostgreSQL export and Python comparison |
| M | Detect idempotency, tenant predicate, maker separation and admission mutations | Harness ready, live checks pending |
| J | Bounded jitter guidance and eligible retry protection | Signed client passed |
| T | Inspect allocation/release/reversal/policy tenant tests and fill consequential gaps | Passed targeted tests |
| E | Correct prior history counts and hosted status, clarify offered load and test both gates binding | Pending |
| F | Final affected regression, exact revisions, clean candidate and outgoing audit | Pending |

## Admission and retry checkpoint

At 3be054e the focused simultaneousApiInstancesDoNotOversubscribeOrConsumeOtherTenantCapacity test passed on PostgreSQL. It already proves both gates binding at shared 5/2 and first tenant 3/1. In the same isolated database a later tenant had zero policy rows under shared 256/128. Both the new controller and retry tests failed against the baseline. The signed client now waits 2.001–2.500 seconds only after the recognized two-second queue refusal. The test checks the request bytes, distinct signing nonces, retry budget and no HTTP 503 retry.

The working change passed `python -B -m unittest verify.test_site_runtime` (26) and the local wrapper with `-Dtest=EventCodecTest -Dit.test=AdmissionPostgresIT` (3 unit, 6 PostgreSQL, zero skips). An initial test compilation failed on the SQLWarning overload and was corrected. The isolated database retained 31/7 through restart and gave a new tenant 64/32. The database is stopped. Raw migration emitted the unbounded warning. Private logs are in `.local/review`. At `119169bb183f2d36738fb2f782cbcba904267528` a fresh V2 rehearsal verified enrolled local images, posted five signed events and reproduced their receipt digest after upgrading to V2.1. All 15 controller calls succeeded. Custom 40/16, disabled shared and second tenant, and a new 64/32 tenant survived restart and upgrade. A new post-upgrade tenant received 64/32. All nine containers are stopped and preserved.

## Generated comparisons

The original input SHA-256 is unchanged. Four unique bodies with one event-count pattern still execute twice each. Eight independently seeded bodies add eight patterns, including a closed window with late settlement and a linked bank reversal and replacement. The focused `GeneratedLifecyclePostgresIT,LifecyclePostgresIT` export passed 2 integrations. `python -B -m verify.compare_generated target/generated-lifecycle-observed.json` passed 51 committed boundaries with fixed-cutoff reports after later evidence. The ordinary lifecycle and walkthrough checks also passed. ## Tenant and reviewer checkpoint

Existing V2 coverage rejects cross-tenant payment and payout proposal/review operations. The allocation, release, reversal and policy suites checked same-tenant workflows and selected read or role denials. New `PayoutTenantPostgresIT` drives ten rejected POST requests with authorized roles, same references and real foreign objects, checking exact rows across 21 tables after each rejection. Its transaction-level maker case covers a role change independently of route authorization. An initial compilation tried to access a package-private outcome, corrected by querying the persisted status. The wrapper passed all six focused integrations and three codec tests without skips. ## Mutation controls

The four new faults target transport payload binding, receipt tenant scope, application maker separation and the V25 database gate. The archive restores each changed source in a finally block. Each fault needs a clean control, the exact selected assertion and an otherwise healthy test invocation. `python -B -m unittest verify.test_application_mutation` passed two harness checks. Clean clone `b915e633380932c839814f4d199d377dc59a9f36` stopped before database startup when one of 148 Python tests expected an exact two-second sleep. The observed 2.012 s was within the new contract. The updated finance test injects a 250 ms offset and requires exactly 2.25 s, preserving all receipt assertions. Boundary checks exercise 1 and 500 ms and the actual signing path. Combined runtime and finance tests passed 31/31. Resume the full regression from a clean clone, then run the live mutations.
