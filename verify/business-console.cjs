"use strict";

// Ordinary operator journey on an EMPTY loopback demo with real PostgreSQL.
// Isolate it from benchmarks and from the separate identity/permissions gate.
const assert = require("node:assert/strict");
const {createHash, randomUUID} = require("node:crypto");
const {setTimeout: delay} = require("node:timers/promises");
const path = require("node:path");
const {chromium} = require(path.resolve(".local/v20-browser/node_modules/playwright-core"));
const base = process.argv[2];
assert.match(base, /^http:\/\/127\.0\.0\.1:\d{4,5}$/, "Supply the isolated demo's loopback URL");
const roles = {analyst: "ANALYST", reviewer: "REVIEWER", auditor: "AUDIT", ingestor: "INGEST"};
const passwords = Object.fromEntries(Object.entries(roles).map(([user, name]) => {
  const value = process.env["VERITY_" + name + "_PASSWORD"];
  assert.ok(value, "Set the local demo password for " + user);
  return [user, value];
}));

async function api(user, resource, data, key) {
  const response = await fetch(base + "/api/v1/" + resource, {
    method: data ? "POST" : "GET", redirect: "error", signal: AbortSignal.timeout(10000),
    headers: {"Content-Type": "application/json",
      Authorization: "Basic " + Buffer.from(user + ":" + passwords[user]).toString("base64"),
      ...(key && {"Idempotency-Key": key})},
    body: data && JSON.stringify(data)
  });
  assert.ok(response.ok, resource + " returned HTTP " + response.status);
  return response.json();
}

async function until(read, ready, description) {
  const deadline = Date.now() + 60000;
  do {
    const value = await read();
    if (ready(value)) return value;
    await delay(150);
  } while (Date.now() < deadline);
  throw Error("Timed out waiting for " + description);
}

const receive = (source, eventType, id, amountMinor, refs, day = 1) =>
  api("ingestor", "events", {schemaVersion: 1, tenantId: "demo-merchant-01", source, eventType,
    sourceEventId: id, sourceRecordId: id, amountMinor, currency: "INR",
    occurredAt: "2025-02-0" + day + "T12:00:00Z", ...refs}).then(r => r.eventId);

const readReport = () => api("auditor", "reports/integrity");
async function drained(count) {
  return until(readReport, report => report.sources.reduce((total, row) => total + row.completed, 0) === count,
    count + " completed receipts");
}

function checkBalances(report, bank, receivable, expense) {
  const amounts = Object.fromEntries(report.balances.map(row => [row.accountCode, row.balanceMinor]));
  assert.equal(amounts.BANK_CASH, bank);
  assert.equal(amounts.PROCESSOR_RECEIVABLE, receivable);
  assert.equal(amounts.SETTLEMENT_SHORTFALL_EXPENSE ?? 0, expense);
}

async function seed() {
  const start = await readReport();
  assert.deepEqual(start.sources, [], "Use a fresh demo database, never an existing installation");
  const items = [];
  for (let i = 0; i < 51; ++i) {
    // Nested prefixes select exactly 24, 25, 26, 50 and 51 records.
    const suffix = (i < 24 ? "aaaa" : i === 24 ? "aaab" : i === 25 ? "aab" : i < 50 ? "ab" : "b")
      + String(i).padStart(2, "0");
    const paymentRef = ("pay-" + suffix).padEnd(i === 0 ? 128 : 0, "x");
    const payoutRef = "out-" + suffix;
    const orderRef = "order-" + i;
    const day = i === 50 ? 2 : 1;
    const order = await receive("MERCHANT", "ORDER_CREATED", orderRef, 100, {paymentRef, orderRef}, day);
    const capture = await receive("PROCESSOR", "CAPTURE", "cap-" + i, 90, {paymentRef, payoutRef, orderRef}, day);
    await receive("PROCESSOR", "PAYOUT_DECLARED", "decl-" + i, 90, {payoutRef}, day);
    const bank = await receive("BANK", "BANK_SETTLEMENT", "bank-" + i, 80, {payoutRef}, day);
    await receive("BANK", "SOURCE_WINDOW_CLOSED", "close-" + i, 0, {payoutRef}, day);
    items.push({paymentRef, payoutRef, order, capture, bank});
  }
  const report = await drained(255);
  checkBalances(report, 4080, 510, 0);
  for (const row of items.slice(0, 26)) {
    for (const payment of [true, false]) {
      const id = payment ? "payment:" + row.paymentRef : row.payoutRef;
      const detail = await api("analyst", "cases/" + encodeURIComponent(id));
      const decision = detail.history.at(-1);
      assert.equal(decision.deltaMinor, -10);
      const target = payment ? "payments/" + row.paymentRef + "/investigation/proposals"
        : "payouts/" + row.payoutRef + "/resolutions";
      const proposal = await api("analyst", target, {proposalId: randomUUID(), expectedVersion: decision.version,
        evidenceEventId: payment ? row.capture : row.bank, reason: "Investigate the ten paise difference",
        ...(!payment && {writeOffShortfall: row === items[0]})});
      if (payment) row.paymentProposal = proposal.proposalId;
      else row.payoutProposal = proposal.proposalId;
    }
  }
  return {items, cutoff: report.asOf};
}

function ui(page) {
  const button = name => page.getByRole("button", {name, exact: true});
  const label = name => page.getByLabel(name, {exact: true});
  const grid = name => page.getByRole("table", {name, exact: true});
  async function login(user) {
    await page.goto(base + "/console/index.html");
    await label("Username").fill(user);
    await label("Password").fill(passwords[user]);
    await button("Sign in").click();
    await button(user === "ingestor" ? "Submit event" : "Transactions").waitFor();
  }
  async function fits() {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), page.viewportSize().width);
    // A long reference can paint over adjacent amounts without causing page overflow.
    const spill = await page.locator("#body td button:visible").evaluateAll(buttons =>
      buttons.filter(button => {
        const bounds = button.closest("td").getBoundingClientRect();
        const rect = button.getBoundingClientRect();
        return rect.width && (rect.left < bounds.left-1 || rect.right > bounds.right+1
          || button.scrollWidth > button.clientWidth+1);
      }).length);
    assert.equal(spill, 0, "Table action painted outside its cell");
  }
  return {button, label, grid, login, fits};
}

async function collections(page, items) {
  const {button, grid, label, fits} = ui(page);
  for (const kind of ["Payment", "Payout"]) {
    const resource = kind.toLowerCase() + "s";
    const title = kind + " results";
    const refs = items.map(r => r[kind.toLowerCase() + "Ref"]);
    await button(kind === "Payment" ? "Transactions" : "Settlements").click();
    await grid(title).waitFor();
    for (const [suffix, count] of [["aaaa", 24], ["aaab", 1], ["aaa", 25], ["aa", 26], ["a", 50], ["", 51]]) {
      const prefix = (kind === "Payment" ? "pay-" : "out-") + suffix;
      await label("Reference prefix").fill(prefix);
      await button("Filter " + resource).click();
      const observed = [];
      while (true) {
        await grid(title).waitFor();
        const keys = await grid(title).getByRole("button").allTextContents();
        assert.equal(keys.length, Math.min(25, count - observed.length));
        observed.push(...keys);
        if (observed.length >= count) break;
        await button("Next page").press("Enter");
        await page.waitForFunction(last => !Array.from(document.querySelectorAll("td button"))
          .some(b => b.textContent === last), keys.at(-1));
        assert.equal(await page.evaluate(() => document.activeElement.textContent), title);
      }
      assert.deepEqual(observed, refs.filter(ref => ref.startsWith(prefix)).sort());
      assert.equal(await button("Next page").count(), 0);
      await fits();
    }
    await button("First page").press("Enter");
    await button(refs[0]).waitFor();
    // Hold the older real response until the second selection has rendered.
    const older = base + "/api/v1/" + resource + "/" + refs[0];
    const release = Promise.withResolvers();
    const intercepted = page.waitForRequest(older);
    await page.route(older, async route => {
      const response = await route.fetch();
      await release.promise;
      await route.fulfill({response});
    }, {times: 1});
    await button(refs[0]).click();
    try {
      await intercepted;
      assert.match(await page.locator("#notice").innerText(), /Loading/);
      await button(refs[1]).click();
      await grid("Evidence lifecycle").waitFor();
    } finally {
      release.resolve();
    }
    await page.waitForFunction(ref => Array.from(document.querySelectorAll("td button"))
      .some(b => b.textContent === ref && !b.disabled), refs[0]);
    await page.getByText("Original decision · Rule", {exact:false}).click();
    assert.equal(JSON.parse(await page.locator("#body pre").innerText())[kind.toLowerCase() + "Ref"], refs[1]);
    assert.deepEqual(await grid("Reconciliation in INR").locator("tbody td").allTextContents(),
      [refs[1], "AMOUNT_MISMATCH", kind === "Payment" ? "₹1.00" : "₹0.90",
        kind === "Payment" ? "₹0.90" : "₹0.80", "−₹0.10"]);
    await label("Reference prefix").fill("absent");
    await button("Filter " + resource).click();
    await page.getByText("No records found.", {exact: true}).waitFor();
    assert.equal(await page.locator("#body pre").count(), 0);
  }
}

async function caseSelection(page, items) {
  const {button, grid, label, fits} = ui(page);
  await button("Investigations").click();
  await label("Reason code").fill("BANK_NET_DIFFERS");
  await button("Filter cases").click();
  const first = items[0].payoutRef;
  const second = items[1].payoutRef;
  const older = base + "/api/v1/cases/" + first + "?limit=26";
  const intercepted = page.waitForRequest(older);
  const release = Promise.withResolvers();
  const returned = Promise.withResolvers();
  await page.route(older, async route => {
    try {
      const response = await route.fetch();
      await release.promise;
      await route.fulfill({response});
    } finally {
      returned.resolve();
    }
  }, {times: 1});
  await button(first).click();
  try {
    await intercepted;
    await button(second).press("Enter");
    await grid("Decision history").waitFor();
  } finally {
    release.resolve();
  }
  await returned.promise;
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  assert.equal(await page.locator("#body h2").first().innerText(), second);
  assert.ok((await grid("Proposal history").innerText()).includes(items[1].bank));
  await fits();
}

async function runPages(page, cutoff) {
  const {button, label} = ui(page);
  for (const count of [50, 51]) {
    const key = randomUUID();
    const scope = {kind: "payment", mode: "REVIEW", asOf: cutoff,
      from: "2025-02-01T00:00:00Z", until: count === 50 ? "2025-02-02T00:00:00Z" : "2025-02-03T00:00:00Z"};
    const run = await api("analyst", "reconciliation/runs", scope, key);
    await until(() => api("analyst", "reconciliation/runs/" + run.runId), r => r.status === "COMPLETED", "review");
    await button("Reconciliation runs").click();
    await label("Run ID").fill(run.runId);
    await button("Find run").click();
    const ordinals = [];
    while (ordinals.length < count) {
      await page.waitForFunction(start => {
        const view = document.querySelector("#body pre");
        return view && JSON.parse(view.textContent).results[0]?.ordinal === start;
      }, ordinals.length + 1);
      const rows = JSON.parse(await page.locator("#body pre").textContent()).results;
      assert.equal(rows.length, Math.min(25, count - ordinals.length));
      ordinals.push(...rows.map(row => row.ordinal));
      if (ordinals.length < count) await button("Next results").press("Enter");
    }
    assert.deepEqual(ordinals, Array.from({length: count}, (_, i) => i + 1));
    assert.equal(await button("Next results").count(), 0);
  }
}

async function approval(page, items, payment) {
  const {button, grid, label, fits} = ui(page);
  const key = payment ? "payment" : "payout";
  const target = items[0];
  const reference = target[key + "Ref"];
  const pending = await api("reviewer", "console/" + key + "-approvals?limit=100");
  assert.deepEqual(pending.map(p => p.proposalId), items.slice(0, 26).map(p => p[key + "Proposal"]).sort());
  await button("Approvals").click();
  const table = grid("Pending " + key + " proposals");
  await table.waitFor();
  const controls = table.locator("../..");
  const observed = () => table.locator("tbody tr td:first-child").allTextContents();
  assert.deepEqual(await observed(), pending.slice(0, 25).map(p => p[key + "Ref"]));
  await controls.getByRole("button", {name: "Next page"}).press("Enter");
  await table.getByRole("cell", {name: pending[25][key + "Ref"], exact: true}).waitFor();
  assert.deepEqual(await observed(), [pending[25][key + "Ref"]]);
  assert.equal(await controls.getByRole("button", {name: "Next page"}).count(), 0);
  if (pending[25][key + "Ref"] !== reference) {
    await controls.getByRole("button", {name: "First page"}).click();
  }
  await table.getByRole("row").filter({hasText: reference}).getByRole("button").press("Enter");
  const last = grid("Decision history").locator("tbody tr").last();
  await last.waitFor();
  assert.deepEqual((await last.locator("td").allTextContents()).slice(4, 8),
    ["INR", payment ? "100" : "90", payment ? "90" : "80", "-10"]);
  const receipt = payment ? target.capture : target.bank;
  await grid("Proposal history").getByRole("cell", {name: receipt, exact: true}).waitFor();
  await button("Review proposal").press("Enter");
  assert.ok((await page.locator("[data-review]").innerText()).includes(receipt));
  await fits();
  await label("Review reason").fill("Checked the original receipt and amount");
  await button("Record review").click();
  await page.getByText("Review recorded for proposal " + target[key + "Proposal"], {exact: false}).waitFor();
  await button("Approvals").click();
  await table.waitFor();
  assert.equal((await observed()).length, 25);
  assert.ok(!(await observed()).includes(reference));
  assert.equal(await controls.getByRole("button", {name: "Next page"}).count(), 0);
}

async function reversal(page, item) {
  const {button, label} = ui(page);
  async function open(user) {
    await ui(page).login(user);
    await button("Investigations").click();
    await label("Status").selectOption("MANUALLY_RESOLVED");
    await button("Filter cases").click();
    await button(item.payoutRef).click();
    await button("Shortfall reversal").click();
    await page.getByRole("heading", {name: "Reverse shortfall of 10 INR minor units"}).waitFor();
  }
  await open("analyst");
  await label("Reversal evidence").selectOption(item.bank);
  await label("Current payout policy version").fill("1");
  await label("Reversal reason").fill("Restore the receivable pending statement review");
  await button("Propose reversal").click();
  await page.getByRole("heading", {name: "Reversal proposal"}).waitFor();
  await page.getByText("View complete record",{exact:true}).click();
  const proposal = JSON.parse(await page.locator("#body pre:visible").last().textContent());
  await open("reviewer");
  await label("Reversal proposal ID").fill(proposal.draft.proposalId);
  await button("Inspect reversal").click();
  await label("Reversal review reason").fill("Reviewed the original adjustment");
  await button("Approve and post reversal").click();
  await page.getByRole("heading", {name: "Reversal posted"}).waitFor();
  const journals = await api("auditor", "ledger/journals?limit=200");
  const original = journals.find(j => j.adjustmentId === item.payoutProposal);
  assert.equal(journals.length, 104);
  assert.equal(original.amountMinor, 10);
  const reversing = journals.filter(j => j.reversalOf === original.journalId);
  assert.equal(reversing.length, 1);
  assert.deepEqual([reversing[0].debit, reversing[0].credit, reversing[0].amountMinor],
    [original.credit, original.debit, original.amountMinor]);
}

async function exportReport(page, before) {
  const {button, label, fits} = ui(page);
  await button("Reports").click();
  await label("Cutoff (ISO 8601, optional)").fill(before.asOf);
  await button("Run report").click();
  // Exercise the UI's snapshot comparison with two actual reports. The first
  // response is the current, post-reversal CSV for a pre-reversal preview.
  const downloads = [];
  const record = file => downloads.push(file);
  page.on("download", record);
  const csv = base + "/api/v1/reports/integrity.csv";
  await page.route(csv + "?*", async route => {
    const response = await route.fetch({url: csv});
    assert.equal(response.status(), 200);
    await route.fulfill({response});
  }, {times: 1});
  await button("Download CSV").click();
  await page.getByText("The report changed before export.", {exact: false}).waitFor();
  assert.equal(downloads.length, 0);
  await button("Run report").click();
  const download = page.waitForEvent("download");
  await button("Download CSV").click();
  const file = await download;
  page.off("download", record);
  assert.equal(downloads.length, 1);
  const bytes = await require("node:fs/promises").readFile(await file.path());
  assert.equal(createHash("sha256").update(bytes).digest("hex"), before.csvSha256);
  assert.ok(bytes.toString().includes('"ledger","PROCESSOR_RECEIVABLE","INR","balanceMinor","500"'));
  await fits();
}

// Compare consecutive rendered pages to one wider, stable API read. Check
// every visible row in order, including the compound cursor in operator audit.
async function continuation(page, title, path, columns) {
  const {grid, fits} = ui(page);
  const rows = await api("auditor", path + (path.includes("?") ? "&" : "?") + "limit=51");
  assert.equal(rows.length, 51, title);
  const table = grid(title);
  const controls = table.locator("../..");
  await table.waitFor();
  async function compare(offset) {
    const expected = rows.slice(offset, offset + 25).map(r => columns.map(([, key]) => String(r[key] ?? "—")));
    const rendered = await table.locator("tbody tr").evaluateAll((tr, indices) =>
      tr.map(row => indices.map(i => {
        const cell = row.cells[i];
        const time = cell.querySelector("time");
        if (!time) return cell.textContent;
        const expectedTime = new Intl.DateTimeFormat("en-GB", {day:"2-digit",month:"short",year:"numeric",
          hour:"2-digit",minute:"2-digit",timeZone:"UTC",hourCycle:"h23"}).format(new Date(time.dateTime)) + " UTC";
        if (cell.textContent !== expectedTime) throw new Error("Rendered UTC timestamp differs");
        return time.dateTime;
      })), columns.map(([i]) => i));
    assert.deepEqual(rendered, expected, title + " at " + offset);
    await fits();
  }
  const first = controls.getByRole("button", {name: "First page"});
  await compare(0);
  await controls.getByRole("button", {name: "Next page"}).press("Enter");
  await first.waitFor();
  await compare(25);
  await first.press("Enter");
  await first.waitFor({state: "detached"});
  await compare(0);
}

async function activityPages(page, {paymentRef}) {
  const {button, label} = ui(page);
  await button("Investigations").click();
  await continuation(page, "Cases", "cases?status=OPEN", [[0,"caseId"],[1,"scope"],[2,"reason"],[3,"caseStatus"]]);
  await button("Receipt audit").click();
  await continuation(page, "Receipt audit events", "console/audit",
    [[0,"action"],[1,"eventId"],[2,"actor"],[3,"recordedAt"],[4,"correlationId"]]);
  await button("Operator audit").click();
  await continuation(page, "Operator activity", "console/operator-audit",
    [[0,"action"],[1,"reference"],[2,"actor"],[3,"at"]]);
  await button("Transactions").click();
  await label("Reference").fill(paymentRef);
  await button("Find payment").click();
  await continuation(page, "Evidence lifecycle", "console/payments/" + paymentRef + "/lifecycle",
    [[0,"recordedAt"],[1,"occurredAt"],[2,"source"],[3,"sourceEventId"],[4,"eventType"],
      [5,"action"],[6,"amountMinor"],[7,"currency"],[8,"eventId"]]);
}

async function sourceReversals() {
  const payoutRef = "source-reversal";
  const payment = {paymentRef: "source-payment", payoutRef};
  await receive("PROCESSOR", "CAPTURE", "original-capture", 1000, payment);
  const charge = await receive("PROCESSOR", "CHARGEBACK_DEBIT", "charge", 90,
    {...payment, relatedRecordRef: "original-capture"});
  const credit = await receive("BANK", "BANK_SETTLEMENT", "credit", 800, {payoutRef});
  const undoCharge = await receive("PROCESSOR", "CHARGEBACK_REVERSAL", "undo-charge", 90,
    {...payment, relatedRecordRef: "charge"});
  const undoCredit = await receive("BANK", "BANK_REVERSAL", "undo-credit", -800,
    {payoutRef, relatedRecordRef: "credit"});
  await drained(291);
  const journals = await api("auditor", "ledger/journals?limit=200");
  for (const [parent, child, amount] of [[charge, undoCharge, 90], [credit, undoCredit, 800]]) {
    const originals = journals.filter(j => j.eventId === parent);
    const reversals = journals.filter(j => j.eventId === child);
    assert.equal(originals.length, 1);
    assert.equal(reversals.length, 1);
    const [original] = originals;
    const [reversal] = reversals;
    assert.equal(original.amountMinor, amount);
    assert.deepEqual([reversal.reversalOf, reversal.amountMinor, reversal.debit, reversal.credit],
      [original.journalId, amount, original.credit, original.debit]);
  }
}

async function allocation(page) {
  const {button, label, fits, login} = ui(page);
  const payoutRef = "split-".padEnd(128, "x");
  await receive("PROCESSOR", "CAPTURE", "split-cap", 100, {paymentRef: "split-pay", payoutRef});
  const anchor = await receive("PROCESSOR", "PAYOUT_DECLARED", "split-decl", 100, {payoutRef});
  await receive("BANK", "BANK_SETTLEMENT", "part-a", 40, {payoutRef, relatedRecordRef: "split-decl"});
  await receive("BANK", "BANK_SETTLEMENT", "part-b", 60, {payoutRef});
  await drained(259);
  await login("analyst");
  await button("Allocations").click();
  await label("Payout reference").fill(payoutRef);
  assert.equal(await label("Payout reference").inputValue(), payoutRef);
  await label("Anchor receipt ID").fill(anchor);
  await label("Payout policy version").fill("1");
  await button("Generate recommendation").press("Enter");
  await page.getByRole("heading", {name: /Recommendation .* UNIQUE/}).waitFor();
  await fits();
  const draft = JSON.parse(await page.locator("details pre").textContent());
  await login("reviewer");
  await button("Allocations").click();
  await label("Lookup payout").fill(payoutRef);
  await label("Record ID").fill(draft.recommendationId);
  await button("Inspect allocation").click();
  await label("Allocation review note").fill("Verified forty and sixty against one hundred");
  await button("Approve allocation").click();
  await page.getByRole("heading", {name: "Approval history"}).waitFor();
  await fits();
  checkBalances(await readReport(), 4180, 510, 0);
}

async function historicalProposal(page, item) {
  const {button, label, grid, fits} = ui(page);
  const {paymentRef} = item;
  for (let i = 0; i < 25; i++) {
    const receipt = await receive("PROCESSOR", "CAPTURE", "history-" + i, 1, {paymentRef});
    await until(() => api("auditor", "events/" + receipt), r => r.processingStatus === "DONE", "history entry");
  }
  await button("Investigations").click();
  await label("Reason code").fill("MULTIPLE_EXACT_REFERENCE_CANDIDATES");
  await button("Filter cases").click();
  await button("payment:" + paymentRef).click();
  await button("More history").waitFor();
  assert.ok(await button("Load remaining history to review").isDisabled());
  await button("More history").press("Enter");
  await grid("Proposal history").getByText("No longer current").waitFor();
  assert.equal(await button("Review proposal").count(), 0);
  assert.equal(await grid("Decision history").locator("tbody tr").count(), 26);
  assert.equal(await page.evaluate(() => document.activeElement.tagName), "SECTION");
  await fits();
}

async function exactAmounts(page) {
  const {login, button, label, grid, fits} = ui(page);
  await login("ingestor");
  for (const [source, eventType, minor] of [["MERCHANT", "ORDER_CREATED", "9007199254740993"],
    ["PROCESSOR", "CAPTURE", "9007199254740992"]]) {
    const row = {schemaVersion: 1, source, eventType, tenantId: "demo-merchant-01", orderRef: "large-order",
      paymentRef: "large-pay", sourceEventId: "large-" + source, sourceRecordId: "large-" + source,
      amountMinor: "exact", currency: "INR", occurredAt: "2025-02-04T12:00:00Z"};
    await label("Synthetic event JSON").fill(JSON.stringify(row).replace('"exact"', minor));
    const accepted = page.waitForResponse(r => r.url() === base + "/api/v1/events" && r.status() === 202);
    await button("Submit event").click();
    const receipt = await (await accepted).json();
    await until(() => api("auditor", "events/" + receipt.eventId), r => r.processingStatus === "DONE", "intake");
  }
  await login("auditor");
  await button("Transactions").click();
  await label("Reference").fill("large-pay");
  await button("Find payment").press("Enter");
  const table = grid("Reconciliation in INR");
  await table.waitFor();
  assert.deepEqual((await table.locator("tbody td").allTextContents()).slice(2),
    ["₹9,00,71,99,25,47,409.93", "₹9,00,71,99,25,47,409.92", "−₹0.01"]);
  await fits();
}

async function main() {
  const {items, cutoff} = await seed();
  console.log("PASS 255 receipts and 52 proposals on separate payment and payout decisions");
  const browser = await chromium.launch({channel: "msedge", headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const {login, button} = ui(page);
    await login("analyst");
    await collections(page, items);
    await caseSelection(page, items);
    console.log("PASS both collections, exact final pages, keyboard focus, empty filters and delayed responses");
    await runPages(page, cutoff);
    console.log("PASS 50 and 51 recorded payment decisions with contiguous ordinals");
    await login("reviewer");
    await approval(page, items, true);
    await approval(page, items, false);
    const before = await readReport();
    checkBalances(before, 4080, 500, 10);
    console.log("PASS both queues from 26 to 25, evidence, review and 10 paise shortfall");
    await reversal(page, items[0]);
    checkBalances(await readReport(), 4080, 510, 0);
    await login("auditor");
    await exportReport(page, before);
    await button("Ledger").click();
    await continuation(page, "Posted journals", "ledger/journals",
      [[0,"journalId"],[1,"debit"],[2,"credit"],[3,"amountMinor"],[4,"currency"],[5,"effectiveAt"],[7,"reversalOf"]]);
    console.log("PASS linked compensation, pinned historical CSV and journal continuation");
    await allocation(page);
    await historicalProposal(page, items[2]);
    await exactAmounts(page);
    console.log("PASS superseded proposal after 26 decisions and exact one-paise difference above 2^53");
    await activityPages(page, items[2]);
    console.log("PASS cases, receipt and operator audit, and long payment lifecycle page return");
    await sourceReversals();
    console.log("PASS 291 completed events including linked bank and chargeback reversals");
    assert.deepEqual(errors, []);
    console.log("PASS 128-character allocation generation, replay and approval at 390 px. Edge " + browser.version());
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
