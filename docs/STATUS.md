# VERITY checkpoint · 2026-12-04

Workspace `C:\Users\sudha\VERITY`. PostgreSQL schema V8, with profiled NDJSON and worker batching updates. The original Recon checkout is preserved. This checkout publishes to the new private GitHub repository at https://github.com/Sudharsan-M-16/VERITY. The authoritative `MASTER_PRD.md` still has its supplied SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

| Milestone | Verified scope and gaps |
| --- | --- |
| M0 | Fresh PostgreSQL migration, V5-to-V8 upgrade and payment-projection backfill, local worker/API startup, and pinned Compose deployment verified. |
| M1 | Durable intake and raw evidence, idempotency, scoped authorization, exact ledger arithmetic, refund caps, immutable records and linked reversals passed. The NDJSON path validates every event and tenant before using the same per-event receipt transaction. |
| M2 | Durable exact-reference and payout cases, source cutoffs, late resolution and reopening, safe ambiguity, and normalized payout allocations passed for the synthetic INR contract. Broader source completeness, unsupported-currency routing and maker-checker workflows remain open. |
| M3 | Concurrent workers, real process death, a database connection terminated during journal processing, unavailable storage, bounded retries, replay, and batch rollback passed. Full reviewer authorization is still open. |
| M4 | V8 was profiled and rerun at 10k. An identical-input batched configuration independently verified the same payout and journal digest. The first 100k run completed and passed every oracle and SQL check. Eight 250-payment trials compared single requests, request and worker batching, and SERIALIZABLE with whole-transaction retry. All canonical outcomes matched. Repeated 100k measurements and high-backlog worker scaling remain open. |
| M5 | Local Compose, Python checks, real Java/PostgreSQL tests, and authenticated Prometheus/Grafana verification passed. Hosted CI has no claimed run. |
| P2/P3 | Deferred until the applicable release gates close. No configurable rules, approval or model-checking claim. |

## Reproduction and evidence

- [Profiled V8 10k repeat](evidence/2026-12-03-v8-profiling.md). API execution samples were dominated by BCrypt. Among recorded SQL statements, the tenant advisory lock accumulated the most time, much of it waiting.
- [Equivalent seed-52 input on the batched 10k configuration](evidence/2026-12-03-batched-10k.md). Canonical financial results matched. Co-location, intake shape, worker batch and verification transport differ, so the run does not isolate a throughput effect.
- [Verified 100k run](evidence/2026-12-03-100k.md). 100,000 payments, 365,000 events, 20,000 payouts, 245,000 journals, eight zero SQL counts, and 5,704 request latency samples.
- Final local release gate passed 26 Java tests and 3 Python tests with zero failures or skips. It verified whole-transaction retry at SERIALIZABLE and passed an additional 20-payment run. See [latest regression](evidence/2026-12-04-release-regression.log), [transaction-mode trials](evidence/2026-12-04-transaction-modes.md), [golden case matrix](evidence/golden-matrix.md), [core gates](evidence/core-gates.md), and [observability evidence](evidence/2026-12-03-monitoring.md).

## Next executable action

Repeat the 100k seed-52 run on an idle laptop to measure variance and record statement and lock statistics during drain. The latest verified configuration is:

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -HttpPort 58088 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2
```

The 100k result had 1,643.599 admitted events/s and a durable payout p95 of 1,194.513 seconds. Use durable completion, input hashes and the canonical oracle result when comparing an optimization. Expand single-tenant drain experiments before changing the locking boundary.
