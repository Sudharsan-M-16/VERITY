# V2.1 continuation

## Current phase and next exact action

Browser packaging and final regression. Use the clean `codex/verity-v2.1` checkout, check resources and run `git archive --format=zip --output=.local/v21/portable/verity-demo.zip HEAD demo` with a fresh destination. Test its four extracted files with `node verify/review-demo.cjs --file DIRECTORY` and `--http DIRECTORY`. Run the protected PostgreSQL and portable gates in a fresh clone. No publication, external service, license change or pilot.

## Completed focused checks

- Baseline `23632de5a0eb79875f57782792b169d40a5f7701`. PRD SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`.
- O1 `e31684b`, 8 histories agreed at 24 boundaries. V1 `6ae6a0c`, three additional Java faults rejected at `e401af7` and `ca76a86`. The response test failed before `f418953` and passed with the storage retry guidance.
- Q1/R1 `1ba182a` through `09b4b39`. [Maple and Cedar operations](operations.json) capture 81 successful site commands, one expected incompatible rollback refusal and actual command revisions. Verified new defaults, populated V2 upgrade, retained disabled/custom limits, V2 rollback on updated service images, return, restart, preserved identities, all 146 table comparisons on Maple recovery and new posting. U1 live browser passed 13 flows and 149 layouts with zero axe violations across 83 checks. The 289 incomplete contrast observations require separate interpretation.
- P1 `5882156` retains 17 [clock-limited observations](admission.json). `4406f14b63f6b45c006891aadf2bc7ecbb940fe7` captured 12 [paced results](admission-paced.json), three per policy. All 44,534 attempts accounted for, including 734 pressure retries. All 43,800 logical events completed. Both tenants' financial and ownership hashes agree across all 29 runs. Do not repeat these workloads.
- B1 signed application `d08752a3392787b9a8990030877f551ee0927957`. See [build and isolation review](REVIEW.md). S1 `0eceb53` and `055c7f2` retain the 219-component inventory, database package results and persistent identity review. Supplier holds remain.
- A1 `09b4b39` compiled checks and four local counterexamples. C1 `3b20569` and D1 `e401af7`, `06738ad` add CI, guidance and a portable entry point.

## Pending acceptance IDs

F1, W1, A1, C1 and D1 integrated regression. U1 and L1 static browser verification. P1 interpretation. S1 supplier dispositions. Reconcile [the frozen register](ACCEPTANCE.md), independent handoff and outgoing audit. H1 remains external.

## Last verification commands and results

`python -B -m unittest verify.test_admission_profile verify.test_tenant_pacing` passed 14 focused tests. `python -B -u -m bench.admission_trials` with `--input .local/v21/input81` and the recorded application and database identities used `--trials 2 --first-subnet 232 --name v21-paced`. The seventh call timed out while connecting for a post-drain negative control. Exit 1 and private log `.local/v21-paced/07-shared.log` retained. Only the missing pair resumed (`--trials 1 --first-subnet 149 --name v21-resume2 --modes shared disabled`, exit 0). Rotated third round `--trials 1 --first-subnet 151 --name v21-paced3 --modes tenant disabled combined shared`, exit 0. `python3 -B -m bench.admission_evidence RUN .local/v21/input81` exited 0 for all 12 retained results at `.local/v21/measurements/paced-01.json` through `paced-12.json`. Database plan checks used only a private copy.

## Running environments and safe recovery

Maple, Cedar, the recovery target and comparison stacks are stopped with data retained. Check `docker ps` and disk, memory, listeners and networks in both Windows and Fedora before any new fixture. Site evidence and browser output are under `.local/v21`. Never modify those reports or the owner's original checkout. Verify branch, clean status, PRD digest and existing Git history before resuming. Never start a second heavy job while one is running.
