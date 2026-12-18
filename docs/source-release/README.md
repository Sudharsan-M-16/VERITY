# VERITY v2.1.1-rc.1

Source prerelease for synthetic INR evaluation. The release tag identifies this source package. Maven's internal version remains `0.1.0-SNAPSHOT`.

[Interactive demo](https://sudharsan-m-16.github.io/VERITY/) · [First reconciliation and evaluation form](../EXTERNAL-REPRODUCTION.md#start-here) · [Event examples](../../src/test/resources/settlement-lifecycle.json) · [OpenAPI](../../specs/openapi.json) · [Security](../../SECURITY.md)

## Changes since V2.1

[PR #7](https://github.com/Sudharsan-M-16/VERITY/pull/7) added managed new-tenant admission defaults, unbounded-queue warnings, bounded signed-client jitter and broader lifecycle, mutation and tenant-write checks. Review [the exact observations](../review-closure/RESULTS.md). Both the candidate and merged `304adad` passed 242 tests and 51 generated comparisons. The [manifest](../review-closure/evidence.json) separates those runs from earlier results. This release adds licensing, attribution and evaluator guidance, with only a notice comment in the Unix wrapper. Check the tag's own CI separately.

At `71c47dc`, the unchanged four demo resources extracted from `304adad` passed [file and loopback subdirectory checks](../EXTERNAL-REPRODUCTION.md#package-the-verified-demo) in Chromium 159 with axe 4.11. Each mode covered 18 views, six opening widths (320–1920 px), keyboard and focus, six CSV downloads and zero reported axe violations. Only those four resources were requested. This is automated evidence. Recheck with real users and assistive technology.

## Scope and limits

- [Apache-2.0](../../LICENSE) covers original material. Retain [NOTICE](../../NOTICE) and [separate terms](../v21/LICENSING-DECISION.md). The latest JAR is unsigned. No application binaries, container images or trust material are distributed. Old signed deployments cannot qualify the current build.
- The static demo replays fixed evidence. No uploads, provider integration, live funds or production approval. [Pilot worksheet](PILOT.md) is a proposal only.
- Raw deployments can remain unbounded. Honor explicit queue refusals and check receipt state on uncertain outcomes. Integrity failures can stop work. Tenant isolation relies on application checks and database constraints. The comparison model shares the accounting specification. [Historical throughput](../v21/PERFORMANCE.md) used unequal offer rates on one host.
- [Supplier and production holds](../RESIDUAL-WORK.md#v21-release-holds) remain. Report reproduction failures through [Contributing](../../CONTRIBUTING.md).

## Verify a download

Check SHA-256 against the release checksum file before extracting. On Windows use `Get-FileHash <archive> -Algorithm SHA256`, or run `sha256sum -c SHA256SUMS` beside both named archives. Checksums detect changes against that list. They do not authenticate a signer. For revision-aware checks clone the repository, detach at the tag and run `python -B scripts/check-portable.py`.
