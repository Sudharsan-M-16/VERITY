import {UserMessage, byId, node, group, icon, button, callout, moment, amount, exactJson, human, badge, inr, facts, dialog} from "./ui.js";
import {shell} from "./shell.js";
import {insights} from "./insights.js";
import {records, reasoning, disclosure} from "./records.js";
import {guide, operations} from "./workspace.js";

const body = byId("body");
const notice = byId("notice");
const layout = shell(openPage);
const requestHeaders = {"X-Requested-With":"XMLHttpRequest"};
let session;
let controller;
let investigationRead;
let currentCaseFilter;
let currentOperation;

function say(text, error = false) {
  notice.textContent = text;
  const loading = text === "Loading…" || text === "Checking the sign-in method…";
  if (text && !loading) {
    const dismiss = button("", () => { say(""); (session?.roles ? byId("heading") : byId("login").querySelector("a:not([hidden]),form:not([hidden]) input,button:not([hidden])"))?.focus(); }, "close", "icon-only");
    dismiss.setAttribute("aria-label","Dismiss message");
    notice.replaceChildren(node("span", text), dismiss);
  }
  notice.classList.toggle("loading", loading);
  notice.classList.toggle("error", error);
}

async function api(path, {data, raw, csv = false, signal, idempotencyKey, onHeaders} = {}) {
  const headers = {...requestHeaders, "Content-Type": "application/json"};
  if (session.authorization) headers.Authorization = session.authorization;
  if (session.csrfToken) headers["X-CSRF-TOKEN"] = session.csrfToken;
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  const response = await fetch("/api/v1/" + path, {
    credentials: session.oidc ? "same-origin" : "omit", cache: "no-store", redirect: "error", signal,
    method: data === undefined && raw === undefined ? "GET" : "POST",
    headers,
    body: raw ?? JSON.stringify(data)
  }).catch(error => {
    if (signal?.aborted) throw error;
    throw new UserMessage("Connection failed. Check the service, then try again.");
  });
  if (!response.ok) {
    if ((response.status === 401 || response.status === 403) && session?.roles && !signal?.aborted) {
      const text = response.status === 403 ? "Permission denied for this operation." : "Sign-in failed. Check the credentials.";
      clearSession(text, true);
      byId("entry-note").textContent = "Your session expired or access changed. Sign in again with an active account.";
    }
    const message = {400: "Check the submitted values.", 401: "Sign-in failed. Check the credentials.",
      403: "Permission denied for this operation.", 404: "No record found in this tenant.",
      409: "Evidence or workflow state changed. Reload before trying again.",
      422: "The request is outside the supported range. Check the values or narrow the scope.",
      503: "The service is unavailable. Try again after recovery."}[response.status];
    throw new UserMessage(message ?? `Request failed (HTTP ${response.status}).`);
  }
  onHeaders?.(response.headers);
  if (response.status === 204) return null;
  return csv ? response.blob() : exactJson(await response.text());
}

async function perform(operation, trigger) {
  const signal = controller.signal;
  const ticket = Symbol();
  currentOperation = ticket;
  byId("view").setAttribute("aria-busy","true");
  say("Loading…");
  try {
    // Let a detail view capture the trigger before disabling moves focus.
    const pending = operation(signal);
    if (trigger) trigger.disabled = true;
    await pending;
    if (ticket === currentOperation && !signal.aborted && notice.textContent === "Loading…") say("");
  } catch (error) {
    if (!signal.aborted && ticket === currentOperation && error.name !== "AbortError") {
      say(error instanceof UserMessage ? error.message :
        error instanceof SyntaxError ? "The response was unreadable. Refresh the view or contact operations." :
          "Could not complete this action. Reopen the workspace and check the recorded outcome.", true);
      if (session?.roles && !body.childElementCount) {
        body.append(button("Reload workspace", () => openPage(byId("heading").textContent), "refresh"));
      }
    }
  } finally {
    if (ticket === currentOperation) byId("view").setAttribute("aria-busy","false");
    if (trigger) trigger.disabled = false;
  }
}

function action(label, handler, symbol, style = "") {
  const button = node("button", label, style);
  if (symbol) button.prepend(icon(symbol));
  button.type = "button";
  button.onclick = () => perform(handler, button);
  return button;
}

function form(fields, label, submit) {
  const element = node("form");
  for (const [name, caption, options = {}] of fields) {
    const wrapper = node("label", caption);
    const field = node(options.choices ? "select" : options.multiline ? "textarea" : "input");
    field.name = name;
    if (options.secret) {
      field.type = "password";
      field.autocomplete = "off";
    }
    field.setAttribute("aria-label", caption);
    field.required = options.required !== false;
    if (options.type) field.type = options.type;
    if (options.placeholder) field.placeholder = options.placeholder;
    if (options.max) field.maxLength = options.max;
    if (options.choices) {
      for (const [value, text] of options.choices) {
        const option = node("option", text);
        option.value = value;
        field.append(option);
      }
    }
    if (options.initial != null) field.value = options.initial;
    wrapper.append(field);
    element.append(wrapper);
  }
  const button = node("button", label, "primary");
  element.append(button);
  element.onsubmit = event => {
    event.preventDefault();
    if (button.disabled) return;
    const values = Object.fromEntries(new FormData(element));
    perform(signal => submit(values, signal, element), button);
  };
  return element;
}

function table(title, columns, rows, parent = body) {
  const block = group("table-block", node("h2",title));
  parent.append(block);
  if (!rows.length) {
    block.append(group("empty",icon("search"),node("p","No records found."),
      node("p","Check the current filters or return when records are available.", "hint")));
    return block;
  }
  const box = node("div");
  box.className = "table-wrap";
  box.tabIndex = 0;
  box.setAttribute("role", "region");
  box.setAttribute("aria-label", title + " table scroll area");
  const grid = node("table");
  grid.setAttribute("aria-label", title);
  const headers = node("tr");
  const right = columns.map((label,i) => rows.some(row => row[i]?.classList?.contains("money"))
    || /\(minor|^Exact paise$|^Count$|^Received$|^Completed$|^Pending$|^Quarantined$/.test(label));
  columns.forEach((label,i) => {
    const cell = node("th", label);
    cell.scope = "col";
    if (right[i]) cell.className = "numeric";
    headers.append(cell);
  });
  const head = node("thead");
  head.append(headers);
  grid.append(head);
  const content = node("tbody");
  rows.forEach(row => {
    const tr = node("tr");
    row.forEach((value,i) => {
      const cell = node("td", null, right[i] ? "numeric" : "");
      cell.append(value instanceof Node ? value : String(value ?? "—"));
      if (!right[i] && !cell.querySelector("time,.badge") && cell.textContent.length>20)
        cell.classList.add("long-value");
      if (typeof value==="string" && value.length<=20 && !value.includes(" "))
        cell.classList.add("compact-value");
      tr.append(cell);
    });
    content.append(tr);
  });
  grid.append(content);
  box.append(grid);
  block.append(box);
  return block;
}

const encoded = encodeURIComponent;
const has = (...roles) => roles.some(role => session?.roles?.includes(role));
const params = entries => new URLSearchParams(entries).toString();
const paymentPath = ref => "payments/" + encoded(ref) + "/investigation/";

// Present recorded values first. Keep the complete response available for inspection.
function summaryCard(parent, title, entries, record) {
  const card = group("panel stack",node("h2",title),facts(entries),disclosure("View complete record",record));
  parent.append(card);
  return card;
}

function policyCard(result, data, title="Policy") {
  summaryCard(result,title,[
    ["Version",data.version],["Bank candidate limit",data.maxBankCandidates ?? "No configured limit"],
    ["Published by",data.publishedBy],["Published",moment(data.publishedAt)],
    ["Preview payout",data.previewPayoutRef],["Preview cutoff",moment(data.previewAsOf)],
    ["Preview digest",data.previewDigest]
  ],data);
}

const pageSize = 25;

function focusHeading(result) {
  const heading = result.querySelector("h2");
  heading.tabIndex = -1;
  heading.focus();
}

function pageCollection(parent, title, path, cursorKey, columns, asRow, query = {}, beforeMove = () => {}) {
  const result = node("div");
  parent.append(result);
  let generation = 0;
  async function load(cursor, signal, moveFocus = true) {
    if (moveFocus) beforeMove();
    const request = ++generation;
    const rows = await api(path + "?" + params({...query, ...cursor, limit: pageSize + 1}), {signal});
    if (signal.aborted || request !== generation || !result.isConnected) return;
    result.replaceChildren();
    const block = table(title, columns, rows.slice(0, pageSize).map(asRow), result);
    const pager = group("pager");
    if (Object.keys(cursor).length) pager.append(action("First page", next => load({}, next), "back"));
    if (rows.length > pageSize) {
      const last = rows[pageSize - 1];
      const nextCursor = typeof cursorKey === "function" ? cursorKey(last) : {after: last[cursorKey]};
      pager.append(action("Next page", next => load(nextCursor, next), "next"));
    }
    if (pager.childElementCount) {
      pager.prepend(node("span","Showing " + Math.min(rows.length,pageSize) + (rows.length > pageSize ? " · More available" : " · Last page")));
      block.append(pager);
    }
    if (moveFocus) focusHeading(result);
  }
  return load({}, controller.signal, false);
}

// Several buttons can update the same detail panel. A slow earlier selection
// must not replace a newer selection or reappear after the filter changes.
function selection(panel) {
  let pending;
  function clear() {
    pending?.abort();
    panel.replaceChildren();
  }
  async function show(path, signal, render) {
    clear();
    pending = new AbortController();
    const current = AbortSignal.any([signal, pending.signal]);
    try {
      const data = await api(path, {signal: current});
      if (!current.aborted) await render(data);
    } catch (error) {
      if (!current.aborted) throw error;
    }
  }
  return {clear, show};
}

function lookup(label, path, render) {
  const result = node("div");
  body.append(form([["ref", "Reference", {max: 150}]], "Find " + label.toLowerCase(), async ({ref}, signal) => {
    result.replaceChildren();
    const data = await api(path + encoded(ref.trim()), {signal});
    if (!signal.aborted) await render(result, data, ref.trim());
  }), result);
}

async function investigation(caseId, signal) {
  // Keep the previous screen until the selected case is available. A second
  // selection must cancel the first read, even within the same screen.
  investigationRead?.abort();
  investigationRead = new AbortController();
  signal = AbortSignal.any([signal, investigationRead.signal]);
  const result = node("div");
  // A lookahead distinguishes a complete 25-row history from an older page.
  const route = "cases/" + encoded(caseId);
  const detail = await api(route + "?limit=26", {signal});
  if (signal.aborted) return;
  const filters = byId("case-filter");
  const query = filters ? Object.fromEntries(new FormData(filters)) : currentCaseFilter;
  currentCaseFilter = query;
  const approvals = byId("view").dataset.route === "Approvals";
  const back = approvals ? button("Back to approvals",()=>openPage("Approvals"),"back") :
    button("Back to investigations",()=>openPage("Investigations",{query}),"back");
  const ref = detail.scope === "PAYMENT" ? caseId.slice("payment:".length) : caseId;
  const record = detail.scope === "PAYMENT" ? "Transactions" : "Settlements";
  const actions = group("actions",back,button("View source record",()=>openPage(record,{ref}),"receipt"));
  if (has("AUDITOR")) actions.append(button("Review operator activity",()=>openPage("Operator audit"),"history"));
  if (has("REVIEWER") && !approvals) actions.append(button("Open approvals",()=>openPage("Approvals"),"approved"));
  body.replaceChildren(actions, result);
  const heading = node("h2", caseId);
  heading.tabIndex = -1;
  result.append(heading);
  heading.focus();
  result.className = "stack";
  const history = group("stack");
  const governance = group("stack");
  const summary = group("panel stack");
  summary.append(callout("Earlier evidence","Load remaining history before reviewing a proposal. The current version has not yet been reached."));
  result.append(summary,history,governance);
  let latest;
  function displayHistory(page, previous) {
    const entries = page.slice(0, 25);
    const section = node("section");
    section.tabIndex = -1;
    section.setAttribute("aria-label", "Decision history from version " + entries[0].version);
    table("Decision history", ["Version", "Status", "Reason", "Rule", "Currency", "Expected (minor)",
      "Observed (minor)", "Delta (minor)", "Recorded at"], entries.map(row =>
      [row.version, row.caseStatus, row.reason, row.ruleVersion, row.currency, row.expectedMinor ?? row.expectedNetMinor,
        row.observedMinor ?? row.observedNetMinor, row.deltaMinor, moment(row.decidedAt)]), section);
    entries.forEach(row => {
      const evidence = node("details");
      evidence.append(node("summary", "Source evidence for version " + row.version),
        node("pre", JSON.stringify(row.sourceEvidence, null, 2)));
      section.append(evidence);
    });
    if (page.length > 25) {
      const cursor = entries.at(-1).version;
      const more = action("More history", async next => {
        const response = await api(route + "?" + params({limit: 26, after: cursor}), {signal: next});
        if (next.aborted || !more.isConnected) return;
        if (!response.history.length || response.history[0].version !== page[25].version) {
          throw new UserMessage("History changed. Reopen this investigation.");
        }
        displayHistory(response.history, more);
      });
      section.append(more);
    } else {
      latest = entries.at(-1);
      const expected = latest.expectedMinor ?? latest.expectedNetMinor;
      const observed = latest.observedMinor ?? latest.observedNetMinor;
      summary.replaceChildren(group("split",group("record-title",badge(latest.caseStatus),node("strong",human(latest.reason))),
        node("p","Current decision · v" + latest.version,"muted")),
        node("p",reasoning(latest.reason),"muted"),
        group("amount-summary",...[[payment ? "Order" : "Expected net",expected], [payment ? "Capture" : "Observed net",observed],
          ["Difference",latest.deltaMinor]].map(([name,value])=>group("",node("span",name),amount(value,latest.currency)))));
      if (payment && latest.excessDebitMinor != null) {
        summary.append(group("split",node("strong","Debits above capture"),amount(latest.excessDebitMinor,latest.currency)));
      }
      if (latest.caseStatus !== "OPEN")
        summary.append(node("p","Resolved cases retain their original evidence. A manual resolution does not replace a bank or processor record.","hint"));
      governance.querySelectorAll("[data-proposal-version]").forEach(updateReview);
      investigationForms(governance, caseId, payment, base, proposals, latest);
    }
    history.append(section);
    if (previous) {
      previous.remove();
      section.focus();
    }
  }
  const payment = detail.scope === "PAYMENT";
  const base = payment ? paymentPath(caseId.slice("payment:".length)) : "payouts/" + encoded(caseId) + "/";
  const proposals = base + (payment ? "proposals" : "resolutions");
  function updateReview(button) {
    if (!latest) return;
    if (button.dataset.proposalVersion !== String(latest.version) || latest.caseStatus !== "OPEN") {
      button.replaceWith(node("span", "No longer current"));
    } else {
      button.disabled = false;
      button.textContent = "Review proposal";
    }
  }
  function reviewAction(entry) {
    if (entry.verdict || !has("REVIEWER")) return "—";
    if (entry.maker === session.username) return "Another reviewer is required";
    const cell = node("span");
    const button = action("Load remaining history to review", () => reviewProposal(proposals, caseId, entry));
    button.disabled = true;
    button.dataset.proposalVersion = entry.decisionVersion;
    cell.append(button);
    updateReview(button);
    return cell;
  }
  const reversal = node("section");
  result.append(reversal);
  if (payment) await pageCollection(governance, "Investigation notes", base + "notes", "noteId",
    ["Actor", "Version", "Evidence", "Note"], entry => [entry.actor, entry.decisionVersion, entry.eventId, entry.note]);
  await pageCollection(governance, "Proposal history", proposals,
    payment ? "proposalId" : entry => ({after: entry.proposedAt, cursor: entry.proposalId}),
    ["Maker", "Version", "Evidence receipt", "Reason", "Reviewer", "Verdict", "Review reason", "Write-off (minor)", "Journal", "Action"], entry =>
      [entry.maker, entry.decisionVersion, entry.evidenceEventId, entry.reason, entry.reviewer, entry.verdict, entry.reviewReason,
        entry.shortfallMinor, entry.adjustmentJournalId,
        !payment && entry.adjustmentJournalId ? action("Shortfall reversal", () => {
          if (!latest) throw new UserMessage("Load the remaining history before reversing a shortfall.");
          return shortfallPanel(reversal, base, entry, latest.evidenceEventIds ?? []);
        }) :
          reviewAction(entry)]);
  if (!signal.aborted && detail.history.length) displayHistory(detail.history);
}

function investigationForms(governance, caseId, payment, base, proposals, version) {
  if (!has("ANALYST", "REVIEWER")) return;
  if (!Number.isSafeInteger(version.version)) return;
  const evidence = {choices: (version.evidenceEventIds ?? []).map(id => [id, id])};
  if (!evidence.choices.length) return;
  function record(note) {
    let id = crypto.randomUUID();
    let previous;
    const fields = [["evidence", "Evidence receipt", evidence], ["reason", note ? "Note" : "Proposal reason",
      {multiline: true, max: 500}]];
    if (!payment) fields.push(["disposition", "Payout resolution", {choices:
      [["classify", "Classify only"], ["write-off", "Propose shortfall write-off"]]}]);
    return form(fields, note ? "Add note" : "Propose resolution", async (values, next) => {
      const signature = JSON.stringify(values);
      if (previous && previous !== signature) id = crypto.randomUUID();
      previous = signature;
      await api(note ? base + "notes" : proposals, {signal: next, data: note
        ? {noteId: id, decisionVersion: version.version, eventId: values.evidence, note: values.reason}
        : {proposalId: id, expectedVersion: version.version, evidenceEventId: values.evidence, reason: values.reason,
          ...(!payment && {writeOffShortfall: values.disposition === "write-off"})}});
      if (!next.aborted) {
        await investigation(caseId, next);
        if (!next.aborted) say((note ? "Note added" : "Proposal submitted") + " for version " + version.version + ".");
      }
    });
  }
  if (payment) governance.append(record(true));
  if (has("ANALYST") && version.caseStatus === "OPEN") governance.append(record(false));
}

function shortfallPanel(parent, base, adjustment, evidence) {
  const path = base + "shortfall-reversals";
  const originalJournalId = adjustment.adjustmentJournalId;
  const panel = node("div");
  const title = node("h2", "Reverse shortfall of " + adjustment.shortfallMinor + " INR minor units");
  title.tabIndex = -1;
  parent.replaceChildren(title, node("p", "Original journal " + originalJournalId), panel);
  title.focus();
  function show(entry) {
    if (entry.draft.originalJournalId !== originalJournalId) throw new UserMessage("Different original journal.");
    panel.replaceChildren();
    const draft = entry.draft;
    const card = summaryCard(panel,entry.reviewer ? "Reversal posted" : "Reversal proposal",[
      ["Proposal",draft.proposalId],["Original journal",originalJournalId],
      ["Amount",amount(adjustment.shortfallMinor,"INR")],["Evidence receipt",draft.evidenceId],
      ["Policy version",draft.policyVersion],["Maker",entry.maker],["Reason",draft.reason],
      ["Reviewer",entry.reviewer],["Review reason",entry.reviewReason],["Compensating journal",entry.reversingJournalId]
    ],entry);
    if (has("AUDITOR") && entry.reversingJournalId)
      card.append(button("Trace reversal",()=>openPage("Ledger",{journalId:entry.reversingJournalId}),"book"));
    if (entry.reviewer || !has("REVIEWER") || entry.maker === session.username) return;
    panel.append(node("p", "Approval posts an equal and opposite journal. The original remains in the ledger."),
      form([["reason", "Reversal review reason", {max: 500}]], "Approve and post reversal", async (data, signal) => {
        const posted = await api(path + "/" + encoded(entry.draft.proposalId) + "/approve", {data, signal});
        if (!signal.aborted) show(posted);
      }));
  }
  if (has("ANALYST") && evidence.length) {
    let previous, proposalId;
    panel.append(form([
      ["evidenceId", "Reversal evidence", {choices: evidence.map(id => [id, id])}],
      ["version", "Current payout policy version", {max: 10}],
      ["reason", "Reversal reason", {multiline: true, max: 500}]
    ], "Propose reversal", async ({evidenceId, version, reason}, signal) => {
      if (!/^[1-9]\d*$/.test(version) || Number(version) > 2147483647) throw new UserMessage("Invalid policy version.");
      const data = {originalJournalId, evidenceId, policyVersion: Number(version), reason};
      const key = JSON.stringify(data);
      if (previous !== key) proposalId = crypto.randomUUID();
      previous = key;
      const entry = await api(path, {signal, data: {...data, proposalId}});
      if (!signal.aborted) show(entry);
    }));
  }
  panel.append(form([["id", "Reversal proposal ID", {max: 36}]], "Inspect reversal", async ({id}, signal) => {
    if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(id)) throw new UserMessage("Invalid proposal ID.");
    const entry = await api(path + "/" + encoded(id), {signal});
    if (!signal.aborted) show(entry);
  }));
}

function reviewProposal(proposals, caseId, entry) {
  body.querySelector("[data-review]")?.remove();
  const panel = node("section");
  panel.dataset.review = "";
  panel.className = "panel stack";
  panel.append(callout("Confirm an independent decision",entry.shortfallMinor != null
    ? "Approving posts " + inr(entry.shortfallMinor) + " to shortfall expense and reduces the processor receivable. Rejection posts nothing."
    : "Approval records a classification for this version. It does not post a financial adjustment."));
  if (entry.shortfallMinor != null) panel.append(node("p", "Approval posts a shortfall journal for " + entry.shortfallMinor + " INR minor units."));
  panel.append(node("h2", "Review " + entry.proposalId),
    node("p", "Version " + entry.decisionVersion + " · Receipt " + entry.evidenceEventId),
    node("p", entry.maker + " proposed: " + entry.reason), form([
    ["verdict", "Verdict", {choices: [["APPROVED", "Approve"], ["REJECTED", "Reject"]]}],
    ["reason", "Review reason", {max: 500}]
  ], "Record review", async ({verdict, reason}, signal) => {
    if (!Number.isSafeInteger(entry.decisionVersion)) throw new UserMessage("The version exceeds the review form's exact range.");
    await api(proposals + "/" + encoded(entry.proposalId) + "/review",
      {signal, data: {verdict, reason, expectedVersion: entry.decisionVersion}});
    if (!signal.aborted) {
      await investigation(caseId, signal);
      if (!signal.aborted) say("Review recorded for proposal " + entry.proposalId + " (" + verdict + ").");
    }
  }));
  body.append(panel);
  panel.querySelector("select").focus();
}

function allocations(signal,{ref="",id=""}={}) {
  const payout = ["payout", "Payout reference", {max:128,initial:ref}];
  const policy = ["version", "Payout policy version", {max: 10}];
  const panel = group("stack");
  body.append(callout("Recommendation and ownership","Review bank movements against a payout. A recommendation is not an approval. Allocation and release do not post journals."), panel);
  function display(title, ...items) {
    const heading = node("h2", title);
    heading.tabIndex = -1;
    panel.replaceChildren(heading, ...items);
    heading.focus();
  }
  function version(value) {
    if (!/^[1-9]\d*$/.test(value) || Number(value) > 2147483647) throw new UserMessage("Invalid policy version.");
    return Number(value);
  }
  function uuid(value) {
    if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(value)) throw new UserMessage("Enter a complete receipt or proposal UUID.");
    return value;
  }
  function root(ref) {
    if (!ref.trim() || ref === "." || ref === "..") throw new UserMessage("Enter a payout reference.");
    return "payouts/" + encoded(ref) + "/";
  }
  function draft(fields, label, submit) {
    let key, id;
    return form(fields, label, (values, signal) => {
      const next = JSON.stringify(values);
      if (key !== next) id = crypto.randomUUID();
      key = next;
      return submit(values, id, signal);
    });
  }
  function release(ref, entry) {
    display(entry.releasedAt ? "Allocation released" : "Release proposal",
      group("panel stack",facts([["Payout",ref],["Release",entry.releaseId],["Recommendation",entry.recommendationId],
        ["Maker",entry.maker],["Reason",entry.reason],["Evidence receipt",entry.evidenceId],
        ["Reviewer",entry.reviewer],["Review reason",entry.reviewReason],["Released",moment(entry.releasedAt)]]),
        disclosure("View release record",entry)));
    if (!entry.releasedAt && has("REVIEWER") && session.username !== entry.maker) {
      panel.append(node("p", "Releases manual ownership. Automatic matching may reclaim eligible movements."),
        form([["reason", "Release review reason", {max: 500}]], "Approve release", async (data, signal) => {
          const posted = await api(root(ref) + "allocation-releases/" + entry.releaseId + "/approve", {signal, data});
          if (!signal.aborted) release(ref, posted);
        }));
    }
  }
  function approval(ref, approved) {
    display("Approval history", node("p", ref + " · Original approval. Current ownership may have changed."),
      group("panel stack",facts([["Recommendation",approved.recommendationId],["Maker",approved.maker],
        ["Reviewer",approved.reviewer],["Note",approved.note],["Approved",moment(approved.approvedAt)]]),
        disclosure("View approval record",approved)));
    table("Approved movements",["Receipt","Event","Amount","Exact paise"],approved.movements.map(row =>
      [row.eventId,human(row.eventType),amount(row.amountMinor,"INR"),row.amountMinor]),panel);
    if (has("ANALYST")) panel.append(draft([
      ["evidenceId", "Supporting receipt ID", {max: 36}], policy, ["reason", "Release reason", {max: 500}]
    ], "Propose release", async (values, releaseId, signal) => {
      const entry = await api(root(ref) + "allocation-releases", {signal, data: {
        releaseId, recommendationId: approved.recommendationId, evidenceId: uuid(values.evidenceId),
        policyVersion: version(values.version), reason: values.reason}});
      if (!signal.aborted) release(ref, entry);
    }));
  }
  function recommendation(view) {
    const ref = view.payoutRef;
    const path = root(ref) + "recommendations/" + view.recommendationId;
    const status = view.outcome.status;
    display("Recommendation · " + status, node("p", ref + " · " + view.createdBy + " · policy " + view.ruleVersion),
      node("p", view.current ? "Current evidence" : "Stale evidence. Approval unavailable."),
      node("p", "Recommendation ID " + view.recommendationId));
    table("Movement evidence", ["Record", "Type", "Amount (minor)", "Currency", "Receipt", "Selection"],
      view.evidence.map(row => [row.record, row.type, row.amount, row.currency, row.id,
        row.id === view.request.anchorId ? "Anchor" : view.outcome.candidates.includes(row.id) ? "Candidate" : "—"]), panel);
    if (view.overlaps.length) panel.append(node("p", "Overlapping recommendations require review: " + view.overlaps.join(", ")));
    if (status !== "UNIQUE") panel.append(node("p", "No unique allocation. No approval is available."));
    panel.append(disclosure("Pinned evidence and search settings",view));
    if (view.current && status === "UNIQUE" && has("REVIEWER") && view.createdBy !== session.username) {
      panel.append(form([["note", "Allocation review note", {max: 500}]], "Approve allocation", async ({note}, signal) => {
        const entry = await api(path + "/approval", {signal, data: {note, expectedRuleVersion: view.ruleVersion,
          scopeDigest: view.scopeDigest}});
        if (!signal.aborted) approval(ref, entry);
      }));
    }
  }
  function start() {
    display("Review an allocation");
    if (has("ANALYST")) panel.append(node("p", "Use the declaration or bank receipt ID from Settlements. Exact amount and time, up to six candidates."),
      draft([payout, ["anchor", "Anchor receipt ID", {max: 36}], policy], "Generate recommendation",
        async (values, recommendationId, signal) => {
          const view = await api(root(values.payout) + "recommendations", {signal, data: {
            recommendationId, anchorId: uuid(values.anchor), expectedRuleVersion: version(values.version),
            candidateLimit: 6, amountToleranceMinor: 0, timeToleranceMinutes: 0}});
          if (!signal.aborted) recommendation(view);
        }));
    panel.append(form([["ref", "Lookup payout", {max:128,initial:ref}], ["id", "Record ID", {max:36,initial:id}],
      ["kind", "Record type", {choices: [["recommendation", "Replay recommendation"],
        ["approval", "Approval history"], ["release", "Release proposal"]]}]], "Inspect allocation",
      async ({ref, id, kind}, signal) => {
        const path = kind === "release" ? "allocation-releases/" + uuid(id) :
          "recommendations/" + uuid(id) + (kind === "approval" ? "/approval" : "/replay");
        const entry = await api(root(ref) + path, {signal});
        if (!signal.aborted) ({recommendation: () => recommendation(entry), approval: () => approval(ref, entry),
          release: () => release(ref, entry)})[kind]();
      }));
  }
  start();
}

const services = {body,api,params,has,openPage,table,pageCollection,selection,form,action,say};
const {overview,reporting,health} = insights(services);
const {projections,reconciliation,ledger,audit} = records(services);
const financialReaders = ["AUDITOR","ANALYST","REVIEWER"];

const pages = {
  Help: [[], () => guide(body, available(), openPage)],
  Overview: [[], overview],
  Transactions: [financialReaders, (signal,options) => projections("payments",{...options,signal})],
  Settlements: [financialReaders, (signal,options) => projections("payouts",{...options,signal})],
  Reconciliation: [financialReaders, reconciliation],
  Allocations: [financialReaders, allocations],
  Investigations: [financialReaders, (signal,{id,query}={}) => {
    if (id) return investigation(id,signal);
    const result = node("div");
    const filter = form([
      ["prefix","Case reference prefix",{max:150,required:false,type:"search",initial:query?.prefix}],
      ["status", "Status", {initial:query?.status,choices: [["OPEN", "Open"], ["", "Any status"], ["RESOLVED", "Resolved"], ["MANUALLY_RESOLVED", "Manually resolved"]]}],
      ["attention","Focus",{required:false,initial:query?.attention,choices:[["","All exceptions"],["shortfall","Shortfalls"],
        ["excess","Excess amounts"],["unknown","Unknown difference"],["ambiguous","Ambiguous"]]}],
      ["reason", "Reason code", {required:false,max:150,initial:query?.reason}]
    ], "Filter cases", async query => load(query));
    filter.id = "case-filter";
    body.append(filter, result);
    function load(query) {
      investigationRead?.abort();
      result.replaceChildren();
      return pageCollection(result, "Cases", "cases", "caseId", ["Reference", "Scope", "Reason", "Status","Difference","Decision time"], row =>
        [action(row.caseId, next => investigation(row.caseId,next),null,"link"),row.scope,row.reason,
          badge(row.caseStatus,true),amount(row.deltaMinor,row.currency),moment(row.decidedAt)],query);
    }
    return load(query || {status: "OPEN"});
  }],
  Approvals: [["REVIEWER"], () => Promise.all([pageCollection(body, "Pending payment proposals",
    "console/payment-approvals", "proposalId", ["Payment", "Maker", "Version", "Reason", "Action"], row =>
      [row.paymentRef, row.maker, row.decisionVersion, row.reason,
        action("Inspect case", signal => investigation("payment:" + row.paymentRef, signal))]),
  pageCollection(body, "Pending payout proposals", "console/payout-approvals", "proposalId",
    ["Payout", "Maker", "Version", "Reason", "Write-off (minor)", "Action"], row =>
      [row.payoutRef, row.maker, row.decisionVersion, row.reason, row.shortfallMinor,
        action("Inspect payout case", signal => investigation(row.payoutRef, signal))])])],
  "Reconciliation runs": [["AUDITOR", "ANALYST", "ADMIN"], async (signal,{id}={}) => {
    const result = node("div");
    const runs = "reconciliation/runs";
    const recoveryKeys = new Map();
    function show(run, moveFocus = false) {
      const path = runs + "/" + encoded(run.runId);
      result.replaceChildren();
      const results = run.results.slice(0, pageSize);
      const scope = run.scope;
      const card = summaryCard(result,"Run " + run.runId,[
        ["State",badge(run.status)],["Scope",human(scope.kind)],["Reference",scope.reference],
        ["Mode",human(scope.mode)],["Evidence cutoff",moment(scope.asOf)],
        ["Start",moment(scope.from)],["End (excluded)",moment(scope.until)],
        ["Accepted",moment(run.acceptedAt)],["Finished",moment(run.finishedAt)],
        ["Result count",run.summary?.resultCount],["Recovered from",run.recoveredFrom]
      ],{...run,results});
      card.querySelector("summary").textContent = "View run record and this page of results";
      if (run.status === "COMPLETED") {
        card.append(node("p","These decisions reflect the specified scope and cutoff. Later evidence can change current results.","hint"));
        table("Historical decisions",["Row","Reference","Status","Reason","Difference","Rule"],results.map(row=>[
          row.ordinal,row.reference,badge(row.status),human(row.decision?.reason),
          amount(row.decision?.deltaMinor,row.decision?.currency),row.ruleVersion]),result);
      } else if (run.status === "FAILED") {
        card.append(callout("Run failed","Record the run ID and contact operations. Recovery uses the original evidence snapshot.","error"));
      }
      if (moveFocus) focusHeading(result);
      result.append(action("Refresh run", async signal => {
        const updated = await api(path + "?limit=" + (pageSize + 1), {signal});
        if (!signal.aborted) show(updated, true);
      }));
      if (run.results.length > pageSize) result.append(action("Next results", async signal => {
        const updated = await api(path + "?" + params({after: results.at(-1).ordinal, limit: pageSize + 1}), {signal});
        if (!signal.aborted) show(updated, true);
      }));
      if (has("ANALYST") && ["ACCEPTED", "RUNNING"].includes(run.status)) {
        result.append(action("Cancel run", async signal => {
          const updated = await api(path + "/cancel", {data: {}, signal});
          if (!signal.aborted) show(updated);
        }));
      }
      if (has("ADMIN") && run.status === "FAILED") result.append(action("Recover run", async signal => {
        if (!recoveryKeys.has(run.runId)) recoveryKeys.set(run.runId, crypto.randomUUID());
        const updated = await api(path + "/redrive", {data: {}, signal, idempotencyKey: recoveryKeys.get(run.runId)});
        if (!signal.aborted) show(updated);
      }));
    }
    body.append(callout("Historical review","Use a known run ID to inspect its original scope. Review reads recorded decisions. Recomputation uses only evidence available at the cutoff and does not change the ledger."));
    body.append(form([["id", "Run ID", {max:36,initial:id}]], "Find run", async ({id}, signal) => {
      const run = await api(runs + "/" + encoded(id.trim()) + "?limit=" + (pageSize + 1), {signal});
      if (!signal.aborted) show(run);
    }));
    let prior;
    let key;
    if (has("ANALYST")) body.append(form([
      ["kind", "Scope", {choices: [["payment", "Payment"], ["payout", "Payout"]]}],
      ["reference", "Scope reference", {max: 150, required: false}],
      ["from", "Window start (ISO 8601)", {max: 40, required: false}],
      ["until", "Window end (ISO 8601)", {max: 40, required: false}],
      ["asOf", "Historical cutoff (ISO 8601)", {max: 40}],
      ["mode", "Run mode", {choices: [["REVIEW", "Review recorded decisions"], ["RECOMPUTE", "Recompute raw evidence"]]}],
      ["paymentRule", "Payment recomputation rule", {choices: [["2", "2 · Check refund and dispute overlap"], ["1", "1 · Original comparison"]]}],
      ["policyVersion", "Policy version for recomputation", {max: 10, required: false}]
    ], "Run historical review", async (values, signal) => {
      const scope = Object.fromEntries(Object.entries(values).filter(([key, value]) =>
        value && key !== "policyVersion" && key !== "paymentRule"));
      if (scope.mode === "RECOMPUTE") {
        scope.ruleVersion = scope.kind === "payment" ? Number(values.paymentRule) : 1;
        scope.policyVersion = Number(values.policyVersion);
        if (!Number.isSafeInteger(scope.policyVersion) || scope.policyVersion < 1) throw new UserMessage("Specify a policy version.");
      }
      const signature = JSON.stringify(scope);
      if (signature !== prior) key = crypto.randomUUID();
      prior = signature;
      const run = await api(runs, {data: scope, signal, idempotencyKey: key});
      if (!signal.aborted) show(run);
    }));
    body.append(result);
    if (id) {
      const record = await api(runs + "/" + encoded(id) + "?limit=" + (pageSize + 1),{signal});
      if (!signal.aborted) show(record);
    }
  }],
  Policies: [["AUDITOR", "ADMIN"], () => {
    lookup("Policy", "reconciliation/payout-policies/",(target,data)=>policyCard(target,data));
    if (!has("ADMIN")) return;
    const target = node("div");
    let generation = 0;
    function invalidatePreview() {
      generation++;
      target.replaceChildren();
    }
    const policyForm = form([["expectedVersion", "Current policy version"], ["maxBankCandidates", "Candidate limit"],
      ["payoutRef", "Preview payout"], ["asOf", "Preview cutoff (ISO 8601)"]], "Preview policy", async (values, signal) => {
      invalidatePreview();
      const requested = generation;
      const draft = {...values, expectedVersion: Number(values.expectedVersion), maxBankCandidates: Number(values.maxBankCandidates)};
      if (!Number.isSafeInteger(draft.expectedVersion) || !Number.isSafeInteger(draft.maxBankCandidates)) {
        throw new UserMessage("Provide exact integer values for policy version and candidate limit.");
      }
      const preview = await api("reconciliation/payout-policies/preview", {data: draft, signal});
      if (signal.aborted || generation !== requested) return;
      const outcome = preview.decision;
      summaryCard(target,"Policy preview",[
        ["Preview payout", preview.draft.payoutRef],["Candidate limit",preview.draft.maxBankCandidates],
        ["Expected version",preview.draft.expectedVersion],["Cutoff",moment(preview.draft.asOf)],
        ["Proposed outcome",badge(outcome.status)],["Reason",reasoning(outcome.reason)],["Digest",preview.digest]
      ],preview);
      target.append(action("Publish previewed policy", async next => {
        if (generation !== requested) return;
        policyForm.inert = true;
        try {
          const published = await api("reconciliation/payout-policies", {signal: next,
            data: {draft: preview.draft, previewDigest: preview.digest}});
          if (!next.aborted) {
            invalidatePreview();
            policyCard(target,published,"Published policy");
          }
        } finally {
          policyForm.inert = false;
        }
      }));
    });
    policyForm.addEventListener("input", invalidatePreview);
    body.append(policyForm, target);
  }],
  Ledger: [["AUDITOR"], ledger],
  Reports: [["AUDITOR"], reporting],
  "Receipt audit": [["AUDITOR"], () => audit(false)],
  "Operator audit": [["AUDITOR"], () => audit(true)],
  Sources: [["ADMIN"], () => {
    body.append(callout("Source signing keys","Share producer secrets only through your approved custody channel. This list shows key identifiers. Confirm producer migration before revoking a key."));
    const keyId = ["keyId", "New key ID", {max: 64}];
    const keySecret = ["secret", "Producer key (base64)", {max: 44, secret: true}];
    if (session.oidc) body.append(form([keyId, ["source", "Source", {choices:
      [["MERCHANT", "Merchant"], ["PROCESSOR", "Processor"], ["BANK", "Bank"]]}], keySecret], "Provision source key",
      async (data, signal, fields) => {
        await api("admin/source-keys", {data, signal});
        fields.reset();
        if (!signal.aborted) await openPage("Sources");
      }));
    return pageCollection(body, "Configured signing keys", "console/admin/signing-keys", "keyId",
    ["Key ID", "Source", "Status", "Revoke", "Rotate"], row => [row.keyId, row.source, row.revoked ? "Revoked" : "Active",
      row.revoked ? "—" : action("Revoke " + row.keyId, async () => {
        const panel = node("section");
        panel.append(node("p", "Revoke " + row.keyId + " permanently?"));
        panel.append(action("Confirm revocation", async signal => {
          await api("admin/signing-keys/" + encoded(row.keyId) + "/revoke", {data: {}, signal});
          if (!signal.aborted) await openPage("Sources");
        }), action("Keep key", async () => panel.remove()));
        body.append(panel);
        panel.querySelector("button").focus();
      }), !session.oidc || !row.managed || row.revoked ? "—" : action("Rotate " + row.keyId, async () => {
        body.querySelector("[data-key-rotation]")?.remove();
        const panel = node("section");
        panel.dataset.keyRotation = "";
        panel.append(node("h2", "Rotate " + row.keyId), form([keyId, keySecret], "Create replacement",
          async (data, signal, fields) => {
            await api("admin/source-keys/" + encoded(row.keyId) + "/rotate", {data, signal});
            fields.reset();
            if (!signal.aborted) await openPage("Sources");
          }));
        body.append(panel);
        panel.querySelector("input").focus();
      })]);
  }],
  Administration: [["ADMIN"], async signal => {
    body.append(callout("Tenant access · " + session.tenant,session.oidc
      ? "Use the exact identity provider subject. Keycloak manages accounts and MFA. Verity records grants and revocations. The site operator manages administrators separately."
      : "This profile uses configured local principals. The list is read-only. Contact the site operator for changes."));
    if (session.oidc) {
      let saving = false;
      function confirmAccess({subject,role,id}) {
        if (saving) throw new UserMessage("An access change is already being recorded. Check the list before continuing.");
        const revoke = id != null;
        dialog(revoke ? "Revoke operator access?" : "Grant operator access?", pane => {
          const cancel = button("Cancel",()=>pane.close());
          cancel.autofocus = true;
          const confirm = action(revoke ? "Confirm revocation" : "Confirm grant", async next => {
            pane.close();
            saving = true;
            try {
              await api("admin/operators" + (revoke ? "/" + encoded(id) + "/revoke" : ""),
                {data:revoke ? {} : {subject,role}, signal:next});
              if (!next.aborted) {
                await openPage("Administration");
                if (byId("view").dataset.route === "Administration" && !notice.classList.contains("error"))
                  say(revoke ? "Access revoked." : "Access granted.");
              }
            } finally { saving = false; }
          },null,revoke ? "danger" : "primary");
          pane.append(facts([["Tenant",session.tenant],["Subject",subject],["Role",human(role)]]),
            node("p",revoke ? "The operator will lose this grant. This does not delete their identity or history." :
              "Check the identity provider subject and intended role before granting access to this tenant."),
            group("actions",cancel,confirm));
        });
      }
      body.append(form([["subject", "Identity provider subject", {max: 255}], ["role", "Role", {choices:
        [["ANALYST", "Analyst"], ["REVIEWER", "Reviewer"], ["AUDITOR", "Auditor"]]}]], "Grant operator access",confirmAccess));
      return pageCollection(body, "Operator access", "admin/operators", "id", ["Subject", "Role", "Status", "Action"],
        row => [row.subject, row.role, row.revoked ? "Revoked" : "Active", row.revoked || row.role === "ADMIN" ? "—"
          : action("Revoke access to " + row.subject, () => confirmAccess(row),null,"danger")]);
    }
    const records = await api("console/admin/principals", {signal});
    if (!signal.aborted) table("Configured local principals", ["Username", "Tenant", "Roles"],
      records.map(row => [row.username, row.tenant, row.roles.join(", ")]));
  }],
  Operations: [["ADMIN"], signal => operations({...services,session,signal,health})],
  Intake: [["INGESTOR"], () => {
    const result = node("div");
    body.append(form([["event", "Synthetic event JSON", {multiline: true, max: 262144}]],
      "Submit event", async ({event}, signal) => {
        const receipt = await api("events", {raw: event, signal});
        if (!signal.aborted) {
          result.replaceChildren();
          function processing(state) {
            return summaryCard(result,"Receipt",[
              ["Event ID",state.eventId],["Admission",human(receipt.disposition)],
              ["Processing",badge(state.processingStatus)],["Received",moment(state.receivedAt)],
              ["Reason",state.reason],["Correlation",state.correlationId]
            ],state);
          }
          let latest = processing(receipt);
          result.append(action("Check processing", async next => {
            const state = await api("events/" + encoded(receipt.eventId), {signal: next});
            if (!next.aborted && latest.isConnected) {
              latest.remove();
              latest = processing(state);
              result.prepend(latest);
            }
          }));
        }
      }), result);
  }]
};

function available() {
  return Object.keys(pages).filter(name => !pages[name][0].length || has(...pages[name][0]));
}

function openPage(name, options = {}) {
  controller?.abort();
  controller = new AbortController();
  body.replaceChildren();
  currentCaseFilter = undefined;
  layout.current(name);
  return perform(signal => pages[name][1](signal, options));
}

async function showSession(identity) {
  Object.assign(session, identity);
  byId("login").hidden = true;
  byId("view").hidden = false;
  layout.signedIn(session, available());
  await openPage(has("INGESTOR") ? "Intake" : "Overview");
}

function clearSession(message, error = false) {
  controller?.abort();
  session = undefined;
  currentCaseFilter = undefined;
  layout.clear();
  byId("view").hidden = true;
  byId("view").removeAttribute("data-route");
  byId("view").removeAttribute("aria-busy");
  body.replaceChildren();
  byId("login").hidden = false;
  byId("sign-in").reset();
  (byId("sign-in").hidden ? byId("oidc-sign-in") : byId("sign-in").elements.username).focus();
  say(message, error);
}

byId("sign-in").onsubmit = async event => {
  event.preventDefault();
  const element = event.currentTarget;
  if (element.querySelector("button").disabled) return;
  const {username, password} = Object.fromEntries(new FormData(element));
  element.reset();
  const button = element.querySelector("button");
  controller = new AbortController();
  session = {authorization: "Basic " + btoa(String.fromCharCode(...new TextEncoder().encode(username + ":" + password)))};
  await perform(async signal => showSession(await api("console/identity", {signal})), button);
  if (!session?.roles) session = undefined;
};

byId("sign-out").onclick = async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    if (session.oidc) {
      const response = await fetch("/api/v1/console/logout", {method: "POST", redirect: "error",
        headers: {...requestHeaders, "X-CSRF-TOKEN": session.csrfToken}, credentials: "same-origin", cache: "no-store"});
      if (!response.ok) throw new UserMessage("Sign-out failed.");
      const destination = response.status === 200 ? await response.text() : null;
      clearSession("Signed out.");
      if (destination) window.location.assign(destination);
    } else clearSession("Signed out.");
  } catch {
    clearSession("Sign-out could not be confirmed. Close this browser and contact your operator.", true);
  } finally {
    button.disabled = false;
  }
};

async function restoreOperatorSession() {
  const basic = byId("sign-in"), oidc = byId("oidc-sign-in"), retry = byId("retry-sign-in");
  const note = byId("entry-note");
  basic.hidden = oidc.hidden = retry.hidden = true;
  say("Checking the sign-in method…");
  try {
    const response = await fetch("/api/v1/console/login-mode", {credentials:"omit", cache:"no-store", headers:requestHeaders});
    if (!response.ok) throw new UserMessage();
    const {mode} = await response.json();
    if (mode === "basic") {
      basic.hidden = false;
      note.textContent = "Enter your assigned credentials to access Verity.";
      return;
    }
    if (mode !== "oidc") throw new UserMessage();
    note.textContent = "Continue securely with your organisation’s identity provider.";
    if (new URLSearchParams(location.search).get("oidc") === "denied") {
      oidc.hidden = false;
      say("This identity has no active VERITY access.", true);
      return;
    }
    const identity = await fetch("/api/v1/console/identity", {credentials:"same-origin", cache:"no-store",
      headers:requestHeaders, redirect:"manual"});
    if (!identity.ok && ![401,403].includes(identity.status)) throw new UserMessage();
    oidc.hidden = false;
    if (!identity.ok) return;
    session = {oidc:true};
    await showSession(exactJson(await identity.text()));
  } catch {
    session = undefined;
    oidc.hidden = true;
    retry.hidden = false;
    note.textContent = "Check the connection and service status, then retry.";
    say("Unable to load the console sign-in state.", true);
  } finally {
    if (!session?.roles) byId("login").hidden = false;
    if (notice.textContent === "Checking the sign-in method…") say("");
  }
}

// Keep a restored browser history entry from redisplaying an old session.
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
byId("retry-sign-in").onclick = restoreOperatorSession;
restoreOperatorSession();
