# V2 engineering record

This branch is a local, synthetic INR evaluation from `592048054b42455322231d1e7dc6c21722f4af31`. The [commercial verification](../product/verification.md), [recovery evidence](../evidence/persistent-site.md) and [historical workloads](../RESEARCH.md) remain attributed to their own builds. No license decision, public prerelease, provider integration, live funds or production assurance is part of this work.

## Reproductions and decisions

| Question | Observation | Decision and verification |
|---|---|---|
| Can a single posting error impede other tenants? | Tests `5192b6f` on unchanged application code injected a persistent PostgreSQL `22003` after one journal header. Six batches aborted. All three valid receipts, including the other tenant's, had zero journals. | `b5e0369` isolates column length and numeric range errors (`22001` and `22003`) in record processing only. Roll back to the work savepoint, record the SQLSTATE and attempt, and publish the exception for investigation. After repair an administrator can redrive the original receipt with an idempotency key. The test saw three valid effects, no partial fact or journal, then one repaired effect. |
| Can contention spend the failure budget? | A held tenant lock turned an otherwise valid event into a dead letter on the fifth timeout. | `b5e0369` defers `55P03` by 0.5–1.5 seconds with jitter without incrementing failed attempts. The next claim prefers another tenant once. This hint provides no strict fairness guarantee. `420455d` records one `RETRY:LOCK_CONTENTION` transition per episode. Five deferrals, no failure records, progress by the other tenant and one final effect after unlock. |
| Is an approval current when evidence is waiting? | Both ordinary reviews returned 200 after a new receipt committed and before processing (`4c99461`). | `88dbca2` serializes review against receipt acceptance and checks evidence membership and work state after taking the lock. Both paths returned 409 and stored zero verdicts. Existing replay of a committed verdict remains idempotent. |
| Can independent debits exceed the capture? | A full refund and a full debit were both posted, leaving a negative receivable but a matched payment. | `88dbca2` retains both postings and flags the excess. At the captured cutoff the original comparison still matches. Rule 2 flags 100,000 paise, then 1 after a partial reversal, then 0 after the remaining paisa is returned. An extra reversal is quarantined. |
| What happens under a backlog? | An early four-test run had one error. A database-issued cutoff was rejected by an application-clock comparison. | `420455d` uses the evidence database clock and still rejects a future cutoff. Two workers, one reviewer and a policy publisher queue concurrently on a held advisory lock. One review, one policy publication and 48 distinct captures survive release. Identical references in two tenants confer no rights to use foreign evidence or change reviews. |
| Does the ingestion path bound a burst? | By default 64 submissions can all queue before a worker starts. The small tenant waits behind 60. | `8f54938` adds centrally configured global and tenant limits and retry guidance. See the measured comparison below. |

The worker uses [PostgreSQL error classes](https://www.postgresql.org/docs/18/errcodes-appendix.html). A [rollback to a savepoint releases locks acquired after it](https://www.postgresql.org/docs/18/explicit-locking.html). The record-error path reacquires the tenant lock before refreshing the decision. Unknown failures, connection ambiguity, projection failures and database integrity errors such as `23514` still abort the transaction. Do not skip or delete those events. Treat a repeated abort as a processing incident, preserve the receipts, inspect storage and constraints, and resume after repair. A systemic failure can stop progress. The existing bounded serializable retry and the read-committed transient retry tests still apply. A sustained lock requires intervention even though the receipt is retained.

### Debit overlap policy

[Original rules](../MASTER_PRD.md) distinguish confirmed processor movements from intentions. For a single unambiguous capture the supported refund total and the chargeback-debit total each have an independent lifetime cap at capture. Each reversal must link to a posted debit and cannot exceed its remaining magnitude. A reversal does not make room for a second full lifetime debit. A mere dispute notice is not a debit. These synthetic rules need independent review before use for any actual provider.

Payment rule 2 reports `max(0, refunds + chargeback debits − linked chargeback reversals − capture)` in integer paise. Fees are excluded. A positive value opens `STATUS_MISMATCH / REFUND_AND_DISPUTE_EXCEED_CAPTURE` unless stronger conflicting, ambiguous or invalid evidence intervenes. The order-to-capture delta retains its original meaning. Payout membership and bank reconciliation use their own explicit references. Review never manufactures a reversal. Live decisions apply rule 2 when both movement families are posted. Other live decisions keep rule 1. Historical review reads stored versions. Historical recomputation accepts payment rules 1 and 2 with policy 1, and payout rule 1 with a retained policy. V24 adds the payment receipt lock and schedules one projection refresh per affected payment, preserving old decisions and immutable journals. Drain the refreshes before relying on upgraded case heads.

### Controlled burst and recovery

On Windows with FedoraLinux-42 WSL, JDK 21.0.13, Maven 3.9.16 and PostgreSQL image `sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97`, `pressure-first` ran the same 64 captures, amounts 1–64 paise, through the Java receipt service and a real database. One producer submitted 60 then 4 for two tenants, then one worker drained in batches of 4. No network time, no simultaneous producer and drain, no warm-up, one sample per variant. This measures order and depth, not service capacity.

| Configuration | Initial ready | Bulk effects ahead of small tenant | Initial offer / initial drain | Replay and drain | Final effects |
|---|---:|---:|---|---:|---:|
| Limits disabled | 64 | 60 | 155 / 321 ms | none | 64 |
| Global 20/8, first tenant 16/8 | 20 | 16 | 153 / 118 ms | 666 ms | 64 |

All 44 refusals were retried in bounded groups. The bounded case ended at 2,080 paise. The time cost and client retry burden are deliberate. These fixture settings are not deployment recommendations. A separate HTTP race through two embedded API instances admitted exactly three out of twelve competing first-tenant attempts, then two from the second tenant before the global cap. V25 limits newly queued work. Waiting dependencies, redrives and already accepted work are preserved. It is not a disk quota or a cap on every unprocessed record.

## Reproduction notes

Use the [local setup](../EXTERNAL-REPRODUCTION.md), check free resources, pick an unused port and subnet for each run and use a verified compatible database image. The local harness creates an isolated PostgreSQL database, stops that project's service and retains the volume. Test logs and database volumes stay private.

```powershell
$env:MAVEN_ARGS = '-o -Dit.test=AdmissionPostgresIT,V2PostgresIT'
pwsh -NoProfile -File scripts/verify-local.ps1 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -DbPort 58976 -NetworkSubnet 10.111.136.0/24
Remove-Item Env:MAVEN_ARGS
python -B -m verify.api_matrix
```

Early local run labels under ignored `.local/v2/` are `w-red` (two expected failures), `w-green` (12 unit and six integration passed), `review-red` (two expected failures), `review-green` (12 and six passed), `v2-backlog` (three integrations passed and one clock error), `v2-review` (eight V2 integrations passed, interrupted before final build status), `pressure-first` (12 unit plus 12 integrations passed), `diagnostics` (five unit passed) and `promtool` (nine rules validated and alert examples passed). These are focused, overlapping runs. Do not sum the counts. The old unexplained HTTP 503 remains unexplained. New logs connect a redacted failure class to the response correlation ID.
