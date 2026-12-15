# Commercial console qualification

This is a local run on synthetic INR. The read-only [GitHub check](evidence/published.json) confirmed successful [branch](https://github.com/Sudharsan-M-16/VERITY/actions/runs/49508968942) and [main](https://github.com/Sudharsan-M-16/VERITY/actions/runs/49510423525) runs. They belong to the previous publication. No hosted workflow ran for this checkout. Run `python -B verify/product/check_evidence.py` in a source checkout for an offline consistency check of report identities, console assets, BOM, tool lock, gallery, tour and supplier snapshot. This cannot establish publisher trust. The [acceptance matrix](ACCEPTANCE_MATRIX.md) controls scope. The [checkpoint](CHECKPOINT.md) preserves intermediate failures. The [review handoff](../EXTERNAL-REPRODUCTION.md) separates local observation from independent acceptance.

## What ran

| Boundary | Exact revision or identity |
|---|---|
| Published parent | `eb001ec7a5958740f5b260e0be0432352d35ad1c` |
| Previous application | `3630245de3f773c0ed251a48c5421bb66f04a205` |
| Commercial application | `a963029569ceab2876c5d3e03f8fcd8d977dca9e` |
| Site configuration | `89f63627739f155520755a23fcf69dff6849a9af` |
| Enrolled installation and artifact inventory | `60092779693b05a0a30c587794bbd243c0355450` |
| Browser and financial qualification | `252e9f4b525129daa13114ffc1dbc94a3df9c3be` |
| Peer maintenance verifier | `c67baa62fae230a7b822e572375076066218c006` |
| Protected regression, upgrade and rollback | `8cdbef8f0879e473892d05ec41bd96e1a2a9837b` |
| Additional offline supplier comparison test | `7d32d9dfae7d472e10393aa095c2019aeed5d068` |
| Application image ID | `sha256:b81f10ac488aa25d6cc3139c28a7f4c40e80f02e57e1e2c792cb6cb1af861433` |
| Git archive SHA-256 | `dcea0ab653e9a6431b9cd1769e1df42800ce939b0d4d2e98d7e9e4432479ed66` |
| Packaged JAR SHA-256 | `081847355fd2e3a05a8abd33f7b0267cae4b718a509d7bbfa5184fcefe858d46` |
| Rehearsal BOM SHA-256 | `2767de7e105416c1ebc552f23ada9500cbc434ec07899c2a3a8f13fe9155af7e` |

The source archive is the **application** commit. Building HEAD instead includes documentation and test changes and produces a different release claim. [Asset and dependency hashes](evidence/a963029-assets.json) reconcile ten console files from the archive to the JAR, and the [BOM](evidence/a963029-bom.json) identifies 219 components, including 79 nested Java archives. Inter 4.1, [OFL-1.1](../../src/main/resources/static/console/Inter-OFL.txt), is the additional runtime asset. The companion list of 75 verification tool manifests is separate. No Java dependency, remote font, hosted script or charting library was added. See [reference versions and supplier holds](REFERENCES.md).

A clean application clone ran `bash scripts/build-local-release.sh a963029569ceab2876c5d3e03f8fcd8d977dca9e` and `pwsh -NoProfile -File scripts/verify-local-provenance.ps1 -Revision a963029569ceab2876c5d3e03f8fcd8d977dca9e`, both exit 0. The policy accepted two and rejected six cases. The local Ed25519 rehearsal verified the known signer and rejected the unknown signer and modified inventory. Separate local enrolment covered both adjacent releases and rejected missing or revoked trust. Only the rehearsal store was used. These keys cannot authorize a production release. Private output remains under `.local/product/` in `build-a963029.log`, `provenance-a963029-20261215-191942.log` and `trust-a963029-1797342672.log`. No private enrolment data is required to inspect the committed evidence.

## Protected regression and focused acceptance

The [command ledger](evidence/a963029-regression.json) records command arguments, hashes of local logs, statuses and measured outcomes. On Windows 11 with Fedora 42 WSL, `8cdbef8` passed 12 Java unit, 47 PostgreSQL integration, 116 Python and 14 Node tests. **189 passed, 0 failed, 0 skipped** at that checkout. The new offline comparison case brought Python to 117 at `7d32d9d`. The [fresh clone](evidence/a963029-clean.json) at `862a652551439ca2e85aaae8f00ec9417ba4c8e0` therefore passed **190 tests, 0 failures, 0 skips**. This is the current distinct total, including 117 Python tests. Do not add repeated runs, SQL rows, expected counterexamples, browser actions or API mappings to the automated-test total.

| Gate | Expected behavior and observed result |
|---|---|
| Contract, integration and independent fixtures | 63 route matches. The integration database exported allocation reacquisition, reversal and three historical fixtures. Independent scripts accepted all five. Both retained governance exports passed again and ten deliberate mutations were detected. The separate offline 20-payment reproduction uses `fa79a57` evidence. |
| Formal scope | Six finite TLC configurations completed with exit 0. Each corresponding deliberate fault produced its expected counterexample with exit 12. The driver exited 0. These models cover specified protocol states and cannot establish general liveness, all database schedules or correctness of every UI. |
| Compatibility console | All 63 mapped operations accounted for. The 55 read and 24 write probes preserved 21 tables on rejection. Two queues were empty and the key page held one row in this fixture. The next two rows supply the missing continuation evidence. Eight invariant observations returned zero. |
| Populated browser | Edge 159 processed a 255-receipt setup with 52 proposals. Each queue went from 26 to 25. The suite checked 50 and 51 decisions, a superseded proposal, one paise above the safe JavaScript integer range, compensation, historical CSV and a 128-character allocation at 390 px. It reached 291 completed events. Eight invariant observations returned zero. |
| Identity staging | Two instances, TLS, OIDC code with PKCE, MFA, shared session, logout, grant and revocation, key overlap, three-row key pagination, two keys rewrapped, and both idle checks returning 401. The operator race had one 201 and one 409. Maker and missing-CSRF requests returned 403, foreign lookup 404. Sixteen invariant observations returned zero. |
| Operations | Both Prometheus rule fixtures passed. During database interruption the unavailable queue reading was not reported as an empty queue. Recovery preserved the report cutoff and allowed three fresh journals. See the business fixture for measured poll times. |

### Fresh application, operational continuity and rollback

[Site evidence](evidence/a963029-site.json) includes the executed command sequences and per-run observations. Both sites are **stopped and retained**. Never reuse their names for a fresh install. All observations are from one physical host.

1. Larch was installed with `.\scripts\site.ps1 verity-larch install -Port 58940 -Subnet 120 -ProductRehearsal`, then supervised with `serve`. The five-event smoke run and replay kept the original receipt identities, three journals, ₹1,000 capture, ₹980 bank, ₹20 fee and zero processor receivable. Separate signed governance checked competing approval 409, release, stale approval 409, ten paise adjustment and linked compensation.
2. The product fixture accepted 186 new events and verified 186 replays. It compared 109 journals and 218 lines, 36 payments and 36 payouts. Expected outcomes were 27 matched, two ambiguous, three amount mismatches, two missing bank and two pending. The single-bank oracle covered 27 cases. Eight SQL counts were zero. The fixture's signed receipt digest was `e4623d3df6b12120a05832d9a9103eaf8216e183e7bcba42deb2d03977d645cf`. These figures describe this fixture alone.
3. After resuming Larch the same fixture produced zero new receipts. Mark `1797343054` preserved historical scrapes, volumes, identities, grants, postings and ownership. The primary served the same report while the peer was stopped. The same session could use the recovered peer. Stop request to full readiness took 17.96 seconds in this trial. An identity alert fired after 80.2 seconds of polling and cleared after 8.0 seconds. A full restart preserved the cutoff and CSV fingerprint `f4fac2deeebecaced7cf576a5630746d7dbbd0560e74fbaa200588db3ebe0f37`.
4. Maple ran the signed sequence `3630245 → a963029 → 3630245 → a963029`. Mark `1797337583` and the same three historical scrapes survived each transition. This demonstrates application compatibility on the retained schema. Do not downgrade the database.
5. The [previous paired recovery drills](../evidence/persistent-site.md) compared 145 tables in four same-host restores from three paired sets. The commercial diff changes read projections, presentation, fixture delivery, a dashboard port and the adjacent application list. It leaves the schema, database images, dump format, backup and restore code, storage layout and identity data model intact. No new full restore drill was triggered by the change. A different host, trust root or production recovery objective still requires a separate exercise.

## Clean source and package comparison

At `862a652551439ca2e85aaae8f00ec9417ba4c8e0` a local single-branch clone without hard links began without a `.local` directory. The working tree was clean before and after. The [machine-readable run](evidence/a963029-clean.json) includes command arguments, private log names, checksums, elapsed times and outcomes. It used the available Maven dependency cache in offline mode and the pinned local PostgreSQL image on one fresh network and volume. No original database participated. The test database stopped after verification. The local verification script exited 0 in 144.265 seconds. Maven XML recorded 12 unit and 47 PostgreSQL successes. The allocation, reversal and historical checks accepted all five generated fixtures.

The Windows Maven test JAR SHA-256 was `b94b1656db39495e19b3fdf014f470733bb53148ee2dc92d0fc8effa9d5e3035`. Its archive bytes differ from the enrolled image JAR. After checking the stopped Larch API image ID, the verifier compared file names and uncompressed SHA-256 values for both archives. **340 of 340 files matched**, including 79 libraries and ten console files. ZIP metadata is outside that comparison. The signed image remains the only authorized commercial rehearsal artifact. Run this after a local build to reproduce the payload comparison.

```powershell
python -B verify/product/check_evidence.py --built-jar target/verity-0.1.0-SNAPSHOT.jar
```

## Browser and interaction acceptance

[Journey and screenshot hashes](evidence/a963029-browser.json), [keyboard samples](evidence/a963029-keyboard.json), [Lighthouse snapshots](evidence/a963029-accessibility.json), [presentation review](DESIGN.md) and [lab timings](performance.md) cover the commercial image. The overview, detail, filters, evidence and reviewer actions ran against actual persisted synthetic records. The dedicated empty tenant and conflicting second tab were real. Controlled delay, offline and injected 401, 403 and 503 responses tested display behavior. They are not evidence of server enforcement. The separate server suites exercise those boundaries. Explicit role, state and page conditions decide applicability. For example a read-only report has no duplicate write to suppress.

All 13 journey flows completed, 149 layouts at eight widths were checked, 143 screenshot hashes verified and 83 axe evaluations recorded no violations. Seven Lighthouse views passed their applicable automated audits. Browser-driven keyboard interaction sampled 61 focus positions, including the short viewport. Manual review items, incomplete rules, actual assistive technology, browser zoom and human task success require independent assessment. The [tour](walkthrough.webm) is from `c89f720573598a066b681feb3097cf4e45904d7e` before the final dialog focus correction. It is illustrative. Use the current gallery and reports for acceptance.

## Failure record and limits

- The published shell exceeded the lab layout-shift budget. Early interaction trials exposed a Basic challenge on first load, long-reference overlap, a missing Operations import, a retry path with no button and focus loss when reopening a dialog. The corrections retained the existing identity provider, validation and permission checks. A separate malformed-query test found a 403 where input validation required 400. The focused integration cases now cover it.
- The first packaged journey reached a real decision before its separate Node certificate check failed. The subsequent driver used the trusted browser context and another fresh case. Certificate validation remained enabled. A [Lighthouse speech-label failure](evidence/lighthouse-55c8a3f.json) led to accessible label, focus and contrast changes. A [later disconnect](evidence/lighthouse-logout-race.json) required observing the final logout document after navigation. A short viewport run then found the dialog Tab boundary. The last application change fixed that boundary, followed by fresh packaging and all current journey results.
- The initial infrastructure expectation omitted the migrator from the four processes using the application image. The expected set was corrected. The rule and plan tools initially used Linux Git against a Windows linked checkout and returned 128. Use Windows Git for the checkout and Fedora for the containers. A package metadata warning during an earlier build did not block resolution. The refreshed supplier comparison initially stopped on a new record. See [references and limitations](REFERENCES.md).
- Private failure logs remain with the local runs. The [checkpoint](CHECKPOINT.md) records the commands, unsuccessful results, corrections and earlier fingerprints. A passing finite regression is neither a finding disposition nor independent assurance. No historical large benchmark was repeated.

## Handoff audit

The pre-handoff audit ran at `71c33e5df0398cd8ca9ea480cca291fa7a6c0e1c` (tree `467ec53687bbf50c7bc1545875f6392c05985243`). The following commands returned zero.

```powershell
git diff --exit-code 862a652 HEAD -- src pom.xml .mvn scripts specs Dockerfile
git diff --check eb001ec7a5958740f5b260e0be0432352d35ad1c HEAD
python -B -m verify.outgoing eb001ec7a5958740f5b260e0be0432352d35ad1c
git fsck --no-dangling --no-reflogs
```

The scanner reported `47 trees, 1631 inline file targets across 110 Markdown files`. Each tree had zero findings under its rules. The private log `.local/product/outgoing-71c33e5-20261215-214846.log` has SHA-256 `92ee6ee893df19d5bde48d8e92f536bdb7cace053b80358f43871ad99250b522`. This count stops before the handoff documentation commit. Rerun the commands on the actual review tip. The test and application sources, build inputs and deployment scripts matched the fresh regression checkout. The additional evidence verifier checks the built JAR. The original specification, historical evidence directory, migrations, Maven project, hosted workflows and paired backup implementation had no commits in the range. The [reference record](REFERENCES.md) describes the limitations of external link checks.

For the exact checkout use `git rev-parse HEAD` and `git status --short`. Verify the original specification SHA-256 `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. The owner workspace and the Spruce and Orchid installations are outside this qualification. No hosted dispatch, push, release approval or public deployment is part of this run. Incremental spend was ₹0. The range check is a bounded publication check. It cannot grant permission to publish or substitute for independent review.
