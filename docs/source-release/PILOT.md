# Amazon India reimbursement to bank · analyst worksheet

**Proposal only.** No participants, permissions or commercial results recorded. Start with synthetic evidence. No connector, account access, live ingestion, payment initiation or automated claim filing.

## Walk the example

A fictional reimbursement R1 credits ₹1,000 in settlement S1. An independently documented ₹20 deduction in the same batch leaves ₹980 payable. Two uniquely linked credits B1 ₹620 and B2 ₹360 account for the full net. Check the reimbursement line, deduction authority, complete batch composition, dates, currency and disbursement references before assigning either movement. If B2 is absent, ₹360 is untraced as of the cutoff. If two batches could own B2, leave ownership unresolved. Neither result proves a loss.

[SET-101](../EXTERNAL-REPRODUCTION.md#start-here) demonstrates the same arithmetic using a processor capture and fee. The reimbursement and deduction above are analyst worksheet entries only. Never encode them as a capture or fee to force a match. Use SET-104 for ambiguity. Record unsupported mappings separately. No claim of native marketplace accounting.

## Discovery and consent

After separate outreach approval, ask the merchant about the last disputed reimbursement, expected payment timing, frequency, cost of investigation, existing reports and the decision still blocked. Ask finance which identifiers survive netting, how they distinguish partial payments from delays, what constitutes proof, who reviews exceptions and what would justify using the process again.

Before any non-synthetic evaluation require separate written owner and participant approval, an agreed purpose, lawful basis, permitted fields, named reviewers, storage location, retention deadline, deletion confirmation and incident contact. Merchant keeps originals and token mapping. Limit any separately authorized offline worksheet to consistent opaque case, batch and bank tokens, relative dates, cutoff, INR minor units, line types and linkage evidence. Exclude names, addresses, order details, bank numbers, free text, raw statements, credentials and screenshots. Treat tokens as sensitive. Use restricted encrypted storage with no public uploads, Git, telemetry, chat or demo entry. Stop, isolate and notify the designated contact on unexpected data. Delete working copies by the agreed deadline. Only synthetic fixtures enter VERITY.

## Compare and decide

1. Agree case selection, cutoff, time target and stop rules before starting. Include complete, missing, split and competing claims. An independent analyst records expected links, amounts and unresolved cases before seeing the assisted review.
2. Time the current workflow and assisted worksheet on the same cases, alternating order. Include preparation, mapping and escalation. Record active minutes per exception separately from elapsed waiting. A second analyst adjudicates disagreements. Leave all real decisions with authorized staff.
3. Report exact agreements / all cases, wrong clearances, missed exceptions, unsupported cases and outstanding paise. Report paired time differences and median when meaningful. Stop on any false clearance, unexplained monetary difference or handling breach. Advance only with all expected outcomes explained, the agreed time benefit, and voluntary repeat use on another cycle. Otherwise document why to revise or stop. Interest alone is insufficient.

### Case log

Copy the [empty case log](pilot-comparison.csv) to a private working directory. Keep the analyst’s expected result sealed until both runs finish. Use one row per case and cutoff. Count all eligible cases, including unsupported ones. An exact agreement requires the same decision, movement links and amount. Record ambiguity explicitly. Never turn an unknown amount into zero. A clearance where the reviewer expected a hold, or a clearance using the wrong movement, triggers the stop rule.

For a synthetic rehearsal, start with R1 above and vary the cutoff. With B2 absent the outstanding amount is 36,000 paise. If B2 is present with two competing owners, log a hold and retain the uncertainty. Do not count the second snapshot as another merchant or another use cycle. Keep paired time differences in minutes (baseline minus assisted), separate waiting time and record the number of comparable pairs. No timings or participant outcomes are supplied.

### Decision for the cycle

| Blank decision record | Reviewer entry |
|---|---|
| Authorization reference, scope, reviewer roles, revision, cutoff | |
| Synthetic case token, expected vs observed links, amounts, decision, confidence | |
| Baseline and assisted minutes, preparation, exception reason, adjudication | |
| Denominators, accuracy, time target vs observed, false clearances, residual exposure | |
| Most confusing step, alternative used, repeat date and observed use | |
| Deletion confirmation, stop / revise / continue, rationale, accountable reviewer | |
