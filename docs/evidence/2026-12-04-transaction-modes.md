# Controlled local transaction-mode trials · 2026-12-04

Each run used the same seed-64, 250-payment dataset, 913 source events, two Docker-local worker processes, 16 closed-loop clients, and PostgreSQL 18.7. Two passes used forward and reversed configuration order. All eight runs passed the independent payment, payout and journal comparisons and the SQL invariants. Input and canonical financial digests matched across configurations.

| Mode | Repeat | Intake events/s | Request p95 (ms) | Durable payout p95 (ms) | Verified wall time (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| single | 1 | 134.10 | 143.05 | 3332.62 | 10.81 |
| http-batch | 1 | 947.71 | 956.87 | 5863.74 | 8.20 |
| both-batches | 1 | 876.98 | 1038.31 | 4994.94 | 8.28 |
| serializable | 1 | 618.90 | 1452.51 | 5507.05 | 8.35 |
| serializable | 2 | 966.57 | 916.87 | 5352.65 | 8.13 |
| both-batches | 2 | 874.89 | 1035.80 | 5153.19 | 8.22 |
| http-batch | 2 | 874.64 | 1027.49 | 5957.46 | 8.27 |
| single | 2 | 121.90 | 177.29 | 3600.43 | 12.22 |

The single path used HTTP batch 1 and worker batch 1. HTTP batching changed only the request limit to 64. Both-batches also changed the worker batch to 8. The serializable mode preserved those two batch sizes and selected SERIALIZABLE for worker transactions.
Request latency is per HTTP request, so the single and NDJSON request latencies have different denominators. Faster admission also changes the queue load. The serializable comparison verifies the same final result across both modes and two small repetitions. It does not establish a high-backlog isolation or throughput advantage.

Docker ran out of automatically allocated bridge subnets before the last two trials. Those trials restarted in fresh projects with explicit unused private subnets of 10.92.201.0/24 and 10.92.202.0/24. Existing Docker networks and data stayed in place. The last two trials therefore also changed bridge address ranges.

Reproduce the same input and trial matrix on a host with enough unused Docker subnets:

```powershell
python bench/generate.py .local/transaction-mode-input --payments 250 --seed 64
.\scripts\compare-transaction-modes.ps1 -InputDirectory .local/transaction-mode-input -Repetitions 2
```

[Raw trial results](2026-12-04-transaction-modes.json)
