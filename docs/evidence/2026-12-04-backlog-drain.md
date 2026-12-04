# Single-tenant backlog profile · 2026-12-04

Base Git revision `5c86ffe`, with local profiler and candidate query changes. The tested PostgreSQL image is the pinned 18.7 Debian image in Compose. The host was Windows 11 build 26300, with an Intel i7-13620H (10 cores, 16 logical CPUs), FedoraLinux-42 WSL, Docker Compose 5.1.4, Python 3.12.4 and Temurin Java 21.0.13.1 for local verification.

All verified rows below used 5,000 payments, 18,250 accepted and completed source events, 1,000 payouts and 12,250 journals. Each used independent input, receipt, payment, payout and journal verification, plus eight zero-count SQL checks. All canonical digests matched `8e9e77199c457c16b8591be7cd63430dae8a975a87946df54a56d3e7a898f20a`. Event and label hashes were `a1f25a7f8c66013c57bf6f230e0de62acb0b8f921f338d3348b97fc1cd530988` and `d775c64df62b7a025019c38a088d09a883a0a7f39d12b9cbb4becb0004d99756`.

An initial staged Docker build failed at Java compilation due to a malformed source edit, before admitting data. After repairing the edit, Java compilation and the two staged workload trials succeeded. The failed launch log is retained locally under `.local/verity-check-18b02a3824-workload/compose.log`.

| Layout | Workers | HTTP clients | Drain span s | Done events/s | Durable payout p95 s | Admission events/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Joined baseline | 2 | 16 | 80.823 | 225.803 | 83.351 | 2,302.728 |
| Staged pilot | 2 | 8 | 87.219 | 209.242 | 91.162 | 1,934.873 |
| Staged control | 2 | 16 | 98.349 | 185.563 | 105.710 | 2,317.717 |
| Joined scale trial | 1 | 16 | 126.327 | 144.467 | 127.556 | 2,260.463 |
| Joined scale trial | 4 | 16 | 71.650 | 254.711 | 77.647 | 2,295.689 |
| Joined repeat | 2 | 16 | 78.544 | 232.355 | 80.939 | 2,241.199 |
| Keyed claim | 2 | 16 | 68.102 | 267.982 | 69.897 | 2,414.198 |
| Joined with 20 ms polling | 2 | 16 | 68.326 | 267.101 | 72.320 | 2,317.206 |
| Keyed repeat | 2 | 16 | 69.714 | 261.785 | 72.992 | 2,184.754 |
| Keyed with pgJDBC batch rewrite | 2 | 16 | 65.033 | 280.628 | 67.950 | 2,257.368 |

`completed_at` measures a timestamp within the transaction. The observed completion span from first to last timestamp excludes worker startup. Durable payout latency is from the last stored source receipt to the last financial decision and includes startup. The separate admission phase allowed each layout to begin with a fully admitted backlog.

| Measured SQL | Joined baseline | Staged control |
| --- | ---: | ---: |
| All queue claim elapsed SQL time | 25,124.920 ms | 36,399.343 ms |
| Queue claim shared buffer hits | 4,789,055 | 162,075,241 |
| Tenant advisory lock SQL time | 18,034.611 ms | 41,866.440 ms |
| WAL bytes during profiled interval | 158,831,675 | 157,748,140 |
| Sampled p95 age of open database transactions | 78 ms | 123 ms |

The first staged query reduced the width of the source lookup but destabilized the waiting-prerequisite plan. The [staged plan](2026-12-04-drain-probe-plans.txt) shows that the economic-fact scan used a partial key and filtered by source and record, examining roughly 1,155 index rows per invocation in that sample. The [keyed plan](2026-12-04-keyed-claim-plan.txt) includes all four identity columns in `Index Cond`. The [original plan](2026-12-04-joined-claim-plan.txt) shows the wide join under `LockRows`. The source-first refund-cap probe also found a targeted lookup through the existing `source_related` index. That query is a diagnostic candidate. It uses additional source metadata predicates and the production refund cap remains unchanged.

The two full-key runs accumulated 3,493.418–3,553.032 ms in queue claim SQL, compared with 25,124.920–25,439.336 ms in the two joined controls. Across observed run ranges, drain throughput improved by 12.7–18.7%, and payout p95 was 69.897–72.992 s. The first full-key trial had 4.53 million claim buffer hits, close to the joined baseline's 4.79 million. The full-key tests recorded 17.42–19.78 aggregate seconds under the tenant advisory lock, which still serializes same-tenant work.

The live plan samples come from changing snapshots with different candidates and worker interleavings. Use them to explain the plan shape and buffer work. The workload trial is the unit for throughput comparison. `pg_stat_statements` elapsed totals include time waiting and aggregate across connections. Sampling open transactions can miss short operations. WAL counters describe writes and cannot be interpreted as disk space or proof of I/O saturation.

With one worker, the tenant guard accumulated 9.63 ms. With four workers it accumulated 140,044.99 ms and the sampled p95 open transaction age was 153 ms. Quadrupling workers from one increased observed throughput by 76.3%. The two-worker controls produced 225.803–232.355 events/s and payout p95 of 80.939–83.351 s. The four-worker gain over those controls was 9.6–12.8%, with substantially more contention. Startup, PostgreSQL statistics, and scheduling can vary across runs. These trials use one tenant and cannot establish multi-tenant capacity.

The 20 ms poll trial retained the joined query and changed only the polling interval. It increased throughput by 15.0–18.3% over the two controls. The trial confirms that scheduling contributed to the measured backlog at this size. Idle polling load and combined behavior with the keyed layout remain unmeasured. The full-key claim was selected for the 100k follow-up, retaining the original 100 ms polling interval and the original concurrent intake shape.

The pgJDBC trial varied only the worker connection option relative to the keyed controls. PostgreSQL received 67,840 evidence insert calls for 232,209 rows. The two controls sent 232,244–232,264 calls for the same numbers of rows as calls. This is approximately 71% fewer evidence insert statements. Server execution time for those inserts stayed within the control range. The trial recorded 280.628 completed events/s, 4.7–7.2% above the keyed controls. One run supports a follow-up with more repeats.

[Machine-readable configurations, timing, waits, WAL and resource samples](2026-12-04-backlog-drain.json)

```powershell
python bench/generate.py .local/research-5k --payments 5000 --seed 52
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58091 -NetworkSubnet 10.92.210.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout joined
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58094 -NetworkSubnet 10.92.213.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout staged
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58098 -NetworkSubnet 10.92.217.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout keyed
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58099 -NetworkSubnet 10.92.218.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout joined -WorkerPollMs 20
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58102 -NetworkSubnet 10.92.222.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout keyed
.\scripts\run-container-workload.ps1 -InputDirectory .local/research-5k -HttpPort 58103 -NetworkSubnet 10.92.223.0/24 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ProfileDrain -ClaimLayout keyed -RewriteBatchedInserts
python verify/summarize_drain.py .local/verity-check-d88da873d1-workload .local/verity-check-17e80d6af5-workload
```

To reproduce scaling, repeat the joined command with `-Workers 1`, `-Workers 4`, then `-Workers 2`, assigning each a fresh subnet and port. The actual configurations, project IDs, and sampled metrics are in the JSON evidence.

To inspect equivalent plan shapes, use a separate disposable seed-52 run and execute the following while its workers have a substantial backlog. The probes lock queue rows and roll back. Running them during a timed trial adds contention, so keep their timings separate.

```powershell
Get-Content verify/backlog-probes.sql -Raw | wsl -d FedoraLinux-42 -- docker exec -i "<disposable-project>-db-1" psql -X -U verity_bootstrap -d verity
```
