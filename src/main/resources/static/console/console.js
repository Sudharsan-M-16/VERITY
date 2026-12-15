import {byId, node, group, svg, icon, button, callout, moment, amount, exactJson, human, badge, inr} from "./ui.js";
import {shell} from "./shell.js";
import {guide} from "./workspace.js";

const body = byId("body");
const notice = byId("notice");
const layout = shell(openPage);
const requestHeaders = {"X-Requested-With":"XMLHttpRequest"};
let session;
let controller;
let investigationRead;
let currentOperation;

function say(text, error = false) {
  notice.textContent = text;
  if (text && text !== "Loading…") {
    const dismiss = button("", () => { say(""); (session?.roles ? byId("heading") : byId("login").querySelector("a:not([hidden]),form:not([hidden]) input,button:not([hidden])"))?.focus(); }, "close", "icon-only");
    dismiss.setAttribute("aria-label","Dismiss message");
    notice.replaceChildren(node("span", text), dismiss);
  }
  notice.classList.toggle("loading", text === "Loading…");
  notice.classList.toggle("error", error);
}

async function api(path, {data, raw, csv = false, signal, idempotencyKey} = {}) {
  const headers = {...requestHeaders, "Content-Type": "application/json"};
  if (session.authorization) headers.Authorization = session.authorization;
  if (session.csrfToken) headers["X-CSRF-TOKEN"] = session.csrfToken;
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  const response = await fetch("/api/v1/" + path, {
    credentials: session.oidc ? "same-origin" : "omit", cache: "no-store", redirect: "error", signal,
    method: data === undefined && raw === undefined ? "GET" : "POST",
    headers,
    body: raw ?? JSON.stringify(data)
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
    throw new Error(message ?? `Request failed (HTTP ${response.status}).`);
  }
  if (response.status === 204) return null;
  return csv ? response.blob() : exactJson(await response.text());
}

async function perform(operation, button) {
  const signal = controller.signal;
  const ticket = Symbol();
  currentOperation = ticket;
  byId("view").setAttribute("aria-busy","true");
  if (button) button.disabled = true;
  say("Loading…");
  try {
    await operation(signal);
    if (ticket === currentOperation && !signal.aborted && notice.textContent === "Loading…") say("");
  } catch (error) {
    if (!signal.aborted && ticket === currentOperation && error.name !== "AbortError") {
      say(error instanceof TypeError ? "Connection failed. Check the service, then try again." :
        error instanceof SyntaxError ? "The response was unreadable. Refresh the view or contact operations." :
          error.message, true);
      if (session?.roles && !body.childElementCount) {
        body.append(button("Reload workspace", () => openPage(byId("heading").textContent), "refresh"));
      }
    }
  } finally {
    if (ticket === currentOperation) byId("view").setAttribute("aria-busy","false");
    if (button) button.disabled = false;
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
    || /\(minor|^Count$|^Received$|^Completed$|^Pending$|^Quarantined$/.test(label));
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

function snapshot(parent, title, data) {
  parent.append(node("h2", title), node("pre", JSON.stringify(data, null, 2)));
}

const pageSize = 25;

function focusHeading(result) {
  const heading = result.querySelector("h2");
  heading.tabIndex = -1;
  heading.focus();
}

function pageCollection(parent, title, path, cursorKey, columns, asRow, query = {}) {
  const result = node("div");
  parent.append(result);
  let generation = 0;
  async function load(cursor, signal, moveFocus = true) {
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

function lookup(label, path, render = async (result, data) => snapshot(result, label, data)) {
  const result = node("div");
  body.append(form([["ref", "Reference", {max: 150}]], "Find " + label.toLowerCase(), async ({ref}, signal) => {
    result.replaceChildren();
    const data = await api(path + encoded(ref.trim()), {signal});
    if (!signal.aborted) await render(result, data, ref.trim());
  }), result);
}

function projections(label, route) {
  async function display(target, data, reference) {
    const amounts = [data.expectedMinor ?? data.expectedNetMinor,
      data.observedMinor ?? data.observedNetMinor, data.deltaMinor];
    table("Reconciliation in INR", ["Reference", "Status", "Expected", "Observed", "Observed minus expected"],
      [[reference, data.status, ...amounts.map(value => inr(value, data.currency))]], target);
    snapshot(target, label, data);
    await pageCollection(target, "Evidence lifecycle", "console/" + route + "/" + encoded(reference) + "/lifecycle",
      "auditId", ["Recorded at", "Occurred at", "Source", "Delivery", "Event", "Action", "Amount (minor)", "Currency", "Receipt"],
      row => [row.recordedAt, row.occurredAt, row.source, row.sourceEventId, row.eventType, row.action,
        row.amountMinor, row.currency, row.eventId]);
  }
  lookup(label, route + "/", display);
  const results = node("div");
  const evidence = node("div");
  const detail = selection(evidence);
  body.append(form([["prefix", "Reference prefix", {required: false, max: 150}],
    ["status", "Matching status", {required: false, max: 50}]], "Filter " + route, async query => {
    results.replaceChildren();
    detail.clear();
    await load(query);
  }), results, evidence);
  function load(query) {
    return pageCollection(results, label + " results", "console/" + route, "reference",
      ["Reference", "Status", "Currency"], entry =>
        [action(entry.reference, signal => detail.show(route + "/" + encoded(entry.reference), signal,
          result => display(evidence, result, entry.reference))), entry.status, entry.currency], query);
  }
  return load({});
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
  body.replaceChildren(action("Back to investigations", () => openPage("Investigations")), result);
  const heading = node("h2", caseId);
  heading.tabIndex = -1;
  result.append(heading);
  heading.focus();
  const history = node("div");
  const governance = node("div");
  result.append(history, governance);
  let latest;
  function displayHistory(page, previous) {
    const entries = page.slice(0, 25);
    const section = node("section");
    section.tabIndex = -1;
    section.setAttribute("aria-label", "Decision history from version " + entries[0].version);
    table("Decision history", ["Version", "Status", "Reason", "Rule", "Currency", "Expected (minor)",
      "Observed (minor)", "Delta (minor)", "Recorded at"], entries.map(row =>
      [row.version, row.caseStatus, row.reason, row.ruleVersion, row.currency, row.expectedMinor ?? row.expectedNetMinor,
        row.observedMinor ?? row.observedNetMinor, row.deltaMinor, row.decidedAt]), section);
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
          throw new Error("History changed. Reopen this investigation.");
        }
        displayHistory(response.history, more);
      });
      section.append(more);
    } else {
      latest = entries.at(-1);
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
          if (!latest) throw new Error("Load the remaining history before reversing a shortfall.");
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
    if (entry.draft.originalJournalId !== originalJournalId) throw new Error("Different original journal.");
    panel.replaceChildren();
    snapshot(panel, entry.reviewer ? "Reversal posted" : "Reversal proposal", entry);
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
      if (!/^[1-9]\d*$/.test(version) || Number(version) > 2147483647) throw new Error("Invalid policy version.");
      const data = {originalJournalId, evidenceId, policyVersion: Number(version), reason};
      const key = JSON.stringify(data);
      if (previous !== key) proposalId = crypto.randomUUID();
      previous = key;
      const entry = await api(path, {signal, data: {...data, proposalId}});
      if (!signal.aborted) show(entry);
    }));
  }
  panel.append(form([["id", "Reversal proposal ID", {max: 36}]], "Inspect reversal", async ({id}, signal) => {
    if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(id)) throw new Error("Invalid proposal ID.");
    const entry = await api(path + "/" + encoded(id), {signal});
    if (!signal.aborted) show(entry);
  }));
}

function reviewProposal(proposals, caseId, entry) {
  body.querySelector("[data-review]")?.remove();
  const panel = node("section");
  panel.dataset.review = "";
  if (entry.shortfallMinor != null) panel.append(node("p", "Approval posts a shortfall journal for " + entry.shortfallMinor + " INR minor units."));
  panel.append(node("h2", "Review " + entry.proposalId),
    node("p", "Version " + entry.decisionVersion + " · Receipt " + entry.evidenceEventId),
    node("p", entry.maker + " proposed: " + entry.reason), form([
    ["verdict", "Verdict", {choices: [["APPROVED", "Approve"], ["REJECTED", "Reject"]]}],
    ["reason", "Review reason", {max: 500}]
  ], "Record review", async ({verdict, reason}, signal) => {
    if (!Number.isSafeInteger(entry.decisionVersion)) throw new Error("The version exceeds the review form's exact range.");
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

function allocations() {
  const payout = ["payout", "Payout reference", {max: 128}];
  const policy = ["version", "Payout policy version", {max: 10}];
  const panel = node("div");
  body.append(node("p", "Review bank movements against a payout. Allocation and release do not post journals."), panel);
  function display(title, ...items) {
    const heading = node("h2", title);
    heading.tabIndex = -1;
    panel.replaceChildren(heading, ...items);
    heading.focus();
  }
  function version(value) {
    if (!/^[1-9]\d*$/.test(value) || Number(value) > 2147483647) throw new Error("Invalid policy version.");
    return Number(value);
  }
  function uuid(value) {
    if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(value)) throw new Error("Enter a complete receipt or proposal UUID.");
    return value;
  }
  function root(ref) {
    if (!ref.trim() || ref === "." || ref === "..") throw new Error("Enter a payout reference.");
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
  function evidence(data) {
    return node("pre", JSON.stringify(data, null, 2));
  }
  function release(ref, entry) {
    display(entry.releasedAt ? "Allocation released" : "Release proposal", node("p", ref), evidence(entry));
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
      evidence(approved));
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
    const details = node("details");
    details.append(node("summary", "Pinned evidence and search settings"), evidence(view));
    panel.append(details);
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
    panel.append(form([["ref", "Lookup payout", {max: 128}], ["id", "Record ID", {max: 36}],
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

const pages = {
  Help: [[], () => guide(body, available(), openPage)],
  Overview: [[], async signal => {
    const health = await fetch("/actuator/health", {credentials: "omit", signal}).then(response => response.json());
    if (!signal.aborted) body.append(node("p", "API status " + health.status));
    if (has("AUDITOR")) await report(body, "", signal);
  }],
  Transactions: [["AUDITOR", "ANALYST", "REVIEWER"], () => projections("Payment", "payments")],
  Settlements: [["AUDITOR", "ANALYST", "REVIEWER"], () => projections("Payout", "payouts")],
  Allocations: [["AUDITOR", "ANALYST", "REVIEWER"], allocations],
  Investigations: [["AUDITOR", "ANALYST", "REVIEWER"], () => {
    const result = node("div");
    const filter = form([
      ["status", "Status", {choices: [["OPEN", "Open"], ["", "Any status"], ["RESOLVED", "Resolved"], ["MANUALLY_RESOLVED", "Manually resolved"]]}],
      ["reason", "Reason code", {required: false, max: 150}]
    ], "Filter cases", async query => load(query));
    body.append(filter, result);
    function load(query) {
      investigationRead?.abort();
      result.replaceChildren();
      return pageCollection(result, "Cases", "cases", "caseId", ["Reference", "Scope", "Reason", "Status"], row =>
        [action(row.caseId, signal => investigation(row.caseId, signal)), row.scope, row.reason, row.caseStatus], query);
    }
    return load({status: "OPEN"});
  }],
  Approvals: [["REVIEWER"], () => Promise.all([pageCollection(body, "Pending payment proposals",
    "console/payment-approvals", "proposalId", ["Payment", "Maker", "Version", "Reason", "Action"], row =>
      [row.paymentRef, row.maker, row.decisionVersion, row.reason,
        action("Inspect case", signal => investigation("payment:" + row.paymentRef, signal))]),
  pageCollection(body, "Pending payout proposals", "console/payout-approvals", "proposalId",
    ["Payout", "Maker", "Version", "Reason", "Write-off (minor)", "Action"], row =>
      [row.payoutRef, row.maker, row.decisionVersion, row.reason, row.shortfallMinor,
        action("Inspect payout case", signal => investigation(row.payoutRef, signal))])])],
  "Reconciliation runs": [["AUDITOR", "ANALYST", "ADMIN"], () => {
    const result = node("div");
    const runs = "reconciliation/runs";
    const recoveryKeys = new Map();
    function show(run, moveFocus = false) {
      const path = runs + "/" + encoded(run.runId);
      result.replaceChildren();
      const results = run.results.slice(0, pageSize);
      snapshot(result, "Run " + run.runId, {...run, results});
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
    body.append(form([["id", "Run ID", {max: 36}]], "Find run", async ({id}, signal) => {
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
      ["policyVersion", "Policy version for recomputation", {max: 10, required: false}]
    ], "Run historical review", async (values, signal) => {
      const scope = Object.fromEntries(Object.entries(values).filter(([key, value]) => value && key !== "policyVersion"));
      if (scope.mode === "RECOMPUTE") {
        scope.ruleVersion = 1;
        scope.policyVersion = Number(values.policyVersion);
        if (!Number.isSafeInteger(scope.policyVersion) || scope.policyVersion < 1) throw new Error("Specify a policy version.");
      }
      const signature = JSON.stringify(scope);
      if (signature !== prior) key = crypto.randomUUID();
      prior = signature;
      const run = await api(runs, {data: scope, signal, idempotencyKey: key});
      if (!signal.aborted) show(run);
    }));
    body.append(result);
  }],
  Policies: [["AUDITOR", "ADMIN"], () => {
    lookup("Policy", "reconciliation/payout-policies/");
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
        throw new Error("Provide exact integer values for policy version and candidate limit.");
      }
      const preview = await api("reconciliation/payout-policies/preview", {data: draft, signal});
      if (signal.aborted || generation !== requested) return;
      snapshot(target, "Policy preview", preview);
      target.append(action("Publish previewed policy", async next => {
        if (generation !== requested) return;
        policyForm.inert = true;
        try {
          const published = await api("reconciliation/payout-policies", {signal: next,
            data: {draft: preview.draft, previewDigest: preview.digest}});
          if (!next.aborted) {
            invalidatePreview();
            snapshot(target, "Published policy", published);
          }
        } finally {
          policyForm.inert = false;
        }
      }));
    });
    policyForm.addEventListener("input", invalidatePreview);
    body.append(policyForm, target);
  }],
  Ledger: [["AUDITOR"], async signal => {
    const accounts = await api("ledger/accounts", {signal});
    if (signal.aborted) return;
    const balance = node("div");
    const account = selection(balance);
    table("Accounts", ["Account", "Currency", "Normal side"], accounts.map(row => [
      action(row.accountCode, next => account.show("ledger/accounts/" + encoded(row.accountCode) + "/balance", next,
        data => snapshot(balance, row.accountCode + " balance", data))), row.currency, row.normalSide]));
    body.append(balance);
    await pageCollection(body, "Posted journals", "ledger/journals", "journalId",
      ["Journal", "Debit", "Credit", "Amount (minor units)", "Currency", "Effective at", "Evidence", "Reverses journal"], row =>
        [row.journalId, row.debit, row.credit, row.amountMinor, row.currency, row.effectiveAt,
          row.eventId ?? row.adjustmentId, row.reversalOf]);
  }],
  Reports: [["AUDITOR"], () => {
    const result = node("div");
    body.append(form([["asOf", "Cutoff (ISO 8601, optional)", {required: false, max: 40}]],
      "Run report", ({asOf}, signal) => report(result, asOf.trim(), signal)), result);
  }],
  "Receipt audit": [["AUDITOR"], () => {
    const result = node("div");
    body.append(form([["action", "Action prefix", {required: false, max: 50}]],
      "Filter audit", async query => {
        result.replaceChildren();
        await load(query);
      }), result);
    function load(query) {
      return pageCollection(result, "Receipt audit events", "console/audit", "auditId",
        ["Action", "Receipt", "Actor", "Recorded at", "Correlation ID"],
        row => [row.action, row.eventId, row.actor, row.recordedAt, row.correlationId], query);
    }
    return load({});
  }],
  "Operator audit": [["AUDITOR"], () => {
    const result = node("div");
    body.append(form([["action", "Operator action prefix", {required: false, max: 50}]], "Filter operator audit",
      async query => {
        result.replaceChildren();
        await load(query);
      }), result);
    function load(query) {
      return pageCollection(result, "Operator activity", "console/operator-audit", row => ({before: row.at, cursor: row.id}),
        ["Action", "Reference", "Actor", "Recorded at"], row => [row.action, row.reference, row.actor, row.at], query);
    }
    return load({});
  }],
  Sources: [["ADMIN"], () => {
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
    if (session.oidc) {
      body.append(form([["subject", "Identity provider subject", {max: 255}], ["role", "Role", {choices:
        [["ANALYST", "Analyst"], ["REVIEWER", "Reviewer"], ["AUDITOR", "Auditor"]]}]], "Grant operator access",
        async (data, next) => {
          await api("admin/operators", {data, signal: next});
          if (!next.aborted) await openPage("Administration");
        }));
      return pageCollection(body, "Operator access", "admin/operators", "id", ["Subject", "Role", "Status", "Action"],
        row => [row.subject, row.role, row.revoked ? "Revoked" : "Active", row.revoked || row.role === "ADMIN" ? "—"
          : action("Revoke access to " + row.subject, async next => {
            await api("admin/operators/" + encoded(row.id) + "/revoke", {data: {}, signal: next});
            if (!next.aborted) await openPage("Administration");
          })]);
    }
    const records = await api("console/admin/principals", {signal});
    if (!signal.aborted) table("Configured local principals", ["Username", "Tenant", "Roles"],
      records.map(row => [row.username, row.tenant, row.roles.join(", ")]));
  }],
  Operations: [["ADMIN"], async signal => {
    const health = await fetch("/actuator/health", {credentials: "omit", signal}).then(response => response.json());
    const rows = await api("console/admin/queue", {signal});
    if (signal.aborted) return;
    body.append(node("p", "API status " + health.status), action("Refresh operations", () => openPage("Operations")));
    table("Tenant worker queue", ["Work status", "Count", "Oldest pending receipt"], rows.map(row =>
      [row.status, row.count, row.oldestPendingReceivedAt]));
  }],
  Intake: [["INGESTOR"], () => {
    const result = node("div");
    body.append(form([["event", "Synthetic event JSON", {multiline: true, max: 262144}]],
      "Submit event", async ({event}, signal) => {
        const receipt = await api("events", {raw: event, signal});
        if (!signal.aborted) {
          result.replaceChildren();
          snapshot(result, "Receipt", receipt);
          result.append(action("Check processing", async next => {
            const state = await api("events/" + encoded(receipt.eventId), {signal: next});
            if (!next.aborted) result.querySelector("pre").textContent = JSON.stringify(state, null, 2);
          }));
        }
      }), result);
  }]
};

async function report(parent, cutoff, signal) {
  if (parent !== body) parent.replaceChildren();
  const query = cutoff ? "?" + params({asOf: cutoff}) : "";
  const data = await api("reports/integrity" + query, {signal});
  if (signal.aborted) return;
  const result = node("section");
  table("Source and queue totals", ["Source", "Currency", "Received", "Completed", "Pending", "Quarantined"],
    data.sources.map(row => [row.source, row.currency, row.received, row.completed, row.pending, row.quarantined]), result);
  table("Payout totals", ["Status", "Currency", "Count", "Expected (minor)", "Observed (minor)", "Unresolved (minor)"],
    data.payouts.map(row => [row.status, row.currency, row.payouts, row.expectedMinor, row.observedMinor,
      row.unresolvedAbsoluteDeltaMinor]), result);
  table("Ledger balances", ["Account", "Currency", "Balance (minor)"],
    data.balances.map(row => [row.accountCode, row.currency, row.balanceMinor]), result);
  table("Shortfall adjustments", ["Currency", "Count", "Amount (minor)"],
    data.adjustments.map(row => [row.currency, row.adjustments, row.amountMinor]), result);
  result.prepend(node("p", "As of " + data.asOf));
  result.append(action("Download CSV", async next => {
    const blob = await api("reports/integrity.csv?" + params({asOf: data.asOf}), {signal: next, csv: true});
    const digest = await crypto.subtle.digest("SHA-256", await blob.arrayBuffer());
    const hex = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    if (next.aborted || !result.isConnected) return;
    if (hex !== data.csvSha256) {
      throw new Error("The report changed before export. Refresh the report and review the totals before downloading.");
    }
    const link = node("a");
    link.href = URL.createObjectURL(blob);
    link.download = "verity-integrity.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }));
  if (parent === body) parent.append(result);
  else parent.replaceChildren(result);
}

function available() {
  return Object.keys(pages).filter(name => !pages[name][0].length || has(...pages[name][0]));
}

function openPage(name, options = {}) {
  controller?.abort();
  controller = new AbortController();
  body.replaceChildren();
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
      if (!response.ok) throw new Error("Sign-out failed.");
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
  say("");
  note.textContent = "Checking the sign-in method…";
  try {
    const response = await fetch("/api/v1/console/login-mode", {credentials:"omit", cache:"no-store", headers:requestHeaders});
    if (!response.ok) throw new Error();
    const {mode} = await response.json();
    if (mode === "basic") {
      basic.hidden = false;
      note.textContent = "Enter your assigned credentials to access Verity.";
      return;
    }
    if (mode !== "oidc") throw new Error();
    note.textContent = "Continue securely with your organisation’s identity provider.";
    if (new URLSearchParams(location.search).get("oidc") === "denied") {
      oidc.hidden = false;
      say("This identity has no active VERITY access.", true);
      return;
    }
    const identity = await fetch("/api/v1/console/identity", {credentials:"same-origin", cache:"no-store",
      headers:requestHeaders, redirect:"manual"});
    if (!identity.ok && ![401,403].includes(identity.status)) throw new Error();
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
  }
}

// Keep a restored browser history entry from redisplaying an old session.
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
byId("retry-sign-in").onclick = restoreOperatorSession;
restoreOperatorSession();
