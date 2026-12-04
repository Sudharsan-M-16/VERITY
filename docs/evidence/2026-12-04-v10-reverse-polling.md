# V10 reverse-order polling and idle cost

Ran the released V10 binaries with 20 ms first and 100 ms second on fresh disposable volumes. Both used seed 52, two workers, 16 clients, HTTP batch 64, worker batch 8, keyed claims, batch rewriting, READ COMMITTED and PostgreSQL 18.7 with both durability settings on. Both verified 18,250 receipts, 5,000 payments, 1,000 payouts and 12,250 journals. The canonical digest matched the earlier pair and all eight SQL counts were zero in each arm.

The original wrapper stopped after verifying the 20 ms result because its log check used incorrect positional arguments. The 100 ms arm used a separate process-scoped wake request. Both Windows event windows recorded zero sleep or standby transition events. V11 PostgreSQL verification overlapped the 100 ms arm on the shared host, limiting the precision of the comparison.

| Metric | 20 ms | 100 ms |
| --- | ---: | ---: |
| Completed events/s | 355.128 | 261.765 |
| HTTP admission events/s | 2,180.806 | 2,033.940 |
| Receipt p50/p95/p99, ms | 415.642 / 772.484 / 1,224.689 | 436.388 / 890.553 / 1,352.085 |
| Durable payout p95, s | 54.224 | 73.669 |
| Maximum reconstructed sampled queue depth | 18,250 | 18,250 |
| Maximum reconstructed sampled oldest receipt age, s | 52.780 | 73.955 |
| Advisory lock calls / aggregate s | 2,679 / 35.697 | 2,679 / 10.364 |
| WAL generated during drain, MB | 164.633 | 162.235 |
| Idle queue claim calls/s, two workers | 91.571 | 19.484 |
| Idle worker CPU summed, % of one core | 14.181 | 5.819 |
| Idle DB CPU, % of one core | 9.585 | 6.339 |

The reversed run also favored 20 ms while draining and spent more cumulative time in the tenant guard. Shorter polling produced about 4.7× as many idle claims and 2.4× measured idle worker CPU. The two idle windows lasted about 20 seconds after worker warm-up, with the verified queue empty. Database idle WAL differed sharply between windows and can include background checkpoint work. This measurement cannot attribute idle WAL to polling. Keep the 100 ms default. Adaptive scheduling merits a separate idle and tail-latency test.

Queue ages were reconstructed from stored receipt and completion timestamps at the observed profiler times. They approximate queue residence and depend on pre-commit timestamps.

[Drain and resource data](2026-12-04-v10-reverse-polling.json) · [Idle and queue-age samples](2026-12-04-v10-reverse-idle.json)
