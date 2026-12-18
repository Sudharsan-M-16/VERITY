# V2.1 local handoff

## Current phase and next exact action

Engineering and documentation handoff on `codex/verity-v2.1`. Use `git rev-parse HEAD` to identify the handoff commit. Audit this exact tree after committing, with the command below. Keep the resulting log outside Git so the measured tree stays identical. If interrupted before a successful audit, resume only that check. The [acceptance register](ACCEPTANCE.md) and [release holds](../RESIDUAL-WORK.md#v21-release-holds) govern all further decisions. This checkpoint predates publication. [C1](ACCEPTANCE.md) records the subsequent hosted runs.

## Completed focused checks

- Baseline `23632de5a0eb79875f57782792b169d40a5f7701`. PRD SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- O1 `e31684b`, four distinct histories each ran for two tenants and agreed at 24 boundaries. V1 `6ae6a0c`, three additional Java faults rejected at `e401af7` and `ca76a86`. The response test failed before `f418953` and passed with the storage retry guidance.
- Q1/R1 `1ba182a` through `09b4b39`. [Maple and Cedar operations](operations.json) capture 81 successful site commands, one expected incompatible rollback refusal and actual command revisions. Verified new defaults, populated V2 upgrade, retained disabled/custom limits, V2 rollback on updated service images, return, restart, preserved identities, all 146 table comparisons on Maple recovery and new posting. U1 live browser passed 13 flows and 149 layouts with zero axe violations across 83 checks. [The review](REVIEW.md#operational-and-browser-evidence) classifies 289 incomplete contrast observations in 44 groups. Independent human assessment remains open.
- P1 `5882156` retains 17 [clock-limited observations](admission.json). `4406f14b63f6b45c006891aadf2bc7ecbb940fe7` captured 12 [paced results](admission-paced.json), three per policy. All 44,534 attempts accounted for, including 734 pressure retries. All 43,800 logical events completed. Both tenants' financial and ownership hashes agree across all 29 runs. Do not repeat these workloads.
- B1 signed application `d08752a3392787b9a8990030877f551ee0927957`. See [build and isolation review](REVIEW.md). S1 `0eceb53` and `055c7f2` retain the 219-component inventory, database package results and persistent identity review. Supplier holds remain.
- A1 `09b4b39` compiled checks and four local counterexamples. C1 `3b20569` and D1 `e401af7`, `06738ad` add CI, guidance and a portable entry point.
- F1/W1/A1/C1/U1/L1/D1 [clean-clone and browser record](qualification.json) for `f3a07d6c357208981f6761da00fff013a4261f6a`. The [measured comparison](PERFORMANCE.md) reconciles all policy modes. Per-tenant progress, aggregate rate and durable completion are distinct.
- `c014bf4` reconciles the clean clone, archived demo, service evidence and four-mode comparison. `0095a05` binds [operator directions](../PERSISTENT-DEPLOYMENT.md#v21-on-the-qualified-host), [reproduction and reviewer instructions](../EXTERNAL-REPRODUCTION.md#v21-local-checkout) and [license decision material](LICENSING-DECISION.md). `8731306864e04b631427b4dbd6d18d7ba1cdd2b0` updates the frozen register, security boundaries, evaluation status and outstanding requirements.

## Pending acceptance IDs

H1 requires external evidence. The later branch and main runs resolved C1 for V2.1. S1 supplier resolution remains blocked, U1 requires human evaluation and D1 needs an independent operator to document reproduction. None authorizes a new local engineering cycle. Unconditional V29 and production approval remain withheld.

## Last verification commands and results

- The command in `qualification.json` under `regression.command` ran from `.local/v21/clean-f3a07d6`. Retained `BUILD SUCCESS`, 12 unit, 63 PostgreSQL, 0 failures, errors or skips, 503 outage, recovered accepted run, matching golden result, 73-event durable batch and final database stop. The parent terminal exit was unavailable after an interruption. See `.local/v21/integrated-f3a07d6.log` and the clone's reports. All final output files and assertions checked.
- `python -B scripts/check-portable.py` passed 142 Python and 14 Node tests. The compiled dependency guard, fresh historical and lifecycle comparisons, governance and demo checks passed. Commands and exit codes retained in `.local/v21/views-f3a07d6.log`. Total 231 distinct tests, no skips. The four-file archive in `.local/v21/portable` passed `node verify/review-demo.cjs` in both file and loopback modes. Each has 18 views, 14 verified screenshot hashes and six CSV checks. No new service is needed.

`python -B -m unittest verify.test_admission_profile verify.test_tenant_pacing` passed 14 focused tests. `python -B -u -m bench.admission_trials` with `--input .local/v21/input81` and the recorded application and database identities used `--trials 2 --first-subnet 232 --name v21-paced`. The seventh call timed out while connecting for a post-drain negative control. Exit 1 and private log `.local/v21-paced/07-shared.log` retained. Only the missing pair resumed (`--trials 1 --first-subnet 149 --name v21-resume2 --modes shared disabled`, exit 0). Rotated third round `--trials 1 --first-subnet 151 --name v21-paced3 --modes tenant disabled combined shared`, exit 0. `python3 -B -m bench.admission_evidence RUN .local/v21/input81` exited 0 for all 12 retained results at `.local/v21/measurements/paced-01.json` through `paced-12.json`. Database plan checks used only a private copy.

The handoff reconciliation verified the exact JAR and inventory, integration and follow-up logs, XML reports, seven fixture hashes, four demo files, site call logs, browser report hashes and the measured table against the retained records. The archive instructions reproduced ZIP SHA-256 `82fd0fc8657e73a5008fc2dc0ab9ce3e28edbb32922484bf40bb88aceeb43d3c`. The live site stays separate from the read-only archive.

## Outgoing history audit

In the clean V2.1 worktree use `git diff --check 23632de5a0eb79875f57782792b169d40a5f7701..HEAD` and `python -B -m verify.outgoing 23632de5a0eb79875f57782792b169d40a5f7701`. The existing gate scans every outgoing tree and checks local Markdown targets. Record the full HEAD, actual exit status and output under `.local/v21`. Check changed links and anchored headings, excluded local materials and the PRD digest independently. These checks have no remote side effects. A finding keeps the range on hold.

## Running environments and safe recovery

Maple, Cedar, the recovery target and comparison stacks are stopped with data retained. Check `docker ps` and disk, memory, listeners and networks in both Windows and Fedora before any new fixture. Site evidence and browser output are under `.local/v21`. Never modify those reports or the owner's original checkout. Verify branch, clean status, PRD digest and existing Git history before resuming. Never start a second heavy job while one is running.
