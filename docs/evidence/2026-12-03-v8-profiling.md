# V8 repeat profile · 2026-12-03

The seed-52 repeat used the previous verified V8 JAR, 10,000 payments, two worker JVMs and 16 single-event HTTP clients on the Windows host. PostgreSQL 18.7 ran in the disposable Fedora WSL Compose project. It retained fsync and synchronous commit and used READ COMMITTED. JFR and pg_stat_statements/I/O timing were enabled during the run. The original workload and generator checksums, 2,000 payouts, 24,500 journals, 10,000 payment projections, and eight zero SQL invariant counts all verified.

| Quantity | Observed |
| --- | ---: |
| Accepted source events | 36,500 |
| Intake throughput | 157.794 events/s |
| Single-event HTTP receipt p50/p95/p99 | 95.696 / 118.660 / 143.441 ms |
| Last durable receipt to final payout p50/p95/p99 | 123.309 / 336.251 / 385.134 s |
| Total verified elapsed | 648.533 s |
| Largest sampled READY backlog | 18,920 |
| API JFR execution samples containing BCrypt | 164,442 / 164,681 |
| Worker JDBC reads with tenant-lock stack, per worker | 5,260 / 5,227 |
| Tenant advisory-lock statement time | 374,711.291 ms across 42,724 calls |
| Queue claim statement time | 6,509.750 ms across 43,344 calls |
| Payout-evidence insert statement time | 15,348.174 ms across 364,278 calls |

The lock total includes PostgreSQL waiting and can overlap other statements. Across 72 samples there were 38 advisory-lock backend observations, 28 WAL-sync observations and a maximum of four concurrently active JDBC backends. Sampled in-flight transaction ages had a 13.5 ms median and 250 ms maximum. They are ages as seen from an external sample. Actual transaction durations were not instrumented. The bounded worker loop handles up to 32 items before its configured 100 ms polling delay. The JFR API recording had 143 thresholded Hikari park events, so some acquisition waits occurred. The sampling does not establish continuous pool saturation.

Between the first and last PostgreSQL samples the database accumulated 54,317 read blocks, 21,397,111 buffer hits, 3,643.205 ms block read time and 1,736.474 ms block write time. Windows process samples recorded about 7,004 API CPU-seconds, about 73 CPU-seconds per worker and observed peak working sets of approximately 380 MB, 298 MB and 265 MB. These are resource observations during the profiled run. The worker CPU figures and lock stacks point to waiting and serialized progress alongside API authentication load.

The original V6 durable payout p95 was 590.229 s. V8's instrumented repeat measured 336.251 s. That comparison includes build, harness and instrumentation differences, and it is one repeat. The controlled V8 queue-index SQL probe remains separate. A second profile is needed to quantify the remaining payout-history write cost after batching.

```powershell
.\scripts\verify-local.ps1 -UsePackagedBuild -DbPort 55435 -HttpPort 58082 -SmokePayments 10000 -SmokeSeed 52 -SmokeClients 16 -WorkerCount 2 -ProfileRun
```

[Oracle report](2026-12-03-v8-repeat-report.json) · [Durable timings](2026-12-03-v8-repeat-timing.json) · [SQL invariants](2026-12-03-v8-repeat-sql.txt) · [PostgreSQL statements](2026-12-03-v8-profile-statements.csv) · [Sample summary](2026-12-03-v8-profile-summary.json) · [Plans](2026-12-03-v8-profile-plans.log) · [API JFR counts](2026-12-03-v8-api-jfr.json)
