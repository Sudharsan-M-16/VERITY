# Run the Enterprise console locally

Use PowerShell 7, Fedora WSL with Docker Compose, Node.js and Microsoft Edge. For ordinary business workflows on fa79a57 follow the [pinned browser and monitoring fixture](../EXTERNAL-REPRODUCTION.md#business-browser-and-monitoring) after installing the dependency below. The second command is the separate full console gate.

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.66.0/24 -HttpPort 58170
```

Choose an unused subnet and loopback port when needed. The script generates credentials and starts a separate Compose project. It tests the console, checks SQL invariants, saves evidence under `.local`, and stops the project.

Follow the [interactive demo](../DEMO.md#walkthrough-setup) for the exact environment, port and startup commands. The example enables the opt-in console on port 58541. The Compose default, if no port is supplied, is 8080. Use the printed URL. Use synthetic data. The console accepts the OMEGA single-event JSON contract when compatibility ingestion is enabled.

The console stores its Basic authorization value in page memory. Signing out clears the value and displayed data. Reloading requires another sign-in. Explicit authorization headers, same-origin requests, the content security policy, and text-only rendering limit exposure. The current credentials are for a loopback demonstration. OIDC, browser session lifecycle, and live identity management belong to V21. Report downloads pin the server cutoff. The browser checks the CSV bytes against the preview fingerprint and asks for a refresh if an intervening commit changed them. Payment and payout details show exact INR and the signed difference. Evidence and journal columns marked minor remain in paise. Use the receipt and recorded timestamps to explain late evidence.

The administrator can inspect configured local accounts, check the tenant's queue, and revoke an existing signing key. Key inventory returns the key ID, source, and revocation status. Configure new key IDs and overlapping rotations through the existing protected startup configuration. [Signed source configuration](../adr/0013-signed-ingestion.md)

In **Reconciliation runs**, choose recorded review or raw-evidence recomputation. Enter a reference, a bounded window, or both. For recomputation, provide the policy version. An analyst can cancel a nonterminal run. An administrator can recover a failed run from its original snapshot. Use **Operator audit** to see tenant-scoped notes, proposals, verdicts, and signing-key revocations.

Look up a payment or payout to open its evidence lifecycle. The timeline orders receipt transitions by durable audit ID. The occurred time comes from the source event, and the recorded time comes from VERITY.

## Owner exercise

Submit an order of 100 paise and capture of 90 paise using separate source records. Predict the discrepancy and both entries in the posted journal. Sign in as the analyst, attach evidence, and submit a proposal. Try the review as the analyst through the API and record the denial. Use the reviewer to approve, then export the auditor report. Explain why the proposal and approval change the case history while the receivable and revenue remain 90 paise. Record your own outcome and compare it with the browser fixture. Owner completion is pending.

## Allocation handoff

Follow the [split and release exercise](../DEMO.md#allocate-a-split-payment-and-release-ownership). Reviewers must check payout, UUID, amount, policy and evidence before submitting. An overlap indicates another recommendation shares evidence. It does not prove that either one is approved. On conflict, reopen Approval history or Release proposal before acting. A historical approval can still be present when its ownership has ended. Use a historical matches query at the relevant cutoff to distinguish these states.
