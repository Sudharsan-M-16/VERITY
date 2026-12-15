import {node, group, button, callout, icon, facts} from "./ui.js";

const tasks = [
  ["Transactions", "swap", "Follow a payment",
    "Enter the start of a reference. Select a row to compare the merchant order with processor evidence and trace the original receipts."],
  ["Settlements", "bank", "Explain a difference",
    "Start with the expected net, then check the bank amount. Inspect each receipt before treating a missing movement as a shortfall."],
  ["Investigations", "folder", "Work an exception",
    "Read the latest decision and its reason. Check prior versions. If you are the maker, leave a note or propose a supported resolution."],
  ["Approvals", "approved", "Check a proposal",
    "Review the maker’s reason, the pinned version and current evidence. Return to the queue after a conflict. Never approve your own proposal."],
  ["Ledger", "book", "Follow the posting",
    "Match the receipt or adjustment to its journal. Check the debit and credit accounts and follow any linked compensation."],
  ["Reports", "report", "Export a snapshot",
    "Use a UTC cutoff. Check the recorded time, source counts and account balances before downloading the matching CSV."],
  ["Administration", "users", "Check operator access",
    "Verify the tenant and subject against the approved operator record. Authentication and MFA enrollment stay with the identity provider."],
  ["Operations", "pulse", "Review the queue",
    "Check the age of pending receipts. If it grows across refreshes, use the operator dashboard and follow the recovery runbook."],
  ["Intake", "receipt", "Trace an event",
    "Submit one synthetic event, keep its receipt ID and check processing. Acceptance precedes posting and reconciliation."]
];

export function guide(parent, available, openPage) {
  const links = group("task-grid");
  for (const [key,symbol,title,copy] of tasks) {
    if (!available.includes(key)) continue;
    links.append(group("panel task",icon(symbol),node("h3",title),node("p",copy),
      button(key, () => openPage(key), "arrow", "link")));
  }
  parent.append(node("h2","Start with a task"), links,
    group("panel stack",node("h2","Reading the evidence"),
      facts([
        ["Receipt","Durable acceptance of a source record. Check processing separately."],
        ["Approval","A second operator’s recorded decision on the maker’s proposal."],
        ["Pending","A required observation has not yet been recorded. Unknown is different from zero."],
        ["Matched","The evidence satisfies the active matching rule."],
        ["Ambiguous","More than one allocation may fit. A recommendation alone does not transfer ownership."],
        ["Delta","Observed amount less the expected amount. A negative delta is a shortfall."],
        ["Minor units","100 paise equals ₹1.00. Times are shown in UTC. Hover over a timestamp for the original value."],
        ["Cutoff","A snapshot can only include evidence visible by the selected instant."]
      ],"glossary")),
    callout("Interrupted or out of date?",
      "Reopen the workspace and check the latest receipt or decision first. If the outcome is uncertain, do not submit a second instruction. Contact your operator with the reference and UTC time."));
}
