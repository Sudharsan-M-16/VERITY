# Learning checkpoint

## Explain the product at three depths

Follow the [worked case](DEMO.md#persistent-walkthrough) with the [workspace guide](product/ROUTES.md). These are practice prompts. No owner performance or independent verdict has been recorded.

### 1. Explain it to a finance operator

A sale, the processor’s obligation and a bank deposit are separate records. Ask which evidence establishes each one. A ₹1,000 capture creates an asset. A ₹20 fee reduces that claim and a ₹980 deposit clears the rest. Open `site-smoke-pay` and `site-smoke-batch`. Show both receipt IDs and the journals that explain why a ₹20 difference from gross can be correct. Then show `STL-7410`. Its −₹125.00 recorded shortfall needs evidence and review. It is not an instruction to write off ₹125.

| Posting | Debit in paise | Credit in paise |
|---|---|---|
| Capture | Processor receivable 100,000 | Sales revenue 100,000 |
| Fee | Processing fee expense 2,000 | Processor receivable 2,000 |
| Settlement | Bank cash 98,000 | Processor receivable 98,000 |

Reconstruct receivable as `100000 − 2000 − 98000 = 0`. Debit and credit totals for the three journals each equal 200,000 paise. That total measures entries across journals. It is not the amount of new cash. Ask why the overall dashboard may still show a receivable. Find another batch before answering.

### 2. Walk a software engineer through one request

Use the [component and sequence diagrams](design/enterprise-console.md) beside the code. Describe the failure point first, predict the stored state, then show where to observe it.

| Interview prompt | What a defensible answer demonstrates |
|---|---|
| A client times out immediately after a submission. Can it retry? | Find `Receipts.accept` and the canonical identity. Explain how a committed duplicate differs from an economic duplicate under another delivery ID. Compare the two receipt sets from `product-demo`. The replay count does not represent new money. |
| Why avoid computing the totals from visible rows? | The transactions list is bounded and live. The report materializes currency-specific balances at one cutoff. Use the exact version and time returned by the server. Explain why converting 64-bit minor units through a floating-point number could lose one paise. |
| Why can a case stay discrepant after approval? | A review records a versioned decision. It cannot change the original amount. Show the proposal, reviewer, evidence and stored result. Distinguish an approved shortfall adjustment, an ownership release and an approved classification by which one creates a ledger entry. |
| How do you add a listing filter safely? | In the [read controller](../src/main/java/com/verity/api/ConsoleDecisionController.java), take the latest decision before filtering on its status. Trace the timestamp and reference cursor. Prove stable ordering with equal timestamps, old clients, invalid input and [plans](product/performance.md). |

### 3. Defend an architecture decision

Draw the transaction boundary around one durable effect. Mark the crash between acknowledgment and worker processing, then the crash before commit. Explain how claim lifetime, tenant serialization, retries, unique economic facts and deferred balance constraints interact. Locate those mechanisms in [the worker](../src/main/java/com/verity/ledger/LedgerWorker.java) and [migrations](../src/main/resources/db/migration/). Explain why a new message broker alone would not remove the serialization bottleneck.

Use the [trial ledger](product/verification.md) to distinguish application interruption from database loss. The peer returned to readiness after 17.96 seconds in one trial. That number cannot price a service-level commitment. Describe the identity, storage and host failures still shared by both APIs. Compare the [recorded 100k run](RESEARCH.md#enterprise-100k-qualification--2026-12-12) with the commercial read lab. Calculate the arrival to completion ratio and explain how the backlog affects decision latency. State the exact revision for each observation.

**Practice assessment.** Without looking at an expected answer, reconstruct one journal, reproduce one historical report hash, show a rejected stale change in retained evidence and name the boundary of one formal model. Record the observed IDs, revision, discrepancy and explanation for a second person. Continue with [75 technical exercises](../learning/VERITY-INTERVIEW-GUIDE.md).

## Defend the persistent installation

Start at [the controller](../scripts/site.py), trace [readiness and retry](../scripts/site_runtime.py) and compare [the paired restore](../scripts/site_backup.py) with [the financial check](../scripts/site_finance.py). Explain why the foreground controller must verify the storage and container identities before retrying the worker. Predict how a manually stopped JVM with exit 143 can become a partial deployment on host resume under a daemon retry policy.

On your synthetic site save a `mark`, reproduce it across `restart` and inspect the old settlement with `audit`. Explain what the sorted row fingerprints prove before a restore receives new events, why the report cutoff is held fixed, why both journals and original receipts must survive and why a valid signature does not authorize deployment. Use [actual observations](evidence/persistent-site.md) to distinguish a successful local drill from host-loss recovery or a production service objective. Record your own explanation and results for a reviewer.

## Defend the release decision

Using [the trial evidence](evidence/3630245-recovery.json), calculate completed events per second from both tenant counts and elapsed time. Explain why 50 offered events/s differs from that result. Trace one 503 retry from the workload to its durable effect. Then explain why a 44-table match at restore cannot establish correctness of later postings. Locate the additional checks in [the rollback verifier](../verify/report_restore.py). Identify which [open decisions](RESIDUAL-WORK.md) need a supplier, a second machine or another person. These are owner exercises.

## Explain the local candidate from receipt to report

Start at the repository root. Run `python -m verify.financial_reproduction`, then open the [synthetic observations](evidence/fa79a57-smoke/canonical.json). The command recreates inputs and expected postings without a running database. The [live demonstration](DEMO.md) uses a separate dataset. Keep its balances separate.

**Worked example.** A capture creates a receivable. A fee debits expense, a refund debits sales returns and a bank settlement debits cash. Each of those three credits the receivable. In seed 81 the processor owes 1,101,039 paise for `bench-81-1` and the bank records 1,100,889. Observed minus expected is −150. The payout stays `AMOUNT_MISMATCH`, with no allocation, and the remaining asset is ₹1.50. Across all 49 journals, debit-positive balances in paise are

```text
4,739,515 bank + 150 receivable + 99,987 fees + 160,226 sales returns
− 4,999,878 sales revenue = 0
```

A balanced ledger and an unresolved settlement can coexist. In the separate 10-paise walkthrough a reviewed write-off debits `SETTLEMENT_SHORTFALL_EXPENSE` and credits `PROCESSOR_RECEIVABLE`. Compensation links a new journal to the original and swaps those sides. The original remains part of an earlier report.

| Owner exercise | Where to trace | Interview prompt |
|---|---|---|
| Trace one event until it appears in the ledger. Draw the two commits and mark a possible lost HTTP reply. | [Receipts.accept](../src/main/java/com/verity/ingestion/Receipts.java) and [LedgerWorker](../src/main/java/com/verity/ledger/LedgerWorker.java) | Which identifier survives delivery retry? Why is a second guard needed for the economic effect? |
| Sketch two workers competing for a tenant. Predict visibility after a failed journal insert. | [PostingPolicy](../src/main/java/com/verity/ledger/PostingPolicy.java), [worker transaction](../src/main/java/com/verity/ledger/LedgerWorker.java) and [SQL checks](../verify/invariants.sql) | Which changes roll back together? Where can unrelated tenants make progress? |
| Compute one payout from its source events by hand. Write a small independent sum in integer paise. | [Decisions](../src/main/java/com/verity/matching/Decisions.java) and [the reference comparison](../verify/financial_reproduction.py) | How could equal totals conceal the wrong movement owner? When should matching abstain? |
| Follow an older report preview across a later commit. Explain why the browser requests a refresh. | [Report controller](../src/main/java/com/verity/api/IntegrityReportController.java) and [reporting contract](design/integrity-reporting.md) | Why does a repeatable-read transaction alone fail to pin two HTTP requests? |
| Compare the interrupted and restored monitoring samples. Identify the first proof of new financial work. | [QueueMetrics](../src/main/java/com/verity/monitoring/QueueMetrics.java), [drill evidence](evidence/fa79a57-financial.json) and [runbook](OPERATIONS-RUNBOOK.md) | How can a successful scrape show unknown queue depth? Which recovery interval excludes application startup? |
| Recalculate the receipt p95 rank for 73 samples. Compare it with the payout p95 clock. | [Trial definitions](RESEARCH.md#financial-smoke-on-fa79a57) and [bounded protocols](../verify/formal/README.md) | Why can neither a finite load test nor these bounded models guarantee starvation freedom? |

Record your predictions, observations and one remaining uncertainty per exercise. Use the [interview guide](../learning/VERITY-INTERVIEW-GUIDE.md) for a second pass without notes. No owner performance has been assessed.

## Defend the six bounded protocols

The [retained run at 02475ae](evidence/2026-12-12-allocation-rc.json) gives the distinct state counts below. With Java 21 and the [pinned TLC jar](../verify/formal/README.md), run `./scripts/check-models.ps1` in PowerShell 7 from the repository root. The [runner](../scripts/check-models.ps1) requires exit 0 for each base model and exit 12 **with the named invariant** for its faulty configuration. A tool crash is a failed experiment.

| Model and distinct states | State and bound | Safety check | Deliberate fault and counterexample | Trace in the implementation |
|---|---|---|---|---|
| [ReceiptWorker](../verify/formal/ReceiptWorker.tla) · 1,741 | Three delivery IDs, two economic keys, two workers, up to two crashes total. Acceptance, acknowledgement, claims, completion and postings are separate. | Only accepted events can be acknowledged or finished. Claims are exclusive. Each finished event has a stable posting for its key. | `PartialCommit` posts a claimed event before completion, violating `PostedFromTerminalEvent`. | [LedgerWorker.processBatch](../src/main/java/com/verity/ledger/LedgerWorker.java). Trace which writes roll back after a connection loss. |
| [ShortfallPosting](../verify/formal/ShortfallPosting.tla) · 29 | One payout, two proposal IDs, two versions. Proposals pin a version. Approval and journal are sets of IDs. | At most one write-off. Its ID equals the approval ID and cannot disappear. | `PartialShortfall` approves without creating the journal, violating `AtomicEffect`. | [PayoutResolutions.review](../src/main/java/com/verity/matching/PayoutResolutions.java). Find the journal insertion boundary. |
| [PayoutReview](../verify/formal/PayoutReview.tla) · 62 | One case, two versions, two proposals, maker and reviewer, approve or reject. Retain actor and version at review. | Distinct reviewer, current evidence, one approval per version, immutable history. Advancing the decision reopens the case. | `StalePayoutReview` reviews a version 1 proposal against version 2, violating `ReviewWasCurrent`. | [PayoutResolutions.propose and review](../src/main/java/com/verity/matching/PayoutResolutions.java). Identify where the reviewer is bound. |
| [MovementOwnership](../verify/formal/MovementOwnership.tla) · 98 | One movement, two recommendations, three generations. Track pinned versions, approvals and automatic or manual owners. | Approval is current and retained. Manual owners agree with approvals. At most one owner exists. | `DuplicateOwnership` adds a manual owner over an automatic one, violating `Exclusive`. | [PayoutRecommendations.approve](../src/main/java/com/verity/matching/PayoutRecommendations.java). Locate contention between competing approvals. |
| [AllocationRelease](../verify/formal/AllocationRelease.tla) · 11 | Start with one approved manual claim. Two generations, one pin, one release flag and possible automatic reacquisition. | Release requires the current generation. Approval history survives. Active ownership stays exclusive. | `StaleActiveClaim` retains the manual owner through release. Reacquisition violates `Exclusive`. | [PayoutReleases.approve](../src/main/java/com/verity/matching/PayoutReleases.java). Separate historical and active rows. |
| [CompensatingReversal](../verify/formal/CompensatingReversal.tla) · 3 | One original, two competing IDs, one commit of 10 minor units. Track approval, journal ID, debit and credit. | Preserve the original. Approval and journal agree, at most one ID wins and both sides balance. | `MissingReversalCredit` records debit 10 and credit 0, violating `Balanced`. | [ShortfallReversals.approve](../src/main/java/com/verity/matching/ShortfallReversals.java). Verify the original journal link separately. |

**Progress boundary.** Only ReceiptWorker checks eventual completion of accepted events. It assumes weak fairness for claiming each eligible event and finishing each worker's claim, plus a finite crash budget. A capture replay uses another delivery ID sharing one economic key. Same-ID HTTP retries, durable response delivery and latency bounds need separate evidence. All configurations disable deadlock checking. The other five specifications permit indefinite stuttering and establish no eventual review, posting or reacquisition. MovementOwnership ends at approval. AllocationRelease starts with a manual owner. Testing these two abstractions separately leaves their composition to the [PostgreSQL integration suite](../src/test/java/com/verity/VerityPostgresIT.java).

**Owner exercise, pending.** Predict the shortest dual-owner trace in each ownership model. Compare the TLC logs with `migratedManualOwnershipIsReleasedAndReacquiredByIndependentWorkers`. Explain why a retry can read a historical approval without restoring ownership. In a scratch copy, change the crash budget and explain which assumption would fail if crashes could continue forever.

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

## Diagnose a failed acknowledgment

Trace EventController.accept, Receipts.accept and ObservationSpool.observe. Explain how SQLSTATE 57P01 can produce a rollback exception and why changing an event identity on retry risks a second effect. Compare trials 89 and 91. Identify which clocks include backoff and which omit admission waiting. Exercise on a disposable copy of trial 91 evidence by increasing total_attempts without changing any outcomes. Predict the invariant violated in validate_outage before running it. Explain why a per-item batch commit requires different retry accounting. Owner exercise pending.

## Why would fewer arrivals make a tenant look slower?

Trace TenantPacer.offer in bench/multitenant.py, LedgerWorker's WAITING branch and the dependency timestamps in bench/tenant_evidence.py. Using trials 89 and 97, derive the two batch intervals from 360 / 3650 and the configured rates. Predict the effect of moving one required parent into the next batch. Build a tiny two-event simulator, then explain which time a customer sees and which delays a scheduler can affect. Why would subtracting marginal p95 values instead of recomputing each interval be wrong? Owner exercise pending.

### Defend the saturation trial

Trace the SHARE barrier in scripts/run-container-workload.ps1, then the retry loop in bench/run.py. Derive 3,670 attempts from the [trial](evidence/2026-12-14-pressure-123.json). Explain why HTTP rejection time cannot substitute for successful pool acquisition time. Change one replay count in a private copy and predict which check in bench/tenant_evidence.py fails. Explain why an ownership digest matters even when all journals balance.

### Defend the rebuild

Run verify/rebuild_compare.py as a module following the [candidate procedure](RELEASE-CANDIDATE.md). Explain how identical nested hashes can produce a different Spring Boot artifact. Trace a resource lookup and predict how classpath order could matter even with unique class names. In a disposable copy, change one library byte and show why the verifier must reject the result. Explain which release claims need fresh evidence and why signing with a temporary key cannot authorize deployment.
