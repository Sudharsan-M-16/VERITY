# Enterprise allocation qualification

Console source 018b591, workload source 3d58718. The [allocation extension](RELEASE-GATES.md#allocation-browser-verification) supersedes the previous UI gap below. [Paced admission and recovery](RESEARCH.md#paced-tenant-trials) cover finite bursts. The previous inventory remains specific to 0ac8f83. Hosted Enterprise verification and independent review remain open.

### Local qualification of 02475ae64975fa99773b3c68d4dcae6e0efa3501

[Gate extracts](evidence/2026-12-12-allocation-rc.json) and [image inventory](evidence/2026-12-12-allocation-bom.json). Follow the commands below with the following substitutions. Run each gate separately.

| Gate | Arguments changed from the December 12 recipe | Result |
|---|---|---|
| Edge and PostgreSQL | 10.96.68.0/24, HTTP 58370 | Allocation, release, shortfall correction and eight zero SQL counts on the same application source before commit |
| Packaged Java | 10.96.75.0/24, database 55575, HTTP 58375 | 6 unit and 43 integration tests, zero failures, errors or skips. Restart, 503 and 20-payment verification passed. Eight SQL counts zero. |
| Two-instance identity | 10.96.76.0/24, HTTP 58376, OIDC 58377, peer 58378 | Hardened runtime, MFA, CSRF, tenant denial, shared session, logout and rewrap. 16 SQL counts zero. |
| Python and models | Same commands | 32 Python tests passed with no skips. Six models passed and six expected faults detected. |
| Local build, release policy, provenance and tree scan | Replace 0ac8f83 with 02475ae | 219 inventoried components, 79 nested jars, eight offline workflow cases. 408 tree entries, zero narrow scan findings. |

The combined Windows command returned exit 1 despite the final inventory PASS output. Its redirected stream contained WSL duplicate configuration warnings and expected negative signature messages. The wrapper exit cause was not isolated. Repeated policy and provenance separately using the existing image with an explicit native exit check, which returned 0. Both inventories were byte-identical. The local fixture signer is ephemeral. The BOM is neither a vulnerability scan nor a protected release attestation. No hosted Enterprise run.

# Enterprise local candidate · 2026-12-12

Application source `0ac8f83bcad33696c72f3026d118906ef7be1c21` on codex/verity-core. [Filtered gate output](evidence/2026-12-12-rc.json) and [CycloneDX inventory](evidence/2026-12-12-rc-bom.json). Release qualification remains open. No Enterprise hosted run, production deployment or independent approval. The archive digest identifies build inputs. Byte-identical independent rebuilds have not been demonstrated.

From the repository root in PowerShell 7 with the existing local toolchain and cached images, confirm the listed loopback ports and Docker subnets are free. Use new disposable ranges if replaying. Run serially.

```powershell
$env:JAVA_HOME=(Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
./scripts/verify-console.ps1 -NetworkSubnet 10.96.65.0/24 -HttpPort 58365
$env:JAVA_TOOL_OPTIONS='-Xmx384m -XX:ActiveProcessorCount=2'
./scripts/verify-local.ps1 -NetworkSubnet 10.96.66.0/24 -DbPort 55566 -HttpPort 58366 -Durability -SmokePayments 20 -SmokeSeed 81 -DatabaseVerify
Remove-Item Env:JAVA_TOOL_OPTIONS
wsl -d FedoraLinux-42 -- bash -lc "set -e; python3 verify/check_release_policy.py; sh scripts/build-local-release.sh 0ac8f83; sh scripts/check-local-provenance.sh 0ac8f83"
./scripts/verify-console.ps1 -NetworkSubnet 10.96.67.0/24 -HttpPort 58367 -OidcPort 58368 -PeerPort 58369 -Staging
./scripts/check-models.ps1
python -m unittest discover -s verify -p 'test_*.py'
python verify/release_tree.py 0ac8f83
```

Use a disposable shell for the temporary Java settings. The final two commands use the verification tooling in the follow-up evidence commit. The [Edge reversal test](RELEASE-GATES.md#shortfall-reversal-browser-gate) ran before committing the same console files. The Java and identity gates exercised the source checkout. The inventory and ephemeral signature refer to the separately built local image. They do not prove protected deployment of that image.

- 6 unit and 43 PostgreSQL tests passed with zero failures, errors or skips. The packaged interruption returned 503 during outage and recovered the accepted run. Independent smoke verified 73 events, 20 payments, four payouts, 49 journals and eight zero SQL counts.
- Staged identity passed HTTPS, MFA, PKCE, shared sessions, revocation, logout and two key rewraps. All 16 SQL results zero. The shortfall UI was tested separately under local role credentials.
- 30 Python tests passed including one added scanner test. Six bounded models passed and six designated mutations failed as expected. Eight local workflow fixtures passed. BOM extraction was repeatable on the same image. Fixture signature accepted, stranger and altered inventory rejected.
- [Capacity](RESEARCH.md) refers to 1d6311b and [counterbalanced trials](RESEARCH.md#reverse-order-and-spill-diagnosis) to 4958a36 and 4903fae. No new Java financial code, schema or live non-INR behavior. The million-payment experiment remains deferred.

Open work includes recommendation and allocation-release UI, sustained overload and fairness, independent accessibility and security review, trusted artifact signing, protected deployment and off-host restore. See [external procedures](EXTERNAL-REPRODUCTION.md) and the [quality scorecard](QUALITY-SCORECARD.md).

# VERITY OMEGA local release candidate

Public release `370e1a0a75ef8ecb91fa8e9e53319c2d1acf2c9a` contains the verified candidate and documentation updates. Historical hosted verification passed on the later OMEGA revision 3d6fe5f. [Publication audit](STATUS.md#omega-publication-audit--2026-12-08)

| Scope | Tested revision | Local result | Evidence and remaining limits |
| --- | --- | --- | --- |
| Original financial core, V14 scoped execution and V15 governance | Java application ancestry `a15250b` | 6 Java unit and 43 PostgreSQL integration tests passed on the December 8 rerun. | [Traceability](REQUIREMENTS-MATRIX.md) · [Financial fixtures and exact commands](STATUS.md). Compensating reversal applies to the established shortfall policy. |
| V16 source authentication | `a15250b` | Scoped HMAC, nonce replay, rotation and revocation verified in PostgreSQL. | [Security boundaries](design/security-and-boundaries.md) · [Signing ADR](adr/0013-signed-ingestion.md). Supported signed contract covers single-event INR intake. General FX is deferred. |
| V17 full financial verification | `346ead5`, `ed81453`, `23766e0` | The application passed 100k. The updated disk-backed path passed 10k and a balanced two-tenant 1k. All eight SQL checks were zero. Python 16/16. | [Scale](evidence/2026-12-08-v17-100k.md) · [Collector and resource preflight](evidence/2026-12-08-bounded-collection.md). 1M deferred. |
| V18 deployment and restoration | `ec396b7` | Independent database cluster restored 27 table digests, eight SQL checks, restricted runtime authorization and a historical receipt through a running API. Patched monitoring smoke passed. | [Recovery](evidence/2026-12-08-off-cluster-restore.md) · [Operations](OPERATIONS-RUNBOOK.md) · [Advisory review](evidence/2026-12-08-container-advisories.md). Full OS package correlation and off-host recovery are pending. |
| V19 documentation and independent reproduction | This manifest and its links | Traceability and scorecard updated for locally exercised capabilities. | [System architecture](architecture/system-overview.md) · [Correctness and performance research](RESEARCH.md) · [Reproduction](EXTERNAL-REPRODUCTION.md) · [Demo](DEMO.md) · [Interview guide](../learning/VERITY-INTERVIEW-GUIDE.md) · [Portfolio claims](CLAIMS.md). External review, owner exercises, and hosted verification of the current candidate remain pending. |

The verified release candidate is `5d0088a86f076b77992667782a0167a3e44c853c`. The original product specification SHA-256 is `b3519cc7bb9bb69eb42dbfe6a3ce625cabe6865eea39ec69e177c73038e94378`. Local verification uses synthetic fixtures, loopback ports and disposable Compose projects. The maintenance phase focuses on independent reproduction and owner-led technical mastery. The optional million-payment run and broker integration remain deferred.
