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
