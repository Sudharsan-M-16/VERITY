import {byId, node, group, button, callout, icon, facts, badge, moment} from "./ui.js";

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

export async function operations({api,health,table,openPage,session,signal}) {
  const body = byId("body");
  const controls = byId("tools");
  controls.append(button("Refresh operations",()=>openPage("Operations"),"refresh"));
  let port;
  const [status,queue] = await Promise.allSettled([
    health(signal),
    api("console/admin/queue",{signal,onHeaders:headers=>{port = Number(headers.get("X-Verity-Dashboard-Port"));}})
  ]);
  if (signal.aborted) return;
  const apiState = status.status === "fulfilled" ? status.value : "UNKNOWN";
  const read = queue.status === "fulfilled";
  const when = new Date().toISOString();
  const service = (name,value,info,symbol) => group("panel stack",group("record-title",icon(symbol),node("h2",name)),
    node("strong",value),node("p",info,"muted"));
  body.append(group("task-grid",
    service("Application","API status " + apiState,apiState === "UP" ?
      "The application health endpoint responded." : "Check the service supervisor before retrying.","pulse"),
    service("Tenant queue",read ? "Read succeeded" : "Unavailable",read ?
      "The database returned a snapshot. Compare pending age across refreshes." : "Processing state is unknown. Check database readiness.","source"),
    service("Identity",session.oidc ? "Federated session" : "Local account",
      "This is the current sign-in method. It does not measure provider uptime.","users")));
  if (read) {
    const rows = queue.value;
    table("Tenant worker queue",["Work status","Count","Oldest pending receipt"],
      rows.map(r=>[badge(r.status,true),r.count,r.oldestPendingReceivedAt ? moment(r.oldestPendingReceivedAt) : "—"]));
    body.append(node("p","Requested at " + when + ". Completed rows show past work. An empty or idle queue does not prove a worker is running.","hint"));
    if (rows.some(r=>r.status === "QUARANTINED" && Number(r.count)>0))
      body.append(callout("Quarantined work","Preserve the receipt and review the recorded cause. Do not create replacement events.","error"));
  } else body.append(callout("Could not read the worker queue","Check the application and database from site status. Retry this view after recovery.","error"));

  const guidance = group("panel stack",node("h2","Monitoring and recovery"),
    node("p","Use the site health command to check both API instances, the worker, storage and the identity service. Review pending age, pool pressure and failed work in Grafana. Dashboard access requires separate credentials.","muted"),
    node("p","If work stalls, preserve the evidence and compare receipt status before resubmitting. Do not promote a second writer, discard a volume or restore over the source.","muted"));
  const actions = group("actions",button("Operator guidance",()=>openPage("Help"),"help"));
  if (Number.isInteger(port) && port >= 1024 && port <= 65535 &&
      location.hostname === "127.0.0.1" && location.protocol === "https:") {
    const link = node("a","Open Grafana","control");
    link.href = "https://127.0.0.1:" + port + "/d/verity-operations";
    link.rel = "noopener noreferrer";
    link.target = "_blank";
    link.append(icon("external"));
    link.setAttribute("aria-label","Open Grafana in a new tab");
    actions.prepend(link);
  }
  guidance.append(actions);
  body.append(guidance);
}
