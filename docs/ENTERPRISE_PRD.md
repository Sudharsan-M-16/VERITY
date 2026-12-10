# VERITY Enterprise requirements

VERITY Enterprise extends OMEGA commit `3d6fe5f` with a financial operations console and reproducible operating procedures. [Published OMEGA evidence](RELEASE-CANDIDATE.md) and [MASTER_PRD.md](MASTER_PRD.md) continue to govern financial invariants and supported accounting. This document governs the enterprise extension.

Analysts investigate discrepancies and propose decisions. Reviewers use separate identities to approve or reject them. Auditors inspect histories, journals, and historical reports. Source producers submit scoped evidence. Administrators manage authorized operational resources. Financial approval requires an explicit reviewer grant.

## V20 console acceptance

An operator starts a disposable deployment, signs in, admits synthetic records, finds a discrepancy, inspects its evidence and accounting, submits a proposal, records an independent review, inspects the subsequent history, and exports a pinned financial report. A real browser exercises the workflow against PostgreSQL and independently checked amounts. The server rejects cross-tenant reads and out-of-role writes. Major screens expose accessible controls, loading and failure feedback, empty states, exact INR amounts, and server-side pagination and filters where applicable.

Required areas are overview, payments, payouts, ledger, investigations, approval inbox, scoped reconciliation runs, policy management, integrity reports, audit trail, sources and credentials, administration, and system operations. Use version-aware actions and preserve existing endpoints. [Traceability and gate status](ENTERPRISE-TRACEABILITY.md)

Start with a same-origin console built into the existing Spring Boot artifact. Compare this with a separately built frontend served by a reverse proxy. Static browser modules keep the API and UI on one origin, fit the current Docker path, and avoid a runtime npm server. The attached roadmap proposes React, TypeScript, and Vite. Re-evaluate those tools once the component and state requirements justify a build step. PostgreSQL remains the owner of authorization-relevant financial state and the browser sends only authorized API commands.

The owner approved moving live user administration, source provisioning, and key rotation to V21 on December 10, 2026. V20 uses opt-in local demo credentials. Its Sources and Administration pages cover tenant-filtered account and key inventory and revocation of configured keys. V21 owns enterprise operator authentication and the three moved capabilities.

## Milestone gates

| Milestone | Acceptance evidence |
| --- | --- |
| V21 Identity | OIDC, privileged MFA, secure sessions, tenant and role enforcement, live user administration, separate producer credentials, source provisioning, key rotation and revocation, and adversarial tests. |
| V22 Deployment | Reproducible staging on isolated infrastructure, hardened containers, protected release workflow, rollback, and documented credentials. |
| V23 Availability | PostgreSQL replication, multiple worker hosts or labeled local emulation, leader fencing and failover with ledger invariants, measured recovery and replication lag. |
| V24 Recovery | Physical restore, continuous WAL archive, target-time recovery tests and independent financial comparisons after restoration. |
| V25 Financial expansion | Independently specified adapters, source provenance, minor units, FX rates, rounding, and hand-calculated accounting. Preserve the INR benchmark digest. |
| V26 Scale and failures | Comparable 1k, 10k and 100k workloads, multi-tenant fairness, overload, durable failover, and measured correctness and resource use. A 1M run requires capacity preflight. |
| V27 Operations | Measured service objectives, useful alerts, structured diagnostics, incident response, and recovery drills. |
| V28 Reproduction | An independent person reproduces the installation, workload, and validation using a recorded revision and records obstacles. |
| V29 Release | A versioned release, reproducible deployment, financial and security evidence, operating procedures, external review, and an end-to-end demonstration. |

Use synthetic data, local resources, and durable transactions by default. Preserve prior findings. Record the command, environment, revision, expected result, observed result, and limitations for each gate. Start later infrastructure milestones after V20 passes. Keep external review and owner work pending until participants complete them.
