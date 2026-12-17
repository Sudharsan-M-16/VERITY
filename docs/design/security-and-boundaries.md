# VERITY trust boundaries

```mermaid
flowchart LR
    Source[Synthetic source clients] --> API[Tenant-bound API]
    Analyst[Analyst] --> API
    Checker[Reviewer] --> API
    API --> Receipt[(Receipt and queue)]
    Receipt --> Worker[Worker under tenant lock]
    Worker --> Decision[(Immutable decisions and evidence)]
    API --> Recommendation[(Read-only-to-finance recommendation history)]
    API --> Approval[(Proposal and verdict)]
    Approval --> Journal[(Append-only journal)]
    Worker --> Journal
    Journal --> Auditor[Scoped audit reads]
```

## V2.1 scope and executable controls

Use the [current artifacts](../RELEASE-CANDIDATE.md#v21-local-evaluation) for the local synthetic profile. The persistent console uses HTTPS and OIDC with PKCE, enrolled second factors and shared sessions. The separate signed intake uses tenant-bound producer keys. HTTP Basic verification probes, offline playback and the historical fixtures below exercise different boundaries.

| Failure or misuse | Evidence and remaining trust |
|---|---|
| A caller reuses another tenant's reference or races an approval against newer evidence | [V2PostgresIT](../../src/test/java/com/verity/V2PostgresIT.java) checks foreign writes, reviewer contention and unchanged decision state. The shared database role remains trusted. [RLS evaluation](../v21/REVIEW.md#row-level-security) explains the trade-off. |
| A signed delivery is replayed, rejected for pressure or loses its response | [AdmissionPostgresIT](../../src/test/java/com/verity/AdmissionPostgresIT.java) checks nonce rollback, exact replay, concurrent limits and prerequisites. [VerityPostgresIT](../../src/test/java/com/verity/VerityPostgresIT.java) checks tampering, revocation, concurrent identity and recovery. A 503 cannot establish commit status. |
| Privileged or stale sessions disclose protected evidence | [Site and live-browser results](../v21/operations.json) cover grants, revocation, shared identity and stale review rejection. Client-side 401 and 403 display checks used controlled responses. Retain server authorization checks independently. |
| Tampered application or inadequate recovery inputs | [Rehearsal policy results](../v21/qualification.json) bind source, archive, image, inventory and enrolled public key. [Paired recovery](../v21/operations.json) checks both databases on the same host. Production custody, off-host recovery and supplier review remain [open](../RESIDUAL-WORK.md#v21-release-holds). |

## Earlier service profile

The local deployment binds the API and Grafana to loopback and keeps PostgreSQL on the Compose network. The runtime account has distinct migration credentials and table-specific grants. Sources cannot choose their tenant or their posting policy. Application role separation governs reviewer identity. PostgreSQL constrains distinct maker and reviewer names, proposal evidence, tenant and currency linkage, one write-off per payout, and balanced journal lines.

Receipt durability and immutable original journals protect against client replay, duplicate delivery, worker interruption and operator corrections. With a shortfall approval, review and posting are one transaction. The database owns the trigger and the runtime role lacks direct insertion permission on the adjustment origin. The adjustment fixture tests this privilege and forces an insert failure to prove rollback.

The trusted boundary includes application database credentials and database ownership. A runtime account with unrestricted access to the review API implementation can bypass the external identity boundary, so protect credentials and use separate deployments and explicit production identity management beyond this local demo. The synthetic app uses loopback Basic authentication. Credential rotation, service TLS, monitoring authorization, and backup recovery belong to a production deployment review.

Recommendation creation is tenant-scoped, idempotent, and append-only. Request size, evidence, candidate count and overlap lookup are bounded. A snapshot fingerprint detects late input and policy changes when the record is read. The recommendation table has no ownership or journal write path. Use the dedicated shortfall workflow for the supported accounting action.

## Threat and evidence matrix

The [02475ae gate extracts](../evidence/2026-12-12-allocation-rc.json) record an aggregate 43 PostgreSQL integration tests with zero skips and the staged identity results. Method names below identify checks in [VerityPostgresIT](../../src/test/java/com/verity/VerityPostgresIT.java) at that revision. The [Edge fixture](../evidence/2026-12-12-allocations.json) exercised the console source committed as 018b591. Use the [local reproduction commands](../RELEASE-CANDIDATE.md#local-qualification-of-02475ae64975fa99773b3c68d4dcae6e0efa3501) for these historical gates. This mapping records tested scope and gaps at the published 5b315bb baseline.

| Threat | Implementation and verification | Residual risk or next check |
|---|---|---|
| Stolen browser session or obsolete grant | `OperatorOidc.operatorClient`, `OperatorIdentity.authenticate` and `OperatorSessionGuard.doFilterInternal`. The staged browser verified MFA, shared sessions, grant revocation and logout. Inactive local grants invalidate the session on a subsequent guarded request. | The MFA decision trusts the configured provider's assurance claim. Separately verify bad issuer and audience, expiry, session ID rotation and provider-only revocation. |
| Forged operator write | `BrowserWriteGuard.doFilterInternal` checks supplied origin and fetch metadata. `ApiSecurity.security` requires a CSRF token on protected operator writes. Edge recorded five denied browser writes and staging recorded 403 for missing CSRF. | Stateless Basic and OIDC operator sessions have different CSRF behavior. Check proxy header normalization, TLS termination and cookie settings on each deployment. |
| Forged or repeated source delivery | `SignedIngestion.accept` checks the raw signature and records a key-scoped nonce. `signedSourceIngressRejectsTamperingAndConcurrentReplayAndEnforcesRevocation` covers stale time, source, tenant, tampering, concurrent reuse and revocation. Staging denied the retired key with 401 and rewrapped two keys. | Signed nonce rejection and a legitimate fresh request replaying a prior event identity have different outcomes. Test key recovery from restored backups and provider clock drift separately. |
| Conflicting movement claims or unauthorized correction | `PayoutRecommendations.approve`, `PayoutReleases.approve` and `ShortfallReversals.approve`. Edge observed stale, ambiguous and competing decisions rejected with 409, a maker denial with 403 and a foreign lookup with 404. `competingRecommendationApprovalsAreAtomicAndReplayAfterRestart` exercises competing approvals. | Preserve separate operator identities. Historical approval alone cannot certify current ownership. A compromised database owner remains trusted. |
| Mutation or partial posting | `restrictedRuntimeCannotCommitPartialJournalOrEditPostedJournal` and `shortfallApprovalIsAtomicProtectedAndReplayable` exercise database grants, rollback and posted history. Staging reported zero unbalanced journals. | Repeat privilege checks after changes to roles or restored ownership. No external tamper-proof archive has been demonstrated. |
| Unauthorized financial export or spreadsheet interpretation | `ApiSecurity.security` restricts integrity CSV to AUDITOR. `IntegrityReportController.cell` quotes fields, escapes quotes and prefixes selected formula-leading strings. Edge compared report balances before and after reversal. | The balance check does not cover spreadsheet parsing, whitespace-prefixed formulas or every role and export route. Keep untrusted text as text at import. |
| Telemetry disclosure or blind monitoring | `ApiSecurity.security` restricts Prometheus to MONITOR. `scripts/verify-observability.ps1` includes an auditor denial and authenticated scrape. The [separate outage drill](../OPERATIONS-RUNBOOK.md#prometheus-triage) exercised failure detection. | Scrape authorization was not part of the 02475ae gate extracts. Independently verify label cardinality, log redaction, alert delivery and incident access. |
| Substituted artifact or unreviewed release | `verify/release_inventory.py` and `scripts/check-local-provenance.sh` verified the [219-component inventory](../evidence/2026-12-12-allocation-bom.json). Local checks rejected an unknown signer and modified inventory. | Ephemeral trust only. Require an enrolled identity, independent approval, current advisory data and artifact digest verification before deployment. |

### Enterprise candidate 0ac8f83

| Boundary | Local check | Residual risk |
|---|---|---|
| Analyst to checker | [Reversal gate](../evidence/2026-12-12-reversal.json) verifies maker denial, distinct approval, direct foreign lookup denial, replay and original journal linkage | Reviewers must compare the supplied ID and original journal. No dedicated reversal inbox. |
| Browser to API | Five origin denials in Basic fixture and [OIDC CSRF, PKCE, MFA and logout](../evidence/2026-12-12-rc.json) | Fixture CA, identity provider and tenants. Production PKI and broad rate limits unqualified. |
| Runtime to host | Both API instances, migrator and worker ran as 10001 with read-only root, all capabilities dropped, no privilege escalation and restricted temporary mount | Single Docker host and shared operator authority. No host isolation certification. |
| Source to artifact | [Inventory](../evidence/2026-12-12-rc-bom.json), repeated extraction, ephemeral signature and two rejection cases | No enrolled signer or independent build. trivy, grype, syft and gitleaks unavailable on checked Windows and Fedora paths. No current advisory coverage inferred. |

Run `python verify/release_tree.py 0ac8f83` from the evidence checkout. 398 tree entries, zero matches for five narrow token/key patterns and the path, size and object rules. The offline check only reports tree position and category. Resolve positions locally with one-based git ls-tree -rzl ordering. The disposable regression initially omitted git init and failed before scanning. After initialization it accepted a clean tree and detected all seven seeded findings without printing the synthetic token. The check excludes history, untracked files, compressed contents and arbitrary credentials. A clean result cannot establish absence of secrets.

## Admission probes on e876d26

[Trial 91](../RESEARCH.md#active-storage-outage) used the compatibility endpoint. Both tenants rejected 65,537 bytes of JSON, 1,048,577 bytes of NDJSON and 65 events with 413 and distinct error codes. The post-drain probes compared five tenant table snapshots before and after, checked concurrent duplicates, wrong tenant and conflicting reuse. EventController bounds each body before admission. The API Hikari pool is capped at six with a 3000 ms checkout timeout and 8 s statement timeout. Those limits do not cap durable backlog or bound all concurrent HTTP bodies. Eight closed-loop clients do not establish open-loop overload protection. No new queue policy introduced. No trivy, grype, syft or gitleaks executable found on Windows or Fedora PATH. CVE and independent security assessment remain open.

## Candidate identity and Maven follow-up

[Staging and advisory evidence](../evidence/2026-12-13-identity96.json) for e876d26. The staged OIDC browser confirmed MFA, PKCE, TLS certificate validation, shared sessions, logout, live revocation, role and tenant denials and key lifecycle. OperatorTokenTest separately checks signed claim rejection. Session inactivity expiry, fixation and provider-only logout remain distinct from these tests.

Extract /app/app.jar with docker run --rm --pull=never --network=none --read-only --entrypoint cat against the immutable candidate ID from RELEASE-CANDIDATE.md using binary stdout. Verify the recorded JAR hash before running python scripts/audit-packaged-maven.py .local/e876d26-audit.jar --output .local/osv-e876d26.json. All 79 byte-matched packaged libraries queried at https://api.osv.dev/v1/querybatch returned no matches and no pagination. Point-in-time version lookup only. Does not assess reachability, future advisories, licensing, browser tools, JVM or distribution packages.

## Runtime security notice triage

[Canonical USN comparisons](../evidence/2026-12-13-usn-before.json) on the e876d26 inventory used the 2026-12-11 Resolute feed from [Canonical](https://ubuntu.com/security/oval). verify/ubuntu_notices.py evaluates binary-package less-than predicates with the image's dpkg and two control comparisons. It does not evaluate full OVAL applicability, installed feature reachability or kernel status. 149 comparisons covered 64 of 140 packages. The other 76 had no matched predicates. There were 22 version matches across nine notices, including the nghttp2 regression notice. No exploitability determination.

The Temurin 21-jre tag and previous digest resolved to the same linux/amd64 image. Keep the base pinned and install the 22 explicit versions from Ubuntu's signed 20261212T000000Z resolute-security snapshot. The install requires HTTPS access to that snapshot and a valid Ubuntu signing keyring. Reassess from a fresh feed when updating the pins. Keep upstream license and copyright files. Other architectures have not been qualified. First dry run failed on a CRLF package name. Repeating with LF and building Dockerfile upgraded 22, added and removed none. Three other packages not upgraded. Logs .local/resolve96.log, resolve96b.log, patch96.log. No security clearance inferred from package version comparisons.

### Runtime recheck on 59b7160

[New inventory](../evidence/2026-12-13-59b7160-bom.json) and [same-feed results](../evidence/2026-12-13-usn-after.json). Exactly the 22 binary versions with older-than predicates changed to the fixed versions. All 79 nested JAR hashes agree with the earlier OSV input. 149 checks across 64 packages, zero remaining matches. The result is limited to this signed build inventory, Ubuntu 26.04 amd64 and this feed snapshot. Refresh it before distribution. Compare the checksum for exact reproduction.

```sh
curl --fail --max-filesize 12000000 https://security-metadata.canonical.com/oval/com.ubuntu.resolute.usn.oval.xml.bz2 -o .local/resolute96.xml.bz2
python3 verify/ubuntu_notices.py docs/evidence/2026-12-13-59b7160-bom.json .local/resolute96.xml.bz2
```

Residual risk register

| Scope | Status | Required follow-up |
| --- | --- | --- |
| Application OS | Partial version triage | Review unsupported OVAL conditions, unchanged packages and new notices. Update snapshot, review diff, rebuild and repeat gates. |
| Application JAR | 79 exact library matches to earlier byte inventory | Repeat public OSV query with each dependency change. JVM and build plugins require separate review. |
| PostgreSQL, Keycloak, Prometheus, Grafana | Image pins are separate from advisory results | Scan each actual deployed digest and record findings and exclusions before external use. |
| Test dependencies and actions | Partial | Inventory Python, browser tooling, CI and transitive build dependencies. Keep credentials out of untrusted builds. |
| Distribution | Pending | Retain license texts, check attribution and source obligations per artifact and consult a qualified reviewer before distribution. No license clearance claimed. |

### Gate 102 database image

[Package and advisory register](../evidence/2026-12-13-postgres-osv.json) for local PostgreSQL 18.7, Debian 13 amd64. The upstream manifest matched the pin. Use a disposable network-isolated read-only container at the recorded digest. Invoke dpkg-query -W with tab-separated db:Status-Status, Package, Version, source:Package and source:Version fields. On Windows use WSL --exec to preserve the format variables. Initial shell expansion produced no valid rows and was rejected.

Of 148 installed binaries, six PGDG packages were excluded from Debian matching including the server and libpq. Review them separately against [PostgreSQL advisories](https://www.postgresql.org/support/security/). We sent only the 95 remaining public source names and exact versions to https://api.osv.dev/v1/querybatch with ecosystem Debian:13. Response length matched and no pagination was indicated. 160 unique advisory IDs on 30 sources are potential matches. Source packages can include absent binaries or unreachable paths.

Disposable APT simulation against https://deb.debian.org/debian-security trixie-security main initially failed TLS verification. Retried with Fedora's public CA bundle mounted read-only and retained Debian keyring signature verification. See .local/pg102-sim.err and pg102-sim2.log. APT proposed 11 upgrades without additions or removals. Querying proposed source versions reduced the four corresponding advisory counts from 42 to 15 with no new IDs. This is a version comparison only. It leaves 133 matches across the proposed package set. No database deployment was modified.

Verify package-specific impact and test a new immutable database image against migrations, runtime privileges, collation versions, logical and physical restore, HA and WAL drills. Check existing indexes for collation effects from the glibc update using an isolated copy.

### Gate 103 database candidate

[Installed versions, changed binaries, advisory IDs and test output](../evidence/2026-12-13-postgres-candidate.json) supplement the [original Debian register](../evidence/2026-12-13-postgres-osv.json). Apply candidate_replacements over original_packages to reconstruct the second inventory. On 13 December 2026 the Debian 13 OSV querybatch for 95 exact source revisions returned 133 candidate matches across 29 sources, down from 160 across 30. No new IDs appeared. Of 148 binaries, the signed security suite upgraded eleven. The versions of glibc, OpenSSL, shadow and libzstd accounted for 27 removed source/ID pairs. A removed match does not establish prior exploitability. glibc supports running processes and locale handling. Presence of OpenSSL, compression libraries or password tools alone does not establish use of affected functions. Six PGDG packages including server and client libraries remain outside this comparison. Check [Debian](https://security-tracker.debian.org/tracker/) and [PostgreSQL](https://www.postgresql.org/support/security/18/) for current applicability. No independent assessment.

Rebuild in Fedora WSL from the repository root. BuildKit mounts a digest-pinned CA bundle only during installation. APT checks signed Debian metadata and package hashes. This uses the live security suite with exact version pins. A superseded version can block rebuilding. Do not relax signature checks or substitute a later package without requalification.

```sh
docker build --no-cache -t verity-postgres:18.7-u6 infra/postgres
db=$(docker image inspect -f '{{.Id}}' verity-postgres:18.7-u6)
# Use a stopped, cleanly shut down synthetic console project created on the original image.
python3 verify/postgres_compat.py "$project" "$db"
python3 verify/recovery_drill.py "$(git rev-parse 59b7160)" verity-local:e876d26 10.96.105.0/24 "$db"
```

Use a free subnet and the recorded local app images. Record the new database ID even when package revisions agree. On Windows pass the ID to PowerShell 7 in $db and use fresh unused networks and ports on subsequent runs. Set JAVA_HOME to JDK 21 and put its bin directory on PATH.

```powershell
$db = (wsl -d FedoraLinux-42 -- docker image inspect -f '{{.Id}}' verity-postgres:18.7-u6).Trim()
$release = @{ReleaseRevision=(git rev-parse 59b7160); ReleaseImage='sha256:aa1f03584a872a19a84be9c40c8abc15c786a08810e0a2dec73180512f55fb17'; DatabaseImage=$db}
./scripts/verify-local.ps1 -NetworkSubnet 10.96.103.0/24 -DbPort 55603 -HttpPort 58405 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify -DatabaseImage $db
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.104.0/24 -HttpPort 58406
./scripts/verify-console.ps1 @release -NetworkSubnet 10.96.106.0/24 -HttpPort 58407 -OidcPort 58408 -PeerPort 58409 -Staging
```

The first comparison stopped on the original cluster because template0 had no recorded version. Only a disconnected template0 marked as a template with a null version is exempted. Both copies of the synthetic fixture showed en_US.utf8 and 2.41 recorded and actual, 83 collatable indexes and identical fingerprints for 44 public tables, including one release and one reversal approval. Each logical restore matched the corresponding physical copy. pg_amcheck checked both databases on both images. No collation refresh or index rebuild was performed. This bounded test materializes sorted rows per table. Never apply it to production data.

Keep the Compose digest 64c8b0d?9328 as the portable fallback until immutable distribution of the derivative and residual risk review. To revert an experiment stop its writers, use the original Compose configuration without DatabaseImage on a separate restored pre-change copy, compare acknowledged receipts, run invariants and verify a new synthetic posting before admitting work. Preserve the later WAL and reconcile intervening acknowledgments before any cutover. The drill exercised application rollback, not a live database downgrade.

### Monitoring image review

13 December 2026, linux/amd64. See [inventory, exact OSV responses and selected metrics](../evidence/2026-12-13-monitoring-images.json). Grafana 12.4.16 was below the 12.4.17 fixes for [organization invitations](https://grafana.com/security/security-advisories/cve-2026-88965/), [preinstalled plugin URLs](https://grafana.com/security/security-advisories/cve-2026-111006/) and [Jaeger](https://grafana.com/security/security-advisories/cve-2026-89048/). Signup is disabled and provisioning uses Prometheus. No vulnerable invocation was demonstrated. Compose now pins the upstream 12.4.17 Ubuntu digest. The first pull failed because the desktop credential helper was absent. A private empty Docker config allowed the anonymous digest pull.

An additional local derivative applies eleven pinned updates from the signed Noble security snapshot, restoring UID 472 after installation. It reduced 11 matching binary predicates to zero in the same 212 comparisons across 56 of 115 installed packages. Notices [9444](https://ubuntu.com/security/notices/USN-9444-1), [9627](https://ubuntu.com/security/notices/USN-9627-1), [9730](https://ubuntu.com/security/notices/USN-9730-1), [9755](https://ubuntu.com/security/notices/USN-9755-1). APT reported three other packages not upgraded. Exact comparisons use dpkg inside the identified image. This is partial OVAL triage. The stock Compose Grafana image still has the 11 matches. The separate OSV query for github.com/grafana/grafana returned 46 IDs requiring deduplication and version-range review. Go module matching may misclassify product tags.

Prometheus 3.16.0 reported Go 1.27.3, with seven OSV standard-library matches. The new 3.17.0 pin reports Go 1.27.4, removing [GO-2026-6859](https://pkg.go.dev/vuln/GO-2026-6859). Six matches remain. No runtime reachability conclusion. OSV returned no direct matches for the 0.316.0 and 0.317.0 module queries. Neither query covers all linked dependencies. No /etc/os-release in the prior Prometheus image. No complete BusyBox, plugin, frontend, tooling or Go dependency review. Do not expose these local services publicly.

Rebuild and check from Fedora WSL. Preserve feed hash and time because the live feed changes. Compare the stock image by replacing the first argument with its full sha256 ID.

```sh
docker build -t verity-grafana:12.4.17-noble infra/monitoring/grafana
curl --fail --max-filesize 16000000 https://security-metadata.canonical.com/oval/com.ubuntu.noble.usn.oval.xml.bz2 -o .local/noble.xml.bz2
python3 verify/ubuntu_notices.py "$(docker image inspect -f '{{.Id}}' verity-grafana:12.4.17-noble)" .local/noble.xml.bz2 --grafana
```

In PowerShell 7 after loading the pinned monitoring images and local derivatives, with fresh ports and subnet, repeat gate 110 using the full local IDs. Resolve rebuilt IDs separately.

```powershell
.local/v22-pwsh-native/pwsh.exe -NoProfile -File scripts/verify-observability.ps1 -NetworkSubnet 10.96.110.0/24 -ApiPort 58413 -GrafanaPort 53110 -ApplicationImage sha256:aa1f03584a872a19a84be9c40c8abc15c786a08810e0a2dec73180512f55fb17 -DatabaseImage sha256:f488c172a7182ea7b153e64463a1b86c556b56179d88a77d7b7fc9c14bc92a59 -GrafanaImage sha256:ba79aed8212af653590cc7dde1beece7cf475c4c1fc8051c0fffe772b7a8d0c5
```

Run promtool test rules alerts.test.yml from the mounted infra/monitoring directory with the pinned Prometheus image. A read-only filesystem alone failed to create test storage. A 64 MiB tmpfs on /tmp fixed the harness and both versions passed. Gate 107 reached eight clean financial checks then lost the services during Windows polling and exited 1. Simultaneous service exits before Compose cleanup were consistent with WSL lifetime loss. The harness now holds WSL open and includes probe status on timeout. Gates 108 (stock Grafana), 109 (patched Grafana) and 110 (patched Grafana with new Prometheus) exited zero. All used the patched PostgreSQL candidate. No incident delivery or availability guarantee.

## Version review for the local release

[Database register](../evidence/debian-advisory-disposition.json) records all 160 source/ID pairs from the original scan. Matched the installed source version against the [Debian security tracker](https://security-tracker.debian.org/tracker/) trixie and trixie-security entries. For 23 resolved CVEs the installed derivative revision exactly equalled the tracker fix. Four further IDs are Debian bulletins, checked separately against their fixed trixie-security rows. Counting them as four more affected CVEs would double count findings. Of 133 remaining source matches, 131 were open and two undetermined. None reported a trixie fixed version in this feed. This concerns the derivative. Default Compose still pins the older upstream database. Do not infer application exposure from the presence of a binary.

[Monitoring register](../evidence/monitoring-advisory-disposition.json) maps 46 Grafana-related OSV IDs to 41 CVEs. For 40 we found a published fix threshold or a version range excluding 12.4.17. Eight older advisory pages returned HTTP errors and some newer pages lacked parseable fixed versions. Cross-checks used the linked CNA and Go records. CVE-2024-10452 remains uncertain. The test uses a single organization without invitation workflows. Six Go standard-library matches remain open for Prometheus. The register records version triage only. More coverage is needed for unreachable versus loaded code, transitive Go modules, the identity provider and build tools. Consult the [vendor advisories](https://grafana.com/security/security-advisories/) again before distribution.

### Prometheus evidence at the service-pair checkpoint

Copy /bin/prometheus from the stopped fixture with `docker cp` after confirming the image digest in compose.observability.yml. Save each of the six linked Go records from [the evidence](../evidence/prometheus-go-names.json) under its GO identifier plus .json. Run `python -m verify.go_inventory .local/prometheus-317.elf .local .local/go-review.json` and compare the binary and advisory hashes. The initial parser assumed one standard-library record per advisory. The corrected comparison includes multiple records for the affected branch. The Go 1.27.4 binary contains names matching all six advisory lists. These matches do not establish reachability. The checker considers the standard library only. The fixed 1.27.5 branch still requires a compatible reviewed Prometheus image. The [Grafana invitation advisory](https://grafana.com/security/security-advisories/cve-2024-10452/) has no explicit upper version bound in the reviewed vendor summary. This fixture has no multi-organization invitation workload.

### Distribution and plugin inventory at d923f04

[Review output](../evidence/distribution-review.json) joins all 148 installed database-image binaries to their source versions. It compares 133 carried CVEs and 14 additional TEMP IDs against the [Debian tracker](https://security-tracker.debian.org/tracker/). Each row identifies the exact release assessment, linked executables and the source-package usage context. The tracker gives no Trixie fixed threshold for the 145 open records. Two remain undetermined. Nineteen pending point updates warrant rechecking once published. No upper or lower affected bound was inferred from missing data. A further 32 source names had no tracker entry. Missing coverage and unavailable fixes are different outcomes.

The [PostgreSQL 18 table](https://www.postgresql.org/support/security/18/) provided 98 branch-specific fixes through 18.7. The server, client and JIT packages are at least those levels. The [19 table](https://www.postgresql.org/support/security/19/) had no branch rows in this snapshot. libpq5 is 19.0 and linked from four client tools. For the two common packages, Debian sid lists three historical fixed thresholds. PGDG packaging equivalence remains unverified. Version comparisons use numeric minor releases only for these fixed major branches. Do not compare Debian revisions as decimal numbers.

The read-only inspection of the pinned Grafana image found 68 built-in plugin manifests and no external plugin manifests in the checked paths. Presence does not imply enabled status. The original link probe selected Debian's psql wrapper. The verified run targets the actual PostgreSQL 18 executable directory.

In Fedora WSL, use `sh verify/service_inventory.sh > .local/qual-inventory.tsv` with the local immutable IDs in the service-pair evidence. Save the input URLs listed in the review as .local/qual-deb, .local/qual-18 and .local/qual-19. Run `python3 -m verify.distribution_review .local .local/review.json`. Compare input hashes before comparing outputs. The live feeds may change. Run `python -m unittest verify.test_distribution_review` for the frozen record. No package or application code changed.

### Toolchain and identity review

The [Keycloak inventory](../evidence/identity-libraries.json) covers 479 regular JARs. Of these, 398 had one Maven metadata record, four had several, 77 had none and 214 carried a recognized embedded license or notice filename. Docker could not archive the stopped fixture with stale realm mount paths. The replacement method reads the same pinned image through an unstarted read-only container with no network or fixture mounts. It leaves the inspection container in place. The hashes bind JARs and recognized embedded notices. Redistribution still requires inspection of transitive and shaded notices.

The [toolchain report](../evidence/local-toolchain.json) checks both Maven 3.9.16 archive hashes against wrapper properties and 52 local Maven runtime JARs byte-for-byte against the ZIP. It records JDK, Edge, Node and Python executable hashes and Playwright entry and license hashes. Static Python imports were accounted for by the standard library and local modules. Dynamic imports, vendor OS packages, plugins and browser internals need separate coverage.

[Action files](../evidence/actions-inventory.json) include two pinned commits, MIT license hashes, runtime lock entries and downloaded entrypoint hashes. The setup-java release tag v6.3.0 points at the reviewed commit, although the package metadata still reads 6.0.0. A release tag is distinct from a bundled dependency version. No runner was dispatched.

The [599 OSV queries](../evidence/osv-component-review.json) found 21 advisory associations with [individual ranges and dispositions](../evidence/component-dispositions.json). Two broad OSV matches are outside the GitHub reviewed ranges for Keycloak 26.8.2. Four affect the bundled MariaDB JDBC driver version but the isolated start-dev fixture has no MariaDB datasource. Reassess any datasource change. Guava 33.6.0-jre matches the [vendor advisory](https://github.com/google/guava/security/advisories/GHSA-xxph-c9ww-hj94) in both the identity and build environments. A regression initially caught a missing Maven origin in the dispositions. Keep this risk open until compatible distribution replacements are tested. Fourteen associations are Action lockfile findings only. No claim of reachable code or complete security coverage follows.

Reproduce from the root with the pinned tools installed. In Fedora WSL supply the actual stopped staging project from the local console run to `python3 -m verify.identity_inventory verity-console-50a478c68f-idp-1 .local/identity.json`. On Windows run `python -m verify.local_toolchain .local/tools.json`. The public metadata collectors are `python -m verify.action_inventory .local/actions.json`, `python -m verify.component_review .local/osv.json` and `python -m verify.component_dispositions`. Each subsequent stage uses the reviewed files in docs/evidence. Compare each output before promoting it. Preserve earlier evidence. A changed range or query count requires a new review.

### Maven build remediation

The 599-query register captures Maven 3.9.16. For [GHSA-xxph-c9ww-hj94](https://github.com/google/guava/security/advisories/GHSA-xxph-c9ww-hj94), Maven 3.10.3 replaces Guava 33.6.0-jre with 33.8.0-jre. Keycloak remains affected at version level. Both Maven archives matched SHA-512 from Apache downloads and Maven Central before pinning SHA-256. Download apache-maven-3.10.3-bin.{zip,tar.gz} from the wrapper URL directory as .local/maven-3.10.3.{zip,tar.gz}. Run `./mvnw.cmd -B clean package` with JDK 21 then `python -m verify.local_toolchain .local/build.json`. [51 runtime JARs](../evidence/maven-3.10.3-toolchain.json) matched extracted wrapper files. [46 coordinates](../evidence/maven-3.10.3-osv.json) returned no OSV matches. AOP Alliance, ASM, Guice classes, javax.inject and jspecify lacked embedded coordinates. Build plugins remain separate. The first PowerShell run stopped at Mockito stderr under Stop. Clean direct and wrapper builds then exited zero, eight tests each. All 79 nested libraries matched 5debe80 in the direct build.

### Monitoring advisory reconciliation

[Refresh](../evidence/monitoring-refresh.json) with `python -m verify.monitoring_refresh .local/monitoring.json`. For CVE-2024-10452 the [vendor CNA](https://www.cve.org/CVERecord?id=CVE-2024-10452) explicitly defaults to unaffected outside 10.4.0. [Reviewed GitHub range](https://github.com/advisories/GHSA-66c4-2g2v-54qw) ends at 10.4.0. Both exclude 12.4.17 even though GO-2024-3240 has no upper bound. This supersedes the old invitation row only. The 68 built-in plugin manifests establish presence, not activation or independent plugin assurance.

The latest upstream Prometheus release returned by GitHub was the pinned v3.17.0. [Symbol evidence](../evidence/prometheus-go-names.json) and refreshed ranges leave six Go 1.27.4 matches open pending a supported build with the 1.27.5 fixes. GO-2026-6859 stays fixed. In [Compose](../../compose.observability.yml) Prometheus has no host port. The [scrape](../../infra/monitoring/prometheus.yml) uses one static HTTP target. These observations limit exposure only within that fixture.

| Go ID suffix | Scope and disposition |
|---|---|
| 7037 | HTTP media parsing. HTTP serving and scraping active. Affected parser use uncertain. |
| 7038 | JSON decode. API and integration paths require call-site review. |
| 7039 | Multipart retention. No multipart upload in configured scrape. Other handlers unverified. |
| 7049 | HTTPS proxy reuse. No HTTPS proxy on the configured static HTTP scrape. Verify effective proxy settings before deployment. |
| 7051 | IDNA CPU cost. Static ASCII scrape hostname. Caller-controlled host handling remains uncertain. |
| 7052 | Reverse proxy trailer handling. No forwarding rule in this fixture. Other linked proxy paths unverified. |

Recheck versions, call paths, plugin enablement and the monitoring smoke before promotion. Do not replace the Go toolchain inside a compiled release image.

### Pinned action bundle comparison

Run `python -m verify.action_bundle_review .local/actions.json`. [Artifact results](../evidence/action-bundle-review.json) use the SHA-256 values for the pinned workflow bundles and npm SHA-512 lock integrity for three packages. The comparison never runs downloaded code. It hashes four successive stripped, nonblank, non-comment-leading lines totaling at least 160 bytes and separately checks long text fragments. Published archives supplied license or notice hashes. See [inventory](../evidence/actions-inventory.json) for lock versions and identifiers.

Checkout shares 2,061 distinct blocks across 75 source paths and 64 text fragments with Undici 6.27.0. For its eleven matches this strengthens evidence of bundled code. Shared code may span multiple versions. Neither the exact effective version nor use of the affected functions follows from these fingerprints. Setup-java had zero matching blocks or text fragments with fast-xml-parser 5.12.0 and minimatch 10.2.6. Bundling and transformations can remove those signals. All three associated records remain unresolved. Keep all 14 under review for an authenticated supported action update and confirm the relevant code paths before hosted qualification.

### PGDG common package provenance

[Signed index evidence](../evidence/pgdg-review.json) supersedes the two common-package provenance gaps in distribution-review.json. Run `python -m verify.pgdg_review docs/evidence/pgdg-review.json C:/Git/usr/bin/gpgv.exe` with Git for Windows or substitute the full gpgv executable path and use a separate output file for a later snapshot. Uses the [PGDG key fingerprint](https://wiki.postgresql.org/wiki/Apt), a seven-day maximum index age for this review and SHA-256 chains through Packages and Sources. This utility installs nothing.

All six versions appeared in the signed trixie-pgdg main index. No newer revision appeared in the listed sets. The two common-package downloads matched the index. The verified 297.pgdg13+1 native archive describes a rebuild without source changes. Its changelog explicitly records CVE-2016-1255 at 178, CVE-2017-8806 at 188 and CVE-2019-3466 at 210 with a further extension at 226. Disposition for each is fixed according to that source history. The four server, client, JIT and libpq packages were compared by index metadata only. No installed-file attestation, regression analysis of the upstream fixes or universal absence of vulnerabilities follows.

### Debian exact source version cross-check

Run `python -m verify.debian_crosscheck .local/debian-crosscheck.json`. [Results](../evidence/debian-crosscheck.json) join the retained package TSV to Debian:13 package queries by source revision, avoiding binary rebuild suffixes. All 95 source versions were queried. The 133 exact source and CVE pairs matched the primary register. No additional results for the 32 previously absent sources. [OSV](https://ossf.github.io/osv-schema/) uses Debian tracker data. This is correlated coverage. Retain 14 temporary records separately and do not equate missing records with safety. PGDG is assessed separately.

### Follow-up on f429cd5

[Live package candidates](../evidence/f429cd5-debian-policy.json) reproduce with `sh verify/debian_candidates.sh` in Fedora. Trial 157 stopped at the first architecture-qualified name because APT reported the native name without its suffix. Trial 158 matched the complete 142 non-PGDG rows using Debian version comparisons and authenticated trixie, updates and security InRelease files. No newer package candidate appeared, including for the 19 next-point-update records. APT may select the installed copy when a package is unavailable. The 145 open and two undetermined tracker entries are unresolved. No unofficial distribution or major-version substitutions were made.

[Monitoring runs](../evidence/f429cd5-monitoring.json) correct an earlier inventory assumption. Image paths alone missed four signature-valid plugins installed in the background at startup. Trial 154 failed the plugin rule. The overlay disables [Grafana preinstallation](https://grafana.com/docs/grafana/latest/setup-grafana/configure-grafana/#preinstall_disabled), preinstall auto-updates and plugin update checks. Fresh trials 155 and 156 each listed 47 enabled core plugins, no non-core plugin, one provisioned Prometheus datasource and eight verified panels. Runtime API listings and on-disk paths have different scopes. Check existing installations separately, since the configuration does not remove previously downloaded files.

[Prometheus source comparison](../evidence/f429cd5-prometheus.json) uses [upstream revision 09044a3](https://github.com/prometheus/prometheus/tree/09044a3c117f4690a75518ae0ef591a9c7181939) reported by the inspected binary. Its query handler invokes FormValue (7037) and target relabel processing uses JSON decoding (7038). These are reachable API operations. Multipart-specific handling (7039) is not exercised by the fixture. The scraper calls Client.Do (7049 and 7051) for a fixed ASCII HTTP host with no HTTPS proxy configured. No ReverseProxy reference (7052) appeared in the three files inspected. Indirect and other handlers remain uncertain. Retain all six as affected version matches. [Latest upstream binary](https://prometheus.io/download/) checked during the run was 3.17.0 built with Go 1.27.4. No newer supported upstream release identified. Monitor for a build containing the listed Go fixes, verify its digest and repeat both monitoring profiles before adoption.

### Installed program and monitoring review at 23ba0d4

Run `python3 -m verify.database_programs` under Fedora WSL. The [immutable PostgreSQL image check](../evidence/database-programs.json) examined 9,613 paths including symlinks under /usr, /opt and /etc. The named programs slapd, sqlite3 CLI, systemd-oomd, systemd-homed, gpgtar and tpm2daemon were absent for the seven listed Debian IDs. This excludes those program entry points in this filesystem scope only. The linked SQLite library is present. Retain the source matches, library and indirect usage questions, nonstandard install paths and all other findings in the [per-source register](../evidence/distribution-review.json). Do not infer any additional patched version. No newer authenticated binary was identified in the recorded candidate comparison.

Run `python3 -m verify.grafana_manifests` against the two retained immutable images. [Manifest linkage](../evidence/89dbb39-manifests.json) reconciles 68 files to 53 IDs with the same mapping for both images. [Both live APIs](../evidence/89dbb39-monitoring.json) returned 47 enabled internal core IDs and no additional plugins. Entries dashboard, debug, grafana, live, logstable and mixed are present in files but absent in those API responses. Their availability through internal paths is undetermined. The test uses a single provisioned Prometheus source. Do not treat other built-ins as absent or all plugin paths as exercised. These inspections leave stopped disposable metadata containers and do not modify application databases.

### Keycloak 26.8.2 coordinate gaps

The [byte comparisons](../evidence/identity-coordinates.json) cover all 77 entries without embedded coordinates in the [identity inventory](../evidence/identity-libraries.json). Maven Central downloads were compared to installed SHA-256 values. Two initial 404s came from dotted artifact names. Parsing the full instrumentation prefix yielded 73 exact matches, 72 direct POM license declarations. Protobuf needs parent-license review. Quarkus runner and two generated archives remain unassigned. The H2 archive differs from Central 2.4.240 in its manifest and native-image reflection configuration. All 1,066 class files match. Central's separate OSV response contained no matches. Retain the archive mismatch and review provenance before distribution.

OSV returned one advisory among those 73 exact matches. [GHSA-ccrj-gw8r-854m](https://github.com/advisories/GHSA-ccrj-gw8r-854m) covers OpenTelemetry API 1.62.0 through the affected range ending at 1.66.0. Fixed at 1.67.0. CPU exhaustion during W3C trace-state parsing remains a version risk. scripts/verify-console.ps1 uses local Keycloak start-dev with no trace option. [Tracing defaults off](https://www.keycloak.org/server/all-config), which does not establish absence of all context extraction. Keep staging isolated. Verify a compatible vendor distribution with corrected dependencies and repeat two-instance testing before promotion. Do not transplant a single library into the augmented server or infer Guava remediation.

In Fedora WSL with the pinned image already installed, use a new ignored destination and Python 3.12 or newer. Only public coordinates go to Central and OSV.

```sh
docker run --pull=never --network none --read-only --cap-drop ALL --entrypoint /bin/cat quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43 /opt/keycloak/lib/lib/main/com.h2database.h2-2.4.240.jar > .local/recheck-h2.jar
python3 -m verify.identity_coordinates .local/recheck-identity.json .local/recheck-h2.jar
```

### Build plugin remediation at 1dc04c9

[Build comparison](../evidence/1dc04c9-build.json) covers 185 distinct successful Maven Central JAR downloads in the c9e123d image build. Maven debug class-realm records independently confirmed all five matches in build plugins. No application code accepts arbitrary build projects. These were affected dependencies on build paths, with no proof that the vulnerable methods ran.

| Plugin | Removed | Replacement | Advisory |
|---|---|---|---|
| compiler | Commons IO 2.11.0 | 2.16.1 | [XmlStreamReader](https://github.com/advisories/GHSA-78wr-2p64-hpwj) |
| compiler | Plexus Utils 4.0.2 | 4.0.3 | [Archive extraction](https://github.com/advisories/GHSA-6fmv-xxpf-w3cw) |
| resources | Plexus Utils 3.6.0 | 3.6.1 | Same archive advisory |
| Spring Boot | Plexus Utils 3.5.1 | 3.6.1 | Same archive advisory |
| Spring Boot | Commons Lang 3.16.0 | 3.18.0 | [Recursion](https://github.com/advisories/GHSA-j288-q9x7-2f5v) |

Overrides affect only Maven plugins. Confirmed patched classpaths and 181 successful download coordinates with zero OSV matches after rebuilding. New builds may return different results. Preserve license and notice files. The cache comparison uses matching paths, without claiming byte identity between host cache and remote builder. In a fresh build capture plain progress in an ignored log including revision and image lines. Run `python -m verify.build_downloads .local/build185.log .local/recheck-build.json` with corresponding Maven cache populated. A cached Docker layer without downloads is insufficient. This scope excludes unprinted downloads, the build OS and dependency behavior specific to hosted runners.
