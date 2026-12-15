# Run the Enterprise console locally

For the persistent commercial application use [the operator guide](../PERSISTENT-DEPLOYMENT.md), [the case study](../DEMO.md), [the workflow matrix](../product/ROUTES.md) and [the exact build record](../product/verification.md). The commercial interface remains part of the Spring application. Its twelve workspaces group several related views. There is no second ledger or browser database.

## Runtime and trust boundaries

```mermaid
flowchart LR
    Operator[Operator in dedicated browser]
    Producer[Synthetic signed producer]
    subgraph Site[One Fedora WSL site]
        subgraph Entry[Loopback HTTPS]
            API[Primary API and console]
            Peer[Peer API and console]
            KC[Production-mode Keycloak]
            G[Grafana]
        end
        subgraph Finance[Internal financial network]
            DB[(Financial PostgreSQL)]
            MIG[One-shot migrator]
            W[Worker]
        end
        subgraph Identity[Internal identity network]
            Users[(Identity PostgreSQL)]
        end
        M[(Prometheus)]
    end
    Operator --> API
    Operator --> Peer
    Operator --> KC
    Operator --> G
    Producer --> API
    API --> DB
    Peer --> DB
    API --> KC
    Peer --> KC
    MIG --> DB
    W <--> DB
    KC --> Users
    G --> M
    M --> API
    M --> Peer
    M --> KC
```

Arrows show callers, not permission inheritance. Only the four HTTPS entry ports bind to loopback. The runtime and migration roles differ. A scheduler, a customer-facing gateway and automatic failover are outside this local profile. [Profile construction](../../scripts/site_config.py), [runtime validation](../../scripts/site_runtime.py) and [operator controls](../../scripts/site.py) own these assumptions. The public site CA is distinct from the operator's release-signing trust.

### Sign-in and role context

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Primary
    participant K as Keycloak
    participant D as Financial PostgreSQL
    participant P as Peer
    B->>A: Open console and discover sign-in mode
    B->>A: Start OIDC authorization
    A-->>B: Redirect to site issuer
    B->>K: Sign in and supply second factor
    K-->>B: Authorization response
    B->>A: Return to registered callback
    A->>K: Exchange code with PKCE
    A->>D: Resolve operator grants and persist session
    A-->>B: Secure session cookie
    B->>P: Read assigned workspace
    P->>D: Check shared session and current grant
    P-->>B: Tenant-scoped response
    B->>A: Sign out
    A-->>B: End application and provider login
```

[OIDC integration](../../src/main/java/com/verity/api/OperatorOidc.java) establishes identity. [Session checks](../../src/main/java/com/verity/api/OperatorSessionGuard.java) and [browser write controls](../../src/main/java/com/verity/api/BrowserWriteGuard.java) enforce the server contract. The menu reflects the roles returned for this session. API responses decide the outcome even if the screen was open before a role changed. A 401 or 403 clears confidential workspace state. The real peer test reuses a valid login. It does not demonstrate automatic traffic redirection.

### Receipt, ownership and ledger

```mermaid
flowchart TD
    E[Validate and normalize event] --> R{Receipt identity}
    R -->|Same canonical event| Old[Return stored receipt]
    R -->|Conflicting reuse| Reject[Reject without a second fact]
    R -->|New| Accept[Commit receipt and work item]
    Accept --> Lock[Worker claim and tenant serialization]
    Lock --> Parent{Evidence ready and consistent}
    Parent -->|Waiting| Wait[Wait for prerequisite]
    Parent -->|Conflict| Q[Retain quarantined evidence]
    Parent -->|Eligible| Effect[Check unique effect and apply posting policy]
    Effect --> J[Balanced journal if required]
    Effect --> M[Payment and payout decisions]
    M --> C[Investigation and evidence history]
    C --> D{Approved current proposal}
    D -->|Classification| H[Record resolution]
    D -->|Allocation or release| O[Update movement ownership]
    D -->|Shortfall| S[Post adjustment]
    S --> Rev[Separately approved linked compensation]
    J --> Read[Cutoff reports and audit]
    O --> Read
    H --> Read
    S --> Read
    Rev --> Read
```

This is the logical dependency view. A database transaction protects the worker's durable effect, associated entries, updated decisions and work state. An HTTP acknowledgment of the earlier receipt does not imply a completed posting. [Receipts](../../src/main/java/com/verity/ingestion/Receipts.java), [LedgerWorker](../../src/main/java/com/verity/ledger/LedgerWorker.java), [PostingPolicy](../../src/main/java/com/verity/ledger/PostingPolicy.java), [Decisions](../../src/main/java/com/verity/matching/Decisions.java) and [ShortfallReversals](../../src/main/java/com/verity/matching/ShortfallReversals.java) are the starting points. Check [historical matching rules](integrity-reporting.md) before changing any lookup.

### Recovery path

```mermaid
flowchart LR
    Fence[Quiesce all writers] --> F[Financial dump and roles]
    Fence --> I[Identity dump and roles]
    Fence --> S[Private configuration and key history]
    F --> B[Authenticated paired backup]
    I --> B
    S --> B
    B --> V[Verify manifest and checksums]
    V --> T[Fresh isolated targets]
    T --> C[Compare rows and counts]
    C --> R[Check separate new posting]
    R --> N[Reproduce login and original cutoff then stop drill]
    Separate[Monitoring volumes] --> History[Retention and scrape history checks]
```

The [recovery controller](../../scripts/site_backup.py) verifies the source identity and requires the backed-up port for the combined drill. Restore tests do not promote a target. Scrape history is not in the paired archive. See [the recovery procedure](../site-backup.md) for the exact order.

## Developer guide

There is no separate frontend server. Static files travel in the JAR. Run the [portable checks](../EXTERNAL-REPRODUCTION.md), then the signed local application for browser acceptance. Never replace files inside an existing signed image.

| Change | Owner in the source tree | Guardrail |
|---|---|---|
| Workspace and session state | [console.js](../../src/main/resources/static/console/console.js) and [shell.js](../../src/main/resources/static/console/shell.js) | Add a named entry to the role map and navigation together. Use the shared request and action handlers. Route changes abort reads. A cancelled browser request cannot undo a committed operation. Reload the record before retrying an uncertain write. |
| Forms, focus and numbers | [ui.js](../../src/main/resources/static/console/ui.js) and [console.css](../../src/main/resources/static/console/console.css) | Use text nodes, labelled controls and the dialog helper. Retain exact integer strings, keyboard return and the distinction between missing and zero. Test the 320 px and long-identifier cases. |
| Financial evidence | [records.js](../../src/main/resources/static/console/records.js) | Keep references, cursor fields and original timestamps intact. Explanations follow recorded reason codes. Add no new inference or approval rule in the browser. |
| Reporting | [insights.js](../../src/main/resources/static/console/insights.js) and [report controller](../../src/main/java/com/verity/api/IntegrityReportController.java) | Derive chart inputs on the server at the report cutoff. Keep accessible amounts, source definitions and chart categories in agreement. |
| Help and operations | [workspace.js](../../src/main/resources/static/console/workspace.js) | Explain missing data. Service state beyond the current API requires the separately authenticated monitoring path. |
| API contract | [Decision controller](../../src/main/java/com/verity/api/ConsoleDecisionController.java), [OpenAPI](../../specs/openapi.json) and [PostgreSQL tests](../../src/test/java/com/verity/VerityPostgresIT.java) | Reuse a scoped operation where possible. If semantics change, test existing consumers, invalid input, tenant isolation, stable continuation and plan cost. Register exact asset names with the existing console enable gate. |

### Query and interaction contracts

- `console/payments` and `console/payouts` take a reference prefix, an exact status and a half-open UTC date range. Default order is `reference_asc`. Use `after` for either reference direction. For `newest` send the last row's `decidedAt` verbatim as `before` and its `reference` as `after`. Do not derive a cursor from the rounded display time. The default size is 25 and the database page is clamped to 1–100. Apply decision-time boundaries after picking the latest decision per reference.
- `cases` adds prefix and focus filtering. Case status is distinct from historical matching status. A bounded page is not a bound on all database reads. [Plans and capacity](../product/performance.md) document the observed work, test data and index trade-off.
- A server rejection wins over local assumptions. Show invalid input at the field or action. Treat a 409 as changed evidence, a 422 as a scope issue and 503 as temporary unavailability. A lost response calls for reading current state and using the operation’s existing replay semantics. A second click is not a recovery policy.
- A display change requires [format, contrast and chart tests](../../verify/product/), the [live role journey](../../verify/product/journey.cjs) and fresh images for changed views. A changed query also requires [PostgreSQL plans](../../verify/product/query_plans.py). Check release inputs and repeat packaging before treating the result as a site candidate. The [decision record](../product/DECISIONS.md) explains the intentionally small read extensions and remaining trade-offs.

## Earlier compatibility profile

Use PowerShell 7, Fedora WSL with Docker Compose, Node.js and Microsoft Edge. For ordinary business workflows on fa79a57 follow the [pinned browser and monitoring fixture](../EXTERNAL-REPRODUCTION.md#business-browser-and-monitoring) after installing the dependency below. The second command is the separate full console gate.

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.66.0/24 -HttpPort 58170
```

Choose an unused subnet and loopback port when needed. The script generates credentials and starts a separate Compose project. It tests the console, checks SQL invariants, saves evidence under `.local`, and stops the project.

Follow the [interactive demo](../DEMO.md#walkthrough-setup) for the exact environment, port and startup commands. The example enables the opt-in console on port 58541. The Compose default, if no port is supplied, is 8080. Use the printed URL. Use synthetic data. The console accepts the OMEGA single-event JSON contract when compatibility ingestion is enabled.

The console stores its Basic authorization value in page memory. Signing out clears the value and displayed data. Reloading requires another sign-in. Explicit authorization headers, same-origin requests, the content security policy, and text-only rendering limit exposure. The current credentials are for a loopback demonstration. Use the separate [persistent OIDC installation](../PERSISTENT-DEPLOYMENT.md) for shared sessions, MFA and current grants. Report downloads pin the server cutoff. The browser checks the CSV bytes against the preview fingerprint and asks for a refresh if an intervening commit changed them. Payment and payout details show exact INR and the signed difference. Evidence and journal columns marked minor remain in paise. Use the receipt and recorded timestamps to explain late evidence.

The administrator can inspect configured local accounts, check the tenant's queue, and revoke an existing signing key. Key inventory returns the key ID, source, and revocation status. Configure new key IDs and overlapping rotations through the existing protected startup configuration. [Signed source configuration](../adr/0013-signed-ingestion.md)

In **Reconciliation runs**, choose recorded review or raw-evidence recomputation. Enter a reference, a bounded window, or both. For recomputation, provide the policy version. An analyst can cancel a nonterminal run. An administrator can recover a failed run from its original snapshot. Use **Operator audit** to see tenant-scoped notes, proposals, verdicts, and signing-key revocations.

Look up a payment or payout to open its evidence lifecycle. The timeline orders receipt transitions by durable audit ID. The occurred time comes from the source event, and the recorded time comes from VERITY.

## Owner exercise

Submit an order of 100 paise and capture of 90 paise using separate source records. Predict the discrepancy and both entries in the posted journal. Sign in as the analyst, attach evidence, and submit a proposal. Try the review as the analyst through the API and record the denial. Use the reviewer to approve, then export the auditor report. Explain why the proposal and approval change the case history while the receivable and revenue remain 90 paise. Record your own outcome and compare it with the browser fixture. Owner completion is pending.

## Allocation handoff

Follow the [split and release exercise](../DEMO.md#allocate-a-split-payment-and-release-ownership). Reviewers must check payout, UUID, amount, policy and evidence before submitting. An overlap indicates another recommendation shares evidence. It does not prove that either one is approved. On conflict, reopen Approval history or Release proposal before acting. A historical approval can still be present when its ownership has ended. Use a historical matches query at the relevant cutoff to distinguish these states.
