# V2.1 continuation

## Current phase and next exact action

Inspect `.local/v21/admission-repeat-driver.log`, each trial's exit and the actual Docker state before starting a demanding job. One complete round of four signed trials passed from `0f1b7cd`. The next trial was interrupted during setup and has no result. Its files remain under `.local/v21-admission-final/05-disabled.*`. Two more rounds launched from `d277600` on unused subnets 214–221, port 59031. The only intervening files at launch are the OpenAPI description and agent navigation. Keep each actual checkout revision from `configuration.json`. The frozen application and workload inputs are unchanged.

After the driver exits, validate every per-tenant oracle, SQL check, trigger cost, snapshot, reviewer response, replay and resource log. Then run the signed deployment, browser and clean-clone regression on the final inputs. No publication.

## Completed focused checks

- Baseline `23632de5a0eb79875f57782792b169d40a5f7701`. Worktree `VERITY-v21`, branch `codex/verity-v2.1`. Master SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- O1 `e31684b`, eight generated histories agreed at 24 PostgreSQL boundaries. Original three boundaries still agree. V1 `6ae6a0c`, the three added Java mutants were rejected on the intended mismatches at `e401af7` and `ca76a86`. Raw per-mutant source and output checksums remain in `.local/mutant-*/result.txt`.
- Q1 `1ba182a`, live fresh V2 defaults and replay succeeded. Storage response `f418953` passed the previously failing wait-hint and redaction test. Site controller `c6f3aac` passed 23 site tests. W1, RLS and B1 conclusions are in [the review](REVIEW.md).
- App `d08752a3392787b9a8990030877f551ee0927957`, image `sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7`. Windows and pinned Linux builds produced the same JAR. Preserve the clean build clone `.local/v21/build-d08752a` and original build evidence.
- C1 `3b20569`, D1 `e401af7` and `06738ad`, contribution, reporting, owner decision and native Node CI checks in place. Hosted execution remains excluded.

## Pending acceptance IDs

F1, W1 full regression, Q1 restart and upgrade, P1 analysis, A1, C1 final local checks, S1 inventory and review, U1, R1, D1 clean reproduction and L1. H1 is external. See [acceptance](ACCEPTANCE.md). No new marketplace features, outreach, distributor terms or licenses.

## Last verification commands and results

`python -B -m verify.compare_generated target/generated-lifecycle-observed.json` reported eight histories and 24 boundaries. `./mvnw.cmd -B -ntp -Dtest=EventStorageFailureTest test` reported one pass, no errors or skips. First workload round reported four exits of zero. Repetition command already launched, do not duplicate it.

```powershell
python -B -u -m bench.admission_trials --input .local/v21/input81 --revision d08752a3392787b9a8990030877f551ee0927957 --image sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7 --database-image sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 --trials 2 --first-subnet 214 --name v21-admission-repeat
```

## Running environments and safe recovery

The trial runner uses one fresh project per test and stops each stack while keeping the volumes. Check the exact project in the current log. Do not prune, remove resources or stop unrelated processes. Use only the named workload's Compose stop command if the driver was interrupted with an active stack. Cedar `verity-cedar21` (base 59060, networks starting at 10.111.190.0/24) was stopped and disarmed on V2. Keep it for populated upgrade. Site stop is `pwsh -File scripts/site.ps1 verity-cedar21 stop -V2Rehearsal`. Stop the test-only WSL keepalive when all testing ends.

## Known limitations and decisions

Queue thresholds are bounded starting settings. Confirm measured headroom before tuning. A storage wait hint cannot establish commit outcome. Unknown and integrity failures retain transaction rollback. No additional reachable record-local error or justification for a blanket SQLSTATE policy was established. Accounting interpretation, organizational trust and human use remain external.

## Recovery instructions for a fresh agent

Verify branch, tree, PRD and resources. Reuse successful trials and immutable inputs. Incomplete trials have no exit and must never enter aggregates. If necessary use a new evidence name, a fresh unused /24 sequence and only missing rounds. Raw logs, private site settings, trust material and databases stay outside Git.
