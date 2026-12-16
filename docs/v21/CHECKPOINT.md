# V2.1 continuation

## Current phase and next exact action

Source and focused verification are in progress. No final V2.1 acceptance is claimed. Finish the running `return-direction` application mutation, then run `parent-limit` on an unused network. Next implement the four-mode repeated admission workload, inspect remaining worker failure classifications, RLS trade-offs, live contrast nodes and deterministic archive metadata. Requalify the affected final artifact and clean clone. Do not publish.

Worktree `VERITY-v21`, branch `codex/verity-v2.1`, baseline `23632de5a0eb79875f57782792b169d40a5f7701`. Existing worktrees and sites are protected. [Acceptance register](ACCEPTANCE.md) is the scope ledger.

## Completed checkpoints

See the appended observations in [ACCEPTANCE.md](ACCEPTANCE.md). CI portable Node tests, fresh V2 bootstrap defaults, generated PostgreSQL observations, HTTP 503 wait guidance and contribution/licensing preparation are committed in separate changes. Several still need final integrated verification.

## Pending acceptance

F1, W1, Q1 restart/explicit-mode checking, P1 measurement, V1 remaining mutation runs, A1, B1, S1, U1, R1, D1 clean reproduction and L1 hosting checks. O1 generated PostgreSQL comparison passed, subject to final regression. C1 local tests passed, hosted run requires separate publication authorization. H1 remains external.

## Last verification

- `node --test verify/test-console-pagination.cjs verify/product/charts.test.mjs verify/product/contrast.test.mjs verify/product/format.test.mjs` passed 14, no failures/skips.
- `python -B -m unittest verify.test_site_runtime -v` passed 23.
- Existing `scripts/verify-local.ps1` with local PostgreSQL image, port 59038 and network 10.111.198.0/24 ran `GeneratedLifecyclePostgresIT,LifecyclePostgresIT` plus `EventCodecTest`. Three unit and two integration tests passed, zero failures/skips.
- `python -B -m verify.compare_generated target/generated-lifecycle-observed.json` reported eight histories and 24 matching boundaries.
- Original lifecycle comparison and demo generator check passed.
- `./mvnw.cmd -B -ntp -Dtest=EventStorageFailureTest test` with cached dependencies passed after the expected missing-header failure.
- Refund-direction application mutation rejected as intended.

Private logs and preserved generated exports are under `.local/v21/`. Application mutation directories are under `.local/mutant-*`. Unsuccessful attempts remain retained.

## Environments

Cedar `verity-cedar21` uses base port 59060 and networks beginning at 10.111.190.0/24. It was stopped and disarmed, with all data retained. The focused test database at 10.111.198.0/24 was stopped by the harness. The first mutant at 10.111.200.0/24 stopped. The second mutant currently uses 10.111.201.0/24 and port 59041.

An agent-owned WSL `cat` session keeps Fedora alive during controlled tests. It must be terminated only after our workloads are stopped. Do not stop owner processes or use Docker cleanup. Check current resource usage and unused ports/subnets before each demanding run.

## Known limitations and decisions

Fresh defaults are conservative lab starting limits, pending comparative capacity measurements. Existing initialized deployments are preserved. Queue limits are not disk quotas. A 503 wait hint does not establish an uncommitted transaction. The signed client still retries only known queue refusals. Integrity, projection and unknown failures remain fail-closed. No expansion of worker quarantine is justified yet.

Claude's full remaining findings were supplied in chat. The original benchmark oracle remains intentionally strict. The new generated lifecycle oracle is separate. No RLS or dependency changes are authorized merely to increase a subjective rating.

## Recovery instructions

Inspect `git status -sb` and latest logs. Read the source and test diff before making changes. Do not rerun completed V2 gates without an affected input. Reuse the installed toolchains and image pins. The V2.1 wrapper runs from this worktree, with owner-local tool binaries available separately. Run generated checks using committed seed inputs. Preserve the original PRD checksum `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
