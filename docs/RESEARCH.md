# Research evidence by application revision

## V2 admission and recovery evidence

The [controlled 64-event comparison](v2/engineering.md#controlled-burst-and-recovery) isolates the effect of configured limits on backlog and the second tenant. The [signed two-peer pressure drill and 186-event sample](v2/engineering.md#queue-and-monitoring) also checked retry instructions, monitoring and preservation of admitted work. These functional experiments do not estimate sustained capacity. No historical throughput is assigned to V2.

## Commercial console and tenant reads

The [commercial measurements](product/performance.md) compare the `3630245` and `a963029` applications on separate signed local sites with the same synthetic cohort. The new shell improved the initial layout-shift result and increased the transferred bytes. Read samples involve one and four clients, not sustained writes. The [PostgreSQL comparison](product/evidence/a963029-queries.json) uses both sets of SQL on one snapshot, with two warmups and twelve measured rounds. These short trials establish neither a maximum tenant size nor a production latency budget.

The earlier studies below retain their own revisions, failures, resource constraints, methods and populations. In particular the 100,000-payment result with 365,000 source events, 245,000 journals and 20,000 payouts belongs to `1d6311b`. Admission and durable completion are different rates. No commercial artifact was assigned its throughput. The optional million-payment trial remains outside this run.

## Persistence and monitoring on one host

The [persistent runs](evidence/persistent-site.md) tested application 3630245 with dedicated identity storage and two APIs. Four isolated restores from three paired backups agreed on 44 financial and 101 identity tables before new activity. One pair was restored twice. These runs share one host and fixtures. They do not estimate a failure probability or independent-host RPO.

The first monitoring comparison used the evaluation timestamp of a derived vector. It could miss a change in the underlying observation. The corrected test records three raw sample timestamps and checks them at the original evaluation instant. An interrupted alert run exposed a partial startup after WSL resumed. A subsequent run with explicit startup and bounded foreground supervision observed identity alarm firing after 72.2 seconds of polling. The recorded 12 seconds to clear began after readiness. No production notification was attempted.

## Pressure and failover on 3630245

In the [clean trial](evidence/3630245-recovery.json) the seed-52 dominant mix targeted 50 events/s using 16 clients and two workers. All six pool slots were occupied. Ten HTTP 503 responses preceded ten verified retries. The two tenants completed 3,290 and 360 unique events. The oracle matched 2,450 journals and 200 payouts. Aggregate first receipt through last completion was 33.367 events/s. WAL grew by 44,808,851 bytes on the measured counter and temporary writes were 10,207,232 bytes. The earlier dirty trial failed collection and is excluded. One forced saturation run cannot estimate steady capacity or a scheduler effect.

The separate physical drill observed 5.397 seconds for fencing and promotion and 13.778 through verified posting. These timings overlap. Do not add them or extrapolate to independent hosts. Historical 100k measurements remain on 1d6311b.

## Financial smoke on fa79a57

Can the rebuilt application recover its financial state and reproduce the known seed 81 result? The [local observation](evidence/fa79a57-financial.json) used 20 synthetic payments, five per payout. A single closed-loop client sent one event per request. Two workers used a batch size of one. PostgreSQL 18.7 used READ COMMITTED, fsync and synchronous commit. The [input generator and independent replay](../verify/financial_reproduction.py) bind the comparison to the input and label hashes.

| Clock or result | Observation | Interpretation |
|---|---|---|
| HTTP admission | 73 events in 6.025 s, 12.116/s | The client waited for each response before sending the next event. |
| Receipt latency | p50 79.888 ms, p95 100.743 ms, p99 225.260 ms | Nearest ranks from 73 [individual observations](evidence/fa79a57-smoke/receipt-latency-ns.txt). At this size p99 is the maximum. |
| Terminal state and verification | Terminal observed at 6.553 s, comparison complete at 6.946 s | Measured from the same start. The terminal observation includes polling delay. |
| Payout decision | p95 1,533.415 ms after first receipt, 84.178 ms after last receipt | [PostgreSQL interpolation](../verify/workload-metrics.sql) over just four payouts. The earlier clock includes time waiting for later source evidence. |
| Expected and observed state | 20 payment projections, 49 journals, four payouts | The 150-paise deficit on `bench-81-1` accounts for all outstanding processor receivables. |

The storage interruption returned HTTP 503. Original receipts and effects were preserved and the accepted reconciliation run finished on recovery. Run `python -m verify.financial_reproduction` to reconstruct the independent expectation and compare the retained PostgreSQL observations. It recomputes the receipt percentiles offline. It cannot reproduce elapsed times, a live outage or the separate [browser and restore trials](RELEASE-CANDIDATE.md#what-was-executed).

This is one correctness sample. Its client concurrency, batches, workload size and polling make a speed comparison with the historical [Enterprise 100k trial](#enterprise-100k-qualification--2026-12-12) inappropriate. The million-payment stretch run remains deferred pending headroom for the host, WSL memory, WAL, temporary files, verification spools and run time.

## Bounded connection pressure at d6a88b6

[Trial 123](evidence/2026-12-14-pressure-123.json) used seed 52, 1,000 payments and a 50 unique-event/s target. The first attempt (11d8b98) failed at startup with sealed Hikari configuration when overriding the pool. At 88e729b six writers blocked, but the five-second HTTP deadline expired during the six-second barrier and an open input generator caused Windows cleanup failure. d6a88b6 closes the generator and gives fault requests a bounded 12-second deadline. The final trial kept the application defaults. No acceptance or worker transaction changed.

After 363 completed events, a SHARE lock on source_events blocked six writers out of six API connections, sampled after three seconds. Sixteen clients produced ten HTTP 503 STORAGE_UNAVAILABLE responses (3 and 7 per tenant), 3059.78 to 3089.32 ms end to end. This measures failed acquisition plus request overhead. The configured acquisition timeout was 3000 ms. Successful connection acquisition latency was not instrumented. The code retries the identical payload at most six times with increasing whole-second delay. All ten retried once and replayed the recovered receipt with matching ID. No Retry-After header was asserted.

3,670 trial attempts including rejections and verification replays, 3,650 unique admissions over a first-to-last receipt span of 109.380 s, 3,650 completions in 109.437 s (33.352/s). Both tenants completed (3290 and 360). Maximum combined pending across aligned five-second snapshots was seven, oldest sampled age 5.502 s. Final aggregate drain took 57 ms. Receipt p50/p95/p99 including retries were 64.261/79.904/86.222 and 64.902/81.373/5367.241 ms. The smaller sample has a substantial retry tail. Advisory SQL averaged 2.8312 ms over 2,031 calls including execution time. Five container samples per service saw API peaks of 373.4 MiB and 220.28% CPU. WAL increased 44,853,139 bytes and temporary writes 10,207,232 bytes.

Per-tenant canonical and durable ownership results matched [control 89](evidence/2026-12-13-replay-89.json), including 2,450 journals and 200 payouts. Eight invariant checks returned zero. The 100 and 250 events/s 10k trials use different batch sizes and populations. No capacity comparison or scheduler change follows from this fault test.

Run from a clean checkout with fresh network and log paths. Use the new run directory printed by the wrapper for subsequent checks.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.123.0/24 -HttpPort 58423 -Workers 2 -Clients 16 -WorkerBatch 8 -HttpBatch 1 -PoolPressure -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 *> .local/pressure123.log; exit $LASTEXITCODE
```

```sh
python3 -m bench.tenant_evidence .local/verity-check-2a7d2c2094-workload .local/enterprise-dominant-1k
python -m unittest discover -s verify -p test_tenant_pacing.py
```

# Evaluating correctness, fault tolerance and performance in VERITY

### Paced tenant trials

Clean 3d58718091df47b655f5f5eafb79da2f6c9d3c81, Windows with Fedora WSL, synthetic seed 52, PostgreSQL durability on. Windows reported 7,537,404 KiB free and 181,794,533,376 bytes available on C before the series. Two workers, eight HTTP clients, keyed claims, batches of eight. Two synchronized tenant senders divide the offered event budget proportionally to event count. This is closed-loop pacing with an initial batch per tenant. Client waits reduce realized admission. Each row is one trial, first tenant then second. Completion rate covers first scoped receipt through last durable completion. Tail is time from that tenant's final receipt to its final completion. Percentiles use database receipt and completion timestamps.

| Run | Distribution and target events/s | Admission events/s | Aggregate durable events/s | Receipt to done p95 ms | Tail seconds |
|---|---|---:|---:|---:|---:|
| [71](evidence/2026-12-12-paced-71.json) | Balanced 150 | 72.6 / 72.4 | 145.78 | 251 / 237 | 0.10 / 0.06 |
| [72](evidence/2026-12-12-paced-72.json) | Dominant 150 | 126.5 / 14.9 | 141.12 | 141 / 636 | 0.07 / 0.13 |
| [73](evidence/2026-12-12-paced-73.json) | Dominant 350 | 244.2 / 34.6 | 210.05 | 4044 / 3857 | 4.20 / 3.87 |
| [74](evidence/2026-12-12-paced-74.json) | Dominant 350, one worker killed | 244.2 / 34.6 | 135.32 | 13299 / 11024 | 13.78 / 11.63 |

The smaller tenant completed 94 of 360 events by five seconds in 73 and 78 in 74. At ten seconds it had completed 233 and 162 respectively. Its largest gap between completions was 0.98 s in 74 even though oldest pending age reached 10.59 s. At the observed kill threshold 737 were ready and 575 done including warm-up. Exit 137 was non-OOM. The surviving worker drained both tenants. Monitoring recorded 44.7 to 47.3 MB WAL and only one or two Docker resource samples per trial. Those samples cannot bound peak CPU or memory. The tests show transient saturation and progress for these finite bursts. They establish neither a starvation bound nor a server admission-control guarantee. No long soak, sustained retry storm or performance attribution from single trials.

Recreate inputs once using the generation loop below. From PowerShell 7 run serially with unused subnets. Use each printed evidence directory in the last command. The follow-up collector adds SQL p50/p95/p99 to the read-only progress replay. The retained JSON also includes per-container observed maxima from container-samples.log.

```powershell
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-balanced-1k -NetworkSubnet 10.96.71.0/24 -HttpPort 58371 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 150
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.72.0/24 -HttpPort 58372 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 150
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.73.0/24 -HttpPort 58373 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 350
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.74.0/24 -HttpPort 58374 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 350 -WorkerLoss
wsl -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-622cf7392a-workload .local/enterprise-dominant-1k
```

All eight independent tenant checks used disk-backed state, verified every projection and compared receipt counts and digests. Each trial covered 1,000 payments, 3,650 receipts and 200 payouts. All 32 SQL counts were zero. Both tenant digests repeated across 72?74. Five-second progress is reconstructed from the stopped database, excluding warm-up. Raw trial IDs are in each record.

### Matched collector trials

[Retained measurements](evidence/2026-12-12-probe-pair.json) on clean 4958a36, seed 52, 10,000 payments each. The trial order was probe then control. Both independently matched the same digest across 36,500 events, 2,000 payouts and 24,500 journals, with all eight SQL checks zero per trial.

| Trial | Admission events/s | Durable events/s | Payout p95 seconds | Through verification seconds | Poll SQL total ms |
|---|---:|---:|---:|---:|---:|
| 60 probe | 2226.910 | 252.979 | 122.064 | 149.410 | 151.985 |
| 61 full | 2127.888 | 239.759 | 130.777 | 157.044 | 1066.656 |

PostgreSQL recorded 42 hints (127.946 ms) and one final count (24.039 ms) versus 44 full counts. Payout time starts at the last receipt. Neither polling query spilled at 10k. Total database temporary bytes were 32,186,368 each. The difference in SQL execution time alone cannot explain the wall time gap. One pair leaves ordering and host activity uncontrolled. Keep the probe optional and do not extrapolate to 100k.

Run sequentially from PowerShell after checking port and subnet availability. Substitute the new evidence directories for the two local run IDs. The comparator checked both input orders against retained evidence and rejected four mutations (reused project, worker mismatch, missing control and altered digest).

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/omega-v17-10k -NetworkSubnet 10.96.60.0/24 -HttpPort 58360 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 600 -ProgressProbe
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/omega-v17-10k -NetworkSubnet 10.96.61.0/24 -HttpPort 58361 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 600
python -m bench.compare_polling .local/omega-v17-10k .local/verity-check-59c69908ee-workload .local/verity-check-21558c28d8-workload
```

### Reverse order and spill diagnosis

[Control 62 then probe 63](evidence/2026-12-12-reverse-pair.json) on clean 4903fae4f96bd15ace99fabf4b647bd80dbd249f. Run trial 61 above with subnet 10.96.62.0/24 and port 58362, then trial 60 with 10.96.63.0/24 and 58363. Compare using

```powershell
python -m bench.compare_polling .local/omega-v17-10k .local/verity-check-de8eb15497-workload .local/verity-check-474958c3d9-workload
wsl -d FedoraLinux-42 -- python3 -m bench.replay_profile .local/verity-check-511e665054-workload --spill
```

| Trial | Admission events/s | Durable events/s | Payout p95 seconds | Through verification seconds | Poll SQL total ms |
|---|---:|---:|---:|---:|---:|
| 62 full | 2237.075 | 259.199 | 118.159 | 146.226 | 1083.042 |
| 63 probe | 1219.171 | 194.405 | 155.368 | 192.874 | 209.549 |

Both passed all eight invariants and complete verification. All four 10k digests match. Between pairs only documentation, evidence and the comparison tool changed. Run 62 finished before interruption and run 63 resumed hours later. Windows reported 8,549,776 KiB available before 63. Run 63 reached only 1,532 DONE by the fourth sample including warm-up versus 14,484 in 62. A diagnostic query during 63 saw 58.035 cumulative seconds of advisory lock calls over 960 calls. Sampling and host state were uncontrolled across the interruption. Neither 10k pair spilled in the polling statements. The SQL cost fell both times but the throughput direction reversed. Keep full counting by default.

[Isolated replay](evidence/2026-12-12-spill.json) of the stopped 100k instance preserved its volume read-only and had no network. 1,790,516 temporary blocks at 8,192 bytes across 406 calls explains 14,667,907,072 cumulative bytes. The full status join at 4 MB work_mem with hash multiplier 2 used four hash batches and wrote 4,412 and 4,396 blocks. Raising only replay-session work_mem to 32 MB reduced this to one batch and zero writes, increasing reported hash memory from 7,488 to 29,856 KiB. Both actual two-part hints returned false on the drained clone and wrote zero blocks. These observations isolate the hash spill mechanism. The hint still needs one full count at completion. Avoid multiplying memory across production sessions or claiming a faster financial pipeline from a drained clone.

### Optional collector probe

`-ProgressProbe` is a single-tenant measurement option. It prioritizes scoped quarantine detection and defers counting every DONE receipt while unfinished work exists. Both hints only prevent success. Once the hints are negative the collector still requires the original full count, exact receipt identities, payment projections, oracle and SQL checks. Diagnostics during backlog show a pending sentinel rather than the full status histogram. The default remains full counting.

Run `python3 -m verify.check_progress_probe` in Fedora. The pinned PostgreSQL 18.7 fixture passed eight results covering empty input, a missing work row, READY, WAITING, RETRY, quarantine alongside unfinished work, and both final counts under unrelated prefixes and tenants. The Python suite initially exposed an outdated six-argument test callback. It now asserts that the seventh argument is false on default replay. All 26 tests passed after correction.

## Enterprise 100k qualification · 2026-12-12

**Single local capacity observation on clean 1d6311b7588ad33aa2fe129d1e6f4bc40dd57a18.** The [profile](evidence/2026-12-12-enterprise-100k.json) records the hashes, runtime, complete settings, samples and results. Seed 52, single tenant, two workers and eight clients, concurrent admission with five-event warm-up. Same Windows i7-13620H and Fedora WSL setup as the 1k and 10k profiles. PostgreSQL 18.7 READ COMMITTED, synchronous commit and fsync on. A temporary Windows execution-state request held the machine awake during the script. CPU load at final preflight was 6%, Windows memory available 4,898,964 KiB and C free 196,964,716,544 bytes. No other running Docker workloads were observed. WSL reported 14,958 MiB available. Input event and label hashes independently matched the OMEGA manifest.

| Population or measurement | Observed |
| --- | ---: |
| Payment projections / durable source events / payouts / journals | 100,000 / 365,000 / 20,000 / 245,000 |
| Admission / database completion events per second | 1,455.985 / 228.961 |
| HTTP batch p50 / p95 / p99 ms across 5,704 requests | 279.356 / 567.827 / 1,490.431 |
| Last receipt to final payout p50 / p95 / p99 s | 723.771 / 1,285.192 / 1,333.953 |
| Admission / first-to-last completion span s | 250.689 / 1,594.158 |
| Admission start through terminal observation / canonical verification s | 1,617.470 / 1,619.834 |
| WAL delta / PostgreSQL temporary bytes | 8,171,498,434 / 15,107,362,685 |
| Sampled peak READY / deadlocks / rollback counter delta | 325,671 / 0 / 0 |
| Observed / expected SQLite spool bytes | 126,963,712 / 281,944,064 |

All eight SQL violation counts were zero. Post-run independent disk recomputation took 10.426 s and reproduced the [historical digest](evidence/2026-12-08-v17-100k.md) `112e042b1f98a228d071e673545a7f0589f15a1f47ba7e253d71e3ffc73ad288`. A separate streaming comparison reverified all 100,000 payment projections. Both checks exclude the warm-up. The report clock excludes build, startup, subsequent projection comparison and cleanup. Admission is measured per event while HTTP latency is per request. The trial used compatibility authentication and no standby. No per-request retry count was exported for this non-resume trial.

The database, API and two workers respectively reached sampled highs of 2483.2, 376.2, 291.3 and 303.1 MiB over 62 Docker observations each. The host monitor recorded 83 samples with a minimum 503,128 KiB physical memory available. An additional interactive check saw 491,180 KiB. The stopped volume occupied 4,204,800 KiB using du -sk. The clone database measured 3,188,381,375 bytes including warm-up. Observed storage and memory differ substantially from simple linear estimates. A 1M extrapolation implies roughly 4.5 hours and around 82 GB of WAL generation plus transient I/O. It has no demonstrated memory margin and remains deferred.

### Reproduce and investigate

From a clean copy of the tested revision in PowerShell 7 use a fresh directory or the checksum-verified input. The original run used the latter. Use the later offline evidence helpers after the run. Replace the generated project identifier.

```powershell
python bench/generate.py .local/workload-100k --payments 100000 --seed 52 --batch-size 5
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.96.59.0/24 -HttpPort 58359 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
$p='.local/verity-check-511e665054-workload'
python verify/disk_workload_oracle.py .local/workload-100k "$p/oracle/report.json"
python verify/compare_payments.py .local/workload-100k "$p/oracle/payment-projection.ndjson"
python bench/enterprise_evidence.py $p .local/workload-100k
python -m verify.check_enterprise_evidence $p .local/workload-100k
```

Raw files remain under the run directory, .local/enterprise-100k-59.log and .local/independent-59.log. Host sampling used Get-CimInstance Win32_OperatingSystem and Get-PSDrive C approximately every 20 seconds. The evidence helper rejected eleven altered cases on both the archived 1k and this 100k run, including inconsistent rates and request percentiles. It checks agreement of exported values, without authenticating the trial.

At 53,433 calls advisory lock SQL accumulated 433.883 s, versus 74.159 s for 374,021 claims and 51.071 s for 406 progress queries. Cumulative SQL time can overlap. The long payout delay coexisted with admission far outpacing drain. Neither the aggregate timings nor a single trial isolate a causal effect of lock scope.

In Fedora run `python3 -m bench.replay_profile .local/verity-check-511e665054-workload`. The helper copies the stopped volume read-only into an isolated disposable container and queries the retained pg_stat_statements before a repeated plan comparison. The initial parser failed because PostgreSQL JSON aggregation inserted line breaks. JSONB aggregation fixed framing. [Replay evidence](evidence/2026-12-12-plans.json) attributes 14,667,907,072 temporary block-write bytes to progress SQL. The separate database temp counter has a different observation window. On a fully drained clone four aggregate probes took 112.66–128.96 ms versus 30.97–33.00 ms for unfinished-work existence checks. An existence check alone cannot prove a complete, non-quarantined population. No application throughput improvement follows from this comparison.

## Concurrent tenant progress · 2026-12-12

### Worker interruption under backlog

At 2bf2f8b, repeat dominant 1k with two workers, subnet 10.96.58.0/24, port 58358 and `-WorkerLoss`. See [the configuration, observed exit and financial totals](evidence/2026-12-12-tenant-58.json). The runner rejects one-worker fault injection before creating the fixture. The profile job verified the generated Compose project and service labels before sending SIGKILL to worker 2 by immutable container ID. The preceding queue snapshot had 3,215 READY, 429 DONE and 11 WAITING including the five completed warm-up events. It confirmed exit 137 without OOM. The surviving worker completed the workload. The final recorded database completion followed the host's exit confirmation by about 26.50 s, subject to Windows and guest clock skew. This measures backlog clearance, not time to re-establish redundancy.

Aggregate rate was 114.57 events/s across the common 31.86 s interval. Tenant 01 completed 3,290 events at 103.86 events/s with 27.226 s p95. Tenant 02 completed 360 at 68.59 events/s with 4.686 s p95. Both digests matched run 49, including 2,450 journals and 200 payouts. All 1,000 projections agreed and eight SQL counts were zero. A single termination during backlog does not establish which transaction the victim was executing. Independent reconstruction command in Fedora:

```sh
python3 -m bench.tenant_evidence .local/verity-check-12c6f65a5f-workload .local/enterprise-dominant-1k
```

### Matched worker controls

Worker controls at 3ab1153 used the same inputs and settings with one worker. Application changes since 927090a were confined to the static console. Replay the dominant command below with Workers 1, subnet 10.96.56.0/24, port 58356 and then balanced with 10.96.57.0/24, port 58357. Recheck verity-check-2ade0a0f36 and verity-check-e8bae05e87 respectively. All four canonical digests matched the two-worker controls. The order was balanced 2, dominant 2, dominant 1, balanced 1 with intervening regression checks. One trial per cell is insufficient for statistical conclusions.

| Workers 1 | Aggregate events/s | Tenant 01 / 02 events/s | Tenant 01 / 02 p95 s | Advisory SQL total ms |
| --- | ---: | ---: | ---: | ---: |
| [Dominant](evidence/2026-12-12-tenant-56.json) | 135.27 | 122.47 / 52.89 | 23.006 / 5.645 | 1.980 |
| [Balanced](evidence/2026-12-12-tenant-57.json) | 141.31 | 71.64 / 70.62 | 23.109 / 22.456 | 1.883 |

With one worker the minority finished at 6.81 s, the majority at 26.98 s. Both two-worker observations had higher aggregate rates despite more advisory SQL time. Do not conflate a shorter minority backlog with preferential scheduling. Admission timing, work mix, caches, CPU scheduling and lock waits are not isolated here.

Two clean runs at 927090a, one per distribution. Seed 52, groups of five, four HTTP clients per tenant, two shared workers, 64 events per HTTP batch, worker batches of eight, 100 ms poll, keyed claims, JDBC rewrite, READ COMMITTED, fsync and synchronous commit on. Windows had 7,719,464 KiB available RAM and 200,178,745,344 bytes free before the first trial. WSL reported 14,985 MiB available. The same-host Docker fixture used PostgreSQL 18.7 and the five-event warm-up. Progress below excludes the warm-up. In each run every tenant matched its independently reconstructed canonical state, payout and journal counts and every payment projection. Eight SQL counts were zero per run. Rechecking from the original inputs with stricter monetary validation preserved all four tenant digests.

| Split and tenant | Payments | Events | Journals | Admission events/s | Durable events/s | Event p95 s | Done by 5 / 10 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced 01 | 500 | 1850 | 1250 | 652.0 | 117.0 | 12.812 | 340 / 996 |
| Balanced 02 | 500 | 1800 | 1200 | 592.6 | 115.0 | 12.595 | 338 / 998 |
| Dominant 01 | 900 | 3290 | 2210 | 935.9 | 172.9 | 14.982 | 299 / 1317 |
| Dominant 02 | 100 | 360 | 240 | 354.2 | 61.3 | 4.929 | 311 / 360 |

Durable rates divide each tenant's events by its own first-receipt to last-completion interval. Percentiles use individual receipt-to-DONE durations. Progress windows begin at the earliest workload receipt across both tenants. Aggregate rates use the common window, so never add the two tenant rates. [Balanced](evidence/2026-12-12-tenant-48.json) reached 230.76 events/s and [dominant](evidence/2026-12-12-tenant-49.json) reached 190.78. Normalized advisory SQL took 2.323 s over 534 calls versus 7.059 s over 536 calls. These are cumulative statement times and cannot attribute waiting to a tenant. The minority finished by 5.873 s, with a maximum inter-completion gap near one second. Both tenants progressed in this finite burst. No sustained fairness guarantee follows from two runs.

Reproduce from the repository root using PowerShell 7 with fresh directories and free subnets. Retain the stopped volumes. In Fedora run the evidence commands using each generated project name. The checker reads the original volume read-only into a 512 MiB isolated temporary copy and rejects mismatched populations, checksums or durability settings.

```powershell
foreach ($n in 48,49) {
    $split = if ($n -eq 48) { 'balanced' } else { 'dominant' }
    $dir = ".local/enterprise-$split-1k"
    python bench/generate.py $dir --payments 1000 --seed 52 --batch-size 5 --tenant-topology $split
    ./scripts/run-container-workload.ps1 -InputDirectory $dir -NetworkSubnet "10.96.$n.0/24" -HttpPort (58300+$n) -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 600
}
```

```sh
python3 -m bench.tenant_evidence .local/verity-check-1783624fb6-workload .local/enterprise-balanced-1k
python3 -m bench.tenant_evidence .local/verity-check-2f87893be4-workload .local/enterprise-dominant-1k
```

## Enterprise concurrent admission · December 12, 2026

Clean source `8a5ab3f8051c5ee436c048f6adf38bad1def8851`, Windows 11, i7-13620H, FedoraLinux-42 WSL, Docker, Java 21 application, Python 3.12.4, PostgreSQL 18.7. One single-tenant trial per size, in ascending order. No competing Docker workload at preflight. Windows CPU 2% before both runs, available physical memory 6,099,700 and 4,795,964 KiB respectively. WSL reported 14,918 and 14,880 MiB available. C had over 199 GB free. Power transitions were not instrumented. Admission and workers ran concurrently, READ COMMITTED, fsync and synchronous commit on. [Configurations, checksums, latency distributions and sampled resources](evidence/2026-12-12-enterprise-profiles.json).

| Observation | 1,000 payments | 10,000 payments |
| --- | ---: | ---: |
| Accepted and completed source events | 3,650 | 36,500 |
| Verified journals / payouts | 2,450 / 200 | 24,500 / 2,000 |
| HTTP admission events/s | 1,562.328 | 2,190.349 |
| Completed events/s across database completion span | 191.770 | 254.763 |
| Completion span (s) | 19.033 | 143.271 |
| Observed terminal / oracle verification elapsed (s) | 22.021 / 22.200 | 146.606 / 146.935 |
| HTTP batch receipt p50 / p95 / p99 (ms) | 255.708 / 613.127 / 621.885 | 216.675 / 264.296 / 339.420 |
| Last receipt to final payout p50 / p95 / p99 (s) | 10.437 / 16.857 / 17.152 | 68.743 / 121.602 / 126.368 |
| Profile WAL delta (bytes) | 47,833,217 | 478,781,091 |
| Stopped database volume (du -sk, KiB) | 131,508 | 840,000 |
| Advisory lock calls / cumulative SQL seconds | 535 / 9.166 | 5,346 / 16.849 |

Each independent comparison covered all payment projections, journal outcomes and payout results. All eight SQL counts were zero per run. The five-event demo precedes each workload and appears in queue gauges. Database completion rates use only workload events. HTTP latency describes 58 and 571 requests. Oracle elapsed excludes deployment, subsequent payment projection comparison and shutdown. Docker samples were sparse (one and six per container), so maxima are lower bounds on peaks. No variance estimate from single trials. This is a local compatibility-ingestion workload, without an OIDC browser, standby or external sources.

The 10k run admitted all events in 16.664 s. Five sampled backend waits were advisory locks. The normalized advisory query led cumulative SQL time, followed by payout-decision inserts (32,762 calls, 6.370 s). ReconciliationLock.forTenant uses this query shape. Statement totals can overlap and do not establish a causal speedup from narrower locks. Compare one and two workers with identical inputs before changing ownership serialization.

Linear extrapolation of 10k to 100k suggests roughly 24.5 minutes, 4.79 GB WAL and 8.60 GB total database volume. WAL can be recycled. These are planning estimates with no allowance for nonlinear backlog or host contention. The current 600-second fixture timeout is inappropriate at that scale. Neither 100k nor 1M was run for this revision.

### Reproduce in PowerShell 7

Use a clean checkout of the tested revision with Docker ready in WSL. Generate to fresh directories or use existing checksum-matched inputs. Reserve unused subnets and ports. Run sequentially.

```powershell
python bench/generate.py .local/omega-v17-1k --payments 1000 --seed 52 --batch-size 5
python bench/generate.py .local/omega-v17-10k --payments 10000 --seed 52 --batch-size 5
$settings = @{HttpBatch=64; WorkerBatch=8; Clients=8; Workers=2; ClaimLayout='keyed'; RewriteBatchedInserts=$true; WorkerPollMs=100; ProfileConcurrent=$true; ProfileIntervalSeconds=5; CompletionTimeoutSeconds=600}
./scripts/run-container-workload.ps1 -InputDirectory .local/omega-v17-1k -NetworkSubnet 10.96.43.0/24 -HttpPort 58343 @settings
./scripts/run-container-workload.ps1 -InputDirectory .local/omega-v17-10k -NetworkSubnet 10.96.44.0/24 -HttpPort 58344 @settings
```

The original invocations used existing SHA-256 verified inputs and `.local/v22-pwsh-native/pwsh.exe -NoProfile -File` with the settings expanded. Using the subsequent evidence tools from the repository root, replace the generated run paths as needed.

```powershell
python bench/enterprise_evidence.py .local/verity-check-99d3ac54a5-workload .local/omega-v17-1k
python bench/enterprise_evidence.py .local/verity-check-6e67fe9532-workload .local/omega-v17-10k
python -m verify.check_enterprise_evidence .local/verity-check-99d3ac54a5-workload .local/omega-v17-1k
python -m verify.check_enterprise_evidence .local/verity-check-6e67fe9532-workload .local/omega-v17-10k
```

Both challenge runs rejected all five altered evidence copies. They exercise summary consistency and cannot authenticate the original measurements. Local directories retain the raw samples and counters. For size, mount the stopped project's named verity-db volume read-only at /data in the pinned PostgreSQL image with network disabled and run `du -sk /data`.

### Worker sensitivity at 1,000 payments

Repeat the 1k command above, replacing Workers, subnet third octet and port as listed. [Trial 43](evidence/2026-12-12-enterprise-profiles.json) ran first. The 10k run intervened before [trials 45–47](evidence/2026-12-12-worker-comparison.json). Original sequence and raw run IDs are retained. The tested revisions differ only in documentation and offline reporting tools. All four 1k runs matched canonical SHA-256 `a188245b40f66aa7d0414734da806cd29997848dc78100d87448aeac15817380`. The generator reproduced the original 1k and 10k event and label hashes in fresh directories.

| Subnet / port | Revision | Workers | Durable events/s | Payout p95 s | Advisory SQL ms |
| --- | --- | ---: | ---: | ---: | ---: |
| 43 / 58343 | 8a5ab3f | 2 | 191.770 | 16.857 | 9165.787 |
| 45 / 58345 | 8299d08 | 1 | 137.331 | 24.123 | 1.877 |
| 46 / 58346 | 2492125 | 1 | 135.341 | 24.657 | 1.908 |
| 47 / 58347 | 2492125 | 2 | 233.772 | 13.453 | 3411.417 |

Two observations per configuration yielded mean ± sample standard deviation 136.34 ± 1.41 events/s with one worker and 212.77 ± 29.70 with two. Both two-worker trials completed faster despite higher advisory query times. Do not infer a saturation point, long-run SLO or a benefit from removing locks. Cache state, host load, small sample count and polling phase limit inference. Preflight before trials 45–47 showed 4,367,256 / 3,922,720 / 3,423,912 KiB Windows memory free and CPU load 7 / 2 / 5 percent, at least 200 GB disk available. No tuning defaults changed.

## Abstract

VERITY reconciles synthetic merchant, processor and bank evidence while atomically committing financial effects, audit evidence and work completion. We verified recoverability against process termination and an interrupted database connection, checked the resulting financial state independently at 100,000 payments, and isolated queue drain at 5,000 payments. A narrower queue claim with a full-key prerequisite lookup improved measured two-worker drain throughput by 12.7–18.7% across observed run ranges. Four workers raised throughput and substantially increased tenant-lock waiting. The experiment uses one hot tenant and a bounded, synthetic INR workload.

## Architecture and correctness

Receipt acceptance stores the original evidence and canonical identity, creates work, and commits before the HTTP acknowledgement. A worker claims an eligible queue row with `SKIP LOCKED` and serializes the financial operations for its tenant using a transaction-scoped advisory lock. Posting, canonical effect registration, projections, evidence, and terminal work status commit together. Audit readers use tenant-scoped interfaces. Flyway runs under a separate owner role and the application uses restricted runtime credentials.

The independent workload verifier compares stored receipts, every expected payout, exact payment status and amounts, and normalized journal decompositions with synthetic inputs. SQL checks add ledger balance, economic uniqueness, allocation, work completion and evidence invariants. The [golden matrix](evidence/golden-matrix.md) and [release audit](evidence/core-gates.md) cover financial and failure cases outside the synthetic benchmark distribution.

The bootstrap and migration roles are trusted to install schema and inspect the disposable benchmark. The API enforces actor and tenant scopes for synthetic clients and the runtime database role has bounded grants. Runtime tests cover duplicate receipts, client disconnect, forced worker death before and after commit, server restart, bounded retry and terminal quarantine. PostgreSQL lock release and transaction rollback are part of the failure model. [Recovery evidence](evidence/core-gates.md)

## OMEGA follow-up on the governance and signing build

The seed-52 100,000-payment run reproduced the historical financial digest across 365,000 source receipts, 20,000 payouts and 245,000 journals. HTTP admission reached 1,769.077 events/s and durable completion reached 224.165 events/s, with payout p95 at 1,349.021 seconds. Durable completion was slower than V11 under the recorded settings. Concurrent restore drills and a historical host power transition limit interpretation. The disk-backed oracle checked the expected state and retained observed exports with a sampled peak working set of 28.5 MB. [Run, resources and replay commands](evidence/2026-12-08-v17-100k.md)

At 1,000 payments the counterbalanced claim comparison put joined at 236.175–236.832 durable events/s and keyed at 198.477–234.355. Keyed cumulative claim SQL fell to 0.234–0.311 seconds from 2.107–2.558. All four runs agreed financially. The default remains unchanged. Balanced and dominant two-tenant cases also passed each tenant oracle and all eight SQL checks. The topology comparison used one run per arm and distinct input hashes. [Claim comparison](evidence/2026-12-08-v17-claim-control.md) · [Tenant experiment](evidence/2026-12-08-v17-tenant-topology.md)

## Related mechanisms and hypotheses

PostgreSQL presents `SKIP LOCKED` as suitable for multiple consumers of a queue-like table. The advisory lock protects a business boundary across rows. The earlier transaction comparison tested READ COMMITTED with explicit locking and SERIALIZABLE with bounded whole-transaction retries on small workloads. This experiment kept READ COMMITTED constant. [PostgreSQL locking](https://www.postgresql.org/docs/18/explicit-locking.html) · [Isolation semantics](https://www.postgresql.org/docs/18/transaction-iso.html) · [Local comparison](evidence/2026-12-04-transaction-modes.md)

| Hypothesis | Evidence and remaining question |
| --- | --- |
| Atomic effects and unique economic identities prevent duplicates under the exercised failures | Recovered receipts and rollback tests produced the expected journals. Independent 100k verification checked all journals and economic uniqueness. Broader fault schedules and production permission models remain open. |
| More workers eventually saturate a shared tenant lock | At four workers the gain over two was 9.6–12.8%, with much more time in the tenant guard. Higher worker counts and mixed-tenant scaling remain open. |
| Tailored indexes can reduce read cost at an ingestion and storage cost | The V8 partial queue index and a keyed prerequisite use targeted plans. The current comparison keeps the indexes constant. A write-cost and size sensitivity study needs its own matched runs. |
| Independent verification detects defects beyond a balanced journal | A test removes an otherwise balanced fee journal and the comparison rejects it. The TLA+ partial-commit mutant independently exposes the atomicity violation. |
| Conservative matching abstains safely on ambiguous cases | Hand-calculated and adversarial properties check ambiguity and reference disagreement. Comparative precision, recall and coverage for bounded composite matching remain open. |

## Why profile worker drain separately

The [historical 100k run](evidence/2026-12-03-100k.md) admitted 1,643.599 source events/s. The median and p95 between durable receipt and final payout decision were 661.283 and 1,194.513 seconds. A faster admission path can build a larger backlog, so receipt throughput is insufficient to explain durable latency.

The isolated profile admits the complete seed-52 dataset into fresh storage before starting workers. It resets `pg_stat_statements` and records SQL, waits, queue state, WAL and I/O counters before starting workers. All layouts use Java 21, PostgreSQL 18.7, READ COMMITTED, `fsync=on`, `synchronous_commit=on`, a worker batch limit of eight, and the same financial verifier. `completed_at` is recorded within the worker transaction, so its first-to-last span is an approximate drain rate. Payout latency includes worker startup when measured from the last receipt in this experiment. The historical 100k run overlapped workers and receipt admission.

The dominant measured baseline statements were queue claims and the tenant advisory lock. At one live sample the same-tenant claim accumulated 20.881 seconds over 12,693 calls, the global claim accumulated 3.113 seconds over 1,815 calls and the advisory lock accumulated 11.613 seconds over 1,814 calls. Claim SQL joins wide source records before `LockRows`. The wait samples and database counters measure advisory-lock waiting and storage cost alongside SQL execution. SQL elapsed totals are cumulative across backends and include overlapping work and waits.

Worker scaling showed diminishing returns in the tested range. One worker achieved 144.467 events/s and four achieved 254.711 events/s, with approximately 140 aggregate seconds spent under the advisory-lock statement at four workers. The worker loop also sleeps 100 ms after each group of up to 32 events at the default interval. The interval is an experiment setting independent of the number of workers, the worker transaction batch, and the HTTP admission batch.

## Experiment and limits

The staged claim locks a queue row before loading its source data. Every layout holds the same database transaction and tenant advisory lock through the financial operation. [ADR 0006](adr/0006-profiled-queue-claims.md)

The first staged design was a negative result. At two workers and 16 HTTP clients the baseline drained at 225.803 events/s and the staged control at 185.563 events/s. The claim accumulated 162.1 million shared-buffer hits compared with 4.8 million in the joined baseline. The live plan showed a partial prerequisite index lookup. The keyed variant changes this to a full economic-key lookup. [Measured runs and execution plans](evidence/2026-12-04-backlog-drain.md)

The keyed query increased two-worker drain throughput to 261.785–267.982 events/s across two runs, versus 225.803–232.355 in the two joined controls. Claim SQL dropped from 25.1–25.4 to 3.5–3.6 cumulative seconds while retaining the same verified financial state. Durable payout p95 was 69.897–72.992 seconds, compared with 80.939–83.351 seconds for the controls. These ranges describe four runs of the synthetic workload. [Complete measurements](evidence/2026-12-04-backlog-drain.md)

The 100k keyed repeat matched the earlier run's complete financial state. Admission was 2,512.573 source events/s. Durable payout p95 rose to 1,363.670 seconds and the run spent 1,580.732 seconds through canonical comparison. Windows Modern Standby occurred during drain. The repeat also added PostgreSQL instrumentation. The raw timing result therefore supports reproducible correctness at 100k and leaves the 100k speedup hypothesis open. The remaining large measured SQL costs include tenant serialization, 4.64 million case-evidence inserts, and the progress query itself. [Profiled 100k evidence](evidence/2026-12-04-100k-repeat.md)

One subsequent 5k trial enabled PostgreSQL JDBC batch rewriting on worker connections only. This lowered evidence insert calls from about 232,000 to 67,840 while producing approximately the same number of evidence rows and the same canonical financial result. Drain throughput was 280.628 events/s, 4.7–7.2% above the two keyed controls. Cumulative server time for those inserts stayed within the control range, so the measured change is statement frequency and end-to-end drain, with the exact contribution of client protocol work still open. [Experiment](evidence/2026-12-04-backlog-drain.md) · [pgJDBC setting](https://jdbc.postgresql.org/documentation/use/#connection-parameters)

The matched awake-host 100k comparison verified the same final state in both runs. The combined candidate increased recorded completion throughput from 241.999 to 249.494 events/s and lowered observed payout p95 from 1,280.533 to 1,220.751 seconds. HTTP admission fell from 2,200.064 to 1,965.952 events/s. Case evidence insert calls fell 70.8% while row volume stayed near 4.64 million. Advisory locking and WAL fsync each still accumulated roughly 280–340 SQL seconds across sessions. One run per configuration leaves the tuning opt-in. A counterbalanced repeat with the revised application is the next basis for a default decision. [Matched comparison](evidence/2026-12-04-matched-100k.md)

The [bounded receipt model](../verify/formal/README.md) explores durable acceptance, crashes, duplicate economic identity, and atomic completion. TLC generated 7,392 states, reached 1,741 distinct states at depth 17, and reported no errors. The partial-commit mutation violated `PostedFromTerminalEvent` at depth four. The model covers a finite execution protocol. Python verification exercises 128 valid seeds with shuffles and replays, and 128 seeds with transport conflicts, economic aliases, and missing fees. [TLC results](evidence/2026-12-04-tlc-results.txt)

The benchmark generator emits a fixed payout size of five with seeded variable amounts, fees, refunds, exact references and a seeded order of delivery. The result includes expected shortfalls. The production matcher has no access to the labels. The Python oracle recomputes expected ledger postings and allocations, cross-checks generator labels, then compares the complete output after verifying durable completion. The 5k and 100k timing workloads do not estimate industry precision or recall. Additional fixture families exercise exact-reference boundaries across 128 seeded amounts and fail closed on mixed-tenant inputs to the current export format.

V10 pins a published policy version on each payout decision and records two-person review as separate, append-only evidence. Tests cover over-limit ambiguity, cross-tenant denial, policy publication races, a stale proposal after new evidence, and competing approvals with no new journal. The tenant barrier test provides direct evidence for concurrency across tenants. Broader unreferenced matching and compensating adjustments remain open. [Decision boundaries](adr/0007-payout-policy-and-review.md) · [V10 regression](evidence/2026-12-04-v10-regression.txt)

A million-payment run remains deferred. Linear extrapolation suggests roughly 4.1–4.4 hours through comparison and about 216–219 GB cumulative database block writes. One 100k run measured about 2.94 GB database storage near completion and 986 MB peak observed verifier memory. A tentative 10× storage estimate approaches the 35.8 GB observed host free space before counting retained WAL, bulk files, or OS headroom. Verify a bounded-memory path and confirm available disk and an uninterrupted window before attempting the stretch.

On V10 a 5k polling trial with the keyed query and driver rewriting increased completion throughput from 285.459 to 380.595 events/s as the interval shortened from 100 to 20 ms. Aggregate tenant-lock SQL time rose from 7.670 to 32.307 seconds. Both trials matched the V8 canonical result. The 20 ms setting remains experimental pending a reversed repeat and an idle CPU measurement. [V10 polling evidence](evidence/2026-12-04-v10-polling.md)

The reversed pair also favored 20 ms for drain and measured 4.7× more empty-queue claims and 2.4× idle worker CPU in short samples. The 100 ms default is retained. V11's balanced and dominant tenant matrix showed useful scaling from one to two workers. Four workers increased balanced throughput by another 30.4% and dominant throughput by 5.7%, with substantially more cumulative advisory locking in the dominant case. These are six small runs and support targeted scale studies rather than a fairness or capacity guarantee. [Reversed polling](evidence/2026-12-04-v10-reverse-polling.md) · [Tenant matrix](evidence/2026-12-04-multi-tenant.md)

V11 verified 100k on the fresh eight-client retry after the first intake stopped on HTTP 503. The successful run produced 242.438 recorded completions/s and a 1,216.666-second durable payout p95. Logs from the failed attempt did not isolate the 503 cause. The successful run used a different admission and worker configuration, so this is an observed recovery path. The shortfall fixture verifies financial adjustment separately from the standard 100k input. [Latest 100k](evidence/2026-12-04-v11-100k.md)

The offline versioned preview found three correct unique suggestions and seven cases with no suggestion across ten labeled fixtures. It can search split candidates within explicit group, currency, tenant and timing boundaries. Its suggestion quality has no production accuracy interpretation. [Preview results](evidence/2026-12-04-matching-preview.md)

V12 persisted recommendation snapshots and added a separate labeled Java evaluation. The matcher returned 128 correct exact suggestions, 256 correct inferred suggestions, and 896 abstentions out of 1,280 cases. The tested candidate-search p95 was 38.4 microseconds, with exhaustiveness bounded by the 12-candidate limit. The experiment excludes transport and database time and uses designed synthetic cases. V12 recommendations preserve existing allocation and monetary state. [V12 evaluation](evidence/2026-12-04-v12-recommendations.md)

## Reproduction

```powershell
python bench/generate.py .local/research-5k --payments 5000 --seed 52
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -NetworkSubnet 10.92.212.0/24 -HttpPort 58093 -HttpBatch 64 -WorkerBatch 8 -Clients 8 -Workers 2 -ProfileDrain -ClaimLayout staged
```

Choose an unused subnet and API port for each run. The runner prints the evidence directory, verifies input hashes before submission, and stops only the new project's containers. The database volume, raw workload, and unredacted local process logs remain under local infrastructure. Git tracks the commands, compact evidence, and code. Hosted CI requires dispatch after separate authorization and cost confirmation.

## V13 movement ownership

The release adds one PostgreSQL ownership projection for both automatic matching and manual approvals. The migration backfills the latest automatic decisions and retains the complete history. Approval pins evidence and the policy version and records all ownership rows in one transaction. The release verification exercises a populated upgrade, a failed partial write, concurrent reviewers, and late evidence. See the [V13 release evidence](evidence/2026-12-04-v13-release.md) and the [ownership ADR](adr/0010-exclusive-movement-ownership.md).

The V13 workload checks correctness on a small fixed seed. The 100,000-payment results characterize the earlier measured revisions. V13 adds receipt locking and allocation writes whose full-scale cost has not been measured.

## Replay and congestion under skewed admission

Code fb808872aec73016e6677c8c5ab6ac8e2eed46c9, 2026-12-13. Each fresh PostgreSQL 18.7 project received the same 1,000-payment dominant input (seed 52, 3,290 and 360 unique events). Eight clients split equally, two workers, keyed claims, HTTP and worker batches of eight, 100 ms worker poll, READ COMMITTED, synchronous commit and fsync on. Trial 86 interrupted worker 2 after sampling 114 READY and 636 DONE including warm-up. No change to server configuration. All seven runs executed serially. Original paced requests are budgeted at 350 events/s in aggregate. Each client repeats the exact bytes of a deterministic prefix after its initial acknowledgement before asking for more work. The fraction is extra deliveries per 100 unique events, rounded down per tenant. 200 means two retries per original. Pacing limits new submissions, so increasing client work can lower actual load on the workers.

| Run | Extra % | Delivery attempts | Initial admissions/s by tenant | Durable events/s overall | Receipt to done p95 ms by tenant | Last receipt to drain s by tenant |
|---|---:|---:|---|---:|---|---|
| [80](evidence/2026-12-13-replay-80.json) | 200 | 10950 | 140.0 / 34.0 | 158.32 | 800 / 834 | 0.04 / 0.10 |
| [81](evidence/2026-12-13-replay-81.json) | 0 | 3650 | 245.8 / 34.4 | 209.63 | 4195 / 3708 | 4.32 / 3.93 |
| [82](evidence/2026-12-13-replay-82.json) | 5 | 3832 | 238.2 / 34.2 | 219.68 | 3577 / 3536 | 3.17 / 3.51 |
| [83](evidence/2026-12-13-replay-83.json) | 50 | 5475 | 187.2 / 34.3 | 191.27 | 2970 / 2627 | 1.91 / 2.67 |
| [84](evidence/2026-12-13-replay-84.json) | 0 | 3650 | 243.8 / 34.6 | 227.53 | 3132 / 3143 | 2.84 / 3.15 |
| [85](evidence/2026-12-13-replay-85.json) | 200 | 10950 | 132.4 / 34.1 | 149.37 | 936 / 1033 | 0.07 / 0.11 |
| [86](evidence/2026-12-13-replay-86.json) | 200 + worker loss | 10950 | 135.2 / 34.1 | 133.48 | 3512 / 2881 | 3.43 / 2.98 |

Across runs 49,457 timed delivery attempts comprise 25,550 initial receipts plus 23,907 verified duplicates. Each run independently matched 3,650 economic facts, 2,450 journals, 200 payouts and all 1,000 payment projections. Stopped-volume copies confirmed matching ownership hashes over 1,473 and 156 owned movements and one recorded conflict and audit per tenant. All 56 invariant counts were zero. The timed requests exclude 28 additional concurrent duplicate responses after drain, 14 changed-payload 409s and 14 wrong-tenant 403s. These checks compared receipts, work, journals, lines and ownership before and after. No signed nonce reuse is implied by compatibility ingestion replay.

Admission is unique count divided by each client's tenant-wide ingestion window, including waits and replays. Durable throughput spans the first database receipt to last completion across tenants. Heavy replay reduced realized unique admission and hence backlog in this closed-loop setup. Lower p95 cannot be interpreted as faster application code. Control throughput ranged 209.63 to 227.53 and heavy replay 149.37 to 158.32. In trial 86 the smaller tenant completed 152 and 275 events by 5 and 10 seconds. Its maximum inter-completion gap was 0.82 s versus 0.49 s in 85. Peak sampled pending counts in 86 were 484 and 77. Sparse five-second samples can miss peaks. No starvation guarantee or long soak. WAL deltas 46.2 to 47.3 MB, temporary bytes 10,207,232 each. Advisory call means varied from 3.96 to 16.29 ms. Docker snapshots every 25 seconds are sparse. Windows free memory dropped from 5,488,296 KiB at initial inspection to 866,476 KiB during the series. No larger runs.

Use the original dominant 1k generator command above. In PowerShell 7, use unused ranges and a clean checkout. Repeat with (subnet, port, percent) (80,58380,200), (81,58381,0), (82,58382,5), (83,58383,50), (84,58384,0), (85,58385,200), (86,58386,200). Add -WorkerLoss only for 86. Reconstruct with the later evidence tools on each stopped project and compare the resulting JSON. Use fresh IDs for new trials.

```powershell
./scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.80.0/24 -HttpPort 58380 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 350 -ReplayPercent 200
wsl -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-1342f1a9e5-workload .local/enterprise-dominant-1k
python -m bench.compare_replay (Get-ChildItem docs/evidence/2026-12-13-replay-*.json).FullName
python -m unittest discover -s verify -p 'test_*.py'
```

## Lower-rate paired replay trial

Clean 940eab5 on Windows, seed 52, PostgreSQL 18.7 in Fedora WSL. Use the command under Replay and restart checkpoint in STATUS.md, then replace 88 with 89 in subnet, port and log and set ReplayPercent 0. Use explicit exit $LASTEXITCODE in a child Windows PowerShell. Original workload and stopped-copy commands above. Compare separately with python -m bench.compare_replay docs/evidence/2026-12-13-replay-88.json docs/evidence/2026-12-13-replay-89.json. Earlier 350/s series uses different settings. No dedicated warm-up beyond the golden fixture.

Trial | Extra deliveries | Unique ingest/s by tenant | Durable events/s | Span s | p95 receipt to done ms | Peak pending sampled | Oldest pending sampled s | Maximum completion gap s
---|---:|---|---:|---:|---|---|---|---
88 | 1825 | 42.61 / 5.026 | 47.421 | 76.970 | 269 / 1692 | 11 / 10 | .356 / 3.005 | .234 / 1.647
89 | 0 | 42.638 / 5.030 | 47.395 | 77.013 | 279 / 1689 | 12 / 10 | .429 / 2.998 | .246 / 1.711

The configured 50/s budget covers original events. Each trial admitted and completed 3290 / 360 events, verified 1000 projections, 200 payouts and 2450 journals, matching both financial and ownership digests, eight zero counts per trial. Smaller tenant completed 55 by ten seconds and 350 by 70 seconds in both. It progressed every five seconds to drain but experienced longer tails even without duplicates. The 8-event batches at roughly 5/s naturally space arrivals. Gaps include idle time and pending includes evidence waits. No causal estimate, sustained capacity or starvation bound from one pair. WAL 45,097,621 / 45,204,570 bytes. Initial Windows free 5,108,120 KiB, CPU 4%, C free 180,676,251,648 bytes, WSL available 14,965 MiB and 826 GiB disk. Before control 3,714,568 KiB Windows free, sampled low 1,071,248 during control.

Control outer Windows PowerShell exited 1 despite PASS and clean stop. WSL wrote duplicate configuration warnings to stderr. Reproduced with pwsh writing stderr and exiting 0. Redirecting all streams left $? false and native LASTEXITCODE 0. Ending with if ($LASTEXITCODE) {exit $LASTEXITCODE} returned 1, explicit exit $LASTEXITCODE returned 0. Preserve original wrapper failure. Both independent stopped-copy checks and paired comparison exited 0.

## Active storage outage

Trial 90 failed on 0718d8a. PostgreSQL shutdown interrupted an insert. The API logged SQLSTATE 57P01, then a failed rollback masked the storage exception. A 403 reached the client. The generator's open input file then blocked Windows cleanup. The retained local log .local/replay-90.log and stopped project verity-check-c2d77c5e5d are diagnostic evidence only. The focused MVC test reproduced the exception. A second failure (400) identified an invalid multiline NDJSON fixture. The corrected single-line fixture tests both endpoints and rejects leaked query details. e876d26 narrowly maps the wrapped connection failure and closes the generator on error.

[Trial 91](evidence/2026-12-13-replay-91.json), clean e876d26, exit 0. Same input as trials 88/89 but one event per HTTP request, two workers, eight clients, 50 events/s budget. The profiler selected the fixture database by project and service and stopped its verified ID. Last pre-stop sample including golden data had 360 DONE, 1 READY and 3 WAITING. A sampled pending item might have finished before shutdown. Docker confirmed a clean exit after 0.679 s. After a seven-second hold, readiness took 8.744 s total from issuing stop. Both tenants saw STORAGE_UNAVAILABLE. From first 503 to first confirmed duplicate on a recovered request took 12.282 / 10.235 s respectively. These client intervals include backoff. Neither clock measures failover.

Tenant | Unique | Storage 503 | Receipt rechecks | Attempts | Receipt to done p95 ms | Max sampled pending age s | Max completion gap s
---|---:|---:|---:|---:|---:|---:|---:
Dominant | 3290 | 12 | 4 | 3306 | 350 | 10.025 | 10.451
Small | 360 | 10 | 4 | 374 | 2121 | 12.071 | 10.462

The harness retained each successful retry response as a witness and simulated losing that acknowledgment by submitting identical bytes again. All eight returned 200 DUPLICATE with the witnessed ID. No packet loss was injected. Use outage.total_attempts for this drill. The ordinary transport counters exclude the 22 rejected requests, eight rechecks and post-drain probes. No automatic retry of permission or identity errors. The live SQLite collector required every acknowledged ID, source and delivery exactly once at DONE. On the stopped copy both tenant financial digests, 1473 / 156 ownership rows and ownership hashes agreed with trial 89. All 3650 events, 1000 projections, 2450 journals and 200 payouts verified with eight zero SQL counts. Zero observed missing acknowledgments in the final state. 116.840 s first receipt to last completion, 31.239 events/s including the interruption. No throughput comparison across differing batch sizes and revisions. WAL delta 47,838,851 bytes. Windows free memory fell from 4,739,304 to 615,892 KiB. No further scale increase.

Reproduce in Windows PowerShell from a clean checkout with the existing generated fixture, PowerShell 7 and free subnet. Execute the second command separately after the first shell exits. Replace the project with the emitted disposable ID.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.91.0/24 -HttpPort 58391 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 1 -DatabaseOutage -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 *> .local/replay-91.log; exit $LASTEXITCODE
wsl -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-bb93fd9ea3-workload .local/enterprise-dominant-1k
```

## Prerequisite timing

[Stopped-copy results](evidence/2026-12-13-prerequisites.json) for trials 88/89 at 940eab5 and outage 91 at e876d26. Re-run bench.tenant_evidence for each retained project. The additional query links WAITING audit reason, tenant, source and related record to the parent economic fact and its receipt, following LedgerWorker.finish. Every prior progress row reproduced with no unmatched waited dependency. The later of child and parent receipt is a lower bound for eligibility. The residual includes processing the parent and scheduling. It is not pure service time.

In both low-rate trials 39 of 360 smaller-tenant events exceeded one second from receipt to completion. All 39 already spent over a second awaiting parent arrival. No dominant events exceeded one second. P95 from the later receipt was 101.6 / 98.9 ms (88) and 107.0 / 102.9 ms (89), dominant / smaller. Never-waited p95 was 100.4 / 98.7 and 104.9 / 103.8 ms. Trial 91 had four dominant events over one second, only two explained by parent gaps over a second. No general claim about contention. Preserve original end-to-end numbers.

Prior prediction for a further run with unchanged seed 52, batch 8 and 25/s instead of 50/s: slower batch arrivals should increase smaller-tenant raw p95, while p95 after both receipts should stay below 250 ms. Reject an attribution to prerequisite arrival if long events do not overlap long parent gaps. Keep scheduling unchanged until evidence implicates worker selection.

### Half-rate check

[Trial 97](evidence/2026-12-13-replay-97.json) on clean 4dd99bd, same seed, 8 clients, 2 workers and batches of 8. Configured unique rate 25/s. Both tenant oracles, 3650 receipts, 1000 projections, 200 payouts, 2450 journals and eight SQL checks passed. Ownership and financial digests matched 89. Windows free 11,821,960 KiB before launch. WAL delta 45,321,616 bytes, temp 10,207,232 bytes. Five-second sampled peak pending counts 12 / 10.

Admission was 22.265 / 2.515 events/s. Durable completion 24.728 events/s over 147.609 s. Raw p95 was 445 / 3332 ms versus 279 / 1689 ms in 89. All 39 smaller-tenant events over a second also had parent arrival gaps over a second. Measured after both receipts, p95 was 107 / 106 ms. The predicted direction and 250 ms bound held. The pacer reserves count divided by share seconds per batch, roughly 3.24 s for eight events in the smaller stream versus 1.62 s at 50/s. A prerequisite arriving a batch later can therefore drive the raw tail. Trial 89 used an earlier revision. This supports an input-timing explanation for the observed disparity, without ruling out contention at other loads. No scheduler change. One additional finite observation, no long-run service claim.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.97.0/24 -HttpPort 58399 -Workers 2 -Clients 8 -WorkerBatch 8 -HttpBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 25 -ReplayPercent 0 *> .local/replay-97.log; exit $LASTEXITCODE
wsl -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-053255333a-workload .local/enterprise-dominant-1k
```

## Sustained dominant workload at 10k

[Trial 112](evidence/2026-12-13-dominant-10k.json), clean 624353e, Compose rebuild with the upstream PostgreSQL 18.7 digest. This was a separate workload from the local patched database trials. Seed 52, 9,000 and 1,000 payments, 32,900 and 3,600 events, no timed duplicates, two keyed workers, worker and HTTP batches of eight, 100 ms polling and eight clients. Durability stayed on. One trial only.

The pacers targeted 250 unique events/s total. HTTP concurrency limited achievable traffic. The observed interval from first to last database receipt was 279.597 s (130.545 events/s), with the smaller tenant finished admitting by 147.439 s. The actual HTTP admission rates by tenant were 117.528 and 24.360 events/s over different windows. Do not sum them. From first receipt to last durable completion the rate was **74.226 events/s** over 491.744 s. Drain after the final admission took 212.146 s. Across synchronized five-second samples the peak pending total was 12,127 and oldest pending age reached 211.351 s. Sampling can miss peaks.

| Tenant | HTTP p50 / p95 / p99 ms | Receipt to DONE p95 s | After prerequisites p95 s | Longest completion gap s |
|---|---|---:|---:|---:|
| Dominant | 262.917 / 332.504 / 381.439 | 195.112 | 195.103 | 0.255 |
| Smaller | 265.837 / 330.835 / 371.799 | 88.575 | 88.571 | 2.089 |

Both completion counts increased in all 29 complete five-second intervals ending before the earlier last admission. No prerequisite lag exceeded one second in the recorded slow-event classification. The large tails survived prerequisite adjustment, unlike the low-rate 1k trials. Advisory waits appeared in 62 of 88 activity snapshots. The profiled advisory statement took 315.046 cumulative seconds over 5,416 calls. Waits can overlap and do not isolate causality. Keep tenant serialization. No starvation guarantee or production capacity estimate.

WAL grew by 525,402,984 bytes and cumulative PostgreSQL temporary writes were 169,394,176 bytes. Nineteen container samples per service and 45 partial Windows samples are retained. Windows available memory started at 5,882,688 KiB and the lowest of those 45 samples was 2,459,956 KiB. A later separate reading near drain completion was 2,101,752 KiB. This does not qualify a million-payment envelope.

Both financial oracles passed, including 24,500 journals, 2,000 payouts and 10,000 projections. Eight SQL checks were clear. Each tenant passed concurrent replay, conflict, foreign-access and three size probes outside timing. The second check repartitioned the original hashed inputs and read from a copy of the stopped cluster. Its 879 MiB data directory exceeded the 512 MiB RAM fixture, so only this larger profile uses an automatic disposable Docker volume with a 512 MiB container memory cap. Preserve the source volume read-only. Payout decision timing, continuous host pressure and explicit backpressure limits remain unmeasured in this trial.

## Matched lower pace

[Trial 113](evidence/2026-12-13-dominant-10k-100eps.json), clean 8b99f0b, reused the exact seed 52 input and worker settings of [112](#sustained-dominant-workload-at-10k). The application source was unchanged. Compose generated different image IDs. These were sequential single observations under variable host conditions. No statistical significance or sustained production capacity is implied.

| Target events/s | First to last receipt events/s | Durable events/s | Duration s | Peak sampled pending | Oldest sampled s | Drain s |
|---|---:|---:|---:|---:|---:|---:|
| 250 | 130.545 | 74.226 | 491.744 | 12,127 | 211.351 | 212.146 |
| 100 | 94.501 | 94.495 | 386.262 | 22 | 1.582 | 0.022 |

Both tenants progressed in 72/72 complete overlapping five-second intervals at the lower target. Dominant and smaller p95 delays were 168.0 and 875.4 ms, or 101.7 and 102.2 ms after prerequisite arrival. All 72 smaller-tenant delays over one second had a prerequisite gap over one second. Advisory waits occurred in 23/75 activity snapshots. WAL increased by 488,016,444 bytes and temporary writes by 168,337,408 bytes. Lower offered load finished sooner in these two runs. A client can use 100/s as an experimental ceiling for this fixture while monitoring oldest age and adjusting down on backlog. Neither this ceiling nor the observed 22-item sample constitutes enforced server backpressure.

Both tenants matched their original financial and ownership digests, including 24,500 journals, 10,000 projections and 2,000 payouts. Each raw gate and each stopped-volume check exited zero. Recheck trial 113 with python3 -m bench.tenant_evidence .local/verity-check-b43d8d45d7-workload .local/enterprise-dominant-10k in Fedora WSL. Compare the committed summaries with the following command. This comparison checks consistency and cannot replace the raw oracle.

```sh
python -m bench.compare_sustained docs/evidence/2026-12-13-dominant-10k.json docs/evidence/2026-12-13-dominant-10k-100eps.json
```

### Build comparison at c562bde

[Comparison](evidence/c562bde-regression.json) of Maven 3.9.16 and 3.10.3 images found one changed archive member, the ordered library index. All 79 library hashes agreed and the seed 81 smoke matched the earlier canonical financial digest. This small paired correctness check supplies no throughput estimate. No change to tenant scheduling, pacing or durability. Trial 123 and the 1d6311b scale result remain historical.

### Bound pressure and recovery, f429cd5

[Trial 147](evidence/f429cd5-pressure.json) used the original seed 52 dominant input, target 50 events/s, 16 clients, two workers and six blocked pool connections. Ten temporary storage rejections (2 dominant and 8 smaller) led to ten verified retries. 3,290 + 360 unique events completed in 109.649 s measured first receipt to last completion, 33.288/s. 1,000 payment projections, 2,450 journals, 200 payouts and 1,629 movement owners agreed with the independent checks. Both final tenant drain spans were below 90 ms. WAL grew 44,887,276 bytes and temporary writes were 10,207,232 bytes. Neither the 33.352/s historical trial nor this sample establishes sustainable capacity.

[Drill 145](evidence/f429cd5-recovery.txt) exposed a race after the controller died. A second connection attempted promotion after the standby had left recovery. At c7fbdb8 the exact server message on retry requires a fresh state read, timeline 2 checkpoint, repeated fence verification and writer identity check. Other errors still abort. Drill 146 observed that race, recovered and passed 12 sets of eight SQL checks. Fencing through promotion took 5.666 s, redundancy 8.005 s from the drill start, and new financial posting 14.569 s. Same-host only. [Logical restore 148](evidence/f429cd5-restore.json) compared counts and digests of all 44 public tables including 40 journals. Restore took 1.683 s after a 0.426 s dump, excluding subsequent verification.

### 89dbb39 recovery and pressure, harness a313455

[Trial 164](evidence/89dbb39-recovery.txt) failed after rejoin with one synchronous peer, 3,600 bytes replay gap and one waiter. A receipt can finish while the independent posting transaction waits. The observation did not identify the waiter. The drill now requires one peer and zero waiters within its 80 s deadline, retaining both ledger comparisons and timing out on persistent failure. Trial 166 returned zero lag and zero waiters. Fencing through promotion took 5.312 s, redundancy 8.083 s and new posting 15.03 s. Twelve eight-invariant sets passed including rollback to c562bde, a rebuilt standby and two timelines. [Logical restore](evidence/89dbb39-restore.json) validated 44 tables including 40 journals and a completed receipt. Dump 0.354 s, restore 1.304 s, verification 27.328 s. Both clusters used the same physical host.

[Trial 165](evidence/89dbb39-pressure.json) repeated the six-connection stall with seed 52, 16 clients, two workers, 50 target events/s. Both tenants recovered (3 and 7 storage rejections respectively, each retried and verified). All 3,650 events, 1,000 payments, 2,450 journals, 200 payouts and 1,629 owners agreed. Eight invariant counts were zero. Aggregate first receipt to last completion 109.582265 s or 33.308 events/s. WAL delta 44,788,789 bytes, temporary writes 10,207,232 bytes. Single run, no causal speed claim. Windows available memory fell near 1.1 GiB. No headroom established for the optional million-payment run.

### 1dc04c9 local results

[Pressure](evidence/1dc04c9-pressure.json) at the same seed 52, two workers, 16 clients and 50 events/s target produced 33.139 durable events/s over 110.144 s. Both tenants completed 3,290 and 360 events with 3 and 7 verified storage retries respectively. Matched 2,450 journals and 1,629 owners. WAL delta 44,843,559 bytes and temporary writes 10,207,232 bytes. [Failover](evidence/1dc04c9-recovery.txt) measured 5.409 s to promotion, 7.634 s to redundancy and 13.830 s through verified posting. [Restore](evidence/1dc04c9-restore.json) matched 44 tables, including 40 journals. Dump 0.385 s, restore 1.281 s excluding validation. One local sample each. No inference of increased capacity, starvation freedom or independent-host recovery.
