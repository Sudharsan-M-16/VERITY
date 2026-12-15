# Verified portfolio claims

## Commercial console

Defensible description for application `a963029569ceab2876c5d3e03f8fcd8d977dca9e`

> VERITY follows synthetic INR receipts to double-entry journals, reconciles processor and bank evidence and separates proposals from independent decisions. Its role-based console connects transaction search, settlement differences, allocation history, approvals and cutoff-matched exports. Local browser and database tests exercised those workflows on a persistent single-host deployment.

- [Real screen captures](product/DESIGN.md) cover 320–1920 CSS px. [Browser automation](product/evidence/a963029-browser.json) recorded 13 flows, 149 layouts and 83 axe checks. No WCAG conformance or user adoption claim follows.
- The [signed product batch](product/evidence/a963029-site.json) recorded 186 new receipts and verified 186 replays. Its 36 payouts include 27 matches. The dashboard screenshot also includes smoke and governance records. Never present the site's percentage as the fixture's match rate.
- [Actual qualification](product/verification.md) distinguishes the current application, previous images, dated supplier records, model bounds and trial failures. Report [lab measurements](product/performance.md) with their population and browser. The 100,000-payment trial remains `1d6311b` only.
- The [remaining holds](RESIDUAL-WORK.md) prevent a claim of unconditional V29 approval, independent audit, trusted production operation, guaranteed uptime or legal compliance.

The sections below describe earlier candidate evidence.

## Persistent deployment evidence

An isolated local deployment retained the original synthetic receipts, identity grants and three monitoring samples through service recreation. A separate [recovery drill](evidence/persistent-site.md) matched 145 table summaries, posted fresh signed INR events and reproduced a fixed-cutoff report. These results concern a specific local profile on one machine. The [published checkpoint](evidence/owner-9535cbb.md) has a separate hosted CI result. No production deployment or independent approval follows.

### Scoped release evidence

[3630245](RELEASE-CANDIDATE.md) passed 158 tracked tests across four suites. On a single host, the [recovery drill](evidence/3630245-recovery.json) took 13.778 seconds through a verified new posting. This is one observation. No production recovery objective, regulatory approval or independent validation was established.

### Local financial evidence

- On [fa79a57](evidence/fa79a57-financial.json), checked 20 synthetic INR payments, four payouts and 49 journals against an independent software oracle. The 150-paise discrepancy remains visible in both the payout and the ledger. [Replay the comparison offline](EXTERNAL-REPRODUCTION.md).
- Exercised two populated review inboxes in Edge, historical CSV consistency through a reversal, and database interruption with queue alert and recovery. A separate same-host restore compared 44 tables and preserved the original journal history across application rollback and return. [Exact scope and limits](RELEASE-CANDIDATE.md)
- The owner’s 143-test regression belongs to 0b11d3d. The rebuilt application has a focused financial regression. Neither establishes independent assurance or production adoption.

### Historical experiments

Enterprise revision 1d6311b [processed 365,000 events across 100,000 synthetic payments](RESEARCH.md) on one Windows/WSL host. The independent disk oracle matched 245,000 journals and 20,000 payouts. All 100,000 payment projections matched and eight SQL checks returned zero violations. Admission averaged 1,455.985 events/s and recorded completion averaged 228.961 events/s. Payout p95 from last receipt was 1,285.192 s. One profiled trial establishes neither production capacity nor a speedup over OMEGA.

On local PostgreSQL 18.7, five Enterprise 1k trials checked balanced and 90/10 tenant workloads with one or two workers, including forced loss of a worker in a backlog. [Run 58](RESEARCH.md#worker-interruption-under-backlog) completed all 3,650 events, with 1,000 independently compared payments, 200 payouts, 2,450 journals and eight zero-count SQL checks. These observations do not establish a fairness bound. [Release verification](RELEASE-GATES.md) includes 49 Java tests, two browser fixtures and six bounded TLC models with mutation detection. FX remains offline review arithmetic only.

Local Enterprise harness `4f1ee04` restored a timeline 1 PostgreSQL backup through promotion to timeline 2, detected three invalid recovery inputs and checked 96 SQL outcomes across 12 synthetic financial states. The original application image was `10ee703`. [Measured scope](evidence/2026-12-12-recovery-drill.md). At `878e0e4`, a [signed INR statement drill](design/contracts.md#synthetic-bank-credit-csv-v1) preserved receipt identity on replay and verified exact postings for two synthetic credits. Neither exercise used a real bank or an independent host.

Enterprise local experiment at `10ee703` recovered a pending capture across a manually fenced primary failure and verified exact INR journals after promotion. A separate physical restore excluded a later capture and accepted a new posting through the rollback image. [Evidence and scope](evidence/2026-12-12-recovery-drill.md)

OMEGA is published on GitHub at `370e1a0a75ef8ecb91fa8e9e53319c2d1acf2c9a`. It carries the locally verified candidate with documentation updates. Hosted OMEGA verification is pending. The V13 hosted result below remains historical. [Publication audit](STATUS.md#omega-publication-audit--2026-12-08)

- Built disk-backed receipt and financial state verification. The 10,000-payment run matched 36,500 receipt identities and 24,500 journals, with a sampled Python working set below 59 MB. The two-tenant run matched each tenant independently. [Evidence](evidence/2026-12-08-bounded-collection.md)
- Restored a governed reconciliation fixture into a separate PostgreSQL cluster. Verified 27 table digests, runtime access controls, eight SQL invariants and a historical API receipt. [Evidence](evidence/2026-12-08-off-cluster-restore.md)

- Built a Java 21 and PostgreSQL reconciliation engine with durable exact-reference investigation history, immutable payout allocations, and balanced double-entry journals. Real PostgreSQL tests exercised identity conflicts, refunds, linked reversals, and tenant boundaries. [Core gates](evidence/core-gates.md)
- Tested concurrent workers with forced process death, a backend connection terminated during journal processing, lost acknowledgments, whole-batch rollback and restart. Benchmarks preserved the expected ledger and payout projections. [Release regression](evidence/2026-12-04-release-regression.log)
- Independently reconciled four 100,000-payment synthetic runs with 365,000 durable events, 20,000 payouts and 245,000 journals each. All produced the same canonical financial digest and eight zero-count SQL checks. [Original run](evidence/2026-12-03-100k.md) · [Repeat](evidence/2026-12-04-100k-repeat.md) · [Matched pair](evidence/2026-12-04-matched-100k.md)
- Profiled JVM and PostgreSQL activity during a 10,000-payment run, then added opt-in authenticated NDJSON and worker transaction batching. The same input yielded the same verified payout and ledger digest in the second configuration. [Profile](evidence/2026-12-03-v8-profiling.md) · [Batched workload](evidence/2026-12-03-batched-10k.md)
- Verified an authenticated Prometheus scrape and a six-panel Grafana dashboard on a disposable local Compose stack. [Monitoring evidence](evidence/2026-12-03-monitoring.md)
- Repeated a 250-payment control workload across HTTP and worker batch configurations and READ COMMITTED versus SERIALIZABLE. All eight trials produced the same canonical financial result. [Transaction-mode evidence](evidence/2026-12-04-transaction-modes.md)
- Modeled receipt durability, two-worker claims and atomic economic completion in TLA+. TLC explored 1,741 distinct states with two modeled crashes. A deliberate partial commit produced the expected counterexample. [Scope and reproduction](../verify/formal/README.md)
- Checked 128 seeds for valid replay, 128 for adversarial input, and 128 for exact-reference payment boundaries in the independent Python verifier. The cases include conflicting transport identities, missing fees, ambiguity, and one-minor-unit deltas. [Property tests](../verify/test_properties.py)
- Used PostgreSQL plans and controlled 5,000-payment drains to reduce cumulative claim SQL from 25.1–25.4 to 3.5–3.6 seconds. The candidate reached 262–268 completed events/s across two runs versus 226–232 across two controls and verified the same financial output. [Backlog experiment](evidence/2026-12-04-backlog-drain.md)
- Implemented immutable, tenant-scoped payout policies with bounded candidates, verified preview publication, and cutoff replay of prior versions. Added two-person manual payout review with current-version checks, append-only evidence, and zero journal changes on approval. [Governance](design/payout-governance.md) · [PostgreSQL regression](evidence/2026-12-04-v10-regression.txt)
- Held one tenant's advisory lock in PostgreSQL while another tenant posted a payment with the same source and business references. The test observed separate receivables of 100 and 200 minor units. [Local verification](evidence/2026-12-04-v10-regression.txt)
- Reversed the order of the V10 polling comparison, verified identical financial output, and measured the resulting idle-CPU and empty-queue claim costs. [Reverse-order polling evidence](evidence/2026-12-04-v10-reverse-polling.md)
- Implemented a PostgreSQL-backed shortfall write-off with maker-checker authorization, immutable evidence, a unique economic identity and atomic journal posting. Verified rollback under an injected journal-line failure and concurrent replay of the same approval. [V11 regression](evidence/2026-12-04-v11-adjustment-regression.txt)
- Verified 100,000 synthetic payments on V11 against an independent oracle and eight SQL invariants, including 245,000 expected journals. [V11 100k](evidence/2026-12-04-v11-100k.md)
- Verified a V11 adjustment in Prometheus and eight Grafana panels on a disposable Compose stack with scoped scraping. [Observed metric samples](evidence/2026-12-04-v11-monitoring.txt)
- Verified separate tenant financial state across six synthetic runs at 1, 2, and 4 workers. Compared throughput, queue latency, and tenant-lock waiting under balanced and dominant traffic. [Multi-tenant matrix](evidence/2026-12-04-multi-tenant.md)
- Built durable, tenant-scoped payout recommendations with immutable evidence, bounded integer subset search, stale detection and replay. Java evaluation matched 1,280 independently labeled synthetic cases including 896 abstentions. [V12 evidence](evidence/2026-12-04-v12-recommendations.md)
- Added a PostgreSQL-enforced ownership key shared by automatic and reviewer-approved payout allocations. Verified a populated V12 upgrade, overlapping approval races, rollback of partial claims, stable retry, and unchanged balances for an approved 40 + 60 settlement. [V13 release gate](evidence/2026-12-04-v13-release.md)
- Checked 98 distinct states in a bounded TLA+ model of movement ownership and detected deliberate double ownership by automatic and manual allocation. [Model and evidence](evidence/2026-12-04-v13-release.md)
- Published V13 to private GitHub `main` at `f9772f6` by fast-forward. The existing manual hosted run passed 6 Java unit, 32 PostgreSQL integration and 12 Python tests on the same SHA. [Release commit](https://github.com/Sudharsan-M-16/VERITY/commit/f9772f67d469cffbdc1d1156d1245d9c936edd09) · [Hosted run](https://github.com/Sudharsan-M-16/VERITY/actions/runs/47375010329)
- Implemented tenant-scoped historical integrity reports with CSV export and automatic payout evidence. A real PostgreSQL fixture verified cutoff separation and reproduced the original report after a later settlement arrived. [Verification](STATUS.md) · [Contract](design/integrity-reporting.md)
- Verified durable tenant-scoped reconciliation runs on PostgreSQL, including concurrent submission and worker claims, idempotency conflicts, API restart and stable results after late evidence. [Checkpoint](STATUS.md) · [Transaction design](adr/0011-scoped-reconciliation-runs.md)
- Verified that killing a packaged worker during a scoped-run outcome write leaves the accepted run available for completion by a second worker. Added independent Python checks for worked historical report and recomputation outputs. [Checkpoint](STATUS.md)
- Verified PostgreSQL-backed bounded retries and idempotent administrator recovery for dry runs. Independent fixtures confirmed preserved policy and historical payout totals after redrive, and a concurrent report retained its snapshot across a journal commit. [V14 evidence](STATUS.md)
- Added append-only, evidence-linked payment notes and versioned maker-checker reviews. Real PostgreSQL tests checked competing approvals, reopening after late evidence, stale-version rejection and no journal change from classification. [Evidence](STATUS.md)
- Verified controlled release of manual payout ownership with preserved historical evidence, competing-review rejection and rollback after session termination. Independently verified an exact compensating shortfall reversal linked to the original journal. [V15 checkpoint](STATUS.md)
- Verified migration of pre-existing manual ownership and safe automatic reacquisition with two independent worker processes. An independent fixture checked unchanged release journals and ownership across three cutoffs. [Checkpoint](STATUS.md)
- Verified source- and tenant-scoped HMAC intake with concurrent nonce protection, rotation and persistent revocation. The INR-only boundary rejects authenticated unsupported currency before posting. [V16 evidence](STATUS.md)
- The independent software oracle verified 10,000 payments at V17 `a15250b`, covering 36,500 receipts, 2,000 payouts and 24,500 journals. A disk-backed expected-state oracle reproduced the canonical digest. [Evidence](evidence/2026-12-07-v17-10k.md)
- Verified 100,000 payments, 365,000 new source receipts and 245,000 journals at V17 `346ead5`. The bounded verifier matched the historical canonical digest using a sampled 28.5 MB peak working set. [V17 100k evidence](evidence/2026-12-08-v17-100k.md)
- Verified balanced and dominant two-tenant workloads at V17 `9fae181` using independent tenant results and eight PostgreSQL checks. A counterbalanced claim test measured lower claim SQL time for keyed and higher durable event throughput for joined at the tested scale. [Tenant trial](evidence/2026-12-08-v17-tenant-topology.md) · [Claim comparison](evidence/2026-12-08-v17-claim-control.md)

### Enterprise application 0ac8f83

[Local release evidence](RELEASE-CANDIDATE.md) verifies a browser-driven analyst and reviewer reversal, original-journal linkage, exact financial CSV changes and replay safety. Local inventory covers 79 nested Java libraries and 140 installed Debian packages. This is an inventory, with no independent vulnerability clearance. [Both 10k pairs](RESEARCH.md#reverse-order-and-spill-diagnosis) reduced collector SQL time but disagree on throughput direction. No application acceleration claim.

### Allocation and pacing update

[Browser allocation and release](RELEASE-GATES.md#allocation-browser-verification) at 018b591 and [four paced workloads](RESEARCH.md#paced-tenant-trials) at 3d58718 are VERIFIED_LOCALLY. Manual review requires ID handoff. The finite trials establish progress and drain under the tested conditions. Long-duration overload, admission controls, independent review and off-host resilience remain open.

At d6a88b6 a six-connection fixture recorded ten temporary storage failures. Ten retries and verification replays preserved the identities and both tenant digests matched the control. [Measurements and negative trials](RESEARCH.md#bounded-connection-pressure-at-d6a88b6). No production capacity claim.
