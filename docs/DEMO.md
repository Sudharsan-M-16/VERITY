# VERITY technical demo

1. **0:00–1:00, receive and replay.** Start the [local Compose demo](../README.md#local-compose-demo) before the walkthrough and run its three synthetic adapters. The capture is 100,000 paise, the fee is 2,000 paise, and the bank confirms 98,000 paise. Show zero processor receivable and the replay's original receipt.
2. **1:00–2:00, allocate.** Set the disposable analyst and reviewer credentials, then run `python scripts/demo_recommendations.py`. Inspect the four owned movements, the rejected competing approval, and the unchanged approval after late evidence makes the suggestion stale. Replay the original evidence.
3. **2:00–3:10, approve and inspect.** Run `python scripts/demo_adjustment.py` for a separate shortfall. Show the stale proposal rejected, the fresh reviewer approval, and the 10-minor-unit compensating journal linked to its evidence.
4. **3:10–4:15, recover.** In a disposable deployment run the [Java and PostgreSQL gate](STATUS.md). Show the pre-commit worker termination, recovery of the durable receipt and post-commit replay. Compare it with the model's deliberately partial approval. [Regression](evidence/2026-12-04-v11-adjustment-regression.txt) · [Shortfall model](evidence/2026-12-04-shortfall-tlc.txt)
5. **4:15–5:00, interpret measurements.** Show the matched digest and eight zero-count SQL checks in the [OMEGA 100k report](evidence/2026-12-08-v17-100k.md). Explain the difference between HTTP admission, recorded work completion, and payout latency. Point to the [separate-cluster restore](evidence/2026-12-08-off-cluster-restore.md) for preserved receipt and approval history.

### Reverse a synthetic shortfall

After a shortfall write-off, record the current policy version and original journal. In Investigations select Manually resolved, filter and open the payout. As analyst select Shortfall reversal, choose the statement receipt, enter the current policy version and a reason, then propose. Copy the returned proposal ID to the independent reviewer. The reviewer opens the same payout and adjustment, inspects the ID and checks the maker, journal, evidence, amount, policy and reason. Only after review enter a reason and approve. On response loss inspect the same ID before retrying. As auditor find the original in Reverses journal and compare historical exports. A reversal offsets the expense and restores receivables. It does not change the bank amount, release movements or erase the decision. The console currently requires manual ID handoff.

### Allocate a split payment and release ownership

In Payouts find the declaration receipt. In Allocations the analyst enters its UUID, payout reference and current policy version. The bounded search uses exact time and amount with up to six candidates. Check the anchor, candidates and overlapping recommendations. Give the recommendation ID and payout reference to a different reviewer. In Allocations choose Replay recommendation. Check the pinned digest and evidence before approving. Stale and ambiguous records cannot be approved.

As analyst open Approval history using the same IDs. Provide a supporting receipt, current policy and reason to propose release. The reviewer looks up Release proposal using its new ID and payout reference, inspects the evidence and records the release reason. Look up the same ID after an interrupted response. Historical approval remains visible after release. Fresh eligible evidence can trigger automatic matching. The operator must transfer IDs between roles. No financial reversal is implied.

## Extended walkthrough on the local candidate

Pre-stage the synthetic fixture and reserve separate roles. The automated harness stops each stack, so use the retained checks for a short presentation and the [manifest](RELEASE-CANDIDATE.md) for live reruns. Do not present independent fixtures as one continuous login session.

| Minutes | Demonstration | Evidence to inspect |
| --- | --- | --- |
| 0 to 5 | Follow the five-minute payment and settlement story above. | Show the accepted receipt and duplicate ID, fee and bank lines. |
| 5 to 10 | Open verify/operator-oidc-browser.cjs beside the identity results. Trace secure login, shared session, tenant denial, grant removal and logout. | Identify where the second API rejects access. Keep secrets off screen. |
| 10 to 17 | Trace the console actions in verify/console-browser.cjs for discrepancy evidence, a unique recommendation, ambiguity, independent approval, competing approval, release and reacquisition. | Compare the three historical ownership states and the unchanged journal digest. |
| 17 to 21 | Follow the shortfall correction, ledger and historical reporting steps. | Locate the link from compensation to the original journal and show both report cutoffs. |
| 21 to 26 | Use the queue dashboard, storage incident and recovery checks. | Explain why a missing response cannot authorize a new event identity. Separate stopped database readiness from a successful financial retry. |
| 26 to 30 | Compare the 100k workload and tenant pair with the independent verification evidence. | Explain the difference between receipt, prerequisite arrival and completion. Show the limits of same-host tests and identify outstanding reviews. |

For the technical walkthrough, show [the pressure trial](RESEARCH.md#bounded-connection-pressure-at-d6a88b6), then run `python -m verify.governance_mutations docs/evidence/2026-12-14-governance`. Expect two validated exports and ten rejected mutations. These are captured synthetic records. Use the browser fixture for live navigation.
