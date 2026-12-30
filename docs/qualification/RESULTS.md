# Bounded qualification after the source prerelease

Review [the protocol](PROTOCOL.md), [40 dispositions](ledger.json) and [run manifest](manifest.json). The comparison starts at `332391d`. The application source tree, migrations, console, synthetic demo and PRD are unchanged. The runtime classpath changes through one JDBC patch. These observations do not qualify an image, a production deployment or an external pilot.

[Hosted run 52781690193](https://github.com/Sudharsan-M-16/VERITY/actions/runs/52781690193) tested `286b98e` on Ubuntu 24.04. It passed 12 Java unit, 76 PostgreSQL integration, 154 Python and 14 Node tests with no skips, failures or errors. The earlier 51 generated comparisons and the new 397 boundaries agreed. All five substitutions failed at the specified assertions. The manifest records each signature and the independently recomputed modified and restored source hashes. No surviving mutant or mismatched seed required a production change.

## Independent replay

Start with the [developer guide](../EXTERNAL-REPRODUCTION.md). Check out the code revision in the manifest and use the joined claim layout. The [verification workflow](../../.github/workflows/ci.yml) provides the exact database, build and comparison sequence. Select **Run workflow** on Verify VERITY with `review_faults=true` to include all five faults. No release workflow is involved.

- Run `python -B -m verify.lifecycle_grammar` to fingerprint the declared corpus. Seeds 730000–730127 form 64 pairs with overlapping tenant-local references. The generator varies stages, order, evidence, child types, cumulative caps, reversals and amounts including one paise, 2^53 + 1 and the signed maximum. It contains 128 ordered shapes but 126 distinct stage multisets.
- GrammarPostgresIT compares 1,663 deliveries at 397 boundaries. Expected HTTP outcomes are 1,525 accepted, 69 replays and 69 conflicts. Final states include 55 economic conflicts, 198 invalid lifecycle quarantines and 47 missing-capture waits. The eight SQL checks per pair allow only the reconstructed outstanding count. Compare exact money lines, facts, decisions, automatic ownership and cutoff snapshots. Manual approvals have separate controls. Both implementations can share an accounting error.
- On failure retain the entire `target/grammar-*/` directory before cleaning. With the same disposable environment run `sh mvnw -B -ntp -Dtest=EventCodecTest -Dit.test=GrammarPostgresIT -Dverity.seed=730000 verify` replacing the example seed. Both tenants replay. Run `python -B -m verify.compare_grammar PATH --seed 730000` on that pair's directory. A pair cannot pass the full-suite gate. Preserve the original witness when reducing to the first divergent stage.
- [Reviewer substitutions](../../verify/application_mutation.py) are AI-selected through the owner. The harness archives the clean revision, requires a passing named XML control and lifecycle comparison, applies one exact substitution and requires one specific assertion failure with zero errors and skips. It restores and hashes the source even when verification fails. Each selected test uses disposable PostgreSQL fixture data. Infrastructure failures cannot earn a detection.

## What the controls establish

| Fault | Regression condition |
| --- | --- |
| M1 | A new transport ID with a reassigned payout conflicts. Keep the original capture and journal. |
| M2 | Observe blocking using PostgreSQL sessions. Review first yields one approval. Receipt first makes the decision stale with no approval. |
| M3 | A refund cannot spend a different payment's capture. Expect invalid lifecycle and no new journal. |
| M4 | Reused references across tenants preserve independent partial refund and chargeback limits. |
| M5 | A future-effective capture stays outside the cutoff. Late backdating cannot change already observed history. Check adjustment and approval boundaries separately. |

WorkerSchedulePostgresIT runs 16 bounded schedules, accepting either lawful serial winner. PoisonedHeadPostgresIT injects SQLSTATE 23514 three times. Two accepted items remain ready with delayed age and no partial effects. Removing the injected condition restores progress and replay preserves identity. This checks the metric condition only. Operators must investigate the integrity cause, correct it under change control and verify drain and audit identities. Never discard the head item. The [six TLC protocols](../../verify/formal/README.md) and six negative controls check abstract transitions. They cannot model PostgreSQL scheduling or replace the observed lock tests.

## Pilot observations

The three one-minute calibrations each completed 300 events and reconciled on fresh data. Calibration 03 observed 4.99923 first offers/s, 4.99886 DONE/s and 0.136 s observed drain. Its read plans used `work_admission_depth`, `economic_facts_pkey` and `source_events_tenant_id_payment_ref_event_id_key`. These are small-fixture observations.

| Four-hour attempt | First-to-last offer (s) | Actual offers/s | Accepted / observed DONE | Stop |
| --- | ---: | ---: | ---: | --- |
| 01 | 154.81 | 4.99970 | 775 / 775 | Windows available memory 672 MiB |
| 02 | 1502.81 | 4.99997 | 7515 / 7515 | Windows available memory 434 MiB |
| 03 | 5219.21 | 4.99999 | 26097 / 26095 | Scheduling guard after system standby |

**No four-hour pass.** No sustained attempt has a completed drain and financial comparison. Windows power events 506 and 507 bracket the last interruption from 05:13:32 to 07:34:31 UTC on 19 December. Two final receipt outcomes are unknown. On resumption the Fedora WSL distribution was absent. The available Ubuntu installation lacked Compose and the pinned local image. No attempt was made to repurpose its running service. Reserve an awake host meeting the protocol and rerun the full window before drawing sustained reliability conclusions.

Attempt 03 recorded only HTTP 202 responses, no retries and 23,490 / 2,605 completions by tenant. First offer to observed completion p50/p95/p99 was 200/1607/2443 ms among confirmed items. These include polling. Across 174 samples the peak ready count was one, peak outstanding two and maximum sampled age 0.298 s. Database size grew from 10.4 to 221.4 MB. Peak API and worker RSS were 256 and 211 MiB. No sampled restarts, worker errors, deadlocks or quarantines. No load contrast was justified at this nonbinding rate. Keep the [earlier unequal-load findings](../v21/PERFORMANCE.md) separate.

## Packaging and suppliers

Two empty-output Windows builds of the same clean checkout with `mvnw.cmd -o -B -ntp package` and the same cached inputs matched byte for byte. All 386 entries use 1980-02-01 00:00 UTC. Identical hashes include ordering, manifest and embedded metadata. Existing wrapper settings suffice. The hosted run is a separate test environment without a cross-host hash claim.

The [pgJDBC security release](https://jdbc.postgresql.org/changelogs/2026-11-23-42.7.15-release/) justified overriding 42.7.14 despite an empty OSV lookup for both versions. Maven Central and [publisher](https://github.com/pgjdbc/pgjdbc/releases/tag/REL42.7.15) JARs matched. [Declaration delta](libraries-delta.json) maps all 79 nested libraries against the [existing inventory](../source-release/libraries.json). Six direct libraries are present alongside 72 transitive libraries and one Boot packaging tool. Five direct starters do not appear as nested files. Preserve all embedded terms, including the five driver texts. SPDX readings exclude additional shaded and file-level terms. Keep Jackson, Log4j, Tomcat schema and image review under the [distribution hold](../source-release/DISTRIBUTION.md). The historical 140 OS entries cannot describe a new image.

The 19 December coordinate screen retains all flagged rows in the manifest. A lockfile match does not demonstrate shipped action code. Two Keycloak component hits were excluded by version review. [OpenTelemetry 1.62.0](https://github.com/advisories/GHSA-ccrj-gw8r-854m) remains in the reviewed identity service. [SCRAM 3.2](https://github.com/advisories/GHSA-p9jg-fcr6-3mhf) remains shaded. Driver-side PLUS checking and absence of a strict-binding configuration here limit what can be inferred. Keep supplier review open. No intrusive assessment, new identity image or signing was performed.

## Review boundaries

The static demo passed file and subdirectory HTTP checks in Chromium 159, Firefox 153 and WebKit 26.5 with axe 4.11.4, 18 views per run. The public Chromium check compared four assets, three CSV downloads and empty origin and cookie state. Human accessibility and operator task success remain open. Use the [evaluation worksheet](../source-release/ASSESSMENT.md), [pilot protocol](../source-release/PILOT.md) and [residual register](../RESIDUAL-WORK.md).

**Conduct draft for owner review.** Critique evidence respectfully, welcome questions and give credit. No harassment, discrimination, threats, retaliation or disclosure of personal or financial data. Maintainers should review reports privately, step aside for conflicts and explain proportionate actions. Before adoption name a confidential contact and appeal reviewer. Use the security channel for vulnerabilities.

For publication, compare the reviewed head with the protected PR, require successful Verify VERITY and compare the resulting main tree with the approved tree. Rerun verification on main and retain both run links. Keep the existing tag and Pages unchanged. Before any later binary release, resolve supplier and license obligations, bind source, inputs, SBOM and output digests, use the organization's signing authority, verify trust and rejection, then rehearse that exact artifact under separate authorization.
