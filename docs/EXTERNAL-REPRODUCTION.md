# Developer and evaluator guide

## Start here

Choose one path. Use **synthetic INR only**. An independent evaluation should record the first attempt, including failures and help needed. No need to complete every path.

| Goal | What you need | What you can check |
| --- | --- | --- |
| [Explore a payout](#browser-walkthrough) | A browser with JavaScript | Decisions and exports from saved snapshots |
| [Check the source](#portable-verification) | Git, Python 3.12, Node 24 | Contracts, portable tests and historical financial observations |
| [Run the application](#application-smoke-test) | Windows 11, Fedora WSL, JDK 21, PowerShell 7, Docker Compose and dependency access | New synthetic receipts, live processing and restart behavior |
| [Test a contribution](#reproduce-integration-and-financial-checks) | Disposable PostgreSQL setup | Integration tests and a separate Python comparison of fresh exports |

### Browser walkthrough

Open the [hosted demo](https://sudharsan-m-16.github.io/VERITY/) or extract the [demo ZIP](https://github.com/Sudharsan-M-16/VERITY/releases/download/v2.1.1-rc.1/VERITY-2.1.1-rc.1-demo.zip) and open `demo/index.html`. Keep the CSS and both JavaScript files beside the HTML. If the page stays on “Opening saved examples”, check extraction and local script permissions or use the hosted copy.

Follow [one payout and one ambiguous case](../README.md#follow-a-payout). Then choose **Guide → Investigate a disputed debit** and compare the three snapshots. In **Late evidence**, inspect the reversal in **SET-107 → Journal**. Use **Report → Export all decisions** to check the snapshot you selected. Expect eight records plus a header, even with a search filter. Close the tab to finish.

### Portable verification

Use a full Git clone. The ZIP has no Git history for revision checks. From a new directory, run the commands below and stop on the first error. On Windows substitute `python` for `python3` if needed. Check versions with `python3 --version` and `node --version` if a command fails.

```sh
git clone https://github.com/Sudharsan-M-16/VERITY.git
cd VERITY
git switch --detach v2.1.1-rc.1
git rev-parse HEAD
python3 -B scripts/check-portable.py
python3 -B -m verify.financial_reproduction
git status --short
```

At the tag expect `553e131576f69163a460b78e69be114570bd5822`, **Portable verification passed** and a clean status. The portable command checks 63 API operations, 148 Python tests, 14 Node tests, retained observations and generated inputs. The [offline financial check](#offline-financial-check) compares a separate seed-81 example with the retained `fa79a57` observations. Look for `"bench-81-1": -150` and `"PROCESSOR_RECEIVABLE": 150`. No database starts.

For contributions, use a branch from `main` and record the actual SHA. The detached tag preserves the original files, including the earlier version of this guide.

### Application smoke test

This is a short, **database-backed** exercise on a prepared host. It starts an isolated local API, workers and PostgreSQL. It skips Maven tests. For the full integration run, use [the longer procedure](#reproduce-integration-and-financial-checks) in a separate checkout.

Use the tagged checkout above and a fresh PowerShell 7 session. Check [host resources](#environment-and-resource-check), set `JAVA_HOME` to JDK 21, and verify Docker Compose in `FedoraLinux-42`. Check two unused loopback ports, one unused /24 subnet, free disk and memory on Windows and WSL. Run heavy steps sequentially. Never target an existing site or database.

Use the PostgreSQL 18.7 image pinned in [Compose](../compose.yml). The clean build used an empty Maven cache. Docker already had the pinned image. On a new host, Docker needs registry access for that image and the Maven wrapper needs network access for the build. The harness generates temporary credentials.

Run this block from the root of the fresh checkout. The tested path had no spaces. Keep this guide open when you switch to the tag. Choose free ports between 1024 and 65535 and a private subnet that does not overlap any Docker network, VPN or host route.

```powershell
$dbPort = [int](Read-Host 'Unused database port')
$httpPort = [int](Read-Host 'Distinct unused HTTP port')
if ($dbPort -eq $httpPort) { throw 'Choose different ports' }
$network = Read-Host 'Verified unused /24 network in CIDR form'
if (-not $network.EndsWith('/24')) { throw 'Expected a /24 subnet' }
$env:MAVEN_USER_HOME = Join-Path $PWD '.local\maven'
$env:MAVEN_ARGS = "-Dmaven.repo.local=$env:MAVEN_USER_HOME\repository"
$env:MAVEN_OPTS = '-XX:ActiveProcessorCount=3 -Xmx512m -XX:TieredStopAtLevel=1'
.\mvnw.cmd -B -ntp -DskipTests package
if ($LASTEXITCODE) { throw 'Packaging failed' }
pwsh -NoProfile -File scripts/verify-local.ps1 -DbPort $dbPort -NetworkSubnet $network -HttpPort $httpPort -UsePackagedBuild -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
if ($LASTEXITCODE) { throw 'Smoke failed' }
```

In `.local/verity-check-*/durability.log`, look for a matched payment and payout, `bank_minor` of `98000` and `fees_minor` of `2000`. The restart exercise compares the receipt IDs and financial results before and after PostgreSQL restarts. The separate 20-payment workload should show 73 accepted events, 49 journals, four payouts and eight SQL checks with zero violations. Check the [recorded hashes](source-release/README.md#application-reproduction).

**Troubleshooting.** Maven reported plugin prefix metadata warnings on the recorded run. Require `BUILD SUCCESS` and exit code zero before proceeding. If packaging fails, check JDK selection and repository access. If Compose fails, check the image digest, WSL path, subnet and ports. Use fresh ports and a new subnet after a collision.

**Shutdown.** The harness stops its database by default. Confirm the generated `verity-check-…-db-1` is stopped with `wsl -d FedoraLinux-42 -- docker ps -a`. If interrupted, use `docker stop` inside Fedora only on that invocation's exact container name. Keep volumes and private logs. Close the PowerShell session to discard its environment settings.

### Supported configurations

- **Source prerelease.** Windows 11 with FedoraLinux-42 WSL covered portable verification and the application smoke test. A separate clean Ubuntu 24.04 WSL checkout passed the portable commands. [Hosted Ubuntu 24.04 CI](source-release/README.md) covers its own service topology. Full native Linux and macOS installations remain unverified. No universal hardware minimum has been measured.
- **Persistent console.** [Host preparation](PERSISTENT-DEPLOYMENT.md#install-another-local-site) and [site maintenance](PERSISTENT-DEPLOYMENT.md#v21-maintenance-and-new-sites) require separate signed artifacts and enrollment. The clone supplies neither. The earlier V2.1 images have their own qualification. Use a new site, four unused ports and four free /24 networks. Stop with `.\scripts\site.ps1 $newSite stop` and retain the volumes.
- **Browser.** See [exact engines and test limits](source-release/README.md#browser-checks). A browser replay cannot exercise authentication, live writes or approval workflows.

### Return an evaluation

[Share a sanitized report](https://github.com/Sudharsan-M-16/VERITY/issues/new/choose) with the revision, environment, elapsed time to first result, expected and observed outcomes, exit status, skips, first confusing step and assistance needed. A blocked attempt is useful. Keep private logs local and use [private reporting](../SECURITY.md) for vulnerabilities.

For formal assessment, use the [reviewer handoff](source-release/ASSESSMENT.md). The sections below retain revision-specific procedures. Follow only the section for your chosen build.

## V2.1 local checkout

For the fastest evaluation open [the synthetic review](../demo/index.html) from disk, choose **Guide**, follow the split settlement, then compare the dispute before and after a return. Export the selected report. The three snapshots come from [the source-only comparison](v2/engineering.md#try-the-offline-review). This replay has no server, credentials, live posting or import. For the installed console use the [separate operator procedure](PERSISTENT-DEPLOYMENT.md#v21-on-the-qualified-host).

### Verify a clean copy

Start from a clean, full checkout on the branch you intend to verify. Earlier V2.1 was `eab9fd7726ae032352e1ec24fe73a2306450eb65`. The [qualification manifest](v21/qualification.json) binds the tests and demo archive to `f3a07d6c357208981f6761da00fff013a4261f6a`. Check differences before reusing results. The [published follow-up](review-closure/RESULTS.md) changes source and tests. Use Git, Python 3.12, Node 24 and PowerShell 7. Stop on any nonzero status. No local data, credentials, package installation or running service is needed for this block.

```powershell
$expected = (git rev-parse HEAD).Trim()
$copy = Join-Path $env:TEMP ("verity-v21-" + [guid]::NewGuid().ToString("N"))
git clone --local --no-hardlinks --config core.autocrlf=false --single-branch . $copy
if ($LASTEXITCODE) { throw 'Clone failed' }
Set-Location -LiteralPath $copy
if ((git rev-parse HEAD).Trim() -ne $expected -or (git status --porcelain)) { throw 'Wrong checkout' }
python -B scripts/check-portable.py
if ($LASTEXITCODE) { throw 'Portable checks failed' }
git status --short
Start-Process (Resolve-Path .\demo\index.html).Path
```

Expect 142 Python passes at `eab9fd7` or 148 at review closure (`304adad`), plus 14 Node passes, 63 API mappings and no uncommitted files. This command also checks syntax, the PRD, release tree and retained financial fixtures. [Contributing](../CONTRIBUTING.md) and [private reporting](../SECURITY.md) describe change and disclosure boundaries.

### Reproduce integration and financial checks

For the bounded qualification branch and later revisions containing [the suite gate](../verify/suite_reports.py), use a clean checkout and the disposable database below. After Maven verification run `python -B -m verify.suite_reports` before accepting any result. It rejects missing methods, skips and incomplete grammar runs. Keep the separate Python export comparisons below. These steps extend the tagged procedure. The tag has no grammar gate.

The recorded run used Windows 11, PowerShell 7.4.13, JDK 21, the repository wrapper (Maven 3.10.3), pre-populated dependency cache, FedoraLinux-42 WSL, Docker 29.5.3 and the verified PostgreSQL 18.7 image below. Use a fresh clone without a `target` directory. Check Windows and WSL disk, memory, host and WSL listeners, existing networks, routes and Docker workloads. Reserve two unused loopback ports and a new unused /24. Check each command separately. Keep heavy work sequential. Never reuse the original project, source database or private operator state.

```powershell
$db = 'sha256:615d208f870793830d88c44b88fd39bf1aefc169857f373aba8cb688e8abf6b4'
$dbPort = [int](Read-Host 'Unused database port')
$httpPort = [int](Read-Host 'Distinct unused HTTP port')
$network = Read-Host 'Verified unused /24 network in CIDR form'
$env:MAVEN_ARGS = '-o'
$env:MAVEN_OPTS = '-XX:ActiveProcessorCount=3 -Xmx512m -XX:TieredStopAtLevel=1'
pwsh -NoProfile -File scripts/verify-local.ps1 -DatabaseImage $db -DbPort $dbPort -NetworkSubnet $network -HttpPort $httpPort -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
if ($LASTEXITCODE) { throw 'Database or durability gate failed' }
python -B -m verify.architecture
python -B verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python -B verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python -B -m verify.governance_mutations target
python -B -m verify.compare_lifecycle target/lifecycle-observed.json
python -B -m verify.compare_generated target/generated-lifecycle-observed.json
python -B -m verify.review_demo target/lifecycle-observed.json
python -B verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
```

Inspect Surefire and Failsafe XML for 12 unit passes and 63 PostgreSQL passes at `eab9fd7` or 68 at review closure (`304adad`). Require zero errors, failures and skips. Verify 73 events, 20 payment projections, 49 journals, four payouts, eight zero-violation observations and three original lifecycle boundaries. Run the Python comparison even after Maven succeeds. It checks 24 generated boundaries at `eab9fd7` or 51 with fixed-cutoff reports at review closure (`304adad`). Confirm database stop and save command statuses and local hashes privately. The [original candidate](RELEASE-CANDIDATE.md#v21-local-evaluation) records an interrupted parent shell. For the source release run `python -B -m verify.outgoing 304adad4d36c9d50c5f436899e15ee090e032d5f` to check every outgoing tree and local Markdown file targets.

### Package the verified demo

Use the exact archive commit so Git preserves its metadata. The expected ZIP SHA-256 is `82fd0fc8657e73a5008fc2dc0ab9ce3e28edbb32922484bf40bb88aceeb43d3c`. Verify the [four individual hashes](v21/qualification.json) as well. Extract the whole folder before opening the HTML. This hash belongs to the original V2.1 archive. The [published prerelease ZIP](source-release/README.md#verify-a-download) includes notices and has a different hash.

```powershell
$bundle = Join-Path $env:TEMP ("verity-demo-" + [guid]::NewGuid().ToString("N"))
git archive --format=zip --output="$bundle.zip" f3a07d6c357208981f6761da00fff013a4261f6a demo
if ($LASTEXITCODE) { throw 'Archive failed' }
$manifest = Get-Content docs/v21/qualification.json -Raw | ConvertFrom-Json
if ((Get-FileHash "$bundle.zip").Hash -ne $manifest.static_evaluation.zip_sha256) { throw 'Archive differs' }
Expand-Archive -LiteralPath "$bundle.zip" -DestinationPath $bundle
foreach ($file in $manifest.static_evaluation.files.psobject.Properties) {
    if ((Get-FileHash (Join-Path $bundle $file.Name)).Hash -ne $file.Value) { throw 'Resource differs' }
}
Start-Process (Join-Path $bundle 'demo\index.html')
```

Browser qualification additionally uses Playwright Core 1.65.2, compatible Chromium (159.0.8154.6 here) and axe-core 4.11.0. Make the existing packages resolvable by Node via `NODE_PATH` and ensure Playwright can locate its browser. Use `node verify/review-demo.cjs --file "$bundle\demo"` then `node verify/review-demo.cjs --http "$bundle\demo"`. The second command binds a temporary loopback server under a subdirectory. Each mode should exercise 18 views, 14 captures and six CSV downloads. No browser test dependency ships with the demo.

### V2.1 independent review brief

Use the [review package](#independent-acceptance-package) and [worksheet](#participant-and-reviewer-worksheet) below with [V2.1 identities](v21/qualification.json), [site evidence](v21/operations.json) and [current holds](RESIDUAL-WORK.md#v21-release-holds). Report disagreements and absent evidence separately.

- Engineering reviewers should reproduce the clean build and challenge the [worker and tenant boundaries](v21/REVIEW.md), prerequisite admission, signed retry, concurrent reviewers and rollback on the patched services.
- Accounting reviewers should derive expected postings independently before comparing the generated histories. Trace fees, overlapping debits, linked returns, late evidence, zero versus unavailable, exclusive ownership, release, shortfall and compensation through a fixed cutoff.
- Security and release reviewers should inspect grants, revoked access, replay, failure redaction, release identities, supplier holds and custody. Require a genuinely separate authorized signer and approver.
- Observe first-time users working by keyboard and assistive technology. Review the incomplete contrast groups in the real console and record actual task outcomes. Use the [second-host exercise](#second-host-paired-recovery-exercise) with independent operators and separate provision for monitoring history. Local recovery cannot establish this outcome.

## V2 local checkout

Use `codex/verity-v2` from the authorized local checkout. The previous commercial branch and its exact console hash checker apply only to their original files. V2 has [its own manifest](v2/qualification.json), [retained financial checks](v2/engineering.md#check-the-retained-evidence) and [offline playback](v2/engineering.md#try-the-offline-review). The published base `5920480` does not include this V2 work.

To inspect the evaluation in a fresh directory without Docker, run the following from the V2 worktree with Python 3.12, Git and Node 24. Check each exit code. The Python and Node suites should report 135 and 14 passes respectively. The final command opens the local read-only demo. No private material is copied from the installation.

```powershell
$expected = (git rev-parse HEAD).Trim()
$copy = Join-Path $env:TEMP ("verity-v2-review-" + [guid]::NewGuid().ToString("N"))
git clone --config core.autocrlf=false --no-hardlinks --single-branch --branch codex/verity-v2 --quiet . $copy
if ($LASTEXITCODE) { throw 'Clone failed' }
Set-Location -LiteralPath $copy
if ((git rev-parse HEAD).Trim() -ne $expected -or (git status --porcelain)) { throw 'Wrong tree' }
python -B -m verify.compare_lifecycle docs/v2/lifecycle-observed.json
python -B -m verify.review_demo docs/v2/lifecycle-observed.json
python -B -m verify.api_matrix
python -B -m unittest discover -s verify -p "test_*.py" -v
node --test verify/test-console-pagination.cjs verify/product/charts.test.mjs verify/product/contrast.test.mjs verify/product/format.test.mjs
git status --short
Start-Process (Resolve-Path .\demo\index.html).Path
```

With Playwright Core 1.65.2, its compatible Chromium binary and axe-core 4.11.0 available, set `NODE_PATH` to the directory containing the two packages and run `node verify/review-demo.cjs`. The application has no runtime dependency on those tools. For the database, use the [Java command in the manifest](v2/qualification.json) in a separate worktree, with verified PostgreSQL image and unused local ports and subnet. The [recorded run](v2/engineering.md#integrated-service-results) explains the scope and environment. The [existing operator sites](PERSISTENT-DEPLOYMENT.md#v2-rehearsal) are excluded from independent reproduction.

## Commercial checkout

Start with an authorized **full** local checkout of `codex/commercial-product`. The published baseline `eb001ec7a5958740f5b260e0be0432352d35ad1c` does not contain these changes. Obtain the exact review commit and previously enrolled public trust material through the owner, separately. Compare it with the [decision and candidate record](RELEASE-CANDIDATE.md). Use a clean copy, dedicated synthetic tenant and one service fixture at a time. Never use retained owner data or sites for a new experiment.

### Portable reproduction

Use Windows PowerShell 7, Git, Python 3.12 or newer and Node 22 with the native test runner. These checks need no browser, Docker or service account. Check exit codes after each command. Stop at a failure. The fresh directory preserves existing reports.

```powershell
$source = (Get-Location).Path
$expected = (git rev-parse HEAD).Trim()
$copy = Join-Path $env:TEMP ("verity-review-" + [guid]::NewGuid().ToString("N"))
git clone --no-local --quiet --single-branch --branch codex/commercial-product $source $copy
if ($LASTEXITCODE) { throw 'Clone failed' }
Set-Location -LiteralPath $copy
if ((git rev-parse HEAD).Trim() -ne $expected -or (git status --porcelain)) { throw 'Wrong tree' }
Get-FileHash docs/MASTER_PRD.md -Algorithm SHA256
python -B verify/product/check_evidence.py
python -B -m verify.api_matrix
python -B -m unittest discover -s verify -p "test_*.py"
node --test verify/test-console-pagination.cjs verify/product/*.test.mjs
python -B -m verify.financial_reproduction
python -B -m verify.governance_mutations docs/evidence/2026-12-14-governance
git status --short
```

Compare the PRD digest with `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Expect 56 gallery files, 63 routes, 117 Python tests, 14 Node tests, the [archived financial digest](#offline-financial-check) and ten rejected governance mutations. The digest belongs to that earlier fixture only. The comparison reads checked-in files. It cannot verify the signature on a separately supplied image.

### PostgreSQL and application reproduction

Use the [resource check](#environment-and-resource-check), Java 21, the Maven wrapper and a working local Docker Compose engine inside FedoraLinux-42. Confirm the [image set](../scripts/site_config.py) locally. The [command ledger](product/evidence/a963029-regression.json) stores actual parameters for `full`, `basic-qa`, `business-qa`, `staging-qa` and `tlc-qa`. Use fresh subnets and ports after checking both Windows and Fedora. The historical coordinates in that ledger may still belong to stopped fixtures. Do not reuse a Docker project or run two stacks together.

```powershell
$db = 'sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97'
pwsh -NoProfile -File scripts/verify-local.ps1 -DatabaseImage $db -DbPort 58960 -NetworkSubnet 10.111.208.0/24
python -B verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python -B verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python -B verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
python -B verify/product/check_evidence.py --built-jar target/verity-0.1.0-SNAPSHOT.jar
git status --short
```

The example block and port must be free. The retained clean test used block 115. The example uses another block to avoid that network. Always check the local network inventory first. With the verified Maven cache the local run used `$env:MAVEN_ARGS='-o'`. A clean source checkout can still depend on an installed toolchain and a preloaded dependency cache. Expect 12 unit and 47 integration passes with no skips and 340 matching JAR payload files on the recorded toolchain. A Maven build without the integration database does not meet this gate. Review both XML report directories under `target`. For the [formal negative controls](#formal-negative-controls) use the pinned TLC runner. A failed counterexample assertion is a gate failure even when the intact model exits successfully.

### Live product journey

Use a new site as in [installation](PERSISTENT-DEPLOYMENT.md#install-another-local-site). Verify the precise signed image and the tenant before continuing. Keep the foreground supervisor open. The following Fedora commands assume the example `verity-office` on its unused coordinates, the verified site trust store and [development-only browser tools](product/REFERENCES.md). Chromium is expected at `/usr/bin/chromium-browser`. The qualification drill exercises a synthetic grant and managed keys. Governance adds nine source events. The journey writes a note and a reviewed proposal. Use an untouched case on a newly seeded fixture. Do not run it against the owner’s reference sites.

```bash
set -eu
site=verity-office
rev=a963029569ceab2876c5d3e03f8fcd8d977dca9e
python3 scripts/site.py "$site" health
python3 scripts/site.py "$site" smoke
python3 scripts/site.py "$site" qualify
python3 scripts/site.py "$site" audit
python3 scripts/site.py "$site" governance
python3 scripts/site.py "$site" product-demo
umask 077
mkdir -p .local/product
out=$(mktemp -d .local/product/review-XXXXXXXX)
node verify/product/performance.cjs "$site" "$out/timing.json" "$rev"
python3 -B verify/product/read_lab.py "$site" "$rev" "$out/reads.json"
PRODUCT_REVIEW=TXN-80414 node verify/product/journey.cjs "$site" "$out/journey" "$rev"
node verify/product/lighthouse.cjs "$site" "$out/accessibility.json" "$rev"
python3 scripts/site.py "$site" audit
python3 scripts/site.py "$site" stop
```

Expect 186 verified replays, 13 browser flows, 149 layout checks, 83 axe observations and seven Lighthouse snapshots on the recorded tooling. Check issuer and CA selection if sign-in fails. Preserve the new directory on failure. Inspect case history before repeating a write. Compare exact financial amounts and decision effects rather than timestamped screenshots. A new site has different keys, report cutoffs and receipt IDs. See [lab methods](product/performance.md) for separate query and capacity checks. Commands that start services, change decisions or interrupt an instance require the appropriate isolated target and a maintenance window.

## Independent acceptance package

**No independent sign-off is included.** The owner describes the earlier main merge as a solo publication. Hosted success and local signing are scoped evidence. Neither supplies a second reviewer. Record conflicts of interest and require a reviewer with the corresponding authority for each decision.

| Reviewer | Start here | Task and expected evidence |
|---|---|---|
| Engineering and architecture | [System and process diagrams](design/enterprise-console.md), [decisions](product/DECISIONS.md), [API matrix](API-COVERAGE.md), [measurements](product/performance.md) | Reproduce from the exact source. Explain receipt versus completion, concurrent ownership and latest decision ordering. Compare the plan cost and page boundaries. Attach the clean tree, runtime identities, counts, timings and any deviations. |
| Financial accounting | [Worked journal](LEARNING.md), [accounting policy](adr/0008-confirmed-payout-shortfall.md), [signed outcomes](product/evidence/a963029-site.json), [historical report semantics](design/integrity-reporting.md) | Compute expected lines before running. Trace 100,000 paise capture, 2,000 fee and 98,000 bank. Find 27 matched of 36 in the additional batch. Explain why an ambiguous candidate cannot own cash. Check a ten-paise adjustment, linked opposite entry, separate authorization and unchanged earlier CSV. Report disagreement per receipt and account. |
| Security and supplier review | [Trust boundaries](design/security-and-boundaries.md), [identity lifecycle](design/enterprise-oidc.md), [signer custody](operator-signing.md), [BOM](product/evidence/a963029-bom.json), [asset hashes](product/evidence/a963029-assets.json), [supplier limitations](product/REFERENCES.md) | Review the role map, approval separation, retained identity observations, exact artifact claims and every supplier hold. Record applicability, affected version, owner, action and independent risk decision. An unavailable assessment stays open. |
| Accessibility and usability | [Task script](DEMO.md), [layout gallery and automation limits](product/DESIGN.md), [open manual items](product/evidence/a963029-accessibility.json) | Run the participant worksheet below. Cover a financial reader, analyst, reviewer and admin. State device and access needs with consent. Separate keyboard, screen-reader and sighted task evidence. |
| Independent infrastructure operator | [Paired recovery](site-backup.md), [earlier restore evidence](evidence/persistent-site.md), [operations guide](OPERATIONS-RUNBOOK.md) | Use a second physical host and the procedure below. Record isolation, queue, every missing acknowledged ID, restored data and monitoring coverage. Distinguish a stopped drill from actual resumption of service. |
| Release approver and trust custodian | [Release gates](RELEASE-GATES.md), [operator signatures](operator-signing.md), [external actions](RESIDUAL-WORK.md) | Identify the exact signed revision and artifact. Verify effective protection, approved branch, distinct approver and no self-approval. Check independently controlled signing, CA, key recovery, backup custody and policy decisions. Do not proceed on self-enrolment alone. |
| Production approving authority | [Residual work](RESIDUAL-WORK.md), [claims](CLAIMS.md), [scorecard](QUALITY-SCORECARD.md) | Review remaining risk, intended data, operational staffing, availability and recovery objectives, observation evidence, incident delivery and organizational or regulatory decisions. Withhold authorization while required evidence is absent. |

### Participant and reviewer worksheet

Use a newly seeded isolated site and fresh users or synthetic fixtures, with consent. Keep participant identities and private data outside the repository. Read the problem aloud, without naming the target button. Ask the participant to explain the result and any uncertainty.

1. Find the capture disagreement for `TXN-80405`, then return without losing filters. Check keyboard focus and announced result count or result heading.
2. Identify the two movements in `STL-7407` and explain why a missing amount on `STL-7418` cannot be zero. Verify that the same facts can be read without inspecting chart colors.
3. Distinguish the maker from the reviewer. Inspect the evidence before deciding. Explain how to recover after a stale review without submitting a second decision. Only make a durable training write in the designated exercise.
4. Locate a source journal and export a fixed-time report. Compare the downloaded bytes. Explain how unavailable service data differs from a true empty queue.
5. Repeat representative tasks keyboard-only, with a screen reader, at 400% zoom on a 1280 CSS px-wide desktop and at phone width. Observe focus order, dialog exit and return, scroll bounds, reflow, names, contrast, announcements and errors. Identify differences from the automated 320 px viewport. Include the provider screens in a human review.

Record one row per task, including failures. A successful task requires the intended record, correct explanation and no unintended write. Count hints separately. Do not average away a blocking step.

| Reviewer code, role, date | Exact revision, site and environment | Task and expected result | Observed result, time, errors and hints | Redacted evidence | Severity, owner, retest and verdict |
|---|---|---|---|---|---|
| To be recorded | Browser, viewport, input and assistive technology | Predeclare before trial | Include partial and abandoned tasks | Artifact ID and digest | Open until independently decided |

### Second-host paired recovery exercise

**External environment required.** Agree on a maintenance window, permitted data, recovery point, service target and isolation owner. Use two independent physical hosts. The command example uses the synthetic `verity-office` site on port 58820 and a previously unused `10.111.207.0/24`. Replace all three with approved values. An overlapping network or a busy port is a stop condition. This paired drill is separate from the [WAL and timeline exercise](#enterprise-recovery-and-bank-evidence-worksheet).

1. On A, follow [paired recovery](site-backup.md). Confirm no backlog, create the fixed report, record the last acknowledged IDs and amounts, take a quiescent `backup`, verify its ID and stop the named source. Preserve it. The isolation owner records positive writer fencing before any target may accept a write. A shutdown command alone is insufficient evidence of fencing.
2. On B provide an isolated full checkout, a private Linux directory at the same relative site path and the approved matching images. Have custodians supply the verified backup set under `backups/ID`, matching `site.json` and `compose.json` metadata, independently protected backup authentication key and current public signer records by approved private channels. Preserve private ownership, 0700 directories and 0600 key permissions. Check the metadata against the source record and confirm that no containers with the source project name exist on B. Do not initialize a new site over this directory. Never transfer a private release signing key. Do not enable an original writer here.
3. Record the start of the declared outage. In Fedora on B run the following from the checkout. Use the site operator’s verified trust store and replace the example addresses as a unit. Capture exit codes and redacted results under separate review custody.

```bash
set -eu
site=verity-office
python3 scripts/site.py "$site" preflight
read -r -p 'Verified backup ID: ' id
python3 scripts/site.py "$site" verify "$id"
python3 scripts/site.py "$site" restore "$id" --identity --posting-port 58820 --restore-subnet 10.111.207.0/24
```

4. Inspect the fresh `verity-recovery-*/result.json` under the site directory. Require equality for every source table manifest on both databases before new writes, all invariant rows zero, a fresh five-receipt posting, an authorized synthetic login and exact earlier cutoff digest, then stopped target containers. Compare missing or duplicate acknowledged IDs individually. Report data-loss interval against the chosen recovery point and elapsed time to each check. The target stops at the end. Do not report continuous availability or a return to service from this drill.
5. Handle monitoring separately. The paired archive has no Prometheus or Grafana volumes. On a separately approved isolated installation, verify provisioned dashboards, fresh scrapes, rule evaluation and a supervised alert test. Record whether protected monitoring history was separately available and restored. Without that evidence mark historical monitoring recovery open. Keep writer ownership with the designated authority. Resumption, cutover and production incident delivery require their own decisions.

## Historical reproduction paths

The following persistent and integrated commands refer to earlier commits and their test counts. They are kept to explain the archived results. Use the commercial checkout instructions above for this branch.

## Reproduce the persistent profile

For the earlier deployment see the [operator guide](PERSISTENT-DEPLOYMENT.md), [acceptance sequence](RELEASE-GATES.md#persistent-deployment-gate) and [expected observations](evidence/persistent-site.md). The named sites in the report are retained. Choose new ports, project and subnets. Obtain the approved offline images and independently verify issuer enrollment and image IDs. A Git checkout alone does not include any site's secrets or a trusted signing identity.

Have a reviewer record their own full Git SHA, host versions, image hashes, backup manifest hash, restoration table counts, original receipt fingerprint, held report cutoff, actual CSV hash and pass or failure at each step. Expect identity values and exact timestamps to vary by site. Compare before and after **within** the same fixture. Keep authentication secrets, raw logs and dumps private. Report each observation independently of the [owner record](evidence/owner-9535cbb.md). The prior GitHub CI run covers the published tree only.

Use a local checkout containing evidence commit `62a8f5ef72bd6b57ab444dd164bce0b85fc7765b` and the documentation checkpoint. The published checkpoint `9535cbb` includes that record. It predates the persistent profile. Run in the repository root. Record the result of `git rev-parse HEAD` and compare the [application and harness identities](RELEASE-CANDIDATE.md) before using the results. The application archive is built from `3630245de3f773c0ed251a48c5421bb66f04a205`. Leave prior reports, databases and volumes intact.

## Integrated candidate checks

Use a clean copy of the committed source. Keep the original workspace and its private evidence intact. In PowerShell at the repository root run these checks before the service tests.

```powershell
python -B -m unittest discover -s verify -p "test_*.py"
node --test verify/test-console-pagination.cjs
python -B -m verify.api_matrix
python -B -m verify.governance_mutations docs/evidence/2026-12-14-governance
```

On that archived checkout expect 114 Python and six Node passes, 63 matched operations and ten rejected mutations. For the full Maven run below omit `-FinancialFixturesOnly` and expect 12 unit and 45 integration passes. Supply the pinned TLC JAR and run `pwsh -NoProfile -File scripts/check-models.ps1` for six model and six counterexample checks.

After building the release and service pair, use the recorded `results.*.cmd` entries in [local results](evidence/3630245-local.json) for the two console modes, business trial and provenance check. Prefix each with `pwsh -NoProfile -File`. Verify image IDs first and allocate unused ports and subnets. Run one stack at a time. The clean pressure run requires the seed-52 dominant source and the command in [pressure_command.cmd](evidence/3630245-recovery.json). From Fedora WSL run `python3 -m bench.tenant_evidence .local/PROJECT-workload .local/enterprise-dominant-1k` with PROJECT replaced by the printed project name. If any collector rejects the run, preserve that directory and rerun on a clean tree.

For the physical drill use the same record from Fedora WSL with the current and previous application tags available. Replace the private subnet if occupied.

```bash
python3 - <<'PY'
import json, subprocess
r = json.load(open('docs/evidence/3630245-recovery.json'))['physical']
i = r['identities']
subprocess.run(['python3', '-u', 'verify/recovery_drill.py', i['revision'],
                i['rollback'], r['subnet'], i['postgres']], check=True)
PY
```

Require successful new posting, rebuilt redundancy and rejection of the damaged recovery inputs. Record actual times independently. Never use a retained production or demonstration cluster as this drill's target.

## Offline financial check

From the complete checkout run `python -m verify.financial_reproduction` with Python 3.12 or newer. No server or installed packages are required. The checker regenerates seed 81, verifies both input hashes, applies the independent disk oracle, checks the [observed projections and journal lines](evidence/fa79a57-smoke/), sums both sides of each posting and recomputes the three receipt percentiles. Expect 20 payments, 49 journals, four payouts, a single −150 paise difference and a +150 paise processor receivable. This compares retained data. A fresh service test follows separately.

## Environment and resource check

The observed toolchain was a Windows PowerShell host with PowerShell 7.4.13 for scripts, Java 21.0.13, Windows Python 3.12.4, Node 24.15.0, Playwright Core 1.65.2, Edge 159.0.4402.55 and FedoraLinux-42 WSL with Python 3.13.13, Docker 29.5.3 and Compose 5.1.4. These are tested versions. Check disk and memory on **both** sides before each run. The VHD uses the host drive. Allow for the JAR, Docker layers, WAL, archives and the outputs you retain. Do not run the browser stack and a separate database drill together.

```powershell
git status -sb
git rev-parse HEAD
(Get-FileHash docs/MASTER_PRD.md -Algorithm SHA256).Hash
(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
(Get-PSDrive C).Free
Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 58533,58535,58536,53076,58541,58542
wsl -d FedoraLinux-42 -- free -m
wsl -d FedoraLinux-42 -- df -h /
wsl -d FedoraLinux-42 -- docker ps
wsl -d FedoraLinux-42 -- docker network ls
wsl -d FedoraLinux-42 -- ss -Hltn
```

Inspect the listed network ranges before reserving subnets, including networks of stopped projects. Adjust the examples if occupied. A failure to start WSL, a busy host or an unexpected image is an incomplete run. Keep the original evidence directory and choose a fresh project on retry. Stop on the first unsuccessful native exit. Use the [portable walkthrough](DEMO.md#walkthrough-setup) for the default database. The following two checks instead used local derivative images from the [service-pair procedure](#rebuild-the-patched-service-pair). Do not assume those IDs exist on another machine. Record and validate the IDs produced there.

## Scoped financial regression

In PowerShell 7, set `JAVA_HOME` and put the JDK's bin directory on PATH. Run the PowerShell examples in a PowerShell 7 terminal. On this host start one from the repository root using `& .\.local\v22-pwsh-native\pwsh.exe -NoProfile` if `pwsh` is absent from PATH. The examples launch child scripts with that terminal’s executable. Windows PowerShell 5 can treat Docker progress on stderr as a terminating error during redirected output. The wrapper needs the usual Maven cache or network to download its declared artifacts. The archive excludes the local evidence and preserves existing Maven XML. Do not reuse an old `target`.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$checkout = '6d415291ae3aa749f21b3a6b469a4903f22cefe5'
$db = 'sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97'
$dir = ".local/financial-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $dir | Out-Null
git archive --format=tar -o "$dir/source.tar" $checkout .mvn mvnw mvnw.cmd pom.xml src compose.yml scripts infra simulator verify bench
tar -xf "$dir/source.tar" -C $dir
& "$PSHOME/pwsh.exe" -NoProfile -File "$dir/scripts/verify-local.ps1" -FinancialFixturesOnly -Durability -DatabaseVerify -SmokePayments 20 -SmokeSeed 81 -DbPort 58533 -HttpPort 58535 -NetworkSubnet 10.97.10.0/24 -DatabaseImage $db
```

Expect 7 unit and 24 PostgreSQL cases, no skips, HTTP 503 during storage loss, a completed scoped run, stable receipt IDs, 73 accepted events, 49 journals, four payouts, 20 payment projections and eight zero counts. Check `$dir/.local/verity-check-*/scope.txt` and `durability.log`. Stay in the original full checkout. Recompute the financial digest directly from the saved workload and canonical state. The historical recovery checks require the full documentation and `compose.yml`.

```powershell
$evidence = Get-Item "$dir/.local/verity-check-*-durability"
python -m verify.disk_workload_oracle "$($evidence.FullName)/workload" "$($evidence.FullName)/oracle/report.json"
python -m unittest verify.test_demo verify.test_recovery_health verify.test_candidate_1dc04c9.CandidateTest.test_physical_recovery_preserves_posting_and_failure_evidence verify.test_candidate_1dc04c9.CandidateTest.test_logical_recovery_has_the_recorded_source_and_populated_governance verify.test_candidate_1dc04c9.CandidateTest.test_recovery_and_pressure
& "$PSHOME/pwsh.exe" -NoProfile -File verify/test-local-startup.ps1
python -m verify.api_matrix
```

Expected canonical SHA-256 is `869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108`. It covers the normalized financial state, so hashing the formatted JSON file directly gives a different value. The recovery evidence tests read historical artifacts. They do not rerun physical recovery. The separate full Maven gate still uses `verify-local.ps1` without either `-FinancialFixturesOnly` or `-UsePackagedBuild`.

## Business browser and monitoring

Build once with `sh scripts/build-local-release.sh 3630245de3f773c0ed251a48c5421bb66f04a205` in Fedora WSL if the candidate is absent. Prepare the pinned browser dependency from [the console guide](design/enterprise-console.md) and the local monitoring images. The harness never pulls missing images. The IDs below are from the measured run. For a new build, use the ID from its build manifest after checking the revision label and recording the change. Record both derivative IDs from the service-pair build in the same way. A different artifact needs a new result. Run from the verification checkout in PowerShell 7.

```powershell
$revision = '3630245de3f773c0ed251a48c5421bb66f04a205'
$image = 'sha256:cf3cfaeba947e218490e707a97b85dc5c83f85f68e1bfb01fa5652682c6f9711'
$db = 'sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97'
$grafana = 'sha256:00462f7b31409cd4ed040957afdf20791ab961b3b087f7366c58e4a6663dd5d9'
& "$PSHOME/pwsh.exe" -NoProfile -File scripts/verify-business-console.ps1 -ReleaseRevision $revision -ReleaseImage $image -DatabaseImage $db -NetworkSubnet 10.97.11.0/24 -HttpPort 58536 -GrafanaPort 53076 -GrafanaImage $grafana
```

Check `browser.log`, `images.txt`, the three `queue-*.json` files, `after-restart.json` and `sql-invariants.txt` under the printed directory. Expect two 26-item review queues, 291 completed receipts before interruption, the same report checksum after recovery, five new source events and eight zero counts. Allow up to three minutes per monitoring observation. Omitting both Grafana arguments exercises the console only. A successful console run alone cannot qualify monitoring.

## Restore and roll back the walkthrough

First complete [the 14-event demo](DEMO.md#walkthrough-setup) including stop and resume. Keep the stopped, disposable demonstration and its original directory. Run in Fedora WSL with the saved `run` path, both app tags and an unused port and subnet. These commands are only for this synthetic, quiescent fixture. Use the [full backup procedure](OPERATIONS-RUNBOOK.md#backup-and-restore) for broader recovery checks.

```bash
current=3630245de3f773c0ed251a48c5421bb66f04a205
previous=fa79a57903805060b926f9da59424b091baf7d2f
if ! docker image inspect "verity-local:${previous:0:7}" >/dev/null 2>&1; then
  sh scripts/build-local-release.sh "$previous"
fi
python3 -m verify.report_restore "$run" --current "$current" --previous "$previous" --port 58542 --subnet 10.97.14.0/24
```

The drill starts the designated demo database alone, reads it and stops it. It checks a custom dump on transfer to an empty same-image cluster, restores in a single transaction and compares all 44 public tables. The retained versions run sequentially. Expect 14, 18 and 22 completed receipts and 10, 13 and 16 journals. Check `original.txt` against `restored.txt`, three `sql-*.txt` files and `result.json`. An orphan-container notice refers to previous stopped stages of this same project. Keep them. After a failure inspect only the printed project's services and logs. Never apply a schema downgrade. No source writes or database replacement are needed.

## Owner handoff for the integrated candidate

Supply the exact committed SHA to reviewers, with the candidate manifest and a fresh copy of the worksheets below. Request separate engineering, accounting, security and usability findings. Record environment, actual versus expected outcome, deviations, operator, date and evidence hashes. Keep credentials, local logs and dumps private. Use a physically distinct destination for a host-loss claim. Treat supplier risk decisions, release approval, trusted signing and owner defence as separate signed records.

For publication review, use a clean copy of the approved commit. Check both fetch and push URLs for `verity` against `Sudharsan-M-16/VERITY`, confirm `git ls-remote verity refs/heads/main`, check ancestry and repeat the outgoing audit from [STATUS](STATUS.md). Review workflow triggers and costs. Stop if the target has moved, the audit fails or authorization does not cover this SHA and target. Only after explicit approval, the non-forced command for main is `git push verity HEAD:refs/heads/main`. Confirm the remote SHA again. A local clone used for auditing may have only a local origin. Never publish via that alias. Hosted CI requires separate permission.

## How to interpret older commands

The remaining sections preserve older release procedures, independent review worksheets and owner actions. Each profile requires its own prerequisites and authorization. Do not combine the older and current results into a single pass count.

## 1dc04c9 local qualification

Use the prerequisite setup below. Recorded local commands require Fedora WSL Docker, JDK 21, the seed 52 fixture and retained immutable images. Substitute inspected IDs for independent rebuilds and report differences. Reserve free networks and ports. Run sequentially, checking each exit. Substitute the new workload directory for collection. Start only the disposable console database from the new browser run for the final restore command and stop that same source afterwards. Use the matching container name. Never restore over a retained source.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
wsl.exe -d FedoraLinux-42 -- sh scripts/build-local-release.sh 1dc04c93800aaf9acc27e25399e3cf56ea79acbc
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local.ps1 -NetworkSubnet 10.96.186.0/24 -DbPort 55686 -HttpPort 58486 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-local-provenance.ps1 -Revision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.188.0/24 -HttpPort 58488 -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-console.ps1 -NetworkSubnet 10.96.189.0/24 -HttpPort 58502 -OidcPort 58503 -PeerPort 58504 -Staging -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/check-models.ps1
wsl.exe -d FedoraLinux-42 -- python3 -u verify/recovery_drill.py 1dc04c93800aaf9acc27e25399e3cf56ea79acbc sha256:71ae821bcf8e8715a50706d00a297177f7d379e6d6504fa8a86faf35f3733a55 10.96.191.0/24 sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/run-container-workload.ps1 -InputDirectory .local/enterprise-dominant-1k -NetworkSubnet 10.96.190.0/24 -HttpPort 58490 -Workers 2 -Clients 16 -WorkerBatch 8 -HttpBatch 1 -PoolPressure -ClaimLayout keyed -RewriteBatchedInserts -WorkerPollMs 100 -ProfileConcurrent -ProfileIntervalSeconds 5 -CompletionTimeoutSeconds 300 -EventsPerSecond 50 -ReplayPercent 0 -ReleaseRevision 1dc04c93800aaf9acc27e25399e3cf56ea79acbc -ReleaseImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97
wsl.exe -d FedoraLinux-42 -- python3 -m bench.tenant_evidence .local/verity-check-4c4789cc0b-workload .local/enterprise-dominant-1k
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.193.0/24 -ApiPort 58493 -GrafanaPort 53193 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:7fba35fb105d2e0124f0cc0a8e413794ca7bb626a2db688c5c053c046d5e1642 -GrafanaImage sha256:1d085cd22dc2165426e2f444c8be6149f4d45e5fa6d06b27d931227494d15c1d
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.194.0/24 -ApiPort 58494 -GrafanaPort 53194 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443 -DatabaseImage sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59 -GrafanaImage sha256:ba79aed8212af653590cc7dde1beece7cf475c4c1fc8051c0fffe772b7a8d0c5
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-postgres-restore.ps1 -Container verity-console-dd9091a914-db-1 -OffCluster -NetworkSubnet 10.96.192.0/24 -HttpPort 58492 -DatabaseImage sha256:12d7bf96709609313d60367b188ab4219728f18103b5ace978d85e5dab781c97 -ApplicationImage sha256:208c3d3062cae29f5c723e03b01c62af4e04a4397df6bfebd99b1fe986b2b443
python -m unittest discover -s verify -p "test_*.py"
python -m verify.api_matrix
python -m verify.governance_mutations docs/evidence/2026-12-14-governance
node --test verify/test-console-pagination.cjs
```

Compare to [expected results](RELEASE-CANDIDATE.md). Independent reproduction remains pending.

# External reproduction

### Reviewer tasks for tenant scheduling and policy usability

Follow [the tenant experiment](RESEARCH.md) using clean inputs. Record the raw workload checksums, number of worker processes, completion gaps, workload order, per-tenant digests and all deviations. Compare one worker, two workers and the worker-loss case without assuming a particular ordering. Explain how changes in receipt arrival times affect fairness conclusions.

Using synthetic data, ask an administrator to preview limit 9, edit to 10 and explain which version could be published. Ask a separate reviewer to locate the evidence supporting a decision, inspect the audit trail and export the report. Record task completion time, assistance needed, mistakes, inaccessible controls and proposed corrections. Preserve disagreement and consented notes without recording credentials. No participant results have been recorded.

## Enterprise recovery and bank evidence worksheet

Record reviewer identity, review date, source SHA, image IDs, available storage and independent expected results before running. Keep credentials, raw backups and signer private keys out of reports. Leave review pending until a second person records their own findings.

1. Rebuild the two pinned revisions using the [recovery commands](evidence/2026-12-12-recovery-drill.md). Compare archive hashes before interpreting image differences. Repeat the release policy and provenance checks. Explain why accepting a disposable signer cannot authorize a release.
2. Predict journal totals from the capture inputs before running the recovery harness. Record fork LSN, history, chosen timestamp, excluded receipt, duplicate count, failover and restore times. Confirm negative restores exited with the expected class of error. Compare raw output against the [reference run](evidence/2026-12-12-timeline.log).
3. For a genuine off-host trial, use two separately authorized physical hosts. On the first host preserve a verified base, both WAL directories with history, the selected cutoff, independent expected IDs and amounts, checksums, role inventory and required historical keys. Encrypt backups, transfer over an approved private channel and keep decryption credentials separate. Verify the manifest and pg_verifybackup on the second host while isolated from the first. Start timing at declared service loss. Reuse the restore settings from verify/recovery_drill.py with a fresh destination, writing only to copies. Fence the original before enabling any new writer. Confirm target, privileges, authorized reads, exact journal lines, all SQL invariants, replay and a new synthetic posting. Stop timing at verified service recovery. Report every missing acknowledged ID separately from deliberate exclusions. Do not connect divergent branches.
4. Run the [bank fixture](design/contracts.md#synthetic-bank-credit-csv-v1). Independently derive both journal lines per record. Record disagreements, unexpected permissions, setup obstacles and any corrections needed. Record a separate verdict per test with artifacts, assumptions and residual risks.

Off-host execution, independent engineering review and accounting sign-off remain pending.

Use a clean local copy, Windows PowerShell 7, Java 21, Python 3.12, and Fedora WSL with working Docker Compose. Commands operate on synthetic data and create uniquely named disposable projects. Select unused loopback ports and Docker subnets if the documented defaults are occupied.

## Reproduce the base gate

```powershell
java -version
python --version
wsl -d FedoraLinux-42 -- docker compose version
git rev-parse HEAD
Get-FileHash docs/MASTER_PRD.md
python -m unittest discover -s verify -p 'test_*.py'
python -m json.tool specs/openapi.json > $null
.\scripts\verify-local.ps1 -NetworkSubnet 10.93.28.0/24 -DbPort 55484 -HttpPort 58146 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
```

Set `JAVA_HOME` to the Java 21 installation before executing the PowerShell verifier. The signed-ingestion release at `a15250b` passed 49 Java tests, and 14 Python tests were observed after the V17 verifier additions. Maven must execute the PostgreSQL integration tests. Inspect the reported skipped count. The complete smoke should verify 73 source events, four payouts, and 49 journals, with eight zero-count SQL checks.

## Verify the financial controls independently

```powershell
python verify/check_allocation_fixture.py target/allocation-reacquisition-fixture.json
python verify/check_reversal_fixture.py target/shortfall-reversal-fixture.json
python verify/check_historical_fixtures.py target/historical-integrity-fixture.json target/historical-run-fixture.json --window target/historical-window-fixture.json
```

Check that payout release left the original journal export byte-for-byte equivalent at the line level. The reversal fixture should restore zero processor receivable and shortfall expense while retaining 100 minor units of cash and the linked original journal. The historical run fixture should retain the original policy and evidence after late input.

## Reproduce scale evidence

Follow the [1,000-payment](evidence/2026-12-07-v17-1k.md) and [10,000-payment](evidence/2026-12-07-v17-10k.md) commands. Preserve input hashes, exact worker settings, durability settings, and measured revision. Compare canonical digests before interpreting performance. Verify the observed `canonical.json` independently with `verify/disk_workload_oracle.py` and verify all exact-reference rows with `verify/compare_payments.py`. Both disk-backed checks need scratch storage in the evidence directory. Timings vary with hardware and instrumentation.

## Formal negative controls

Follow the [TLC instructions](../verify/formal/README.md). Check the allocation-release, shortfall-reversal, and versioned-review configurations, then run their deliberate mutations. The expected mutation exit is 12, accompanied by the named invariant violation. A successful normal run records the generated and distinct state counts.

## Troubleshooting and reviewer record

Check Docker health and available host storage before large tests. A passing unit-only Maven build does not establish database correctness. If a port or subnet is occupied, select another unused value and record it. Keep any failed test logs and workload reports. Treat partial admission, partial drain, a checksum discrepancy or any nonzero invariant as a failed scale gate.

An external reviewer should record the revision, command, environment, counts, checksums, and any failures. Independent human reproduction and the project owner's interview exercises remain pending.

### Candidate evaluation handoff

1. Owner supplies a read-only local Git bundle containing the [candidate and evidence](RELEASE-CANDIDATE.md) to an authorized reviewer. Verify the full application SHA, master checksum and archive input hash. Use fresh synthetic credentials and a disposable cluster. Retain the actual image ID, inventory differences, logs and every failed assertion. Do not reuse the fixture signing identity.
2. For a separately authorized hosted rehearsal the repository administrator must protect main, restrict verity-release to protected branches, require an independent reviewer and prevent self-review. Record redacted rules and the protected head SHA. The earlier 404 predates the [owner's configuration](evidence/owner-9535cbb.md). The reviewer remains unconfigured. Confirm effective permissions and zero additional cost before any dispatch. A separate approver checks the exact revision and artifacts. Abort if the branch moved. Record URL, approver role, tested SHA and result. A workflow check alone does not deploy anything.
3. A qualified independent assessor records scope and exclusions, checks current advisories against the inventory and reviews tenant boundaries, key custody, browser sessions, authorization, replay and restore privileges using synthetic fixtures. Record control, test identity, expected and actual behavior, redacted evidence, severity, owner and retest. Preserve dissent. No external evaluation has been recorded here.
4. A separate operator performs the off-host procedure above. A representative user follows the [reversal exercise](DEMO.md#reverse-a-synthetic-shortfall) without assistance. Record task time, errors and any assistance separately. External reproduction, usability and owner defence remain pending.

## Owner actions before any public update

1. Record the exact local candidate and evidence HEAD. Run git remote get-url verity and git ls-remote verity refs/heads/main. Expect Sudharsan-M-16/VERITY. Avoid origin. Fetch main from verity, require git merge-base --is-ancestor verity/main HEAD to exit zero and inspect every outgoing commit. Verify the master checksum and run python verify/release_tree.py on each outgoing revision. Review generated files and diffs manually. Stop on divergence or exposure.
2. [Recorded controls](evidence/owner-9535cbb.md) include protected main and the protected-branch policy on verity-release. Verify that those rules still apply, including restrictions on force updates and deletions. Require independent review and the verified check name after observing an authorized run. Existing ci.yml is callable or manual. A required check without a matching PR trigger can block merges. Confirm the check is available for the exact revision before enforcing it. Configure verity-release for protected branches with a distinct required reviewer and prevent self-review. Record the actual rule responses and any unavailable features.
3. Check workflow triggers, runner, quota and spending limits. Require separate authorization for publication and hosted execution. If authorized and permitted by protections, use only a fast-forward to main through verity or the required reviewed merge process. Compare the resulting SHA with a separate git ls-remote lookup. Do not bypass reviews. Keep execution local whenever incremental cost is uncertain.
4. For an authorized approval rehearsal, dispatch release.yml on protected main. Capture URL, exact SHA, reviewer, job exits, artifacts and elapsed time. It records approval only. Deployment requires separate authorization, a trusted signer, protected credentials, independent signature verification and the [rollback procedure](design/enterprise-staging.md).
5. Assign independent people to the engineering, accounting, security and usability worksheets above. Schedule an independent host and record the restore result. The owner demonstrates a failure diagnosis and defends the transaction boundaries without assistance. None of these steps is attested by this checklist.

## Rebuild the patched service pair

Use a clean LF checkout, Linux amd64, Fedora WSL with Docker BuildKit, network access to the pinned registries and signed apt repositories, and the release application built per [candidate](RELEASE-CANDIDATE.md). The wrappers require PowerShell 7. Do not use a retained cluster. Run the following from the repository root in WSL.

```sh
sh scripts/build-service-pair.sh
sh scripts/check-alerts.sh
```

Keep the printed .local/service-pair directory. Both builds use --pull and --no-cache. Base manifests use SHA-256 and apt verifies signed release metadata. The database uses live Debian security with exact pins, so missing packages must stop the build. Grafana uses the dated Ubuntu snapshot. Review changes to base digest, keyrings, repository date and full package lists before changing the [expected inventories](evidence/2026-12-14-service-pair/). Columns are binary, binary version, source and source version. A new local Docker ID can differ even for an identical list. Do not trust a checksum shipped alongside a directory from an unknown party. Review the source revision first.

In PowerShell replace the directory and reviewed application image ID with the local results. Use unused ports. Check each exit.

```powershell
$pair='.local/service-pair.vko6CYTF'
$db=(Get-Content "$pair/postgres.id" -Raw).Trim()
$grafana=(Get-Content "$pair/grafana.id" -Raw).Trim()
pwsh -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.127.0/24 -ApiPort 58427 -GrafanaPort 53427 -ApplicationImage sha256:da2b4c9cbf4f0e841825d455de80bdfd23b91405bcc53f49490dfb278286f54b -DatabaseImage $db -GrafanaImage $grafana
```

The wrapper pins each image by ID, uses never-pull for these services, checks actual running identities and stops the isolated project. Expect 14 completions, one adjustment, eight panels, auditor denial and eight zero SQL counts. Inspect images.txt, metric-samples.txt and sql-invariants.txt locally. Keep monitor-password private. A missing required series or changed image identity fails the fixture.

Build the 59b7160 rollback image too before running the recovery command from the candidate document with the newly inspected database ID. Use an unused recovery subnet. For service rollback rerun the smoke on a fresh project using the previously reviewed pair of IDs. For populated recovery first fence writers, preserve the original data and verify a compatible restore on an isolated volume with receipt and posting checks. Never point a downgraded image at a retained volume. Neither script publishes images. Redistribution needs license and notice review.

### Audit the unpublished range

Start in a clean checkout. Compare `git remote get-url verity` with https://github.com/Sudharsan-M-16/VERITY.git and `git ls-remote verity refs/heads/main` with the approved baseline. Run `python -B -m verify.outgoing eb001ec7a5958740f5b260e0be0432352d35ad1c` while that remains the published SHA. A changed base requires renewed ancestry and range review. This checks every included Git tree for the patterns and structural limits in verify/release_tree.py plus relative inline Markdown file targets in the checkout. It does not check external URLs, fragments, commit messages or all personal data. Privately review findings by tree position. Never publish flagged material.

Reproduce the [rebuilt application](RELEASE-CANDIDATE.md#v29-decision-for-build-c562bde) from a checkout containing the later test harness. Verify its metadata against [the BOM](evidence/c562bde-bom.json) and preserve outputs separately. References to 5debe80 elsewhere describe the earlier controls.
