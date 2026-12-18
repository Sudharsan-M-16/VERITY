# V2.1 admission measurements

## Decision

Keep the fresh-site defaults at **256/128 shared and 64/32 per initial tenant**. On this host the tenant limits bounded the burst, kept the smaller tenant moving and slowed the dominant client. The shared gate did not bind in combined mode. Use the [operator guide](../PERSISTENT-DEPLOYMENT.md#v21-on-the-qualified-host) to inspect installed policy. Existing settings, including disabled limits, survive upgrade. This experiment does not select an optimal production threshold.

## Check the offered load first

[The paced record](admission-paced.json) contains each trial's source, image identities, trace hashes, clock, active spans, request counts, queue samples, reviewer observations, resources and independent checks. All twelve successful trials used clean harness `4406f14b63f6b45c006891aadf2bc7ecbb940fe7`. One workload per fresh project. Windows 11 10.0.26300 on i7-13620H (10 cores, 16 logical), 33,172,468 KiB physical RAM, native Python 3.12.4 and PowerShell 7.4.13. FedoraLinux-42 WSL, 15,806 MiB guest RAM, Docker 29.5.3, Linux amd64. Every run checked Windows disk, available Windows and WSL memory, free port 59031, empty running-container set and unused subnet. No production traffic.

- Seed 81, 1,000 synthetic payments split 900/100. Each trial had 3,290 and 360 source events. Baseline warm-up was a five-event golden check with replay. Twelve extra proposals on separate references used 24 other source events. Exclude these from rate numerators. They contribute to database and resource measurements.
- One API, two workers, joined claim layout, worker batch eight, 100 ms poll, eight clients split evenly. One signed event per HTTP call, HMAC-SHA256. Both tenants start at a barrier. Fixed budgets 270.411 and 29.589 first offers/s, no catch-up. Closed-loop clients share each tenant's budget. They wait for HTTP and receipt recording. A recognized queue 429 waits at least two seconds before a signed retry of unchanged evidence, at most 30 retries per event. Unknown outcomes cannot enter this retry path.
- The client recorded a first-offer timestamp, attempt start and finish, and response code per attempt. `validate_offers` verified 44,534 attempts, including 734 refusals, all 43,800 first offers with exactly one terminal 202 each, no missing or early retries, valid elapsed windows and no over-budget stream. Measured first-offer windows overlapped for 12.247–23.737 seconds. The clock resolution was 100 ns. The 300/s budget was never an observed sustained rate.
- Actual median first-offer rates for the dominant/small tenant, using (N−1) over each first-to-last span, were 201.19/29.26 disabled, 81.22/16.33 shared, 52.44/29.31 per tenant and 49.31/29.31 combined. In the same order the dominant client's median accumulated receipt-recording times were 14.99, 15.12, 12.16 and 11.49 seconds. This observer is part of the measured client. It can overlap in-flight requests.
- Aggregate offered attempts/s and accepted unique events/s use the union of the overlapping client windows, including retries. Durably completed events/s uses the database interval from earliest receipt to latest DONE timestamp for the same 3,650-event prefix. Receipt and completion timestamps are observed inside transactions. Window endpoints can differ slightly. PostgreSQL had fsync and synchronous commit on, and each stopped volume was verified via an isolated read-only source mount.

## Comparison

Three runs per policy, in forward, reverse and rotated order. Values are medians of the three trial values except the displayed min–max ranges, counts and maxima. Rates in events or attempts per second. Queue and age are sampled READY and RETRY work across both tenants. A count at a review probe can exceed the roughly one-second sampler's peak. In this workload two tenants capped at 64 each could reach at most 128 queued items, below the shared stop at 256. The largest sampled combined peak was 64. The shared row still incurred a lookup and lock. The difference between the tenant and combined arms cannot establish a benefit from the shared cutoff.

| Policy | Offered | Accepted | Durable | Durable range | 429 / attempts | Median sampled peak | Largest sampled age (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Disabled | 222.866 | 222.866 | 105.224 | 72.059–164.529 | 0 / 10,950 | 2,096 | 33.528 |
| Shared | 91.617 | 89.990 | 89.203 | 79.524–132.152 | 150 / 11,100 | 243 | 3.947 |
| Tenant | 59.690 | 58.176 | 58.000 | 56.601–61.005 | 280 / 11,230 | 62 | 0.426 |
| Combined | 56.198 | 54.700 | 54.728 | 53.263–56.483 | 304 / 11,254 | 60 | 0.636 |

The offered rates above were unequal. Closed-loop clients waited after refusals, so gated completion tracked arrivals. These trials measure client behavior under pressure. They do not isolate processing capacity at equal load. The [functional check](../review-closure/RESULTS.md) exercises both gates with smaller thresholds.

Each latency cell gives **p50 / p95 / p99 in ms**, medians of within-run percentiles. Admission is initial offer through final receipt, including any two-second waits but excluding pre-offer pacing. Individual attempt latency is in the JSON. Completion is elapsed database receipt to DONE including prerequisite waits. Client samples use nearest rank and database samples use continuous percentiles.

| Policy | Tenant | Admission | Completion | 429 total | Median DONE by 5 s | Median last DONE (s) |
|---|---|---:|---:|---:|---:|---:|
| Disabled | Dominant | 14 / 22 / 30 | 12,088 / 17,882 / 18,278 | 0 | 456 | 34.69 |
| Disabled | Small | 14 / 23 / 36 | 8,466 / 14,829 / 15,126 | 0 | 73 | 27.48 |
| Shared | Dominant | 15 / 25 / 93 | 873 / 1,715 / 1,980 | 86 | 473 | 40.92 |
| Shared | Small | 16 / 2,024 / 2,032 | 778 / 1,763 / 2,354 | 64 | 77 | 22.23 |
| Tenant | Dominant | 11 / 21 / 2,028 | 228 / 371 / 428 | 280 | 213 | 62.93 |
| Tenant | Small | 11 / 20 / 27 | 77 / 406 / 605 | 0 | 146 | 12.30 |
| Combined | Dominant | 11 / 21 / 2,029 | 248 / 390 / 724 | 304 | 208 | 66.69 |
| Combined | Small | 11 / 25 / 34 | 77 / 457 / 634 | 0 | 145 | 12.27 |

## Contention, reviews and resources

| Policy | Work insert / gate lookup (ms) | Insert lock samples / snapshots | Nonempty pre-review samples | Approval p50 / p95 / p99 (ms) | DB peak CPU % / MiB | API peak CPU % / MiB | Median WAL MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Disabled | 0.2393 / 0.0215 | 0 / 106 | 36 / 36 | 138.6 / 280.7 / 294.8 | 98.07 / 159.0 | 54.59 / 405.6 | 46.79 |
| Shared | 0.7829 / 0.3238 | 9 / 111 | 32 / 36 | 112.0 / 271.5 / 375.9 | 109.09 / 127.3 | 49.25 / 419.7 | 46.85 |
| Tenant | 0.3790 / 0.0698 | 0 / 169 | 33 / 36 | 66.8 / 160.0 / 166.8 | 45.00 / 126.6 | 55.58 / 414.4 | 47.44 |
| Combined | 0.5444 / 0.0833 | 0 / 176 | 30 / 36 | 67.5 / 157.1 / 181.1 | 78.65 / 123.0 | 56.18 / 394.3 | 47.52 |

- The database trigger locks the shared row before the tenant row, then checks capped READY/RETRY counts. SQL numbers are medians of run means from nested statement statistics. Work inserts include trigger time. Adding the two columns would count part of the path twice. Each run reported 3,674 work inserts including 24 proposal-support events. Disabled still executes the trigger lookup. The nine shared-only insert observations coincided with eight transaction-ID waits and one tuple wait in the samples. Advisory locks were also visible in every mode. No deadlocks were recorded. These observations identify contention without measuring cumulative wait time or proving other modes are lock-free.
- The gate lookup and shared depth query cost more during overlapping ingress. The queue often drained while clients backed off. The dominant tenant's combined admission p99 of about two seconds, compared with individual attempt p99 near 25 ms, makes the retry policy a substantial part of this result. Removing the shared lock or shortening the wait would change enforcement or retry semantics. The shared and disabled durable ranges overlap, and the client is closed-loop. No isolated causal overhead percentage, production throughput limit or index rewrite follows from these samples.
- 144 separate-maker reviews succeeded. The 131 reviews in the table were preceded by a nonempty READY/RETRY count. The reviews measured HTTP through response including password verification. Percentiles use pooled nearest ranks on this subset. The cases had different references from incoming work. This measures approval during observed backlog, not continuous same-payment contention. The raw record also contains the all-review distribution for each run.
- DB and API values are maxima across two or three Docker observations per run. Each worker stayed within **observed** maxima of 17.09% CPU and 307.7 MiB. Docker CPU can exceed 100% on multiple cores. Temporary bytes increased by 10,289,152 per run. Resource snapshots can miss spikes. WAL and database counters include verification traffic.
- On a read-only copy of the drained combined trial 4 (3,679 work rows), `EXPLAIN (ANALYZE, BUFFERS)` selected `work_admission_depth` at both bounds (257 and 65). Both returned zero qualifying rows. The tiny three-row policy table used a sequential scan, sort and row lock. The joined worker used a bitmap combination of admission, retry and waiting indexes. Locking statements used plain `EXPLAIN`. Those are plans on a drained copy, with no throughput inference. The runtime role lacked permission to configure limits, update policy directly, update source rows or delete journals. The first plan collection stopped at WSL resolution of a Windows linked-worktree path. The successful one used the trial's source record and checked both SQL and worker source hashes against the Windows checkout.

All 12 workloads matched the independently rebuilt benchmark oracle and exact per-tenant projections (1,000 payments, 200 payouts and 2,450 journals per workload). All eight invariant queries returned zero each time. The retained post-drain challenges checked concurrent duplicate identity, conflicting redelivery, foreign tenant refusal and unchanged tables. Both tenants made progress in the first five seconds of every run. The expected per-tenant exports and durable ownership fingerprints agreed. The separate lifecycle oracle covers additional invalid histories.

## Preserve the previous experiments

[Original measurements](admission.json) retain the driver and exact per-workload checkout separately. Regular trials 1–12 used two workers and the original PostgreSQL image (`12d7bf9…`). Durably completed medians were 70.919, 70.909, 70.989 and 70.834/s in table order, with no 429s. Trial 17 used the updated database and combined limits, 70.966/s. All still used the original clock. [A 64-sample timing probe](pacing-clocks.json) at `09b4b39` showed Windows Python 3.12.4 monotonic ticks of 15.625 ms, longer than the dominant tenant's target interval. Without HTTP it delivered 64.08 and 21.34 first offers/s against budgets of 270.41 and 29.59. The corrected counter delivered 246.63 and 29.28/s in that timing probe. The earlier trials remain evidence of correct outcomes under their actual arrivals. They cannot establish full-budget or saturation behavior.

Trials 13–16 used one 500 ms poll worker and the original database. Durable rates were 39.992, 41.884, 36.166 and 36.800/s respectively, with sampled queue peaks 1,733, 256, 82 and 85. Keep these single constrained trials separate from both two-worker groups. All 29 completed trials had identical tenant-specific financial and movement ownership fingerprints. The [historical 100,000-payment study](../RESEARCH.md) used `1d6311b` and different inputs. Repeating it would not isolate the tenant gate or address the timing limitation. No comparable large-scale or field claim is made here.

## Reproduce the corrected comparison

Use an isolated full checkout of the harness revision above with both local images verified, PowerShell 7 and Fedora Docker. Confirm no running stacks. Create a fresh input directory and fresh evidence name. Reserve port 59031 and twelve unused, non-overlapping subnets. Substitute an available first index after checking the host. The example groups three alternating rounds. To reproduce the actual order use two forward/reverse rounds and one separate invocation with `--trials 1 --modes tenant disabled combined shared` on different unused networks.

```powershell
python -B bench/generate.py .local/input81 --payments 1000 --seed 81 --batch-size 5 --tenant-topology dominant
$app = 'd08752a3392787b9a8990030877f551ee0927957'
$image = 'sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7'
$db = 'sha256:615d208f870793830d88c44b88fd39bf1aefc169857f373aba8cb688e8abf6b4'
python -B -u -m bench.admission_trials --input .local/input81 --revision $app --image $image --database-image $db --trials 3 --first-subnet 81 --name v21-repeat-local
```

Run `python3 -B -m bench.admission_evidence RUN .local/input81` under Fedora for each stopped trial's evidence directory in its log, one at a time. It verifies attempt traces, configured admission policy, counts, projections and timing using a copy of the original database. Raw test material stays private. The input SHA-256 is `a977f20bd7f28346c84abd1e6068e16a3b6c843b0407a17740e105d84d836b2b` and the label SHA-256 is `48599a96a63e829721897751e9c0dd4712f8b35ac452799cbecdd634690d3c1c`.

The actual first command used `.local/v21/input81`, `--trials 2 --first-subnet 232 --name v21-paced`. Six workloads passed. A TCP connect timed out in the seventh trial's post-drain rejection probe, before an HTTP result. There was no container OOM or restart. All 71 logged database errors were admission pauses. The cause of the connect timeout remains undetermined. Keep `verity-check-e5379a4c36` and its incomplete report excluded. The two missing workloads used `--trials 1 --first-subnet 149 --name v21-resume2 --modes shared disabled`. Round three used `--trials 1 --first-subnet 151 --name v21-paced3 --modes tenant disabled combined shared`. Both resumed commands and all 12 reducers exited 0. No timeout or check was relaxed. Earlier Basic-authentication pilots, an interrupted fifth setup and a blocked preflight on the earlier backlog run remain outside the scored series.
