# V11 two-tenant worker matrix

Each disposable run verified 500 logical payments, 1,825 receipts and 100 payouts against separate tenant oracles. Both tenants' payment, payout and journal projections matched their input, their canonical digests stayed identical across worker counts, and all eight SQL invariants reported zero. Each tenant used its own tenant-bound HTTP credential with two clients.

The balanced scenario contained 925 and 900 source events. The dominant scenario contained 1,645 and 180. Both used seed 82, PostgreSQL 18.7 with durability on, two clients per tenant, HTTP batch 32, transaction batch 8, the keyed layout and driver batch rewriting. Runs used separate disposable projects and concurrent instrumentation. The aggregate rate spans the first recorded receipt to the last recorded completion, including admission and queueing.

| Topology | Workers | Aggregate events/s | Per-tenant events/s | Per-tenant receipt-to-DONE p95 s | Advisory SQL s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balanced | 1 | 129.85 | 65.82 / 64.80 | 11.891 / 11.525 | 0.001 |
| Balanced | 2 | 222.00 | 112.65 / 109.48 | 5.209 / 5.273 | 1.556 |
| Balanced | 4 | 289.56 | 146.76 / 145.14 | 4.162 / 4.031 | 7.396 |
| Dominant | 1 | 134.78 | 121.51 / 58.77 | 10.350 / 2.682 | 0.001 |
| Dominant | 2 | 230.74 | 208.02 / 97.67 | 4.797 / 1.440 | 1.291 |
| Dominant | 4 | 243.99 | 219.98 / 115.03 | 4.371 / 1.093 | 14.202 |

The smaller tenant completed in every run. The short batch windows and different traffic volumes limit claims about starvation and scheduling fairness. From two to four workers, aggregate rate rose 30.4% with balanced input and 5.7% with dominant input. Advisory time increased in both workloads. This supports retaining tenant serialization and measuring workload distribution before increasing worker count. Resource samples and input hashes are in the JSON evidence. Some short runs had only an early container sample.

```powershell
python bench/generate.py .local/multi-balanced --payments 500 --seed 82 --tenant-topology balanced
python bench/generate.py .local/multi-dominant --payments 500 --seed 82 --tenant-topology dominant
.\scripts\run-container-workload.ps1 -InputDirectory .local/multi-balanced -NetworkSubnet 10.92.242.0/24 -HttpPort 58120 -Workers 1 -Clients 4 -HttpBatch 32 -WorkerBatch 8 -ClaimLayout keyed -RewriteBatchedInserts -ProfileConcurrent -ProfileIntervalSeconds 2
```

The matrix used networks `10.92.242.0/24` through `10.92.247.0/24` and ports `58120` through `58125`. Run in topology order balanced, dominant, then worker order 1, 2, 4 within each. Choose unused addresses and ports for any new run.

[Raw per-tenant and resource results](2026-12-04-multi-tenant.json)
