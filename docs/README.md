# docs/

For the commercial product start with the [walkthrough](DEMO.md), [operator guide](PERSISTENT-DEPLOYMENT.md), [workflow definitions](product/ROUTES.md) and [screen gallery](product/DESIGN.md). Maintainers should read the [runtime diagrams](design/enterprise-console.md), [decisions](product/DECISIONS.md), [measurement report](product/performance.md) and [reproduction procedure](EXTERNAL-REPRODUCTION.md#commercial-checkout). Reviewers can go directly to the [verification ledger](product/verification.md), [frozen matrix](product/ACCEPTANCE_MATRIX.md), [scorecard](QUALITY-SCORECARD.md), [external actions](RESIDUAL-WORK.md) and [review package](EXTERNAL-REPRODUCTION.md#independent-acceptance-package).

To operate a retained local site use the [persistent deployment guide](PERSISTENT-DEPLOYMENT.md), [signing instructions](operator-signing.md), [recovery procedure](site-backup.md) and [measured results](evidence/persistent-site.md).

Start with the [current candidate](RELEASE-CANDIDATE.md), [Enterprise requirements](ENTERPRISE_PRD.md), [traceability](ENTERPRISE-TRACEABILITY.md) and [residual register](RESIDUAL-WORK.md). Use the [console guide](design/enterprise-console.md), [runbook](OPERATIONS-RUNBOOK.md) and [reproduction instructions](EXTERNAL-REPRODUCTION.md) for the implemented system.

The original ReconCore design package below records early design intent. Check current decisions and migrations before relying on an interface or table description.

---

## Reading Order

| Step | Document | What You Get |
|---|---|---|
| 1 | [`architecture/domain-model.md`](architecture/domain-model.md) | The nouns. What the system thinks about. |
| 2 | [`architecture/system-overview.md`](architecture/system-overview.md) | The shape of the whole system at a glance. |
| 3 | [`architecture/component-diagram.md`](architecture/component-diagram.md) | What's inside each box, and how they connect. |
| 4 | [`architecture/state-machines.md`](architecture/state-machines.md) | Lifecycle of every entity. Valid/invalid transitions. |
| 5 | [`architecture/sequence-diagrams.md`](architecture/sequence-diagrams.md) | Every important flow, step by step. |
| 6 | [`architecture/database-design.md`](architecture/database-design.md) | Every table, column, constraint, index. |
| 7 | [`architecture/api-contract.md`](architecture/api-contract.md) | Every endpoint. Every field. Every error code. |
| 8 | [`architecture/deployment.md`](architecture/deployment.md) | How it runs. How to run it locally. |
| 9 | [`architecture/architecture-decisions.md`](architecture/architecture-decisions.md) | Why it works the way it does. |

---

## Reconciling changes

Preserve the original master PRD. Record approved scope changes in the decision records and requirements matrix, together with verification evidence.
