# VERITY checkpoint · 2026-12-04

Workspace `C:\Users\sudha\VERITY`, branch `codex/verity-core`, PostgreSQL schema V8. GitHub confirmed private repository visibility and remote `main` at `5c86ffeb5c936c50d051b353e4f42ef2c1de3cb5`. The new experiment and verification changes are local. The original Recon checkout is preserved. The authoritative `MASTER_PRD.md` still has its supplied SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.

| Milestone | Verified scope and gaps |
| --- | --- |
| M0 | Fresh PostgreSQL migration, V5-to-V8 upgrade and payment-projection backfill, local worker/API startup, and pinned Compose deployment verified. |
| M1 | Durable intake and raw evidence, idempotency, scoped authorization, exact ledger arithmetic, refund caps, immutable records and linked reversals passed. The NDJSON path validates every event and tenant before using the same per-event receipt transaction. |
| M2 | Durable exact-reference and payout cases, source cutoffs, late resolution and reopening, safe ambiguity, and normalized payout allocations passed for the synthetic INR contract. Broader source completeness, unsupported-currency routing and maker-checker workflows remain open. |
| M3 | Concurrent workers, real process death, a database connection terminated during journal processing, unavailable storage, bounded retries, replay, and batch rollback passed. Full reviewer authorization is still open. |
| M4 | Two verified 100k runs matched their complete canonical financial state. Ten backlog profiles at 5,000 payments verified identical full state. The full-key query reached 261.785–267.982 events/s versus 225.803–232.355 in two joined controls. One additional driver batch-rewrite trial reached 280.628 events/s. The 100k timing result includes host standby and additional observation overhead. |
| M5 | Three Windows release-equivalent runs passed 27 Java tests each under joined, keyed, and keyed with pgJDBC rewriting enabled in Hikari. Six Python tests passed. All runs reported zero failures or skips. The keyed packaged smoke verified PostgreSQL outage/restart and a 20-payment workload. Prometheus/Grafana has prior local evidence. Hosted CI is pending authorization and cost confirmation. |
| P2/P3 | Verified a bounded TLA+ receipt/worker model and its partial-commit mutation. Verified six independent Python tests, including 384 seeded history or matching checks across three families. Configurable rule governance, maker-checker, broader matching, and the million-payment trial are deferred. |

## Reproduction and evidence

- [Profiled V8 10k repeat](evidence/2026-12-03-v8-profiling.md). API execution samples were dominated by BCrypt. Among recorded SQL statements, the tenant advisory lock accumulated the most time, much of it waiting.
- [Equivalent seed-52 input on the batched 10k configuration](evidence/2026-12-03-batched-10k.md). Canonical financial results matched. Co-location, intake shape, worker batch and verification transport differ, so the run does not isolate a throughput effect.
- [Verified 100k run](evidence/2026-12-03-100k.md). 100,000 payments, 365,000 events, 20,000 payouts, 245,000 journals, eight zero SQL counts, and 5,704 request latency samples.
- [Backlog drain evidence](evidence/2026-12-04-backlog-drain.md), [raw profile summary](evidence/2026-12-04-backlog-drain.json), and [research report](RESEARCH.md). The joined baseline recorded 225.803 completed events/s and 83.351 s payout p95 in the 5,000-payment drain. The same-configuration staged query recorded 185.563 and 105.710 s. Both verified the same payments, payouts, receipts, journals and eight SQL invariants.
- [Keyed 100k repeat](evidence/2026-12-04-100k-repeat.md). Complete oracle and SQL verification passed. Payout p95 from the last receipt was 1,363.670 s, including observed Windows Modern Standby, versus 1,194.513 s previously. At receipt admission the repeat recorded 2,512.573 events/s, versus 1,643.599 previously. The profiled repeat confirmed correctness. Timing needs an uninterrupted matched comparison.
- [Formal evidence](evidence/2026-12-04-tlc-results.txt). The good run exited `0`, generated 7,392 states and reached 1,741 distinct states at depth 17. The deliberately weakened transition exited `12` on `PostedFromTerminalEvent` at depth four. [Exact TLC commands](../verify/formal/README.md)
- [Keyed regression](evidence/2026-12-04-keyed-regression.txt) includes the concurrent refund cap fixture, real process failures, SERIALIZABLE retry and database restart. Separate runs checked the [joined control](evidence/2026-12-04-joined-regression.txt) and [batch rewriting](evidence/2026-12-04-rewrite-regression.txt). See the [transaction-mode trials](evidence/2026-12-04-transaction-modes.md), [golden case matrix](evidence/golden-matrix.md), [core gates](evidence/core-gates.md), and [observability evidence](evidence/2026-12-03-monitoring.md).

## Next executable action

The exact keyed regression and completed 100k commands were:

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:VERITY_WORKER_CLAIM_LAYOUT = 'keyed'
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.219.0/24 -DbPort 55442 -HttpPort 58100 -Durability -SmokePayments 20 -SmokeSeed 66 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
Remove-Item Env:VERITY_WORKER_CLAIM_LAYOUT
python -m unittest discover -s verify -p 'test_*.py' -v
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.220.0/24 -HttpPort 58101 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout keyed -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
```

The joined verification used `VERITY_WORKER_CLAIM_LAYOUT=joined` and `.\scripts\verify-local.ps1 -NetworkSubnet 10.92.221.0/24 -DbPort 55443`. The rewrite verification used `VERITY_WORKER_CLAIM_LAYOUT=keyed`, `SPRING_APPLICATION_JSON={"spring":{"datasource":{"hikari":{"data-source-properties":{"reWriteBatchedInserts":"true"}}}}}`, and `.\scripts\verify-local.ps1 -NetworkSubnet 10.92.224.0/24 -DbPort 55444`. Both used the same local Temurin installation.

Keep the host awake through both 100k runs. Run the matched joined control first, then the keyed layout with worker insert rewriting. Run each in a fresh Compose project with the same input, polling interval, durability, and profiler settings. The following two unused networks and ports were reserved for a future pair from this checkpoint:

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.225.0/24 -HttpPort 58104 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout joined -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
.\scripts\run-container-workload.ps1 -InputDirectory .local/workload-100k -NetworkSubnet 10.92.226.0/24 -HttpPort 58105 -HttpBatch 64 -WorkerBatch 8 -Clients 16 -Workers 2 -ClaimLayout keyed -WorkerPollMs 100 -RewriteBatchedInserts -ProfileConcurrent -ProfileIntervalSeconds 20 -CompletionTimeoutSeconds 3600
```
