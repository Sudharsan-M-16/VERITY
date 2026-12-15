# Console and read-path measurements

## What changed

The first signed product render in this local sample painted its largest content at **196 ms**. Maximum observed layout shift was **0.05181**. The slowest of the eight measured interaction p95s was **63.5 ms**. The previous application exceeded the project layout-shift budget of 0.1. Keep that failed result in the comparison. Each result applies to one short authenticated session, a synthetic tenant and the tested host.

| Data | Application and site | Driver revision | Exit |
|---|---|---|---|
| [Before, browser](evidence/timing-3630245.json) | `3630245de3f773c0ed251a48c5421bb66f04a205` on Maple | `7b4b7325c31cdf85124d38e7cb023e9f24893fb8` | 1, CLS 0.14259 |
| [Before, read lab](evidence/reads-3630245.json) | Same Maple application | `1202cf9292c4758f920132185cfe98c7a06e786a` | 0 |
| [Product, browser](evidence/a963029-timing.json) and [reads](evidence/a963029-reads.json) | `a963029569ceab2876c5d3e03f8fcd8d977dca9e` on Larch | `252e9f4b525129daa13114ffc1dbc94a3df9c3be` | 0 both |
| [Paired SQL](evidence/a963029-queries.json) | `eb001ec7a5958740f5b260e0be0432352d35ad1c` and `a963029569ceab2876c5d3e03f8fcd8d977dca9e` query text against one Larch snapshot | Same product driver | 0 |

Windows 11 Home 10.0.26300, i7-13620H, 16 logical CPUs, 33,172,468 KiB physical memory. Fedora 42 under WSL, 15,806 MiB, Docker 29.5.3, Compose 5.1.4. PostgreSQL 18.7. Chromium 148.0.7778.96 on Fedora, 1440 × 960, loopback TLS, one active browser. Both sites used the signed worked scenario and 36 generated payments with 36 payouts. They had distinct identities, receipt IDs, clocks and governance activity. The [site record](evidence/a963029-site.json) describes replay. This is a paired method with comparable inputs, not an identical disk image or controlled field trial.

## Browser observations

[Browser method](../../verify/product/performance.cjs) samples a first authenticated navigation followed by five reloads. It waits for fonts and two animation frames after the named target appears. Each action starts at its browser click timestamp. Twelve cycles follow two warmups. Nearest-rank p95 is the maximum with these small samples. One cycle opens 25 rows, pages forward, filters to nine `TXN-8040` references, inspects TXN-80401 and visits Ledger, Reports, the generated report and Overview. Authentication time is outside the measured path. No browser errors were recorded.

| Time in ms | Earlier median | Earlier p95 | Product median | Product p95 |
|---|---:|---:|---:|---:|
| Warm LCP | 64 | 64 | 136 | 144 |
| Transaction table | 61.9 | 63.6 | 61.9 | 63.2 |
| Next page | 59.9 | 63.3 | 61.8 | 62.9 |
| Prefix filter | 47.1 | 63.8 | 62.5 | 63.2 |
| Transaction evidence | 46.6 | 97.1 | 62.4 | 63.3 |
| Ledger | 62.7 | 63.9 | 62.1 | 63.2 |
| Reports | 29.7 | 30.7 | 28.9 | 44.2 |
| Generate | 47.0 | 63.3 | 62.3 | 63.4 |
| Overview | 96.4 | 97.4 | 62.6 | 63.5 |

The [Web Vitals thresholds](https://web.dev/articles/vitals) informed local budgets of 2,500 ms LCP, 0.1 CLS and approximately 200 ms for interaction. Click observations with an interaction ID and a 16 ms observer threshold yielded 95 entries, median and p95 16 ms, maximum 32 ms. These entries omit shorter events and are distinct from end-to-render measurements. No field INP or population percentile was measured.

**Cost of the richer view.** The first resource transfer rose from 51,278 to 504,690 bytes, six to thirteen resources. The [local font](REFERENCES.md) accounts for 352,240 bytes. Warm LCP rose 80 ms at p95. The earlier first navigation painted at 604 ms and reached its readiness target at 665.6 ms. The new readiness target appeared at 232 ms. The two views have different paint candidates. Do not infer an acceleration factor. Additional rendering and data add work to filter, detail and report actions. Their median changes were within approximately one 60 Hz frame and measured p95s stayed within budget. The console uses server pagination. It does not render the historical 100k dataset in one table.

## Read cost and capacity

[Read lab](../../verify/product/read_lab.py) sends eight bounded requests per cycle over both TLS ports with one synthetic auditor session. Each stage warms up with 16 requests. It measures 12 cycles per client for payments, prefix, payouts, journals, operator activity, receipt activity, open cases and an integrity report. List limits are 26. A failed request or missing fixture result stops the lab.

| Site | Clients | Successful reads | Elapsed s | Reads/s | Highest endpoint p95 ms |
|---|---:|---:|---:|---:|---:|
| Maple 3630245 | 1 | 96 | 1.2689 | 75.65 | 19.802 |
| Larch a963029 | 1 | 96 | 1.2983 | 73.94 | 23.727 |
| Maple 3630245 | 4 | 384 | 1.3899 | 276.28 | 21.764 |
| Larch a963029 | 4 | 384 | 1.3680 | 280.70 | 23.163 |

All measured requests completed. Responses grew where the product includes evidence. The largest ledger page in the four-client sample increased from 9,145 to 15,837 UTF-8 bytes. Payments rose from 1,693 to 6,449. This keeps list sizes bounded and supplies amounts, timestamps, reasons and links without per-row client fetches. The small 1-client throughput drop and 4-client increase do not establish a trend or saturation point.

[SQL comparison](../../verify/product/query_plans.py) extracts the read statements from the two Git trees and uses `EXPLAIN (ANALYZE, BUFFERS)` as the runtime role in one read-only repeatable-read transaction with a five-second per-statement timeout. Two warmups and 12 measured rounds alternate order. The sample contained 200 source events, 120 journals, 113 payment and 163 payout decisions. The 12 earlier and 23 product variants include first and subsequent pages, filtered and date order, lifecycle, case evidence, ledger and activity. No product sample recorded a shared-block read or temporary write. These were warm plans.

| Query | Earlier median ms | Product median ms | Product p95 ms | Interpretation |
|---|---:|---:|---:|---|
| Open cases | 0.461 | 0.5055 | 0.848 | Highest measured p95. Evaluates latest decisions over both scopes. |
| Journals | 0.073 | 0.219 | 0.366 | Additional source, proposal and reversal joins plus paired line values for the selected page. Median increase of 0.146 ms. |
| Operator history | 0.0675 | 0.166 | 0.223 | Adds linked records. |
| Receipt history | 0.027 | 0.068 | 0.133 | Adds event context. |
| Payment recent continuation | — | 0.161 | 0.267 | Uses a timestamp and reference key. |
| Payout recent continuation | — | 0.2095 | 0.358 | Ordering and filtering operate on latest decisions. |
| Optional activity | — | 0.1275 | 0.183 | Daily sums use the same report snapshot. |

A page bound limits returned rows. Aggregate histories, sorting and newest-per-reference work can still grow with the tenant. Large tenants need representative cardinalities, cache conditions and writer load before any indexing decision. Monitor query time, pool wait, advisory locks, oldest work, quarantine, temp I/O and WAL. Additional API instances share the database. Tenant serialization still constrains a hot writer. Scaling clients cannot remove that limit.

## Resources and limits

Three product browser-run Docker snapshots show API 268.5–271.7 MiB, peer 207.8–208.6 MiB, database 112–115.5 MiB and worker 148.1 MiB at those instants. CPU examples at completion were 6.79%, 0.17%, 5.10% and 1.04% respectively. These measurements exclude identity and monitoring and are not peaks. JS heap varied from 9,317,776 to 14,581,016 bytes, ending at 11,665,688. DOM node counters fell from 13,012 to 4,494 and later to 2,849. Reclamation is visible during this run. Twelve cycles cannot rule out a long-session leak.

Both sites share one host. No independent failover, WAN latency, sustained SLA or concurrent posting capacity follows from these reads. See [historical research](../RESEARCH.md) for writes, admission versus completion and the limited 100,000-payment result on `1d6311b`. No workload at that scale was rerun here. A million-payment run requires measured WAL, temporary storage, free memory and an explicit research need.

Reproduce on a fresh, signed synthetic site after the fixture and before manual decisions using [the verification commands](verification.md). Different hardware, browser releases, clocks, fonts and evidence populations can move these results. Preserve failed output before comparing.

### Repeating a measured read

Run the [fresh-site procedure](../EXTERNAL-REPRODUCTION.md#live-product-journey) through `read_lab.py`, leaving the supervisor up. Before starting the maker and reviewer steps, run this separately from PowerShell in a full Git checkout, with the same fresh site name. The tool extracts both SQL versions from Git and invokes the Fedora database. Do not compare two different evidence populations as a code-only effect.

```powershell
$rev = 'a963029569ceab2876c5d3e03f8fcd8d977dca9e'
$plans = Join-Path .local/product ("plans-" + [guid]::NewGuid().ToString("N") + ".json")
python -B -m verify.product.query_plans verity-office $rev $plans
```

The retained measurements used Larch, the review example uses another name. Review row counts, buffer activity, p95s and query fingerprints together. The original experiment retained admission and completion on older application revisions. There is no new write-capacity estimate in these read samples.
