# V2.1 continuation

## Current phase and next exact action

Check the Maple start logs in `.local/v21/maple-start-*.log` and Docker before continuing. At `055c7f2` two Maple installs, validation, startup, health, smoke, queue and audit all returned zero. Smoke verified five receipts and their replays, three journals and eight zero checks. Global 256/128, tenant 64/32. Verify queue pressure, product demonstration, live browser and paired restoration. Then exercise the populated Cedar V2 to V2.1 upgrade, adjacent rollback and return. Run the portable demo and clean-clone regression. Keep only sanitized evidence in Git.

## Completed focused checks

- Baseline `23632de5a0eb79875f57782792b169d40a5f7701`. Worktree `VERITY-v21`, branch `codex/verity-v2.1`. Master SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- O1 `e31684b`, eight generated histories agreed at 24 PostgreSQL boundaries. Original three boundaries still agree. V1 `6ae6a0c`, the three added Java mutants were rejected on the intended mismatches at `e401af7` and `ca76a86`. Raw per-mutant source and output checksums remain in `.local/mutant-*/result.txt`.
- Q1 `1ba182a`, live fresh V2 defaults and replay succeeded. Storage response `f418953` passed the previously failing wait-hint and redaction test. Site controller `c6f3aac` passed 23 site tests. W1, RLS and B1 conclusions are in [the review](REVIEW.md).
- App `d08752a3392787b9a8990030877f551ee0927957`, image `sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7`. Windows and pinned Linux builds produced the same JAR. Preserve the clean build clone `.local/v21/build-d08752a` and original build evidence.
- C1 `3b20569`, D1 `e401af7` and `06738ad`, contribution, reporting, owner decision and native Node CI checks in place. Hosted execution remains excluded.

- P1: 12 signed regular trials (three rounds), four constrained trials and one updated-image confirmation completed. All 17 passed independent comparison, both tenants have identical financial and ownership digests across all runs. Retained summaries are `.local/v21/measurements/pilot.json` (first complete run), `trial-02.json` through `trial-17.json`. Exclude the interrupted setup of trial 05 from `v21-admission-final` and the failed port preflight after two successful constrained trials. Use only the successful repeats in `runs.json` and the last `v21-admission-confirm` trial.
- S1: `0eceb53` records the 219-component inventory (79 nested JARs), identical components to V2, authorized local signature, rejection controls, and two updated Debian packages. The existing local rehearsal identity signed and verified the V2.1 release. `10f76b8` selects new database and Keycloak images on upgrade, persisting that choice on application rollback. A test exposed the old pin, then all 24 site tests passed. `055c7f2` records 479 image JARs identical to supplier bytes, 487 version queries, three advisory IDs. Supplier holds remain open.

## Pending acceptance IDs

F1, W1 full regression, Q1 restart and upgrade, P1 public evidence, A1, C1 final local checks, S1 disposition, U1, R1, D1 clean reproduction and L1. H1 is external. See [acceptance](ACCEPTANCE.md). No marketplace features, outreach, distributor terms or licenses.

## Last verification commands and results

`python -B -m verify.compare_generated target/generated-lifecycle-observed.json` reported eight histories and 24 boundaries. `./mvnw.cmd -B -ntp -Dtest=EventStorageFailureTest test` reported one pass, no errors or skips. The final comparison at `0eceb53` used the invocation below. It exited 0 and `python3 -B -m bench.admission_evidence .local/verity-check-c5b106ca38-workload .local/v21/input81` verified the durable export, 3,650 accepted and 70.966 durable events per second. The new inventory review used `python3 -B -m verify.identity_inventory --v21` with a fresh output file. The first notice fetch attempted Windows curl from Fedora. Native Linux curl succeeded with the pinned notice hash.

```powershell
python -B -u -m bench.admission_trials --input .local/v21/input81 --revision d08752a3392787b9a8990030877f551ee0927957 --image sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7 --database-image sha256:615d208f870793830d88c44b88fd39bf1aefc169857f373aba8cb688e8abf6b4 --trials 1 --first-subnet 230 --name v21-admission-confirm --modes combined
```

## Running environments and safe recovery

New site `verity-maple21` on 59040–59043 and subnets 226–229 can be stopped with `pwsh -File scripts/site.ps1 verity-maple21 stop -V2Rehearsal`. The trial runner uses one fresh project per test and stops each stack while keeping the volumes. Check the exact project in the current log. Do not prune, remove resources or stop unrelated processes. Use only the named workload's Compose stop command if the driver was interrupted with an active stack. Cedar `verity-cedar21` (base 59060, networks starting at 10.111.190.0/24) was stopped and disarmed on V2. Keep it for populated upgrade. Site stop is `pwsh -File scripts/site.ps1 verity-cedar21 stop -V2Rehearsal`. Stop the test-only WSL keepalive when all testing ends.

## Known limitations and decisions

Queue thresholds are bounded starting settings. Confirm measured headroom before tuning. A storage wait hint cannot establish commit outcome. Unknown and integrity failures retain transaction rollback. No additional reachable record-local error or justification for a blanket SQLSTATE policy was established. Accounting interpretation, organizational trust and human use remain external.

## Recovery instructions for a fresh agent

Verify branch, tree, PRD and resources. Reuse successful trials and immutable inputs. Incomplete trials have no exit and must never enter aggregates. If necessary use a new evidence name, a fresh unused /24 sequence and only missing rounds. Raw logs, private site settings, trust material and databases stay outside Git.
