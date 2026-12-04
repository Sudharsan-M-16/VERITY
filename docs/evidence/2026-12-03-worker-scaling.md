# Worker-count experiment · 2026-12-03

```powershell
.\scripts\compare-workers.ps1 -Payments 100 -Seed 54 -Clients 4 -Repetitions 2
```

The experiment used one verified V7 package, seed 54, the same 365-event input per trial, four closed-loop clients, and fresh PostgreSQL databases. Trial order was 1, 2, 2, 1 workers. Each trial used the same small golden warm-up and restart sequence. All trial input and generator hashes agreed. Each trial independently verified 100 payment projections and matched the same canonical ledger and payout digest. Runs were serial. V8 verification was also active on the laptop during part of the experiment.

| Workers | Repeat | Intake events/s | HTTP receipt p95 (ms) | Durable last-receipt-to-payout p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1 | 48.52 | 85.48 | 203.90 |
| 1 | 2 | 49.04 | 85.76 | 127.47 |
| 2 | 1 | 48.81 | 82.85 | 143.09 |
| 2 | 2 | 48.43 | 89.73 | 106.61 |

Intake throughput ranged from 48.52 to 49.04 events/s with one worker and 48.43 to 48.81 events/s with two. Intake was similar. The durable p95 samples overlapped across configurations. Two repeats at this low offered load cannot establish a scaling limit. This experiment was separate from the V8 index change.

[Trial report](2026-12-03-worker-scaling.json) · [Command output](2026-12-03-worker-scaling.log)
