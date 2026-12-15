# VERITY technical demo

## Persistent walkthrough

Use synthetic data only. [Start Larch, enrol the site certificate and sign in](PERSISTENT-DEPLOYMENT.md). The [recording](product/walkthrough.webm) and [chapters](product/evidence/walkthrough.json) show a 42.4 second tour on `c89f720`. The [current screenshot gallery](product/DESIGN.md) and [role matrix](product/ROUTES.md) cover `a963029` after the keyboard fix. If recording a live demonstration, begin after sign-in. Pause before changing accounts, exporting data or opening a private terminal.

### A ten-minute case study

**Problem.** A capture, a bank credit and a human resolution answer three separate questions. Establish what the processor collected, what reached the bank and what an operator decided. Do not infer a financial correction from a change in case status.

1. **Auditor, minutes 0–2.** Open Overview and expand the balance definitions. Compare the 7 and 14 day daily tables with the cumulative balances. The [recorded screen](product/screens/overview-1440.png) includes several synthetic batches. The `product-demo` fixture ends on 14 December 2026. An empty later activity window is legitimate. Use a report with the exact cutoff returned by the original preview to compare historical values.
2. **Minutes 2–4.** In Transactions, enter `TXN-` and choose Amount mismatch. Open `TXN-80405`. Locate the [₹250.00 difference](product/screens/payment-evidence-1440.png). Return to results, clear filters, open `TXN-80436` and follow its capture receipt to [the recorded journal](product/screens/journal-evidence-1440.png). Explain why debits and credits agree even when an order and capture differ. In Reconciliation, inspect the ambiguous payouts `STL-7418` and `STL-7431`. Missing observed net cannot be treated as zero.
3. **Minutes 4–5.** In Settlements inspect [STL-7407](product/screens/split-settlement-1440.png). Locate both bank movements and a zero difference. Open Allocations to inspect ownership. In Investigations filter on `STL-` and Shortfalls. [STL-7410](product/screens/investigation-detail-1440.png) records −₹125.00. Identify the evidence version before discussing a resolution.
4. **Minutes 5–7.** For a read-only tour, choose any case status and review `payment:TXN-80414` on Larch. For a deliberate training write, sign out and sign in as analyst. Use Open investigations, filter `payment:TXN-80405`, verify that it is open with no pending proposal, inspect the capture, add a note and choose Propose resolution. Explain the shortfall and explicitly request classification only. Sign out. A different reviewer opens Approvals, reads the original receipt and impact, then selects Review proposal, supplies a verdict and reason and chooses Record review. Confirm that the review appears in the case history. A conflict means the evidence changed. Reload and reassess. Do not submit again blindly. If the case is already handled, inspect its history or choose an untouched `TXN-80423` or `TXN-80433` with the same discrepancy. These are durable writes. The automated journey needs an untouched example too.
5. **Minutes 7–9.** Return as auditor. Compare Receipt audit with Operator audit. In Reports run the report with no cutoff, copy the full returned instant, enter it again and rerun. Compare fingerprints and use Download CSV. Check the saved bytes with `Get-FileHash -Algorithm SHA256 -LiteralPath (Read-Host 'Downloaded CSV path')` before opening a spreadsheet. Preserve the original file. A later case classification leaves the earlier cutoff intact.
6. **Minute 10.** Sign in as admin and open Operations. Check queue progress. Use the dashboard link and its separate login for service observations. Compare the last scrape with site health. Stop with `.\scripts\site.ps1 verity-larch stop`. On the next start run `audit -ProductRehearsal` through the same wrapper to compare the saved cutoff.

### Check the isolated five-event example

For the already installed rehearsal, use the [PowerShell startup and enrollment steps](PERSISTENT-DEPLOYMENT.md). Sign in as the auditor, find `site-smoke-pay` and `site-smoke-batch` and inspect the three source-linked journals. Expect a 100,000-paise capture, 2,000-paise fee and 98,000-paise settlement, with no remaining processor receivable for this batch. Run `smoke` again and require five existing receipts. Compare the saved report using `audit`. The whole site's balances include separate governance scenarios.

For an additional deliberate worked example run `governance` once. It adds nine events. Trace its four-movement approval, competing decision, late evidence, allocation release, stale shortfall decision and linked compensation. Review the dashboard queues and stop the site with `stop` when finished. The procedure below uses separate disposable data.

## Walkthrough setup

**Historical compatibility path** for `3630245` and its original navigation. Run separately from Larch. Use the persistent walkthrough above for the commercial application.

Use a fresh Fedora WSL Bash session at the repository root. This example uses the checked-in portable PostgreSQL image and the loopback console on a single host. Leave this shell open. Prepare the images before presenting. If the application image already matches the revision, skip its build. Image IDs can differ across local builds. Compare the recorded ID to the one in use and retain the new build manifest.

```bash
set -euo pipefail
revision=3630245de3f773c0ed251a48c5421bb66f04a205
if ! docker image inspect "verity-local:${revision:0:7}" >/dev/null 2>&1; then
  sh scripts/build-local-release.sh "$revision"
fi
db=postgres:18.7@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328
docker image inspect "$db" >/dev/null 2>&1 || docker pull "$db"
free -m
df -h /
docker ps
docker network ls
for network in $(docker network ls -q); do
  docker network inspect --format '{{.Name}} {{range .IPAM.Config}}{{.Subnet}} {{end}}' "$network"
done
ss -Hltn sport = :58541
```

Check physical memory and free disk in Windows too. Choose a free port and a non-overlapping subnet before proceeding. Enter each of the seven disposable values at its terminal prompt. Use distinct values that you can re-enter for this project. The `AUDIT` value is for the local `auditor` walkthrough. The demonstration uses the normal synthetic compatibility profile in a fresh shell. The commands below leave the repository's existing `.env` alone.

```bash
for role in BOOTSTRAP MIGRATION DB INGEST AUDIT ANALYST REVIEWER; do
  IFS= read -rs -p "Local $role password " value </dev/tty
  printf '\n'
  test -n "$value"
  export "VERITY_${role}_PASSWORD=$value"
done
unset value
image=$(docker image inspect --format '{{.Id}}' "verity-local:${revision:0:7}")
test "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")" = "$revision"
mkdir -p .local
run=$(mktemp -d .local/verity-demo-XXXXXXXX)
project=$(basename "$run" | tr '[:upper:]' '[:lower:]')
export VERITY_CONSOLE_ENABLED=true VERITY_HTTP_PORT=58541
url=http://127.0.0.1:$VERITY_HTTP_PORT
cat > "$run/release.yml" <<EOF
services:
  api: &app {image: '$image', pull_policy: never}
  worker: *app
  migrate: *app
networks:
  default:
    ipam:
      config:
        - subnet: 10.97.12.0/24
EOF
verity_demo() {
  docker compose -p "$project" --env-file /dev/null -f compose.yml -f "$run/release.yml" "$@"
}
printf '%s\n' "$run" "$project" "$url/console/index.html"
verity_demo config --quiet
verity_demo up -d --wait --no-build --pull never
python3 simulator/golden.py "$run/golden"
python3 scripts/demo.py "$run/golden" --url "$url" | tee "$run/first.json"
```

This uses the same image for migration, the API and the worker. Save the printed run directory and project name. Keep the generated files private. The [current restore trial](evidence/3630245-recovery.json) used this release, an unused port and a fresh subnet. The [earlier recorded demo](evidence/fa79a57-financial.json) used generated local values. Its first five events and three journal entries refer only to the golden example. The following commands create separate payouts. Run each once for the 14-event restore drill.

```bash
python3 scripts/demo_recommendations.py --url "$url" | tee "$run/split.json"
python3 scripts/demo_adjustment.py --url "$url" | tee "$run/shortfall.json"
```

## Five-minute walkthrough

1. **Receive and replay, minute 1.** Open the printed console URL. As `auditor`, find `demo-pay` in Payments and `demo-batch` in Payouts. Compare the original receipt IDs in `first.json` to the evidence lifecycle. An exact replay returns HTTP 200 with the original ID. Both projections should say MATCHED.
2. **Trace the money, minute 2.** In Ledger, identify the 100,000 paise capture, 2,000 fee and 98,000 bank credit by their receipt IDs. The three entries bring this payout's processor receivable to zero. The account balance in the console includes the other fixtures too.
3. **Inspect a split, minute 3.** In Allocations enter `payout` from `split.json` as Lookup payout and `approved_recommendation_id` as Record ID. Approval history shows four movements. The competing approval returned 409. Replay the original recommendation, now stale, then use `ambiguous_recommendation_id` to see why a later 100 paise line competes with 40 + 60. The system abstains.
4. **Understand a shortfall, minute 4.** Find the payout in `shortfall.json` using Investigations and Manually resolved. Check the 100 expected, 90 received, stale proposal and independent approval. The journal identified by `adjustment_journal_id` debits shortfall expense by 10 and credits receivable by 10. Inspect the statement receipt and the approval reason.
5. **Pin the evidence, minute 5.** Open Reports, run a report, note its server cutoff and download the CSV. Compare the bank and receivable rows with the journal history. Show the [restart observations](evidence/fa79a57-financial.json) and the [historical 100k result](RESEARCH.md#enterprise-100k-qualification--2026-12-12) separately.

## Stop and resume the same demo

```bash
verity_demo stop
verity_demo start db
verity_demo start api worker
python3 scripts/demo.py "$run/golden" --url "$url" | tee "$run/restarted.json"
cmp "$run/first.json" "$run/restarted.json"
verity_demo stop
```

A silent `cmp` and exit status zero confirm identical receipt IDs, replay status and financial totals. The original project, volume and files remain. In a new shell, re-enter the same values, set `run`, `project`, `VERITY_HTTP_PORT`, `VERITY_CONSOLE_ENABLED` and `url` as before, and redefine `verity_demo` using the retained `release.yml`. Start the existing services. Do not create another project to resume this database.

For a failed startup, inspect `verity_demo ps -a` and `verity_demo logs --tail 40 db migrate api worker` locally. Check the chosen port, project, image and migration exit first. The demo polls readiness for up to two minutes before sending any events. Retry the same golden files after recovery. Each of the other two commands deliberately creates a new payout. Keep a stopped, unmodified 14-event demo for the [restore exercise](EXTERNAL-REPRODUCTION.md#restore-and-roll-back-the-walkthrough). Use a separate fresh project for the optional manual changes below.

### Reverse a synthetic shortfall

After a shortfall write-off, record the current policy version and original journal. In Investigations select Manually resolved, filter and open the payout. As analyst select Shortfall reversal, choose the statement receipt, enter the current policy version and a reason, then propose. Copy the returned proposal ID to the independent reviewer. The reviewer opens the same payout and adjustment, inspects the ID and checks the maker, journal, evidence, amount, policy and reason. Only after review enter a reason and approve. On response loss inspect the same ID before retrying. As auditor find the original in Reverses journal and compare historical exports. A reversal offsets the expense and restores receivables. It does not change the bank amount, release movements or erase the decision. The console currently requires manual ID handoff.

### Allocate a split payment and release ownership

In Payouts find the declaration receipt. In Allocations the analyst enters its UUID, payout reference and current policy version. The bounded search uses exact time and amount with up to six candidates. Check the anchor, candidates and overlapping recommendations. Give the recommendation ID and payout reference to a different reviewer. In Allocations choose Replay recommendation. Check the pinned digest and evidence before approving. Stale and ambiguous records cannot be approved.

As analyst open Approval history using the same IDs. Provide a supporting receipt, current policy and reason to propose release. The reviewer looks up Release proposal using its new ID and payout reference, inspects the evidence and records the release reason. Look up the same ID after an interrupted response. Historical approval remains visible after release. Fresh eligible evidence can trigger automatic matching. The operator must transfer IDs between roles. No financial reversal is implied.

## Extended walkthrough on the local candidate

This retained walkthrough uses the earlier release and its existing harnesses. Compare the [current run](product/verification.md) separately.

Pre-stage the synthetic fixture and reserve separate roles. The automated harness stops each stack, so use the retained checks for a short presentation and the [manifest](RELEASE-CANDIDATE.md) for live reruns. Do not present independent fixtures as one continuous login session.

| Minutes | Demonstration | Evidence to inspect |
| --- | --- | --- |
| 0 to 5 | Follow the five-minute payment and settlement story above. | Show the accepted receipt and duplicate ID, fee and bank lines. |
| 5 to 10 | Trace an accepted receipt from Intake to its payment evidence lifecycle and journal. Then compare the two runs of the golden demo. | Explain which transaction commits before HTTP 202, how the worker claims work, and why HTTP 200 on replay contains the same ID. |
| 10 to 17 | Trace the console actions in verify/console-browser.cjs for discrepancy evidence, a unique recommendation, ambiguity, independent approval, competing approval, release and reacquisition. | Compare the three historical ownership states and the unchanged journal digest. |
| 17 to 21 | Follow the shortfall correction, ledger and historical reporting steps. | Locate the link from compensation to the original journal and show both report cutoffs. |
| 21 to 26 | Use the queue dashboard, storage incident and recovery checks. | Explain why a missing response cannot authorize a new event identity. Separate stopped database readiness from a successful financial retry. |
| 26 to 30 | Compare the 100k workload and tenant pair with the independent verification evidence. | Explain the difference between receipt, prerequisite arrival and completion. Show the limits of same-host tests and identify outstanding reviews. |

For the technical walkthrough, show [the pressure trial](RESEARCH.md#bounded-connection-pressure-at-d6a88b6), then run `python -m verify.governance_mutations docs/evidence/2026-12-14-governance`. Expect two validated exports and ten rejected mutations. These are captured synthetic records. Use the browser fixture for live navigation.
