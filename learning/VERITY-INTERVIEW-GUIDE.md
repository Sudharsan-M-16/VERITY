# VERITY technical interview guide

Run exercises on uniquely named disposable databases. Write down the predicted result before opening the logs or model answers.

## Guided financial transaction walkthrough

1. Read [ingestion](../src/main/java/com/verity/ingestion/Receipts.java) and [API intake](../src/main/java/com/verity/api/EventController.java). Trace the committed source evidence and queue row through redelivery.
2. Trace [the worker](../src/main/java/com/verity/ledger/LedgerWorker.java) and [journal constraints](../src/main/resources/db/migration/V2__ingestion_and_ledger.sql). Draw the transaction boundaries for capture, fee, refund, and settlement.
3. Calculate the 100-to-90 worked settlement from the [shortfall ADR](../docs/adr/0008-confirmed-payout-shortfall.md). Follow [the approval trigger](../src/main/resources/db/migration/V11__approved_payout_shortfalls.sql), then rerun the failure fixture in [the PostgreSQL tests](../src/test/java/com/verity/VerityPostgresIT.java).
4. Follow [the recommendation service](../src/main/java/com/verity/matching/PayoutRecommendations.java), [subset matcher](../src/main/java/com/verity/matching/SubsetRecommendation.java), and [independent oracle](../verify/reference.py). Compare immutable historical replay, overlap and currentness with the original ledger output.

## Architecture and implementation (30)

1. Trace a canonical receipt from HTTP to its first financial effect
2. Why does HTTP 202 precede reconciliation?
3. Which input identity survives transport redelivery?
4. Which identity prevents a duplicate economic effect?
5. What difference does canonicalization make?
6. Where do raw and canonical evidence live?
7. Why use integer minor units?
8. Explain the capture journal
9. Explain the fee journal
10. Explain the bank settlement journal
11. Where is journal balance enforced?
12. Why preserve original rows on correction?
13. Where does adjustment authorization enter?
14. Why does V11 use a database trigger?
15. What happens if the adjustment amount changes before approval?
16. Which input conditions make an automatic payout match safe?
17. How does a source cutoff matter?
18. Why keep case decision history?
19. How is a payout policy version activated?
20. What does historical recommendation replay use?
21. Where is recommendation freshness computed?
22. What makes a candidate combination bounded?
23. What does a recommendation overlap tell an operator?
24. Why separate recommendation from financial effect?
25. How is a monetary tolerance scoped?
26. How do authorization and tenancy interact?
27. What differs between the worker and the oracle?
28. Why preserve versioned migrations?
29. Which metrics can be compared with a benchmark?
30. What does the formal model actually cover?

## Scenario debugging (20)

31. Two identical events receive different HTTP statuses. Is that a fault?
32. A transport ID repeats with a different amount
33. A refund arrives before its capture
34. One worker dies between journal inserts
35. A client misses an approval response
36. Two valid reviewers race
37. A reviewer is also the maker
38. A new bank event arrives just before approval
39. A recommendation stays unique after additional evidence
40. There are two exact-value subsets
41. The policy changes between preview and publication
42. One tenant sees another tenant's recommendation ID
43. The preexisting payout appears to lose money after a write-off
44. A journal is balanced but a fee is missing
45. Payout p95 rises while HTTP admission gets faster
46. A 503 coincides with a WAL checkpoint
47. Tuning cuts evidence statements but runtime barely moves
48. An unsupported currency enters ingestion
49. A benchmark input checksum changes
50. The one-million trial looks close to available disk

## SQL and database exercises (10)

51. Write an imbalance query for one disposable journal
52. Find the latest decision per payout and tenant
53. Find immutable recommendation provenance
54. Check a recommendation’s snapshot size
55. Find the actual effective cutoff on an account balance
56. Show an operational partial queue index
57. Prove the runtime cannot edit journal history
58. Compare source-event and adjustment journal origins
59. Inspect evidence for a stale case version
60. Find current advisory waiters during a disposable test

## Concurrency and isolation exercises (10)

61. Draw the worker lock order
62. Demonstrate why SKIP LOCKED is useful
63. Show two tenants making progress independently
64. Explain why a stale approval must lock and reread
65. Compare READ COMMITTED and SERIALIZABLE
66. Why can a lock timeout preserve forward progress?
67. Which conflicts matter for finer-grained locks?
68. Why use repeatable read for recommendation GET?
69. Show why overlap metadata is insufficient for allocation
70. What race survives recommendation creation?

## Hands-on failure injection (5)

71. Terminate a worker before and after commit in a disposable test
72. Force a journal-line failure inside shortfall approval
73. Stop and restart a disposable database
74. Drop the client connection before reading the receipt acknowledgement
75. Run the partial-posting TLC mutation

## Model answers

### Architecture and implementation

1. Follow EventController → EventCodec → Receipts → work_items → LedgerWorker → journals.
2. The receipt transaction commits independently of the worker, preserving intake through worker failure.
3. Compare tenant, source and source event ID, then verify canonical payload equality.
4. Use tenant-scoped economic facts keyed by source, business record and type, plus unique journal origin.
5. Reformat a JSON event and compare its stable semantic representation and returned receipt.
6. Inspect source_events and ingest_conflicts. Trace immutable source data into case evidence.
7. They preserve exact decimal units. Use BigInteger or PostgreSQL numeric for sums that can exceed bigint.
8. Debit processor receivable and credit sales revenue by the captured amount.
9. Debit processing fee expense and credit processor receivable.
10. Debit bank cash and credit processor receivable for observed cash.
11. Find the deferred constraint trigger in V2 and explain its two distinct-account requirement.
12. The shortfall is a separate approved journal with immutable provenance.
13. ApiSecurity scopes proposal and review roles, then PayoutResolutions binds the authenticated actor.
14. Review, adjustment identity and balanced journal share a transaction, even on injected failure.
15. The trigger recomputes the eligible amount from current scoped evidence and rejects the stale request.
16. Trace the explicit references, processed evidence, declaration and exact net equality in Reconciliation.
17. A missing bank line can become a discrepancy with completed source evidence.
18. An updated classification retains the evidence and policy that produced earlier decisions.
19. Publication checks expected head and preview digest under the tenant lock.
20. It evaluates the stored snapshot with immutable algorithm settings and compares the stored outcome.
21. PayoutRecommendations hashes current policy and scoped evidence and compares with the stored fingerprint.
22. V12 caps candidates at 12 and evidence at 256, so at most 4,095 nonempty subsets are considered.
23. Two current unique suggestions in the payout refer to at least one common source movement.
24. Investigative candidates do not reserve movements or create a journal.
25. It applies to a preview only with an explicit tenant and payout reference and bounded integer amounts.
26. ApiSecurity maps each authenticated name to tenant identity, and service queries bind that identity.
27. The Python oracle evaluates an independent expected history and compares canonical exported ledger results.
28. Flyway validates migration history and applies V12 to a released V11 database without rewriting prior migrations.
29. Separate sampled Prometheus operational gauges from independent workload timing and oracle results.
30. Inspect the finite state and mutation in ShortfallPosting, then name the financial SQL details excluded by abstraction.

### Scenario debugging

31. Compare receipt IDs and dispositions. ACCEPTED then DUPLICATE is expected.
32. Observe 409 and inspect immutable prior payload plus conflict evidence.
33. Observe WAITING and inspect the parent eligibility predicate in the claim query.
34. Find the provisional transaction rollback and verify terminal work stays retryable.
35. Retry the same proposal and review fields and compare the returned adjustment journal ID.
36. Check current version under the tenant lock and count approved reviews and adjustment identities.
37. Check HTTP role mapping and the relational reviewer inequality constraint.
38. Verify stale rejection both before and after the event gets processed.
39. Compare stored and live scope digests, then inspect whether the recommendation is stale.
40. Observe AMBIGUOUS and show that candidate selection is empty.
41. Try the old expected version and verify HTTP 409.
42. Request it as the second auditor and verify the tenant-filtered lookup returns 404.
43. Compare original bank and capture rows against the separate expense and receivable adjustment.
44. Use the independent effect identity comparison, which can detect a missing balanced journal.
45. Inspect queue depth, completion span and contention independently.
46. Collect evidence without assigning causation based on timestamps alone.
47. Compare cumulative server time, locking and WAL, and repeat the control before changing defaults.
48. Show EventCodec rejection and why no conversion or ledger insertion occurs.
49. Observe the verified_rows failure before submitting a fresh workload.
50. Distinguish retained database and WAL capacity from cumulative block writes.

### SQL and database exercises

51. Group by journal ID and sum debit-positive signed lines as numeric. Compare verify/invariants.sql.
52. Use DISTINCT ON with tenant and payout first, ordered by decision ID descending.
53. Join payout_recommendations to payout_policies and source_events on tenant-scoped keys.
54. Use jsonb_array_length(snapshot) and compare with the V12 check constraint.
55. Trace LedgerController's timestamp filter and check ordinary and compensating entries.
56. Use EXPLAIN for the worker predicate and inspect V8's unfinished index.
57. In a disposable database query has_table_privilege and assert UPDATE and DELETE are denied.
58. Query both origin columns and validate that exactly one is populated.
59. Join proposal keys and decision IDs without dropping the tenant predicate.
60. Use pg_stat_activity with wait_event and sampled transaction age, then distinguish sampled and cumulative time.

### Concurrency and isolation exercises

61. Show queue row acquisition, tenant guard, state effects and commit.
62. Hold one row in a disposable transaction and see another worker claim available work.
63. Reproduce the existing barrier test and compare both receivables.
64. A check against an earlier read can race a new decision. The current decision must be validated in the transaction.
65. Inspect whole-transaction retry, then reproduce the small controlled transaction-mode comparison.
66. A bounded timeout releases the transaction so bounded retries or quarantine can follow.
67. Trace the parent refund cap, economic identity, payout decisions and allocation ownership together.
68. A stored result and the live snapshot can be read consistently while ingestion proceeds.
69. A read result does not enforce exclusivity. A write gate would need transaction locks and ownership constraints.
70. Append-only receipt ingestion can occur after the creation snapshot. The next read reevaluates freshness.

### Hands-on failure injection

71. Run the packaged integration tests, record work and journal counts, and compare the replay outcomes.
72. Use shortfallApprovalIsAtomicProtectedAndReplayable and show the missing verdict and effect after rollback, then replay.
73. Use verify-local.ps1 -Durability. Verify HTTP 503 during outage and unchanged receipt IDs after restart.
74. Use the integration fixture and show duplicate-safe recovery of the committed ID.
75. Run PartialShortfall.cfg, expect exit 12, then explain the counterexample and the atomic SQL boundary that prevents it.
