# ADR 0014 · Cross-currency evidence before posting

Status: proposed synthetic review fixture only. No posting approval. ADR 0013 remains in force.

The live ledger records INR paise. The rules below define test vectors for accounting review in verify/fx_fixture.py, outside every ingestion, matching and journal path. No rate is inferred, fetched or selected by recency. Require the exact reviewed policy, source, quote ID, version, direction, rate and effective interval. Accept only integer minor units and the half-open interval [valid_from, valid_until). Quote target major units per source major unit. Synthetic USD and INR have two decimal places and JPY has zero.

Calculate target minor units as source minor units times the rational rate times 10^targetScale divided by 10^sourceScale. Round once to nearest integer with ties to even. Retain signed residual as exact target minor units minus rounded target. Reject zero or overflowing legs. The residual is evidence for review. Never silently post it to an expense account. Model gross currency exchange only. Credit source cash, debit source clearing, debit target cash and credit target clearing. Each currency balances independently. A reversal must reference the original and exactly negate all four lines with no rate substitution. Duplicate reversals fail. No realized profit, carrying-value remeasurement, spread, tax or fee policy is assumed.

Hand calculation: 125 US cents at 83.334 INR per USD yields 10416.75 paise, so debit INR cash 10417 paise with residual −1/4 paise. At 82.5, one cent rounds to 82 paise, three cents to 248. A one-yen input at 0.555 INR per yen yields 55.5 paise rounded to 56. These are invented quotes for synthetic tests.

Pending before enablement: accounting owner approval for quote custody and validity, functional currency, valuation and FX gain or loss recognition, settlement timing, residual disposition, reversal authorization and accounting-period restrictions. Require independent reviewer fixtures, database constraints, concurrent duplicate and partial failure testing, historical replay and calibrated policy governance before changing INR rejection. A clearing bridge alone cannot establish economic gain or loss.

From 3ab1153 on December 12, 2026 run `python -m unittest discover -s verify -p 'test_*.py'` (26 passed, zero failures or skips) and in Fedora `python3 -m verify.fx_postgres`. The latter used the pinned PostgreSQL 18.7 container without network access and read-only SQL. It compared 3,000 exact Fraction results and signed residuals to independently scaled NUMERIC quotient/remainder arithmetic plus three expected overflows. Run verity-fx-review-553af6b798ad passed. The Python tests reject one-unit balanced drift, missing and repeated reversal legs, provenance substitution and out-of-window rates. These checks confer no accounting approval.

## Proposed realized settlement review

The offline `whole-lot-review-v1` policy in `verify/fx_settlement.py` values one complete foreign cash lot on settlement within a single open period. This is a separate functional INR view of the gross trade above. Never add its cash line to the gross exchange or count the same proceeds twice.

An independent instruction fixes lot ID and version, trade ID, currency, amount, time, conversion policy and quote. The synthetic opening book supplies currency units, carrying paise and acquisition time. Require an existing lot booked by settlement time. Fees are outside the model. Reject partial sales, multiple disposals and missing instructions. No implicit revaluation or rate selection occurs. Debit INR cash for proceeds rounded once by the gross policy. Credit the foreign cash asset at its prior INR carrying value. Credit realized gain for excess proceeds or debit realized loss for a shortfall. Omit a zero difference. Keep fractional paise in evidence only. Each INR view sums to zero.

| Lot and quote | Exact proceeds in paise | Rounded | Residual | Prior basis | Realized outcome |
|---|---:|---:|---:|---:|---|
| A, 125 cents at Q1 | 10416.75 | 10417 | -0.25 | 10240 | credit gain 177 |
| B, 125 cents at Q2 | 10312.5 | 10312 | +0.5 | 10417 | debit loss 105 |
| C, one yen at Q3 | 55.5 | 56 | -0.5 | 56 | zero |

An explicitly instructed correction pins the original sale and correction IDs. Reverse every line and the residual once using the same basis and quote. Undoing B credits cash 10312, debits foreign cash basis 10417 and credits loss 105. Reusing the lot after reversal is outside this fixture. No authentication, database concurrency, period close, tax, remeasurement or live posting is implied.

Run `python -m unittest verify.test_fx_fixture verify.test_fx_settlement` for the hand-calculated vectors and adversarial checks. Six tests passed locally, including balanced drift, quote timing, future lots, changed policy, incomplete histories and unsolicited reversals. These proposed figures still require independent domain review.
