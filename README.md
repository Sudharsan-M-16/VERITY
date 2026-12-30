# VERITY

**Reconcile merchant orders, processor payouts and bank deposits.** VERITY traces each amount back to its source records, posts a double-entry ledger and shows finance reviewers what still needs investigation.

**[Try the interactive demo](https://sudharsan-m-16.github.io/VERITY/)** · [Download the offline demo](https://github.com/Sudharsan-M-16/VERITY/releases/download/v2.1.1-rc.1/VERITY-2.1.1-rc.1-demo.zip) · [Developer quickstart](docs/EXTERNAL-REPRODUCTION.md#start-here) · [Watch the console tour](https://raw.githubusercontent.com/Sudharsan-M-16/VERITY/v2.1.1-rc.1/docs/product/walkthrough.webm) · [Source prerelease](https://github.com/Sudharsan-M-16/VERITY/releases/tag/v2.1.1-rc.1)

The demo replays three synthetic INR snapshots. No sign-in, uploads or bank connection. The [Apache-2.0](LICENSE) source prerelease is for evaluation. Production approval and binary distribution remain on hold.

[![VERITY settlement review showing the records queue and two bank credits that make up the ₹980 payout for SET-101](docs/source-release/settlement-review.png)](https://sudharsan-m-16.github.io/VERITY/)

## Follow a payout

1. Open **SET-101** in [Closing review](https://sudharsan-m-16.github.io/VERITY/). A ₹1,000 capture less a ₹20 fee leaves ₹980 due. Bank credits of ₹620 and ₹360 account for the full amount.
2. Search for `bank-104-a` and open **SET-104**. The ₹1,800 and ₹2,700 credits add up to the declared ₹4,500, but lack an explicit link to the declaration. A balanced journal cannot establish ownership.
3. Choose **Report → Export all decisions**. The CSV contains eight decisions. In `bank_net_paise`, SET-101 has `98000` and SET-104 has a blank cell. A blank means unknown. A zero is a known amount.

Close the report and clear the search. Open **SET-103** and switch to **Late evidence**. The missing bank credit arrives and the payout matches. For the underlying records, open the [synthetic event fixture](src/test/resources/settlement-lifecycle.json).

## Verify the source

Use Git, Python 3.12 and Node.js 24. Start in a new directory and run each command in order. On Windows, replace `python3` with `python` if needed.

```sh
git clone https://github.com/Sudharsan-M-16/VERITY.git
cd VERITY
git switch --detach v2.1.1-rc.1
python3 -B scripts/check-portable.py
python3 -B -m verify.financial_reproduction
```

Expect `Portable verification passed`. The second check recreates a [separate historical example](docs/EXTERNAL-REPRODUCTION.md#offline-financial-check) from `fa79a57`. Across 20 payments, 49 journals and four payouts, `bench-81-1` is short by 150 paise. That explains the ₹1.50 processor receivable.

Neither command starts a service. For a fresh calculation, [run the application with disposable PostgreSQL](docs/EXTERNAL-REPRODUCTION.md#application-smoke-test). Maven can skip database tests when the database is absent. The Python comparison of fresh exports runs separately.

## How it works

| Step | What VERITY records |
| --- | --- |
| [Receive](docs/design/contracts.md) | A Spring Boot API commits the receipt and work item together. HTTP 202 acknowledges intake. Exact replays and conflicting reuse have distinct outcomes. |
| [Post and reconcile](docs/design/enterprise-console.md) | Java 21 workers write financial effects and decisions transactionally in PostgreSQL. Amounts use integer paise. Replaying an economic fact leaves the original posting intact. |
| [Review exceptions](docs/design/payout-governance.md) | Operators inspect linked evidence. A different reviewer approves governed changes. Movement ownership can change without a journal entry. Corrections retain the original entry. |

[OpenAPI](specs/openapi.json) · [Event schema](specs/events.schema.json) · [Console gallery](docs/product/DESIGN.md) · [Security boundaries](docs/design/security-and-boundaries.md) · [Architecture decisions](docs/adr/) · [Persistent deployment](docs/PERSISTENT-DEPLOYMENT.md)

## Evidence and limits

The [bounded qualification](docs/qualification/RESULTS.md) extends the prerelease checks. [CI on `286b98e`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/52781690193) passed **256 tests** with zero skips. Separate checks matched 397 snapshots from 128 seeded histories and detected five deliberate faults. The four-hour workload was interrupted. No sustained capacity claim follows from the shorter runs.

The [source prerelease](docs/source-release/README.md) is pinned to `553e131`. Both [PR #8 candidate CI](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50242594602) and [merged CI](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50243310253) passed **242 tests** with zero skips and **51 generated financial comparisons** with their cutoff reports. The [PR #7 record](docs/review-closure/RESULTS.md) separately covers [`1d760e8`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50237481922) and [`304adad`](https://github.com/Sudharsan-M-16/VERITY/actions/runs/50238168661).

The Java implementation and Python checks share accounting assumptions. [Performance experiments](docs/v21/PERFORMANCE.md) ran on one host. The [tour and gallery](docs/product/verification.md) show earlier console revisions. The latest application JAR is unsigned, and earlier signed deployments cover only their own images. See [open assurance and recovery requirements](docs/RESIDUAL-WORK.md#v21-release-holds).

## Help evaluate VERITY

Try the [unaided developer exercise](docs/source-release/ASSESSMENT.md), [share synthetic feedback](https://github.com/Sudharsan-M-16/VERITY/issues/new/choose) or [contribute a change](CONTRIBUTING.md). Please [report vulnerabilities privately](SECURITY.md).

[License](LICENSE) · [Notices](NOTICE) · [Third-party terms](docs/v21/LICENSING-DECISION.md)
