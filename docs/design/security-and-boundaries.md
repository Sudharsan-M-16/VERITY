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

The local deployment binds the API and Grafana to loopback and keeps PostgreSQL on the Compose network. The runtime account has distinct migration credentials and table-specific grants. Sources cannot choose their tenant or their posting policy. Application role separation governs reviewer identity. PostgreSQL constrains distinct maker and reviewer names, proposal evidence, tenant and currency linkage, one write-off per payout, and balanced journal lines.

Receipt durability and immutable original journals protect against client replay, duplicate delivery, worker interruption and operator corrections. With a shortfall approval, review and posting are one transaction. The database owns the trigger and the runtime role lacks direct insertion permission on the adjustment origin. The adjustment fixture tests this privilege and forces an insert failure to prove rollback.

The trusted boundary includes application database credentials and database ownership. A runtime account with unrestricted access to the review API implementation can bypass the external identity boundary, so protect credentials and use separate deployments and explicit production identity management beyond this local demo. The synthetic app uses loopback Basic authentication. Credential rotation, service TLS, monitoring authorization, and backup recovery belong to a production deployment review.

Recommendation creation is tenant-scoped, idempotent, and append-only. Request size, evidence, candidate count and overlap lookup are bounded. A snapshot fingerprint detects late input and policy changes when the record is read. The recommendation table has no ownership or journal write path. Use the dedicated shortfall workflow for the supported accounting action.

### Enterprise candidate 0ac8f83

| Boundary | Local check | Residual risk |
|---|---|---|
| Analyst to checker | [Reversal gate](../evidence/2026-12-12-reversal.json) verifies maker denial, distinct approval, direct foreign lookup denial, replay and original journal linkage | Reviewers must compare the supplied ID and original journal. No dedicated reversal inbox. |
| Browser to API | Five origin denials in Basic fixture and [OIDC CSRF, PKCE, MFA and logout](../evidence/2026-12-12-rc.json) | Fixture CA, identity provider and tenants. Production PKI and broad rate limits unqualified. |
| Runtime to host | Both API instances, migrator and worker ran as 10001 with read-only root, all capabilities dropped, no privilege escalation and restricted temporary mount | Single Docker host and shared operator authority. No host isolation certification. |
| Source to artifact | [Inventory](../evidence/2026-12-12-rc-bom.json), repeated extraction, ephemeral signature and two rejection cases | No enrolled signer or independent build. trivy, grype, syft and gitleaks unavailable on checked Windows and Fedora paths. No current advisory coverage inferred. |

Run `python verify/release_tree.py 0ac8f83` from the evidence checkout. 398 tree entries, zero matches for five narrow token/key patterns and the path, size and object rules. The offline check only reports tree position and category. Resolve positions locally with one-based git ls-tree -rzl ordering. The disposable regression initially omitted git init and failed before scanning. After initialization it accepted a clean tree and detected all seven seeded findings without printing the synthetic token. The check excludes history, untracked files, compressed contents and arbitrary credentials. A clean result cannot establish absence of secrets.
