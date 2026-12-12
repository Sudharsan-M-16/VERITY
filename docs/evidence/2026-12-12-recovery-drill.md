# Enterprise release and recovery drill

Tested application revision `10ee703ccc9f69dfe5d3585052eb41d255f17327` on Windows and FedoraLinux-42 WSL using Docker, PostgreSQL 18.7 and synthetic INR captures. Windows reported 3,015,704 KiB free RAM, 23% CPU load and 202,777,264,128 free bytes on C. WSL reported 14,989 MiB available and 847 GiB guest filesystem space. The host disk limits actual growth. The fixture uses a small database, loopback ports assigned by Docker, and one network per run. The existing port 5432 listener stays outside the drill.

## Reproduce from the repository root

Run these commands in Fedora WSL with Python 3, Git and Docker. Use a free subnet for each invocation. The existing rollback image was built by the [V22 rollback procedure](../design/enterprise-staging.md). To rebuild it locally from the same source, use the first two commands.

```sh
sh scripts/build-local-release.sh 3008a33
docker tag verity-local:3008a33 verity-v22-rollback:3008a33
sh scripts/build-local-release.sh 10ee703
python3 -u verify/recovery_drill.py 10ee703ccc9f69dfe5d3585052eb41d255f17327 verity-v22-rollback:3008a33 10.96.38.0/24
```

The build uses a Git archive of committed Dockerfile, Maven wrapper, POM and source files. The tested archive SHA-256 was `a7c9b615bcc2b0461109c9f1cc9e8ad2121e5b65724a1855803f87fd1372d01f`. Two builds produced the same image configuration digest and different Docker manifest IDs. Each build records its revision, archive digest and image ID under `.local/release-*.tar.manifest`. Verify those values before selecting the candidate. The harness resolves both images before launch and retains run-specific tags. The rollback image ID was `sha256:9ddd2171b670bf3ef94077fe0da68d4dcdf4f395a8bdc87d9dd4ecba6263a24a`. Both revisions have identical application build inputs. This covers compatible-schema redeployment. A changed application binary and schema evolution need a separate rehearsal. Database downgrade is unsupported.

## Results

Local logs are `.local/drill-31.log` through `.local/drill-35.log`. Each suffix also identifies the third octet of the subnet. The first run passed physical restore and rollback. Run 32 added synchronous replication and a controlled promotion. Run 33 failed when a concurrent rebuild moved the candidate tag and the replacement API could no longer resolve the old manifest. Run 34 retained the images during another rebuild and exited 0.

Run 34 used `verity-drill-c023436ea6`. Backup plus SHA-256 manifest verification took 0.571 s for 50,448 KiB on disk. Archive replay through the named target took 1.736 s including copy, recheck, startup and promotion. The base contained 901 paise. Restoring through the next 99-paise capture produced exactly 1,000 paise. A later one-paise receipt returned 404. The old API read the expected receipt, rejected a second tenant with 404 and an auditor write with 403. The old worker posted a new seven-paise capture for 1,007 paise. A damaged copy failed pg_verifybackup.

The primary used synchronous commit with one required streaming standby after bootstrap. A disconnected standby can block primary commits. The controller disconnected and killed the disposable primary, verified its stopped state and detached network, then called pg_promote. The measured replay gap immediately before the fault was zero bytes. Fencing and promotion took 0.480 s. Recovery through a verified new posting took 6.555 s including application startup. Replaying the accepted 17-paise capture returned the original receipt. Two workers drained that work and a new 23-paise capture. The promoted database contained five journals totaling 1,041 paise. Each financial checkpoint compares receipt-linked INR debits and credits against hand-calculated expectations and runs all eight SQL checks.

Run 35 (`verity-drill-6097b5a253`) added a transaction barrier. A separate session held a SHARE lock on journals. The controller observed the runtime worker waiting for RowExclusiveLock, disconnected and killed the primary, then stopped the interrupted worker before promotion. The old receipt replay returned HTTP 200 with the same ID. The promoted database held exactly three journals before worker restart and five after processing the pending and new captures. Six checkpoints each passed the eight SQL checks. Backup and verification took 0.520 s, restore 1.816 s, fencing through promotion 0.627 s and recovery through verified posting 6.722 s. The zero-byte replay gap was a single pre-fault sample. The run exited 0. These timings describe different scenarios and include Docker command overhead.

Run 36 failed after promotion because the cloned volume root prevented postgres from creating a backup directory. The controller now provisions a private postgres-owned directory with mode 0700. Run 37 (`verity-drill-8456349ba2`, subnet `10.96.37.0/24`, logs `.local/drill-36.log` and `.local/drill-37.log`) exited 0. The verified 50,448 KiB backup took 0.537 s and named recovery took 1.319 s. With the worker waiting on the journal write, the observed replay gap was zero bytes. Fencing and promotion took 0.588 s. A new physical backup of the promoted node seeded a replacement synchronous standby by 2.827 s. Recovery through the new verified posting took 9.323 s. Both active and rebuilt nodes held the same five expected receipts and journal amounts totaling 1,041 paise. All eight SQL checks passed at seven checkpoints. The corrupt-copy check passed. The pilot uses one network, a dedicated replication login and plain TCP inside that network. The primary archives locally. The promoted node needs a new archive destination before resuming continuous recovery coverage.

## Hosted controls

Read-only GitHub queries on December 12 showed a public repository, zero environments, HTTP 404 for verity-release and an unprotected main branch. The owner must protect main, create verity-release restricted to protected branches, require an independent reviewer, prevent self-review and disable approval bypass. Confirm the workflow token can read the environment. Obtain explicit authorization and confirm zero incremental cost before publishing or dispatching. A reviewer must independently approve the tested revision. The local script ran both release shell checks with synthetic responses and accepted two cases and rejected six, including an unprotected branch and a superseded revision.

```sh
gh api repos/Sudharsan-M-16/VERITY/environments --jq '.total_count'
gh api repos/Sudharsan-M-16/VERITY/environments/verity-release --jq '.name'
gh api repos/Sudharsan-M-16/VERITY/branches/main --jq '.protected'
python3 verify/check_release_policy.py
```

## Limits and custody

This is a same-host drill with a single controller and explicit application replacement. An administrator can reattach the old primary. Keep it stopped and detached until rebuilt from the promoted database. Automated election, physical host loss, general zero-loss guarantees and off-host recovery remain unverified.

The harness stops its containers and retains the isolated synthetic volumes, archives, logs and image tags for inspection. Docker administrators can inspect fixture credentials. Restrict Docker access and treat even disposable physical copies as sensitive. A deployed backup needs independent encrypted storage, retention and key custody, including every wrapping key needed by the restored data. Preserve the last verified base and the continuous WAL chain through each retained target. The harness does not enforce a production retention schedule.
