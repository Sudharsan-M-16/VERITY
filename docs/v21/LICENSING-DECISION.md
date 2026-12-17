# Owner licensing decision

No project license is selected or applied by this assignment. No public demo, release, redistribution of bundled images or new external service is authorized. The owner must confirm rights in original code and contributed material before choosing distribution terms.

| Candidate | What the owner should evaluate |
|---|---|
| [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) | Includes copyright and contributor patent grants with specified redistribution, attribution and change-notice conditions. Review sections 2–6, compatibility of bundled material and the intended contribution model. |
| [MIT](https://opensource.org/license/mit) | Allows use, modification and sale subject to retention of the copyright and permission notice. Assess whether the text matches the intended distribution and business model. |
| Retain the present licensing state pending a decision | Prepare technical artifacts privately while ownership, dependency obligations and the commercial model are reviewed. This creates no new grant of rights. |

The links identify the authoritative texts consulted for this package. These summaries do not replace the texts or establish that every artifact is compatible with either choice.

## Distribution inventory

The [V2.1 application inventory](d08752a-bom.json) binds 79 nested JARs and 140 OS packages to the [qualified artifact](qualification.json). None of its 219 component rows contains a licenses field. Use it as an identity list. The separate [Keycloak record](identity.json) binds its 26.8.3 publisher archive, third-party notice and 479 regular JARs. It records several license families and generated files. These are different distributions. The [earlier V2 inventory](../v2/f474653-bom.json) remains historical.

| Proposed distribution | Evidence needed before the owner authorizes it |
|---|---|
| Source checkout or demo-only ZIP | Confirm ownership and intended rights for source, data and assets. Review the four [demo file hashes](qualification.json) and [asset attribution](../product/REFERENCES.md). The portable archive contains no browser tools, service binaries, external fonts or service images. |
| Application binary or image | Match the JAR hashes to artifact metadata and license texts, collect required notices, check changes and source availability obligations for each included OS package. Separate build-only dependencies from shipped components. |
| Bundle including infrastructure | Review publisher terms and notices for the exact PostgreSQL, identity, monitoring and base images individually. Preserve corresponding source and modifications where required. Do not redistribute a collection of cached images based on a successful deployment. |

Before an owner decision, record the desired source and binary rights, patent expectations, notices, contributor terms, trademarks and commercial distribution model. Preserve third-party licenses and required notices independently of the project-level choice. Resolve missing metadata or incompatible obligations explicitly. Applying a root LICENSE or enabling public distribution requires the owner's explicit choice. Independent legal review may be needed for the intended business model.
