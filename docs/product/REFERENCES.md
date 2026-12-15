# Local browser tooling and references

From Fedora in the worktree use Node 22, installed sandboxed Chromium and the site owner account for the synthetic qualification site. The development-only dependency lock contains Playwright Core 1.65.2 (Apache-2.0), axe-core 4.11.0 (MPL-2.0) and Lighthouse 13.8.0 (Apache-2.0). Never bundle these tools in the application. The driver creates a private browser home, imports only the site's public CA with NSS and uses real sign-in. Use system certutil or point CERTUTIL at a verified, compatible binary. On Fedora 42 the [supplier RPM](https://archives.fedoraproject.org/pub/archive/fedora/linux/updates/42/Everything/x86_64/Packages/n/nss-tools-3.123.1-1.fc42.x86_64.rpm) (MPL-2.0) verified with rpmkeys, SHA-256 `4d6bd848efcc716bb869189e8517e31b1979800cb00806fd7188a11bf1ae72b7`.

```bash
npm ci --prefix verify/product --ignore-scripts --no-audit --no-fund
# Before-capture only, on a separate site running the original application
node verify/product/baseline.cjs verity-maple .local/product/baseline
```

The local run used the same pinned packages under .local/product/tools, NODE_PATH pointing at its node_modules folder and CERTUTIL at its usr/bin/certutil. No certificate warning was ignored. See [Chromium NSS guidance](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/cert_management.md).

## Runtime assets

The only new runtime asset from a third party is Inter variable v4.1, downloaded from the [official release](https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip). Archive SHA-256 `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e`. The unmodified WOFF2 SHA-256 is `693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3`. Inter uses the [SIL Open Font License 1.1](../../src/main/resources/static/console/Inter-OFL.txt). Symbols, mark and illustrations use original SVG geometry. The application does not load the reference sites, test packages or any third-party origin for rendering.

## Source and licensing checks

[Reference status](evidence/references.json) lists the 49 original design and tooling checks. 48 reached HTTP 200 during the direct check. The ISO landing page returned 403 to that client. The [official SIX maintenance agency](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html) and [List One](https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml) returned 200. The INR entry for India gives numeric code 356 and two minor digits. The application enforces its own INR-only contract. The checked resources redirected Carbon to [www](https://www.carbondesignsystem.com/), Polaris to [Shopify developer guidance](https://shopify.dev/docs/api/polaris) and ASVS to [OWASP's current site](https://asvs.owasp.org/).

Use the [WCAG 2.2 specification](https://www.w3.org/TR/WCAG22/) and [APG](https://www.w3.org/WAI/ARIA/apg/) for interaction review. [Web Vitals](https://web.dev/articles/vitals) defines field metrics. The [local performance observations](performance.md) use a narrower method. The three supplied references informed task grouping and data density only. No third-party visual asset, logo, financial data or hosted resource was copied into the runtime.

[Application manifest](evidence/a963029-assets.json) identifies all ten static assets, distribution notice, 75 resolved verification-only package manifests with license declarations, and the lock checksum. [Inventory](evidence/a963029-bom.json) retains 219 runtime entries and 79 exact nested library hashes. The font is separate from those 219. For development tools preserve notices with any redistributed tool archive. No development module, browser, FFmpeg executable or NSS binary ships inside the console.

## Supplier review for the commercial product

Compare [the dated supplier record](evidence/a963029-suppliers.json) with [the authenticated database comparison](evidence/a963029-database.json). Inputs were fetched under `41e4983871a6cfac7c56b6a9b1fcf5adae2a2935`. The fail-closed feed check initially exited 1 on a new Kerberos ID. At `7d32d9dfae7d472e10393aa095c2019aeed5d068` reviewed source pairs were added. All three checker tests passed including wrong-source, disappeared-record and fix-threshold rejection. The refreshed Python suite passed 117 tests. Original data and prior limits remain available.

| Scope | Result against unchanged deployment pins | What still holds release |
|---|---|---|
| Debian and PGDG | [Debian tracker](https://security-tracker.debian.org/tracker/) and signed trixie indexes. 142 Debian package comparisons, zero newer. [PGDG index](https://apt.postgresql.org/pub/repos/apt/dists/trixie-pgdg/InRelease) signature, contents and six package rows checked. The [upstream series](https://www.postgresql.org/support/versioning/) lists server 18.7. libpq is from branch 19, with no fix threshold established by this comparison. | 159 open and 2 undetermined source records, 32 sources absent from the tracker. APT may fall back to an installed version. Only a supported signed candidate followed by migration, collation, finance and recovery gates can replace these pins. |
| Changes to Debian records | 150 earlier records unchanged. Seven new krb5 records at 1.21.3-5+deb13u2 and four Perl records at 5.40.1-6+deb13u1. The [krb5 release announcement](https://seclists.org/oss-sec/2026/q4/1159) and [File::Path announcement](https://www.openwall.com/lists/oss-security/2026/12/14/19) identify corrected upstream versions 1.22.4 and 2.21 respectively. Per-ID ranges, file hashes and distribution status are retained above. | Both File::Path copies identify as 2.18. Library presence and use by local maintenance scripts are separate questions. The Kerberos libraries are present. The two server paths checked were absent and JDBC uses password login. Neither observation establishes safety. Preserve controlled input paths and local isolation. Do not mix distributions. |
| Monitoring | [Prometheus releases](https://prometheus.io/download/) 3.17.0 and LTS 3.13.7 linux-amd64 hashes equal those in the [six-record comparison](../evidence/fa79a57-monitoring-review.json). The active binary reports Go 1.27.4 and x/net 0.63.0. Retain prior scoped Grafana package and plugin findings. | Corrected branch thresholds include Go 1.27.5 and, for two records, x/net 0.64.0. The observed LTS excludes only one record. Require a verified publisher build and rerun monitoring. Keep the private network and disabled downloads. |
| Identity | [Keycloak downloads](https://www.keycloak.org/downloads) and the release API matched the pinned 26.8.2 release. [Vendor comparison](../evidence/fa79a57-identity-review.json) records OpenTelemetry API 1.62.0 and Guava 33.6.0-jre in affected ranges. Both persistent and disposable fixtures use this supplier image with different runtime modes. | Require a compatible vendor image, recheck its actual libraries and repeat sign-in, migration and rollback. Tracing defaults and a synthetic realm do not settle reachability. A hand-replaced JAR cannot qualify this vendor image. |
| Automation | Release tag SHAs for [checkout](https://github.com/actions/checkout/releases/tag/v7.0.1) and [setup-java](https://github.com/actions/setup-java/releases/tag/v6.3.0) still equal the workflow pins. [Attribution](../evidence/action-bundle-review.json) is preserved. | Eleven Undici overlaps and three uncorroborated setup-java lock records remain unresolved. Require refreshed distribution evidence and approved hosted execution. No hosted run was dispatched. |

For the database repeat in Fedora from the full tree. Use a fresh private output directory. Capture both streams. A changed row or package requires review. Never edit an existing evidence file to make the check pass.

```bash
run=$(mktemp -d)
sh verify/debian_candidates.sh > "$run/apt.tsv" 2> "$run/apt.log" &&
python3 -B -m verify.database_review "$run/apt.tsv" "$run/apt.log" > "$run/comparison.json"
```

## Documentation destinations

[Link observations](evidence/links.json) cover 80 distinct HTTP destinations at the reviewer handoff in tracked Markdown. Twelve had successful earlier requests, including resolved redirects, and 68 additional URLs returned HTTP 200. These are availability observations. They cannot establish the accuracy of a remote statement or whether a reviewer has permission to see a referenced run. The separate ISO landing page result above remains 403. Two additional [published workflow links](evidence/published.json) returned 200 in the read-only release audit. No application code loads these resources.
