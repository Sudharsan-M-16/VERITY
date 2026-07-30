# docs/

This directory contains the complete design package for ReconCore. Read these documents in order before writing any code.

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

## The Single Rule

> If the code disagrees with these documents, **either fix the code or update the document with the rationale written down**. Never silently diverge. The value of this design package comes entirely from it remaining the source of truth.
