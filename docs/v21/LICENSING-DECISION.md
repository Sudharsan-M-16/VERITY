# Owner licensing decision

At the V2.1 handoff no project license was selected or applied by this assignment. The following options and distribution requirements record that earlier decision point. The [subsequent decision](#source-decision-after-pr-7) records owner confirmation.

| Candidate | What the owner should evaluate |
|---|---|
| [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) | Includes copyright and contributor patent grants with specified redistribution, attribution and change-notice conditions. Review sections 2–6, compatibility of bundled material and the intended contribution model. |
| [MIT](https://opensource.org/license/mit) | Allows use, modification and sale subject to retention of the copyright and permission notice. Assess whether the text matches the intended distribution and business model. |
| [AGPL-3.0](https://www.gnu.org/licenses/agpl-3.0.en.html) | Permits commercial use. Section 13 requires a modified interactive network program to offer remote users its corresponding source. Stronger reciprocity complicates closed hosted modifications and later dual licensing without sufficient contributor rights. |
| Retain the present licensing state pending a decision | Prepare technical artifacts privately while ownership, dependency obligations and the commercial model are reviewed. This creates no new grant of rights. |

The links identify the authoritative texts consulted for this package. These summaries do not replace the texts or establish that every artifact is compatible with either choice.

## Distribution inventory

The [V2.1 application inventory](d08752a-bom.json) binds 79 nested JARs and 140 OS packages to the [qualified artifact](qualification.json). None of its 219 component rows contains a licenses field. Use it as an identity list. The separate [Keycloak record](identity.json) binds its 26.8.3 publisher archive, third-party notice and 479 regular JARs. It records several license families and generated files. These are different distributions. The [earlier V2 inventory](../v2/f474653-bom.json) remains historical.

| Proposed distribution | Evidence needed before the owner authorizes it |
|---|---|
| Source checkout or demo-only ZIP | Confirm ownership and intended rights for source, data and assets. Review the four [demo file hashes](qualification.json) and [asset attribution](../product/REFERENCES.md). The portable archive contains no browser tools, service binaries, external fonts or service images. |
| Application binary or image | Match the JAR hashes to artifact metadata and license texts, collect required notices, check changes and source availability obligations for each included OS package. Separate build-only dependencies from shipped components. |
| Bundle including infrastructure | Review publisher terms and notices for the exact PostgreSQL, identity, monitoring and base images individually. Preserve corresponding source and modifications where required. Do not redistribute a collection of cached images based on a successful deployment. |

## Source decision after PR #7

The owner confirmed rights over original code, documentation including the PRD, synthetic fixtures and media, including contributor and institutional considerations. Git history through `304adad` lists Codex (234 commits), Sudharsan-M-16 (43) and Srisudharsan Mukundan (12). Commit labels alone cannot establish ownership. The owner approved [Apache-2.0](../../LICENSE) for original material, a source prerelease and the synthetic static walkthrough. This choice accommodates commercial integrations and support, includes an express contributor patent grant absent from MIT, and avoids AGPL network reciprocity. It grants no general trademark permission. Follow sections 3–6 for patent termination, license and attribution retention, marking modifications, applicable [NOTICE](../../NOTICE) content and intentional contributions.

- The [3.3.4 wrapper scripts](https://repo.maven.apache.org/maven2/org/apache/maven/wrapper/maven-wrapper-distribution/3.3.4/) retain Apache headers and the [upstream notice](https://github.com/apache/maven-wrapper/blob/maven-wrapper-3.3.4/NOTICE). Windows matched after line-ending normalization. Unix adds the separate tarball checksum check and carries a change notice.
- Keep the [font copyright and OFL](../../src/main/resources/static/console/Inter-OFL.txt) with Inter. The sole WOFF2 matches the [asset record](../product/REFERENCES.md). Follow [OFL conditions](https://openfontlicense.org/open-font-license-official-text/) including restrictions on standalone font sales and reserved names for derivatives. The 59 PNGs and walkthrough WebM at the release tag are project illustrations. The [later README capture](../source-release/CHECKPOINT.md#published-state) shows the same synthetic demo. The four demo files embed no font, tool or service.
- [Library declarations](../source-release/libraries.json) are a separate review of the unsigned clean regression JAR at `eabc5ef`. All 79 nested hashes match the V2.1 inventory. Reproduce with `python -B verify/jar_licenses.py --bom docs/v21/d08752a-bom.json --application target/verity-0.1.0-SNAPSHOT.jar --output review.json` and a populated Maven cache. The report's revision identifies the input BOM. Of 79 declarations, 78 came from local POM chains and one from a JAR notice. 59 libraries contained recognized embedded files. Check the actual texts, shaded code, Logback EPL/LGPL, Jakarta EPL/GPL exception and HdrHistogram CC0/BSD alternatives before selecting applicable terms. Retain MIT/BSD notices and disclaimers and meet corresponding-source obligations where applicable.
- No dependency distribution is authorized by this inventory. Release reviewer must resolve all package licenses, source offers, third-party notices and supplier holds against each exact artifact, including OS packages and independent service images. No cached tools or browser dependencies ship. See the [prerelease JAR and source archive review](../source-release/DISTRIBUTION.md) and [production gates](../RESIDUAL-WORK.md#v21-release-holds).
