# Counterbalanced claim-layout experiment

Source revision `9fae181`. Four disposable PostgreSQL runs used the same seed-52 manifest for 1,000 payments, 3,650 receipts, 200 payouts, and 2,450 journals. Intake completed before the worker gate opened. Two workers, four clients, HTTP batch 32, worker batch 8, READ COMMITTED, synchronous commit and fsync remained fixed. pgJDBC rewriting stayed disabled. The arms ran joined, keyed, keyed, joined.

```powershell
$arms=@(
  @{layout='joined';subnet='10.93.33.0/24';port=58151},
  @{layout='keyed';subnet='10.93.34.0/24';port=58152},
  @{layout='keyed';subnet='10.93.35.0/24';port=58153},
  @{layout='joined';subnet='10.93.36.0/24';port=58154}
)
foreach ($arm in $arms) {
  .\scripts\run-container-workload.ps1 -InputDirectory .local/omega-v17-1k -NetworkSubnet $arm.subnet -HttpPort $arm.port -HttpBatch 32 -WorkerBatch 8 -Clients 4 -Workers 2 -ClaimLayout $arm.layout -ProfileDrain -ProfileIntervalSeconds 2 -CompletionTimeoutSeconds 300
}
```

| Trial | Layout | Completion span, seconds | Durable events/s | Cumulative claim SQL, seconds |
| --- | --- | ---: | ---: | ---: |
| 1 | joined | 15.412 | 236.832 | 2.558 |
| 2 | keyed | 15.575 | 234.355 | 0.234 |
| 3 | keyed | 18.390 | 198.477 | 0.311 |
| 4 | joined | 15.455 | 236.175 | 2.107 |

All four financial digests were `a188245b40f66aa7d0414734da806cd29997848dc78100d87448aeac15817380`. The oracle and eight SQL invariant checks passed every trial. Keyed claims used materially less cumulative claim SQL, but joined produced higher durable throughput in both runs. With only two runs per arm, the keyed range was wider. Keep the existing default. SQL time sums the observed `SKIP LOCKED` work-item queries across workers and is distinct from elapsed drain time.

Raw logs are `.local/omega-v17-control-0.log` through `.local/omega-v17-control-3.log`; disposable artifact suffixes in trial order are `487756610e`, `79cce94fb3`, `6fd350269b`, and `284e0c292d`.
