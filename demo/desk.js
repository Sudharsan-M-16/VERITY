"use strict";

// The application owns all financial decisions. Display only the checked paise
// and linkage exported by verify.review_demo, never infer a match in this page.
const byId = id => document.getElementById(id);
const node = (tag, content, cls) => {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (content != null) el.textContent = content;
  return el;
};
function box(cls, ...children) {
  const el = node("div", null, cls);
  el.append(...children);
  return el;
}
function button(label, callback, cls = "outline") {
  const result = node("button", label, cls);
  result.type = "button";
  result.addEventListener("click", callback);
  return result;
}
const number = new Intl.NumberFormat("en-IN");
function money(value) {
  if (value == null) return "Unknown";
  if (!Number.isSafeInteger(value)) throw new Error("Missing exact paise");
  const raw = BigInt(value);
  const paise = raw < 0n ? -raw : raw;
  return (raw < 0n ? "−₹" : "₹") + number.format(paise / 100n) + "." + String(paise % 100n).padStart(2, "0");
}
function title(value) {
  return value[0] + value.slice(1).toLowerCase().replaceAll("_", " ");
}
function badge(word) {
  const tone = ["MATCHED", "DONE"].includes(word) ? "good" :
    ["WAITING", "PENDING"].includes(word) ? "hold" : "attention";
  return node("span", title(word), "badge " + tone);
}
function item(label, value, note = "") {
  const result = box("metric", node("span", label), node("strong", value));
  if (note) result.append(node("span", note, "note"));
  return result;
}
function table(label, headers, rows, columns = []) {
  const grid = node("table");
  grid.append(node("caption", label, "sr"));
  const head = grid.createTHead().insertRow();
  headers.forEach((text, i) => {
    const th = node("th", text, columns.includes(i) ? "num" : "");
    th.scope = "col";
    head.append(th);
  });
  const body = grid.createTBody();
  for (const cells of rows) {
    const tr = body.insertRow();
    cells.forEach((cell, i) => {
      const td = tr.insertCell();
      if (columns.includes(i)) td.className = "num";
      td.append(cell);
    });
  }
  const region = box("scroll", grid);
  region.tabIndex = 0;
  region.setAttribute("role", "region");
  region.setAttribute("aria-label", label);
  return region;
}

let stage = 0;
let filter = "All";
let selected = REVIEW[0].cases[0].payment;
let tab = "Summary";
const sample = () => REVIEW[stage];
const choices = ["All", "Review", "Pending", "Matched"];
const sections = ["Summary", "Evidence", "Journal", "History"];
const feedback = text => { byId("announcement").textContent = text; };
// No posted capture means the raw processor subtotal is not a settlement expectation.
const expectedNet = payout => payout?.grossMinor ? payout.expectedNetMinor : null;
const payoutDelta = payout => expectedNet(payout) == null ? null : payout.deltaMinor;
const rowsFor = entry => entry.receipts.map(key => sample().receipts[key]);
function totals() {
  const snap = sample();
  const payouts = Object.values(snap.payouts);
  const matched = payouts.filter(p => p.status === "MATCHED").length;
  const unassigned = snap.cases.filter(c => c.bucket === "Review").length;
  byId("metrics").replaceChildren(
    item("Bank cash", money(snap.balances.BANK_CASH), "Settlements less returns"),
    item("Processor receivable", money(snap.balances.PROCESSOR_RECEIVABLE), "Net ledger balance"),
    item("Payouts matched", matched + " of " + payouts.length, "Payout decisions only"),
    item("Review needed", unassigned + " of " + snap.cases.length, "Payment or payout exception")
  );
}
function displayStages() {
  byId("stages").replaceChildren(...REVIEW.map((snapshot, index) => {
    const control = button(null, () => {
      stage = index;
      draw("snapshot");
      byId("stages").children[index].focus();
    }, "step");
    control.setAttribute("aria-pressed", String(index === stage));
    control.append(node("span", index + 1), snapshot.name);
    return control;
  }));
}
function matches(entry) {
  const query = byId("search").value.trim().toLowerCase();
  return [entry.payment, entry.payout, ...rowsFor(entry).flatMap(r =>
    [r.sourceEventId, r.sourceRecordId, r.orderRef, r.relatedRecordRef]
  )].some(id => id && id.toLowerCase().includes(query));
}
function pick(ref, view = "Summary") {
  selected = ref;
  tab = view;
  draw("record");
  byId("detail").focus({preventScroll: true});
  byId("detail").scrollIntoView({block: "nearest"});
}
function listRow(entry) {
  const payout = sample().payouts[entry.payout];
  const payment = sample().payments[entry.payment];
  const price = payout ? expectedNet(payout) : payment.expectedMinor;
  const issue = [payment, payout].find(d => d && !["MATCHED","PENDING"].includes(d.status));
  const reason = issue ? title(issue.status) : entry.bucket === "Pending" ? "Incomplete" : "Both agree";
  const control = button(null, () => pick(entry.payment), "record");
  control.setAttribute("aria-pressed", String(entry.payment === selected));
  control.append(
    box("stack", node("strong", entry.payout || entry.payment), node("span", entry.payout ? entry.payment : "No payout", "small")),
    box("stack end", node("strong", money(price)), node("span", payout ? "Expected net" : "Order", "small")),
    box("stack end", badge(entry.bucket.toUpperCase()), node("span", reason, "small"))
  );
  return control;
}
function draw(event) {
  const message = byId("selection");
  message.hidden = true;
  let change = "";
  if (event === "snapshot" || event === "initial") {
    displayStages();
    totals();
    const current = sample().cases.find(c => c.payment === selected);
    if (current && ((!matches(current)) || (filter !== "All" && current.bucket !== filter))) {
      resetFilters();
      change = "Filters cleared to keep " + selected + " in view at this snapshot. ";
      message.textContent = change;
      message.hidden = false;
    }
  }
  const eligible = sample().cases.filter(matches);
  const entries = eligible.filter(c => filter === "All" || c.bucket === filter);
  if (!entries.some(c => c.payment === selected)) selected = entries[0]?.payment;
  byId("filters").replaceChildren(...choices.map(word => {
    const count = eligible.filter(c => word === "All" || c.bucket === word).length;
    const control = button(word + " " + count, () => {
      filter = word;
      draw("filter");
      byId("filters").children[choices.indexOf(filter)].focus();
    }, "filter");
    control.setAttribute("aria-pressed", String(filter === word));
    return control;
  }));
  byId("hit-count").textContent = entries.length + " of " + sample().cases.length + " shown";
  const list = byId("results");
  if (!entries.length) {
    list.replaceChildren(box("empty", node("p", "No records match your search and filter."), button("Clear filters", () => {
      resetFilters();
      draw("filter");
      byId("search").focus();
    })));
    byId("detail").replaceChildren(box("empty", node("h2", "No record selected"),
      node("p", "Try a shorter reference or choose another filter. Snapshot totals include all records.")));
  } else {
    list.replaceChildren(...entries.map(listRow));
    details(entries.find(c => c.payment === selected));
  }
  if (event !== "initial") feedback(change + sample().name + ". " + entries.length + " records." + (selected ? " Showing " + selected : ""));
}
function resetFilters() {
  byId("search").value = "";
  filter = "All";
}
function details(entry) {
  const payment = sample().payments[entry.payment];
  const payout = sample().payouts[entry.payout];
  const back = button("← Back to records", () => {
    byId("results").querySelector('[aria-pressed="true"]').focus();
  }, "back");
  const nav = box("tabs");
  nav.setAttribute("role", "group");
  nav.setAttribute("aria-label", "Record views");
  const body = box("body");
  const heading = box("heading", node("h2", entry.payout || entry.payment),
    node("span", entry.payout ? entry.payment : "No payout evidence", "small"));
  byId("detail").replaceChildren(back, box("row detail-head", heading, badge(entry.bucket.toUpperCase())), nav, body);
  const render = () => {
    [...nav.children].forEach((control, index) => control.setAttribute("aria-pressed", String(sections[index] === tab)));
    body.replaceChildren();
    if (tab === "Summary") summary(body, payment, payout, entry);
    if (tab === "Evidence") sources(body, entry);
    if (tab === "Journal") postings(body, entry);
    if (tab === "History") historyView(body, entry);
  };
  for (const name of sections) {
    nav.append(button(name, () => {
      tab = name;
      render();
      feedback(name + " for " + entry.payment);
    }, "tab"));
  }
  render();
}

// Narrative explains the fixed training evidence. Never substitute it for a decision.
const reasons = {
  EXACT_PAYMENT_REFERENCE_AGREES: "The order and capture agree.",
  EXPLICIT_PAYOUT_NET_AGREES: "Declared net, processor movements and attributed bank evidence agree.",
  CAPTURE_AMOUNT_DIFFERS: "The capture differs from the order. Request the processor’s capture evidence.",
  BANK_NET_DIFFERS: "The bank total differs from the processor net. Check returns and the settlement advice.",
  BANK_WINDOW_CLOSED: "The statement window closed without a credit. Check the next statement before resolving.",
  MULTIPLE_BANK_SETTLEMENTS: "The credits lack an explicit link to this declaration. An equal total alone cannot assign ownership.",
  NO_DECLARATION: "The processor has not supplied a payout declaration. No bank match is confirmed.",
  UNPROCESSED_EVIDENCE: "Processing is waiting for a referenced parent. The child has no ledger effect yet.",
  REFUND_AND_DISPUTE_EXCEED_CAPTURE: "Refunds and outstanding dispute debits exceed the capture. Trace the linked reversals before closing.",
  PROCESSOR_WINDOW_CLOSED: "The processor window closed without a capture. Ask for the missing processor record.",
  ECONOMIC_CONFLICT: "A second delivery for the same business record disagrees with the first. The conflicting effect is quarantined.",
  INVALID_LIFECYCLE: "The refund exceeds its capture. The invalid movement is quarantined and has no journal."
};
function summary(body, payment, payout, entry) {
  const steps = [
    ["Order", payment.expectedMinor], ["Captured", payment.observedMinor],
    ["Expected net", expectedNet(payout)], ["Bank net", payout?.observedNetMinor]
  ];
  body.append(box("flow", ...steps.map(([name, amount]) => item(name, money(amount)))));
  for (const [name, head] of [["Payment", payment], ["Payout", payout]]) {
    if (!head) continue;
    const block = box("decision",
      box("row", box("heading", node("h3", name), badge(head.status)),
        node("span", "Rule " + head.ruleVersion, "small")),
      node("p", reasons[head.reason] || title(head.reason))
    );
    const delta = name === "Payment" ? "Capture less order" : "Bank less expected";
    block.append(line(delta, money(name === "Payment" ? head.deltaMinor : payoutDelta(head))));
    if (head.excessDebitMinor != null) block.append(line("Debits above capture", money(head.excessDebitMinor)));
    if (name === "Payout") block.append(line("Declared by processor", money(head.declaredNetMinor)));
    body.append(block);
  }
  if (!payout) body.append(node("p", "No settlement reference has arrived.", "note"));
  if (payout) {
    const movement = box("breakdown", node("h3", "Processor breakdown"));
    movement.append(line("Gross captures", money(payout.grossMinor)));
    for (const [label, key] of [["Less processing fees", "feeMinor"], ["Less refunds", "refundMinor"],
      ["Less dispute debits", "chargebackMinor"], ["Plus dispute reversals", "chargebackReversalMinor"]]) {
      if (payout[key]) movement.append(line(label, money(payout[key])));
    }
    movement.append(line(payout.grossMinor ? "Expected net" : "Posted subtotal", money(payout.expectedNetMinor), "total"));
    const bank = box("breakdown", node("h3", "Bank movements"));
    const sources = rowsFor(entry).filter(r => ["BANK_SETTLEMENT","BANK_REVERSAL"].includes(r.eventType));
    if (!sources.length) bank.append(node("p", "No bank movements at this snapshot.", "small"));
    for (const source of sources) {
      bank.append(line(source.sourceRecordId, money(source.amountMinor)));
      bank.append(node("span", source.relatedRecordRef ? "Linked to " + source.relatedRecordRef :
        "No declaration link", "small"));
    }
    bank.append(line("Attributed bank net", money(payout.observedNetMinor), "total"));
    body.append(box("duo", movement, bank));
  }
  body.append(node("p", "Unknown means missing or unattributed evidence. Differences are separate comparisons and should not be added.", "note"));
}
function line(name, value, cls = "") {
  return box("row line " + cls, node("span", name), node("strong", value));
}
const time = value => value.slice(0, 10) + " " + value.slice(11, 19) + " UTC";
function sources(body, entry) {
  body.append(node("p", "Source times describe the events. A later snapshot can include older evidence. HTTP codes show delivery outcomes.", "note"));
  for (const source of rowsFor(entry).sort((a,b) => a.occurredAt.localeCompare(b.occurredAt))) {
    const block = box("source", box("row", node("h3", title(source.eventType)), node("strong", money(source.amountMinor))),
      node("p", title(source.source) + " · " + time(source.occurredAt), "small"),
      line("Source event", source.sourceEventId), line("Source record", source.sourceRecordId));
    if (source.relatedRecordRef) block.append(line("References", source.relatedRecordRef));
    if (source.orderRef) block.append(line("Order reference", source.orderRef));
    if (source.owner) block.append(line("Current payout owner", source.owner));
    if (source.journal) block.append(line("Journal effect", source.journal));
    block.append(box("heading", badge(source.status), node("span", source.reason ? title(source.reason) : "Recognized", "small")));
    for (const [code, status, amount] of source.delivery) {
      block.append(node("p", code + " · " + title(status) + " · " + money(amount), "note"));
    }
    body.append(block);
  }
}
function postings(body, entry) {
  body.append(node("p", "Each entry shows a positive magnitude on the debit and credit sides. Returns reference the entry they reverse.", "note"));
  const entries = rowsFor(entry).filter(s => s.journal);
  if (!entries.length) body.append(node("h3", "No posted entries at this snapshot"));
  for (const source of entries) {
    const journal = sample().journals[source.journal];
    const head = box("entry", node("h3", title(source.eventType) + " · " + source.sourceEventId),
      node("p", source.journal + " · " + time(journal.effective), "small"));
    if (journal.reverses) head.append(node("p", "Reversal of " + journal.reverses, "note"));
    head.append(table(source.journal, ["Account", "Debit", "Credit"], journal.lines.map(([account, side, value]) =>
      [title(account), side === "DEBIT" ? money(value) : "—", side === "CREDIT" ? money(value) : "—"]), [1, 2]));
    body.append(head);
  }
}
function historyView(body, entry) {
  body.append(node("p", "Decisions at the end of each replay stage through the selected snapshot. Intermediate decisions are omitted.", "note"));
  REVIEW.slice(0, stage + 1).forEach((snap, i) => {
    const original = snap.cases.find(c => c.payment === entry.payment);
    const payment = snap.payments[original.payment], payout = snap.payouts[original.payout];
    const block = box("entry", node("h3", (i + 1) + " · " + snap.name));
    for (const head of [payment, payout].filter(Boolean)) {
      block.append(node("p", (head === payment ? original.payment : original.payout) + " · " + title(head.status)
        + " · " + title(head.reason) + " · Rule " + head.ruleVersion));
    }
    if (payment.excessDebitMinor != null) block.append(line("Debits above capture", money(payment.excessDebitMinor)));
    if (i < stage) block.append(button("Inspect snapshot " + (i + 1), () => visit(i, original.payment, "Evidence")));
    body.append(block);
  });
}
function visit(index, ref, section = "Summary") {
  stage = index;
  resetFilters();
  totals();
  displayStages();
  byId("modal").close();
  pick(ref, section);
}

function modal(label, ...children) {
  byId("dialog-title").textContent = label;
  byId("contents").replaceChildren(...children);
  byId("modal").showModal();
  byId("modal").scrollTop = 0;
}
function guide() {
  const examples = [
    ["Trace a split", "Find the declaration shared by both credits in SET-101, then compare SET-104 without those links.", 0, "PAY-101", "Summary"],
    ["Find two differences", "Compare order to capture and expected net to bank separately for SET-102.", 0, "PAY-102", "Summary"],
    ["Review an ambiguous total", "SET-104 has two candidate credits. Check what is missing before assigning either one.", 0, "PAY-104", "Evidence"],
    ["Follow a late credit", "See SET-103 move from missing bank evidence to a confirmed settlement.", 1, "PAY-103", "History"],
    ["Investigate a disputed debit", "A full refund and dispute both post. Check how two linked returns clear the exposure on PAY-105.", 2, "PAY-105", "History"],
    ["Check duplicate deliveries", "Inspect the accepted, duplicate and conflicting amounts for cap-107. Only one capture posts.", 0, "PAY-107", "Evidence"],
    ["Check a reversal", "Trace the bank return on SET-107 to the original cash journal.", 1, "PAY-107", "Journal"]
  ];
  modal("Walk through a close",
    node("p", "Start anywhere. Each task opens an exact record and snapshot. Use Evidence for source records, Journal for entries and History for changes."),
    ...examples.map(([label, text, index, payment, section]) =>
      box("task", button(label + " →", () => visit(index, payment, section), "link"), node("p", text))),
    node("h3", "Reading the queue"),
    node("p", "Review means at least one decision has a discrepancy. Pending means incomplete evidence with no exception. Matched requires both payment and payout agreement. These group labels do not change ownership or approve a decision."),
    node("p", "All figures are synthetic INR. One rupee equals 100 paise. This offline replay cannot ingest files, change a ledger, sign in or approve proposals. The full VERITY application performs live review and posting.")
  );
}

function exportCsv() {
  const snap = sample();
  const rows = [["snapshot", "payment", "payout", "currency", "order_paise", "capture_paise", "payment_status",
    "payment_reason", "excess_debit_paise", "gross_paise", "fee_paise", "refund_paise", "dispute_paise",
    "returned_dispute_paise", "expected_net_paise", "declared_net_paise", "bank_net_paise", "delta_paise",
    "payout_status", "payout_reason", "source_events", "processor_subtotal_paise"]];
  for (const item of snap.cases) {
    const pay = snap.payments[item.payment], out = snap.payouts[item.payout];
    rows.push([snap.name, item.payment, item.payout, "INR", pay.expectedMinor, pay.observedMinor, pay.status,
      pay.reason, pay.excessDebitMinor, out?.grossMinor, out?.feeMinor, out?.refundMinor, out?.chargebackMinor,
      out?.chargebackReversalMinor, expectedNet(out), out?.declaredNetMinor, out?.observedNetMinor,
      payoutDelta(out), out?.status, out?.reason, item.receipts.join(" "), out?.expectedNetMinor]);
  }
  const cell = value => {
    if (value == null) return "";
    if (typeof value === "number" && Number.isSafeInteger(value)) return String(value);
    const text = String(value);
    const safe = /^\s*[+@=-]/.test(text) ? "'" + text : text;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const csv = rows.map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob([csv], {type:"text/csv;charset=utf-8"}));
  const link = node("a");
  link.href = url;
  link.download = "verity-synthetic-snapshot-" + (stage + 1) + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function report() {
  const snap = sample();
  const rows = snap.cases.map(c => {
    const p = snap.payments[c.payment], s = snap.payouts[c.payout];
    return [button(c.payment, () => visit(stage, c.payment), "link"), title(p.status), c.payout || "—",
      money(expectedNet(s)), money(s?.observedNetMinor), s ? title(s.status) : "No evidence"];
  });
  modal("Snapshot report",
    node("p", snap.name + " · All records · Synthetic INR", "eyebrow"),
    node("p", Object.keys(snap.receipts).length + " distinct receipts · " + Object.keys(snap.journals).length
      + " journals · " + Object.keys(snap.owners).length + " assigned movements"),
    table("All payment and payout decisions", ["Payment", "Payment result", "Payout", "Expected", "Bank", "Payout result"], rows, [3, 4]),
    box("duo", item("Total debits", money(snap.debitMinor)), item("Total credits", money(snap.creditMinor))),
    node("h3", "Net account balances"),
    node("p", "Debits are positive. Credits are negative. Unknown amounts are blank in the CSV. A zero means the amount is known.", "note"),
    ...Object.entries(snap.balances).map(([account, net]) => line(title(account), money(net))),
    button("Export all decisions · CSV in paise", exportCsv, "primary"),
    node("p", "Includes IDs, reasons and raw processor subtotals. Without a posted capture the expected amount is unknown, even if the raw subtotal is zero.", "note")
  );
}
byId("guide").addEventListener("click", guide);
byId("report").addEventListener("click", report);
byId("close").addEventListener("click", () => byId("modal").close());
byId("search").addEventListener("input", () => draw("search"));
draw("initial");
byId("workspace").hidden = false;
byId("loading").hidden = true;
