# VERITY v2.1.1-rc.1

[Source prerelease](https://github.com/Sudharsan-M-16/VERITY/releases/tag/v2.1.1-rc.1) · [Interactive walkthrough](https://sudharsan-m-16.github.io/VERITY/) · [Developer guide](../EXTERNAL-REPRODUCTION.md#start-here) · [Independent assessment](ASSESSMENT.md) · [Security](../../SECURITY.md)

The tag identifies commit [`553e131`](https://github.com/Sudharsan-M-16/VERITY/commit/553e131576f69163a460b78e69be114570bd5822). Maven's internal version remains `0.1.0-SNAPSHOT`. The release contains source and a standalone synthetic INR walkthrough. No application binary, service image, signing key or production authorization is included.

## Changes since V2.1

[PR #7](https://github.com/Sudharsan-M-16/VERITY/pull/7) added managed admission defaults for new tenants, warnings for unbounded queues, bounded signed-client retries with jitter and broader lifecycle, mutation and cross-tenant checks. The [observations](../review-closure/RESULTS.md) and [manifest](../review-closure/evidence.json) preserve the local and hosted revisions.

[PR #8](https://github.com/Sudharsan-M-16/VERITY/pull/8) added the owner-approved [Apache-2.0 license](../../LICENSE), [notices](../../NOTICE), evaluation and packaging instructions, and a change notice in the Unix wrapper. No financial behavior changed.

## Verify a download

Download [SHA256SUMS](https://github.com/Sudharsan-M-16/VERITY/releases/download/v2.1.1-rc.1/SHA256SUMS) and the two named archives into one directory. Compare before extracting. Run `sha256sum -c SHA256SUMS` or use `Get-FileHash -Algorithm SHA256` with each archive path in PowerShell.

| Uploaded archive | SHA-256 |
| --- | --- |
| [VERITY-2.1.1-rc.1-demo.zip](https://github.com/Sudharsan-M-16/VERITY/releases/download/v2.1.1-rc.1/VERITY-2.1.1-rc.1-demo.zip) | `6d352d7d3b2efa51e400784b02b3a1c2049fe486603ecc784d5df544959e72c7` |
| [VERITY-2.1.1-rc.1-source.zip](https://github.com/Sudharsan-M-16/VERITY/releases/download/v2.1.1-rc.1/VERITY-2.1.1-rc.1-source.zip) | `9db36c2b31d86da22c30ed3b936748ebb96dd69d0c147a7eaeff5b7a369c006f` |

The checksums cover these uploads only. GitHub's automatically generated source archives differ. Matching a checksum does not authenticate a signer. Use a clone for [revision-aware checks](../EXTERNAL-REPRODUCTION.md#portable-verification).

## What passed

| Candidate and merge | GitHub verification jobs |
| --- | --- |
| Review closure · PR #7 | [`1d760e8`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922/job/154941831735) → [`304adad`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661/job/154944066083) |
| Source prerelease · PR #8 | [`810880f`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50242594602/job/154958497802) → [`553e131`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50243310253/job/154960839891) |

Within each row the candidate and merge have identical Git trees. Each job passed 12 Java unit, 68 PostgreSQL integration, 148 Python and 14 Node tests with zero skips. All 51 generated financial comparisons and corresponding cutoff reports agreed. The Python model and Java implementation share accounting assumptions.

### Application reproduction

The [smoke test](../EXTERNAL-REPRODUCTION.md#application-smoke-test) ran from two clean Windows checkouts of `553e131` with JDK 21 and Fedora WSL. The original used a populated cache and the locally qualified PostgreSQL 18.7 image. The follow-up used empty Maven wrapper and dependency caches and the existing PostgreSQL image pinned in `compose.yml`. Both built the same unsigned JAR. The second run used the public image reference without pulling a new image.

| Observation on the second run | Value |
| --- | --- |
| JAR SHA-256 | `7daa0fdcc5d201b965e33e3fc2cde5e0cd6006793935e35fe07965922831747a` |
| Restart exercise | Five receipts, three journals, ₹980 in bank cash and ₹20 in fees. Receipt IDs and results matched after restart. |
| Seed 81 workload | 73 events, 20 payment projections, 49 journals, four payouts and eight SQL checks with zero violations |
| Canonical financial result SHA-256 | `869f998c3c2565c130662cf6cda125dc89881759bf1d7205a4f5865a70e17108` |

A further empty-cache build using the guide’s project-local Maven repository produced the same JAR and library inventory. Its database preflight stopped for low host memory, so it contributes build evidence only. Packaging skipped Maven tests. Both disposable databases were stopped. A separate Ubuntu 24.04 WSL clone reproduced the portable checks and historical financial example.

## Browser checks

At `71c47dc`, Chromium 159 with axe 4.11 checked the four unchanged demo files from `304adad` in file and loopback modes. The [publication record](CHECKPOINT.md) identifies the served files. The following additional checks use [the later test harness](../../verify/review-demo.cjs) from `37a5e3f` with the same demo bytes. Run them from that commit or a newer checkout. They are separate from hosted CI.

Make `playwright-core` and `axe-core` resolvable by Node with the matching Playwright browsers available. Run `node verify/review-demo.cjs --file` and `node verify/review-demo.cjs --http`. To test an extracted copy append the directory containing just the four demo files. The script compares the bytes to Git and confines its temporary server to loopback. Set `VERITY_DEMO_BROWSER` in the environment to select another engine.

| Windows 11, Node 24, axe-core 4.11 | Playwright Core | Observations per mode |
| --- | --- | --- |
| `chromium` 159 (default) | 1.65.2 | 14 captures. File mode used offline emulation. |
| `firefox` 153 | 1.62.0 | 14 captures. File requests were absent from browser events, so the offline check inspected loaded document resources. |
| `webkit` 26.5 | 1.62.0 | Routing blocked network access for file mode. Keyboard activation tested focus return. Screenshot injection conflicted with the style policy, so no captures were taken. |

All six runs covered 18 views each, opening widths of 320–1920 px and six CSV downloads per run. Navigation, filters, evidence history, keyboard focus and exported amounts passed. Axe reported zero violations for the selected rules. Automated engines do not establish support for every device or human accessibility.

## Limits

Raw deployments can remain unbounded. Honor explicit queue refusals and check receipt state after uncertain outcomes. Integrity errors can halt the worker. [Prior throughput experiments](../v21/PERFORMANCE.md) used unequal offered rates on one host. Tenant isolation depends on application checks and database constraints.

The latest JAR is unsigned. Older signed deployments apply only to their own images. [Third-party review](DISTRIBUTION.md) and [supplier and production gates](../RESIDUAL-WORK.md#v21-release-holds) remain open. The [pilot worksheet](PILOT.md) is a proposal. No live funds, provider integration or commercial validation are claimed.
