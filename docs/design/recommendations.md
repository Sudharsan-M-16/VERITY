# Payout recommendation API

The local demo uses a tenant-bound analyst to create a recommendation and an analyst, reviewer or auditor to inspect it. Record IDs are scoped by the authenticated tenant and payout reference.

| Request | Result |
| --- | --- |
| `POST /api/v1/payouts/{ref}/recommendations` | Persists a bounded investigation result. |
| `GET /api/v1/payouts/{ref}/recommendations/{id}` | Returns immutable evidence, currentness, and overlapping current suggestions. |
| `GET /api/v1/payouts/{ref}/recommendations/{id}/replay` | Recomputes the stored snapshot and checks it against the original result. |
| `POST /api/v1/payouts/{ref}/recommendations/{id}/approval` | Allows an independent reviewer to acquire exclusive movement ownership for a complete exact match. |
| `GET /api/v1/payouts/{ref}/recommendations/{id}/approval` | Returns the immutable approval and its owned movements. |

Supply `recommendationId`, `anchorId`, `expectedRuleVersion`, `candidateLimit`, `amountToleranceMinor`, and `timeToleranceMinutes`. Use the source receipt ID for an anchor on the payout. The policy binds integral limits and the server rejects unknown, duplicate, or fractional request fields. Send the same request for safe response-loss retry. A pending or incompatible set returns an abstention with an empty candidate list.

Send the stored `ruleVersion` as `expectedRuleVersion`, the stored `scopeDigest`, and a reviewer `note` between 1 and 500 characters after trimming. Approval requires a unique, reproducible recommendation covering every declaration and bank settlement in an exact one-to-many or many-to-one scope. A competing ownership claim, policy change, late evidence, partial allocation, or inexact total returns HTTP 409. Exact retries by the same reviewer return the original approval even after later evidence. The approval adds allocation evidence without posting a journal.

Run `python scripts/demo_recommendations.py` against a disposable local Compose deployment with the analyst and reviewer credentials. The script verifies approval of a 40 + 60 split against 100, rejection of overlapping approval, and abstention after a new bank line for 100. It checks that the earlier approval and replayed snapshot remain available.

[Recommendation evidence](../adr/0009-durable-recommendations.md) · [Movement ownership](../adr/0010-exclusive-movement-ownership.md) · [OpenAPI](../../specs/openapi.json)
