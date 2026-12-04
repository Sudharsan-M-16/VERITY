# V12 recommendation verification

The PostgreSQL integration fixture upgraded a released V11 schema, ingested four payout events, persisted a two-line split suggestion and verified its exact historical replay. A second suggestion exposed an overlap. Late bank evidence invalidated the original snapshot before worker completion, then yielded an ambiguous result after processing. The fixture checked tenant isolation, rejected altered retries and fractional inputs, verified restricted update and delete privileges, and checked that recommendation creation left the ledger and allocations intact.

Initial regression found that the old V10 upgrade test assumed exactly one remaining migration. The regression now asserts the distance from V10 to the current schema, and a separate test asserts exactly one migration from V11 to V12.

The seeded Java matcher test used seed `81219` with 128 trials across ten independent scenario labels. It tested both matching directions, explicit references, amount and time thresholds, refund evidence, unsupported currency, and pending and ambiguous candidates. Tenant boundary evidence comes from the PostgreSQL fixture.

| Labeled outcome | Unique recommendation | Abstention |
| --- | ---: | ---: |
| Exact | 128 | 0 |
| Inferred split or aggregate | 256 | 0 |
| Should abstain | 0 | 896 |

Observed suggestion precision and recall were 384/384 on this dataset, coverage was 30%, and abstention was 70%. Wrong suggestions were zero. The recommendation path has no allocator. Candidate evaluation p95 was 38.4 microseconds in the Java test, excluding PostgreSQL, HTTP and JSON. The fixtures examined up to six subsets. The enforced bound is 4,095. These designed synthetic scenarios do not establish real-world accuracy or tail latency.

The local suite passed 36 Java and 12 Python tests, with zero failures or skips, plus a 20-payment oracle smoke with all eight SQL checks and a real database restart. The preceding V11 100k remains the scale result. V12 adds an investigation path and leaves the financial worker unchanged.

The live V12 Compose walkthrough observed 14 queue completions and one adjustment in Prometheus. Grafana provisioned eight panels, and the auditor was denied scrape access. The recommendation demo returned two candidates, an overlap, stale historical replay and ambiguity abstention.

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-local.ps1 -NetworkSubnet 10.92.250.0/24 -DbPort 55454 -HttpPort 58128 -Durability -SmokePayments 20 -SmokeSeed 81 -SmokeClients 4 -HttpBatch 16 -WorkerBatch 8 -DatabaseVerify
python -m unittest discover -s verify -p 'test_*.py' -v
.\scripts\verify-observability.ps1 -NetworkSubnet 10.92.251.0/24 -ApiPort 58129 -GrafanaPort 53005
```

[Regression records](2026-12-04-v12-regression.txt) · [Design ADR](../adr/0009-durable-recommendations.md)
