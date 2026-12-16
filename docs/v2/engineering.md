# V2 engineering record

This branch is a local, synthetic INR evaluation from `592048054b42455322231d1e7dc6c21722f4af31`. The [commercial verification](../product/verification.md), [recovery evidence](../evidence/persistent-site.md) and [historical workloads](../RESEARCH.md) remain attributed to their own builds. No license decision, public prerelease, provider integration, live funds or production assurance is part of this work.

## Local qualification decision

**VERIFIED_LOCALLY for the V2 synthetic INR evaluation.** The final replay, regression and evidence comparison are complete. V2 has no hosted CI run, independent acceptance, production operation or release authorization. The [remaining decisions](../RESIDUAL-WORK.md) include supplier assurance and independent reviews. No provider format, license or market demand is assumed.

| What was checked | Exact revision | Result |
|---|---|---|
| Application including migrations V24–V26 | `f474653d771c37c63e9aa036ed363a9fa93afe9d` | 12 Java unit and 62 real PostgreSQL integration tests passed. Durability and storage interruption passed. |
| Node suites and API contract mapping in a clean clone | `61747a74f04f580620ab3018898d248d06753ff9` | 14 Node tests passed and 63 operations matched. The mapping checks the contract against the implementation. |
| Final site controller and signed client | `acefe3880ee55813fd875183e02cab87568668e9` | Fresh install, bounded admission, replay, backup, restore and incompatible rollback refusal. Earlier upgrade and browser revisions are recorded separately. |
| Offline files, browser harness and final Python suite | `c7f831512f3375a7bcbd9532317e6a34d63f9de6` | 135 Python tests passed in a fresh local clone. The corrected CSV passed at both workflow widths. |
| Reconciled evidence | `6b91728c233a525bb81efa1fbcf64deb94f6a50d` | [Qualification record](qualification.json), [inventory](f474653-bom.json), [offline checks](offline-browser.json), screenshot and six synthetic exports. |

**223 distinct tests passed, zero failures, errors or skips in the applicable final suites.** This is a consolidated count. Comparing Git trees through `c7f8315` showed no change to application sources, Maven inputs, database configuration or the Java harness after `f474653`. Console inputs, Node suites and API contracts are unchanged since `61747a7`. Only the standalone replay and its browser checks changed after `acefe38`. Site and monitoring tests had changed since the initial Python run, so the complete Python suite ran again. Neither the browser observations nor the additional checks below count as unit tests. The previous 190 local and 176 hosted results describe the commercial candidate.

The [six bounded models and six expected counterexamples](../product/evidence/a963029-regression.json) are retained from `8cdbef8f0879e473892d05ec41bd96e1a2a9837b`. Both `verify/formal` and the TLC driver are byte-identical. Those models do not establish queue fairness, the new admission thresholds or the new debit policy. The PostgreSQL tests and site exercises cover these cases within their measured limits.

## Try the offline review

Open [demo/index.html](../../demo/index.html) locally with its three sibling files. If using the ZIP, extract the entire folder first. No installation, account or network is required. This is a read-only replay of the [synthetic scenario](../../src/test/resources/settlement-lifecycle.json). Only the persistent service can post, authenticate or approve.

![Closing review showing the two bank credits and twenty-rupee processing fee](opening-1024.png)

1. Select **SET-101**. Inspect the ₹1,000 gross capture, ₹20 fee and the two bank credits of ₹620 and ₹360. Follow the source rows into **Journal**.
2. Select **SET-103**. Switch from **Closing review** to **Late evidence** to see why a missing bank movement later matches. **SET-104** demonstrates why candidate movements alone cannot settle a payout.
3. Use **Guide** to investigate **PAY-105**. Check **History** and the two linked returns. Excess exposure falls from ₹1,000 to ₹0.01 and finally zero while the order comparison stays unchanged.
4. Open **Report** and export all decisions. The CSV records integer paise. An absent capture leaves the expected net and dependent delta blank, even with a zero processor subtotal. An actual zero remains numeric. A missing bank total is also blank.

The review uses checked observations from PostgreSQL. The Python checker rebuilds expected postings, balances, ownership and decisions from the source rows. It matches the browser data byte for byte. Of 47 deliveries, 45 distinct receipts remain after an identical retry and a conflicting redelivery. Snapshot totals are cumulative.

| Snapshot | Receipts | Journals | Payments | Payouts | Active ownership links |
|---|---:|---:|---:|---:|---:|
| Closing review | 32 | 16 | 8 | 7 | 6 |
| Late evidence | 42 | 24 | 8 | 8 | 11 |
| Dispute resolution | 45 | 25 | 8 | 8 | 6 |

### Check the retained evidence

Run these commands from the checkout root with Python 3.12. They require no site secrets, database or install. The [observations](lifecycle-observed.json) are the actual synthetic exports from `full-f474653`. All four checkers passed against the retained copies. The commands are read-only. Do not pass `--write`.

```powershell
python -B -m verify.compare_lifecycle docs/v2/lifecycle-observed.json
python -B -m verify.review_demo docs/v2/lifecycle-observed.json
python -B -m verify.governance_mutations docs/v2
python -B -m verify.check_historical_fixtures docs/v2/historical-integrity-fixture.json docs/v2/historical-run-fixture.json --window docs/v2/historical-window-fixture.json
```

The last two checks validate allocation release and reacquisition, a linked accounting reversal, two historical reports, a raw-evidence run and three scoped payout totals. Ten deliberate corruptions of exported evidence were detected. Separately, at `d8f48bb26894f71e8d7ef5c93c04be174dd45400`, [two isolated Java mutations](../../verify/application_mutation.py) reversed the direction of the fee journal or missed overlapping debits. The source-based comparison rejected both for the intended reason. These were different experiments. The earlier benchmark oracle still has its original scope.

### Browser coverage

The offline command `node verify/review-demo.cjs` used the existing Playwright and axe tools with Chromium 159.0.8154.6 in offline mode. It checked six opening widths from 320 to 1920 CSS pixels and workflows at 360 and 1280. All 18 views passed with zero axe violations, zero incomplete results and no external requests. The run checked navigation, focus, filters, evidence, review history, journal entries and CSV contents. All 14 recorded image hashes matched. See [browser results](offline-browser.json).

On the signed service, Chromium 148.0.7778.96 exercised 13 workflows, 149 layouts and 83 axe scans. The three additional dispute stages each covered 20 layouts and eight scans. All 203 recorded screenshots matched their hashes. No violations were reported. Axe left contrast for human inspection in 44 main and nine dispute scans. Some screens recur. The browser used real operator login, a second tenant, distinct reviewers and a stale-tab 409. HTTP 401, 403 and 503 presentation in the main journey used controlled responses. The separate storage interruption produced an actual 503. These automated observations cannot certify accessibility or independent review.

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

## Integrated service results

The [operator procedure](../PERSISTENT-DEPLOYMENT.md#v2-rehearsal) uses the V2 trust store explicitly. Both sites were stopped and disarmed after the exercises. Their data, private trust material and backup sets stay on the operator host. The [manifest](qualification.json) records exact revisions, command lines, private log hashes and results. Private log names are relative to the ignored `.local/v2/` directory. Restore identifiers are omitted. A file checksum establishes consistency only.

### Financial regression and upgrade

- The full regression used the PostgreSQL 18.7 image in the reproduction example above with the command recorded under `regression.java`. It used cached Maven dependencies, three active JVM processors and a 512 MiB heap limit. The durable run verified 73 source events, 20 payment projections, 49 journals, four payouts and eight SQL checks with zero violations. It returned `503 STORAGE_UNAVAILABLE` during interruption, recovered the accepted reconciliation run and retained receipt identities and effects after restart. The canonical financial digest was `bedaadbb3e221aea452bd9f0b7b7dd3b3645a5d3dec05f4cc913b99415b1f435`.
- Willow began on the commercial image. The V2 upgrade took a paired backup before changing the application pin and running migrations. The pre/post read-only snapshots matched on all 196 receipts, 196 work items, 196 economic facts, 116 journals, 232 journal lines, 158 payout decisions, 87 ownership rows and five grants. All 114 prior payment decisions matched. One new decision flagged the excess on PAY-105. The pre-upgrade report and CSV fingerprint remained `e8461e99dfb32d41c9a1ec1c32daac84e0aaa444d53276f5e7dd6c2976da6ce2`.
- The signed PAY-105 sequence preserved the open case through the last paisa. Repeating resolution returned all seven original receipts, zero new receipts and the same 12 lines. Distinct operator accounts exercised grant revocation, signing key overlap and retirement, MFA, shared sessions and logout. Stale and competing approvals returned 409. A late bank movement produced ambiguity. The shortfall example posted and compensated ten paise with a linked journal.
- The source was stopped for two isolated, same-host identity and financial restores. The commercial pair matched 44 financial and 101 identity tables. V2 matched 45 and 101. Both restored five enabled operators and reproduced the earlier fingerprint. Each passed eight zero-violation checks before and after five fresh signed deliveries and five duplicate replays. Each produced three journals, ₹980 in bank credits, a ₹20 fee and zero processor receivable. One V2 recovery delivery required a pressure retry. After restart the source reproduced three historical monitoring samples and its original financial and identity state. These checks establish neither off-host recovery nor a database downgrade path.

### Queue and monitoring

Willow held an ordinary processing lock while four receipts were queued. Both API peers refused the next new delivery with 429 and a two-second retry instruction. An acknowledged replay still returned 200. Monitoring observed two contended items after 22.12 seconds and cleared the signal 16.1 seconds after release. All five receipts completed with five verified replays and three journals. These are polling observations.

A fresh V2 install at Ash validated twice. With the tenant stop/resume set to 4/1, the 186-event product sample encountered 41 pressure responses. The signed client retried only recognized refusals. All 186 completed, all 186 repeats matched, and the oracle checked 36 payments, 36 payouts, 109 journals and 218 lines. Eight SQL checks found no violations. The command took 98.52 seconds including readiness, waiting, replay and verification. The separate five-event smoke sample explains the 191 accepts and 191 duplicate responses in telemetry. A sampled queue depth of zero did not capture the short peaks. The pressure alert fired and later cleared. This is a bounded functional test, not sustained throughput or an SLA.

The incompatible commercial rollback failed as required with exit 1. Subsequent health, replay, smoke and audit passed. Both sites ended with the temporary admission limits disabled and no queued, retrying or prerequisite-waiting work in the final check. Both patched and fallback monitoring fixtures observed 14 completions, one adjustment, eight dashboard panels and denied auditor scraping. Promtool validated nine rules and the alert fixtures. External incident routing remains untested.

### Packaging and limits

The local build and provenance commands ran in a clean `61747a7` clone targeting `f474653`. The [V2 inventory](f474653-bom.json) lists 219 components. Its component array equals the previous commercial inventory, including all 79 nested library hashes. The Windows test JAR matches those libraries and the checkout's ten console resources and 26 migrations. Its archive hash differs from the Linux image JAR. Full byte equivalence is not claimed. The policy accepted two cases and rejected six. The local Ed25519 rehearsal accepted the enrolled identity and rejected an unknown signer and a modified inventory. The operating trust store was explicitly enrolled for this rehearsal. This cannot resolve supplier findings or authorize production.

### Corrections retained in the evidence

| First observation | Correction and final check |
|---|---|
| A delivery-order example put a refund before the capture in source time. | Preserved the invalid chronology as a rejection case. Valid histories use separate source and arrival times. |
| Upgrade refresh created a fifth payout decision in a four-decision fixture. | `28d3ee4` limits refresh to affected payments. The regression and populated upgrade preserved payout history. |
| Repeating queue settings reopened admission partway through drainage. | `f474653` preserves the pause. The PostgreSQL test passes. |
| The first clean Python suite at `61747a7` passed 124 of 125. A monitoring test still expected the previous dashboard hash. | `b25d209` checks both versions and the new gauges. Both monitoring profiles and the final 135-test Python suite passed. |
| The site selector tests initially had three errors. The signed demo client later stopped on a temporary pressure refusal. | `3c07ba2` isolates V2 trust. `acefe38` retries the refused row with a fresh signature and bounded attempts. Live retry and replay succeeded. |
| Offline scanner preloading tried to fetch a local stylesheet under the page policy. A later CSV check found that PAY-106 exported unknown expected settlement as zero. | Scan the rendered DOM without a second stylesheet request, retaining the page policy. `c7f8315` separates the raw subtotal from the expected net and verifies blank, negative and known zero cells. |
| A temporary interruption stopped the first Willow session. | Reconnected to the same site and checked history before the upgrade. Stop records and private failure logs are retained. |

[Owner handoff](../STATUS.md) · [Evidence ledger](qualification.json) · [Remaining decisions](../RESIDUAL-WORK.md)
