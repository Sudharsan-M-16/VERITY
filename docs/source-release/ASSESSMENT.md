# Independent evaluation of v2.1.1-rc.1

**Independent review remains open.** Give each reviewer only their starting material. Keep signed decisions, reviewer identities, security reports and private environments out of public issues. Use synthetic INR. The [release notes](README.md) describe maintainer checks. The [acceptance register](../RESIDUAL-WORK.md#v21-release-holds) identifies who can close each requirement.

## First installation

Give an unfamiliar developer the [repository](https://github.com/Sudharsan-M-16/VERITY) and [demo](https://sudharsan-m-16.github.io/VERITY/) links. Let them choose a path and work unaided. Ask for a short explanation of a match, an unresolved record and one exported amount. Record time to first result, the earliest point of confusion, commands, tool versions, skips and help received. Keep unsuccessful attempts.

Use the [public evaluation form](https://github.com/Sudharsan-M-16/VERITY/issues/new/choose) for sanitized feedback. Record demo, portable checks, new application processing and persistent installation separately. For X2.b retain the exact checkout, build identity, fresh fixture hashes and comparison results. A walkthrough alone leaves installation untested.

## Accounting review before seeing results

1. Give a qualified reviewer the [event schema](../../specs/events.schema.json), [47 deliveries](../../src/test/resources/settlement-lifecycle.json) and a private copy of [the blank expectations sheet](accounting-expectations.csv). Withhold the demo, expected outcomes, implementation and exports until the reviewer records their own expectations. Record prior exposure. If already familiar with the answers, have the reviewer choose a fresh synthetic case.
2. The source fixture SHA-256 is `cb179927a2585bdf20844dc71362319c982dc9b922a8dda09128e3be8afe77ea`. Process the three cumulative delivery cutoffs at 34, 44 and 47 in file order. The sheet has one row per payment at each cutoff. A payout reference in a source event does not prove declaration or ownership.
3. Derive amounts in integer paise, the sign convention, evidence links and both decisions. Enter `unknown` or `not applicable` explicitly. Reserve `0` for known zero. In a separate posting schedule identify each source record, duplicate or conflict, debit, credit, magnitude and reversal link. Explain any event with no posting. Record assumptions where the commercial agreement would matter.
4. Save and hash the expectations before comparison. Then obtain [fresh application exports](../EXTERNAL-REPRODUCTION.md#reproduce-integration-and-financial-checks). Compare by payment and cutoff. Explain each disagreement, including whether it arises from policy, missing information or implementation. Revisit [ownership, release and shortfall reversal](../adr/0012-allocation-release-and-shortfall-reversal.md) separately. The walkthrough alone cannot demonstrate those approvals.

## Other assessments

| Reviewer | Exercise and required evidence |
| --- | --- |
| Security assessor · X2.d | Agree written scope, isolated test identities and stop conditions. Review [trust boundaries](../design/security-and-boundaries.md), [signed intake](../adr/0013-signed-ingestion.md) and [role and tenant assertions](../../src/test/java/com/verity/PayoutTenantPostgresIT.java). Record coverage, omissions, impact, fixes and independent retest privately. Use [private disclosure](../../SECURITY.md). |
| Finance users and accessibility reviewers · X2.e | With consent, ask someone to find two credits, explain an unassigned amount and recover from an empty search. Observe focus, names, announcements, zoom and assistance. Record task errors and abandoned attempts. For the live console use [the separate worksheet](../EXTERNAL-REPRODUCTION.md#participant-and-reviewer-worksheet) and revisit the [44 incomplete contrast groups](../v21/REVIEW.md#operational-and-browser-evidence). |
| Operations · X3 | Declare a recovery point, a service restoration target, workload, alert recipients and a test window. Use the [fenced second-host drill](../EXTERNAL-REPRODUCTION.md#second-host-paired-recovery-exercise). Reconcile acknowledged IDs and amounts, time from outage to verified service, and record identity and monitoring recovery separately. Document alert delivery, acknowledgment, response, escalation and any missed target. |
| Release owner, custodian and independent approver · X1, X2.a, X4 | Review [distribution evidence](DISTRIBUTION.md), supplier findings and [custody requirements](../operator-signing.md). Require a separate decision for the intended artifact, effective protections and evidence for signing, revocation, identity and certificate renewal. Use [the owner exercises](../LEARNING.md) to observe unaided operation. |
| Merchant and finance analyst | Only after written authorization, follow [the separate pilot protocol](PILOT.md). A successful synthetic example establishes no customer demand. |

## Private decision record

Copy this record per exercise. Leave missing evidence open. The accountable organization retains the production decision.

```text
Exercise, date, scope, authority and conflicts of interest
Reviewer and role, candidate SHA, artifact and input hashes
Environment, declared targets and expected result recorded before execution
Observed results, steps, elapsed time, assistance, failures and skipped checks
Disagreements, severity, evidence location, owner and retest outcome
Decision, limitations, expiry or reassessment trigger, accountable sign-off
```
