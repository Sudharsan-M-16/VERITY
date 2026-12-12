# Run the Enterprise console locally

Use Windows PowerShell, Fedora WSL with Docker Compose, Node.js, and Microsoft Edge. From the repository root, run the disposable browser gate.

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.66.0/24 -HttpPort 58170
```

Choose an unused subnet and loopback port when needed. The script generates credentials and starts a separate Compose project. It tests the console, checks SQL invariants, saves evidence under `.local`, and stops the project.

For interactive use, use the [local Compose demo](../../README.md#local-compose-demo). Put `VERITY_CONSOLE_ENABLED=true` in the untracked local Compose environment before starting the project. Set distinct local passwords for `ingestor`, `auditor`, `analyst`, and `reviewer` using the names in `.env.example`. Open `http://127.0.0.1:8080/console/index.html`. Use synthetic data. The console accepts the OMEGA single-event JSON contract when compatibility ingestion is enabled.

The console stores its Basic authorization value in page memory. Signing out clears the value and displayed data. Reloading requires another sign-in. Explicit authorization headers, same-origin requests, the content security policy, and text-only rendering limit exposure. The current credentials are for a loopback demonstration. OIDC, browser session lifecycle, and live identity management belong to V21. Report downloads pin the server's cutoff and use a separate snapshot for CSV.

The administrator can inspect configured local accounts, check the tenant's queue, and revoke an existing signing key. Key inventory returns the key ID, source, and revocation status. Configure new key IDs and overlapping rotations through the existing protected startup configuration. [Signed source configuration](../adr/0013-signed-ingestion.md)

In **Reconciliation runs**, choose recorded review or raw-evidence recomputation. Enter a reference, a bounded window, or both. For recomputation, provide the policy version. An analyst can cancel a nonterminal run. An administrator can recover a failed run from its original snapshot. Use **Operator audit** to see tenant-scoped notes, proposals, verdicts, and signing-key revocations.

Look up a payment or payout to open its evidence lifecycle. The timeline orders receipt transitions by durable audit ID. The occurred time comes from the source event, and the recorded time comes from VERITY.

## Owner exercise

Submit an order of 100 paise and capture of 90 paise using separate source records. Predict the discrepancy and both entries in the posted journal. Sign in as the analyst, attach evidence, and submit a proposal. Try the review as the analyst through the API and record the denial. Use the reviewer to approve, then export the auditor report. Explain why the proposal and approval change the case history while the receivable and revenue remain 90 paise. Record your own outcome and compare it with the browser fixture. Owner completion is pending.

## Allocation handoff

Follow the [split and release exercise](../DEMO.md#allocate-a-split-payment-and-release-ownership). Reviewers must check payout, UUID, amount, policy and evidence before submitting. An overlap indicates another recommendation shares evidence. It does not prove that either one is approved. On conflict, reopen Approval history or Release proposal before acting. A historical approval can still be present when its ownership has ended. Use a historical matches query at the relevant cutoff to distinguish these states.
