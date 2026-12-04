# Payout recommendation API

The local demo uses a tenant-bound analyst to create a recommendation and an analyst, reviewer or auditor to inspect it. Record IDs are scoped by the authenticated tenant and payout reference.

| Request | Result |
| --- | --- |
| `POST /api/v1/payouts/{ref}/recommendations` | Persists a bounded investigation result. |
| `GET /api/v1/payouts/{ref}/recommendations/{id}` | Returns immutable evidence, currentness, and overlapping current suggestions. |
| `GET /api/v1/payouts/{ref}/recommendations/{id}/replay` | Recomputes the stored snapshot and checks it against the original result. |

Supply `recommendationId`, `anchorId`, `expectedRuleVersion`, `candidateLimit`, `amountToleranceMinor`, and `timeToleranceMinutes`. Use the source receipt ID for an anchor on the payout. The policy binds integral limits and the server rejects unknown, duplicate, or fractional request fields. Send the same request for safe response-loss retry. A pending or incompatible set returns an abstention with an empty candidate list.

Run `python scripts/demo_recommendations.py` against a disposable local Compose deployment with the same role credentials as the normal demo. It exercises 40 + 60 against 100, then overlapping suggestions. A new bank line for 100 makes the earlier result stale and creates two possible subsets. The demo verifies abstention and historical replay.

[Transaction and evidence design](../adr/0009-durable-recommendations.md) · [OpenAPI](../../specs/openapi.json)
