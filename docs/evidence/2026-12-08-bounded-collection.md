# Disk-backed workload collection

Implementation `ed81453`; tenant-label compatibility fix `23766e0`. The runner stages validated files, keeps the HTTP submission window bounded by client and batch settings, and spools exact event ID, source, and producer delivery ID. Unique indexes reject repeated acknowledgments. PostgreSQL output streams from one repeatable-read snapshot. SQL-snapshot receipts must agree with the acknowledged identities and all must be DONE. Canonical output is sorted and hashed incrementally against the independently generated answer. Exact nearest-rank receipt percentiles come from a local SQLite index. Raw samples now live in `receipt-latency-ns.txt`. The HTTP fallback verifies receipt IDs and processing status, which are the identity fields exposed by its endpoint.

```powershell
python -m unittest discover -s verify -p 'test_*.py'
.\scripts\run-container-workload.ps1 -InputDirectory .local/omega-v17-1k -NetworkSubnet 10.93.39.0/24 -HttpPort 58157 -HttpBatch 32 -WorkerBatch 8 -Clients 4 -Workers 2 -ClaimLayout joined -ProfileDrain -ProfileIntervalSeconds 2 -CompletionTimeoutSeconds 300
.\scripts\run-container-workload.ps1 -InputDirectory .local/omega-v17-10k -NetworkSubnet 10.93.43.0/24 -HttpPort 58161 -HttpBatch 32 -WorkerBatch 8 -Clients 4 -Workers 2 -ProfileConcurrent -ProfileIntervalSeconds 8 -CompletionTimeoutSeconds 600
```

| Payments | Receipts | Payouts | Journals | Observed SQLite bytes | Expected SQLite bytes | Python runner elapsed after expected oracle |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 3,650 | 200 | 2,450 | 1,228,800 | 2,744,320 | 27.913 s |
| 10,000 | 36,500 | 2,000 | 24,500 | 12,337,152 | 27,410,432 | 227.876 s |

The 1k run verified the receipt and observed-state spool before the input-staging and partition changes. The 10k run exercised the staged single-tenant path and exact payment projection export, matched digest `3b2f8c769ce03cdcad7aad69bc3b4dff0acd1ca4136590181c031b0c977efef6`, and returned eight zero-count SQL checks. Both runs used seed 52 and maintained fsync and synchronous commit. At 10k the Python benchmark process peaked at 58,626,048 bytes across 435 approximately half-second working-set samples. Expected and observed SQLite figures are file sizes, with additional staged inputs, export files and SQLite transient storage. Process and configuration differences preclude interpreting these workloads as a controlled throughput comparison.

The 10k run measured 105.559 cumulative advisory-lock SQL seconds across 5,342 calls, approximately 490 MB of generated WAL and 19,374,055,424 cumulative temporary bytes from PostgreSQL. The concurrent profiling loop included database introspection. Restore and monitoring checks shared the host. These counters establish resource activity for this configuration. They cannot attribute temporary bytes to reconciliation alone or establish a claim-layout improvement. See the [counterbalanced claim test](2026-12-08-v17-claim-control.md) for the control data.

Fresh preflight captured 195,113,902,080 available bytes on the Windows volume, 926,763,950,080 available bytes in the WSL filesystem and 11,360 MiB available as reported inside WSL. Windows reported 482,728 KiB free physical memory under the concurrently executing local gates. Scaling the measured 100k database size, WAL and observed durations by ten suggests 31.9 GB of database files, 79.4 GB cumulative WAL generation, roughly 181 GB cumulative temporary writes, 1.32 GB of staged input and around 4.55 hours. Cumulative writes differ from peak retained storage. PostgreSQL temporary files and Windows host memory still need an isolated resource envelope. The optional 1M run was deferred on runtime, limited observed host headroom and unmeasured peak database temporary storage.

Python coverage checks missing, repeated, conflicting and out-of-order observations, cross-tenant labels, exact latency ranks, recovery replay, mutation of a canonical export and removal of a balanced fee journal. The verified scope covers the Python oracle and streaming verification paths at their tested sizes. The generator, PostgreSQL execution plans and surrounding profiler are outside that memory claim.

Raw runs are `.local/verity-check-cea94738d6-workload/` and `.local/verity-check-5c2b7f2b54-workload/`, with host samples in `.local/omega-bounded-10k-memory.csv`.

The balanced two-tenant regression initially rejected the partition labels because they carry a tenant field. Revision `23766e0` checks that field against the selected tenant before it removes the field for canonical comparison. A regression exercises both partition layouts and rejects a foreign tenant. The PostgreSQL rerun at `23766e0` matched both independent tenant results for all 3,650 receipts and all eight SQL checks. Aggregate durable completion was 223.609 events/s over 16.323 seconds.

```powershell
.\scripts\run-container-workload.ps1 -InputDirectory .local/omega-v17-tenants-balanced -NetworkSubnet 10.93.47.0/24 -HttpPort 58164 -HttpBatch 32 -WorkerBatch 8 -Clients 4 -Workers 2 -CompletionTimeoutSeconds 300
```

Evidence `.local/omega-bounded-two-tenant-retry.log` and `.local/verity-check-1d0cf06645-workload/`.
