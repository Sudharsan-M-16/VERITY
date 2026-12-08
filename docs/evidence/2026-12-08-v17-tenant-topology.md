# Two-tenant verification on the V17 application

Revision `9fae181`, Windows host and disposable PostgreSQL 18.7 on Fedora WSL. Each topology used seed 52, 1,000 payments across two tenants, two workers, four HTTP clients split between the tenants, HTTP batch 32, worker batch 8, and keyed claims. The runner sampled concurrent database activity every three seconds.

```powershell
$cases = @(
  @{layout='balanced'; subnet='10.93.37.0/24'; port=58155},
  @{layout='dominant'; subnet='10.93.38.0/24'; port=58156}
)
foreach ($case in $cases) {
  $inputDir = ".local/omega-v17-tenants-$($case.layout)"
  python bench/generate.py $inputDir --payments 1000 --seed 52 --tenant-topology $case.layout
  .\scripts\run-container-workload.ps1 -InputDirectory $inputDir -NetworkSubnet $case.subnet -HttpPort $case.port -HttpBatch 32 -WorkerBatch 8 -Clients 4 -Workers 2 -ClaimLayout keyed -ProfileConcurrent -ProfileIntervalSeconds 3 -CompletionTimeoutSeconds 300
}
```

| Workload | Tenant event counts | Payouts | Journals | First receipt to last durable completion | Durable events/s | Per-tenant HTTP receipt p95 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Balanced | 1,850 / 1,800 | 200 | 2,450 | 15.919 s | 229.286 | 177.157 / 170.780 ms |
| Dominant | 3,290 / 360 | 200 | 2,450 | 15.621 s | 233.655 | 170.394 / 420.515 ms |

Both independent tenant oracles passed on each run. All eight SQL counts were zero in each database. There was one run per topology, and assignment changed the manifest hashes and sample counts. Use the rates as observations at this configuration. The smaller dominant tenant contributed 12 HTTP receipt samples.

| Workload | Event manifest SHA-256 | Label manifest SHA-256 |
| --- | --- | --- |
| Balanced | `c2613fb9317c8dd6684a00b4e4dea0724c36ea1af0a8910d8f8c7de748c3f6d7` | `ea27b42613ee0b469561ec9a7341689f830be61254d87de64ea5f4a8534ef2aa` |
| Dominant | `a90f6e67953bce64ba73689bef1939ed9af7fa6e4c1f648bdfa7ea9e406db09f` | `e00429d2d30b658b87e471edb9b04a985a556fe7eec53031180ac294ac80d58e` |

Raw logs `.local/omega-v17-tenants-balanced.log` and `.local/omega-v17-tenants-dominant.log` include per-tenant hashes and results. Disposable output suffixes are `9e97eaa671` and `fc40241f06`.
