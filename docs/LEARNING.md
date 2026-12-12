
# Learning checkpoint

## Owner exercise · tenant scheduling and draft freshness

Compare the 5 s and 10 s counts in [the tenant trials](RESEARCH.md). Derive aggregate throughput from the earliest receipt and latest completion, then explain why summing per-tenant rates differs. Trace the advisory lock in ReconciliationLock and identify one correctness failure that a narrower lock must rule out. In console.js explain how a generation check prevents an old response from restoring a publish action. Explain what the server must still check if a client never executes this JavaScript. Finally derive the half-even examples in [ADR 0014](adr/0014-cross-currency-review.md) by hand and defend why a balanced journal can still be wrong. Independent answers remain pending.

## Owner lab · recovery and settlement

Trace `promote`, `failover` and `restore` in [the drill](../verify/recovery_drill.py). Draw the timeline 1 fork, timeline 2 and both independent restore branches. Mark what the client knows when a commit waits on SyncRep. Explain why an acknowledged WAL flush and replay visibility differ. Defend the stop-and-detach requirement if the controller can reach only the standby. Identify what an administrator could still override.

Before reading [run 40](evidence/2026-12-12-timeline.log), predict the ledger at both restore points and after replay. Explain how the missing-history test could fail even with every child segment present. Then trace [bank import](../scripts/import_bank.py) through SignedIngestion, Receipts and PostingPolicy. Change one cent in a synthetic copy. Predict the separate outcomes of a stale file checksum, a fresh signature on a conflicting identity and a retry with an identical event. Explain why the two bank credits do not prove a payout matched. Record your own answers and observations. This exercise remains pending.

## Enterprise recovery exercise

Read [the drill](../verify/recovery_drill.py) and predict the balances at the backup, named restore point and promotion. Explain why a receipt can survive a failed worker transaction, why replay must return the original ID, and why synchronous replication still needs fencing. Compare the cost of blocking writes during standby loss with the risk of asynchronous replication. Independently reproduce the drill and record any disagreements with the [observed results](evidence/2026-12-12-recovery-drill.md).

- Trace canonical receipt bytes through durable acceptance. Explain why a fresh transport ID for an existing capture does not produce another journal.
- Calculate the shortfall from 10,000,000 paise gross, 250,000 fees, 500,000 refunds, 200,000 chargebacks, and 8,900,000 observed bank cash. Compare the signed delta and receivable balance with the integration fixture.
- Trace the process-kill test. Identify which transaction holds the source receipt and which transaction holds the provisional journal. Explain why another process can recover the queue item.

- Compare the queue claim plans from the SQL probe. Identify where the baseline filters completed history and why PostgreSQL can choose the partial index when the SQL explicitly states its predicate. Explain why a lookup result is independent of end-to-end throughput.
- Explain how the payment case timeline differs from its latest snapshot. Trace an order from pending to a missing case after a processor closure, then to resolved after matching late evidence.
- Run the two [TLC configurations](../verify/formal/README.md). Identify the first state where an economic effect is visible without a terminal work item, and explain which database transaction rules out that transition in the implementation.
- Compare queue claim and advisory-lock time in the [research report](RESEARCH.md). Explain why sampled lock waits and cumulative SQL time cannot be added to estimate elapsed time. Compare buffer hits, physical reads, and WAL bytes before changing an index.
- Trace a version-1 split through policy preview, publication and historical replay. Explain why the new candidate bound can abstain without changing a bank journal. Review the lost-update race in the payout approval test and the stale-review mutation in the model. [Governance walkthrough](design/payout-governance.md) · [Model](../verify/formal/README.md)
- Run the five-minute demo on a disposable project and write down each journal before opening the ledger. Recompute the 10-minor-unit effect, identify the stale and approved proposal versions, and explain which rows roll back on a line-insert failure. [Demo](DEMO.md) · [Accounting policy](adr/0008-confirmed-payout-shortfall.md)
- Reproduce the reverse polling pair and compare idle claims, CPU, and durable p95. State the shared-host threat to the result and defend or challenge keeping the 100 ms default. [Reverse polling evidence](evidence/2026-12-04-v10-reverse-polling.md)

### Candidate defence exercise

Use bench/replay_profile.py and the retained plans to explain why four hash batches can generate many gigabytes of cumulative writes on a smaller database. Compare both trial orders before attributing any throughput change. Then trace shortfallPanel through ShortfallReversals.approve and the original journal link. Predict the second approval response, debit and credit, bank balance and foreign lookup before reading the [fixture](evidence/2026-12-12-reversal.json). Explain why a release of ownership would require different assertions. No owner attempt recorded.
