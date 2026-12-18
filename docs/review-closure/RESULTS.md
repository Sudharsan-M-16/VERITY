# Final V2.1 review results

**All six review items passed locally for synthetic INR.** The starting point was `eab9fd7726ae032352e1ec24fe73a2306450eb65`. The clean regression and four new fault experiments used `eabc5efebb975e4e7c753792ea5502bf60a854ce`. The [evidence manifest](evidence.json) binds commands, exits, hashes, inputs and observations to their revisions. [Release holds](../RESIDUAL-WORK.md#v21-release-holds) remain in effect.

## Admission and signed retry

At `3be054e` (baseline code), a tenant inserted after bootstrap got **zero** policy rows despite the shared 256/128 gate. The controller lacked an unbounded warning. The [updated controller](../../scripts/site.py) at `119169bb183f2d36738fb2f782cbcba904267528` installs an [insert trigger](../../infra/managed-tenant-admission.sql) for managed V2 and V2.1 sites before starting writers. New tenants get 64/32 in the creating transaction. A raw [Flyway callback](../../src/main/resources/db/migration/afterMigrate.sql) warns when a tenant lacks both limits. It changes no policy. The integration log captured the warning.

| Check | Observed outcome |
|---|---|
| [Schema 25 → 26 and reapplication](../../src/test/java/com/verity/AdmissionPostgresIT.java) | Missing, disabled and paused 40/16 policies survived. A new default could be overridden to 7/3. Runtime tenant creation failed with SQLSTATE 42501. |
| Fresh managed V2, populated restart, then V2.1 upgrade | Shared 256/128 and both initial 64/32 policies observed. Insertions before and after upgrade received 64/32. Restart and upgrade retained 40/16, disabled shared and disabled second tenant. Operator warnings identified one unbounded tenant. |
| Signed posting before and after upgrade | Five new receipts then zero new receipts, five exact replays each time, identical receipt digest. Three journals, ₹1,000 capture, ₹20 fee, ₹980 bank, zero processor receivable. Eight SQL checks returned zero in each run. |
| Both limits binding | Existing `simultaneousApiInstancesDoNotOversubscribeOrConsumeOtherTenantCapacity` passed at baseline and in final regression. Two API instances admitted exactly 3 of 12 first-tenant offers at 3/1. A second tenant filled the two remaining shared slots at 5/2 and received 429 on its next offer. |

The [signed client](../../scripts/site_finance.py) formerly slept exactly two seconds. [Tests](../../verify/test_site_finance.py) and [controller cases](../../verify/test_site_runtime.py) exercise a two-second minimum plus 1–500 ms jitter after a recognized queue refusal. They cover request identity, renewed signing nonces, bounded retries and refusal to retry HTTP 503. The site smoke runs had zero pressure retries. The timing checks use deterministic offsets. See the [operator instructions](../PERSISTENT-DEPLOYMENT.md#v21-maintenance-and-new-sites).

The site used the existing enrolled V2 and V2.1 images pinned in [site configuration](../../scripts/site_config.py). The clean build includes the new warning callback. It is unsigned and was never substituted for either enrolled image.

## Source-derived financial comparisons

| Inputs | Distinct bodies | Stage patterns | Tenant executions | Compared cutoffs | Deliveries | Receipts | Journals | Reversal links | Active owners |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [Original identical-reference pairs](../../src/test/resources/generated-lifecycle.json) | 4 | 1 | 8 | 24 | 136 | 120 | 72 | 16 | 0 |
| [New independently seeded cases](../../src/test/resources/varied-lifecycle.json) | 8 | 8 | 8 | 27 | 97 | 97 | 67 | 5 | 41 |
| Total | 12 | 9 | 16 | 51 | 233 | 217 | 139 | 21 | 41 |

Counts of receipts, journals, reversal links and owners use each execution's last snapshot once. The [generator](../../verify/generated_lifecycle.py) removes only tenant identity when counting bodies and ignores within-stage order and values when counting event patterns. The eight chosen seeds exercise a single credit, a missing credit, a linked reversal and replacement, three-way split, ambiguous attribution, one-paise discrepancy, late settlement after close and a wrong reference. These are bounded cases.

The [exporter](../../src/test/java/com/verity/GeneratedLifecyclePostgresIT.java) queried historical reports at recorded database cutoffs after both tenants completed their histories. The [separate comparator](../../verify/compare_generated.py) matched **51/51** snapshots and reports. It checks receipt bindings, worker outcomes, account direction, amounts, linked reversals, decisions and evidence, allocation ownership and balances. Reports check the requested cutoff, source counts, payout totals, adjustments and account-normal balances, including unavailable amounts. Running Maven alone omits this independent calculation. The accounting specification is shared.

## Tenant and mutation controls

The earlier test covered payment cases and payout resolutions. [Additional cases](../../src/test/java/com/verity/PayoutTenantPostgresIT.java) exercised authenticated writers against foreign allocation, release, shortfall reversal and policy inputs. All ten POSTs were rejected (four 404, six 409). Exact rows across 21 financial, governance and audit tables in both tenants stayed unchanged after each request. A direct transaction test also required a 403 when a maker subsequently acts as reviewer.

Claude proposed the categories. The precise edits and assertions were selected locally. The [harness](../../verify/application_mutation.py) applied one change per archive and required a passing unmodified control plus the named assertion failure. Each inner run returned 1 and each outer verifier returned 0. All four archived sources were restored byte-for-byte and all four PostgreSQL containers stopped.

| Fault | Observed rejection signal |
|---|---|
| `idempotency` | A changed payload with a reused identity returned 200 DUPLICATE where 409 was required. |
| `tenant-predicate` | Foreign receipt lookup returned 200 where 404 was required. |
| `maker-review` | The application missed its 403. PostgreSQL's approval constraint still rejected the write. |
| `admission` | Disabling gate selection in an isolated V25 copy allowed 202 where 429 was required. The tracked migration is unchanged. |

The [five previous application faults](../v21/ACCEPTANCE.md) retain their original revisions. The ten corrupted governance exports are a separate verifier check.

## Regression and historical attribution

The [clean checkout procedure](../EXTERNAL-REPRODUCTION.md#v21-local-checkout) passed **242 tests** (12 Java unit, 68 PostgreSQL, 148 Python, 14 Node), zero failures, errors or skips. Windows 11 build 26300, PowerShell 7.4.13, Temurin 21.0.13.1, Maven 3.10.3 via the offline wrapper, Python 3.12.4, Node 24.15.0, FedoraLinux-42 WSL, Docker 29.5.3 and PostgreSQL 18.7. The portable check matched 63 HTTP operations. The integration and durability command exited 0. Storage interruption produced HTTP 503 and restart preserved receipts and completed accepted work. Seed 81 verified 73 events, 49 journals, 20 payment projections, four payouts and eight zero-violation checks. The compiled architecture gate, allocation, reversal, original lifecycle, demo, governance, generated and historical comparisons passed.

[Branch 1197f1c](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50128597546) and [main eab9fd7](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50129586939) share one tree. Each hosted run passed 231 tests (12/63/142/14) and 24 generated comparisons. The [original local record](../v21/qualification.json) predates those jobs.

[PR #7](https://github.com/Sudharsan-M-16/VERITY/pull/7) merged identical trees for [branch 1d760e8](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922) ([job 154941831735](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922/job/154941831735)) and [main 304adad](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661) ([job 154944066083](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661/job/154944066083)). Each passed **242 tests** (12 Java unit, 68 PostgreSQL, 148 Python, 14 Node) with zero failures, errors or skips. All **51 generated financial comparisons** and corresponding cutoff reports matched across 12 distinct histories, nine shapes and 16 tenant executions. The manifest records hashes of the retained log copies. The local JAR remains unsigned. Linden exercised earlier signed images only.

The [twelve retained trials](../v21/PERFORMANCE.md) offered 222.866, 91.617, 59.690 and 56.198 attempts/s at the median for disabled, shared, tenant and combined modes. Two 64-item caps could reach only 128 against a shared stop of 256 in combined mode. Client waits changed offered load. No new benchmark ran.

## Reproduction and retained attempts

After a clean regression, keep its XML and lifecycle export together in `target`. From the same checkout run one fault at a time using a fresh port, unused /24 and the verified image from the [integration commands](../EXTERNAL-REPRODUCTION.md#reproduce-integration-and-financial-checks). Replace `idempotency` with each other fault name above. Expect one specific negative assertion per experiment.

```powershell
python -B -m verify.application_mutation idempotency --control target/lifecycle-observed.json --image $db --port $dbPort --subnet $network
```

Private logs under `.local/review/` include the baseline admission probe and failing warning and jitter checks. Two focused test builds exited 1 before execution. The fixes disambiguated an AssertJ SQL warning overload and queried persisted status instead of an inaccessible outcome. Corrected runs passed. The first portable clone at `b915e63` exited 1 on a remaining fixed-delay expectation (2.012 seconds observed). At `eabc5ef` the test requires exactly 2.25 seconds for a controlled 250 ms offset. All other retry assertions remain. Focused repetitions are excluded from the totals.

For the site records in the manifest, the command prefix was `pwsh -NoProfile -File scripts/site.ps1 verity-linden21` and the suffix was `-V2Rehearsal`. In order the 15 actions were install V2 (port 43832, subnet index 22), start, queue for the first tenant, smoke, set first tenant 40/16, second tenant 0/0 and global 0/0, restart, health, upgrade to V2.1, health, queue for the new tenant, smoke, stop and status. A test script acting as `verity_owner` inserted a synthetic tenant before the limit changes and another after the post-upgrade health check. All calls returned 0. All nine services stopped with data preserved. Always choose fresh resources for reproduction.
