const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {execFileSync} = require("node:child_process");
const {chromium} = require(path.resolve(".local/v20-browser/node_modules/playwright-core"));

const [base, evidence] = process.argv.slice(2);
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const reference = "console-payment";
const payout = "console-payout";
const observed = {};
const accounts = {
  ingestor: "INGEST", analyst: "ANALYST", reviewer: "REVIEWER",
  auditor: "AUDIT", "auditor-two": "SECOND_AUDIT", administrator: "ADMIN"
};

const project = process.env.VERITY_CONSOLE_TEST_PROJECT;
assert.match(project, /^verity-console-[a-f0-9]{10}$/);
function docker(...args) {
  return execFileSync("wsl", ["-d", process.env.VERITY_CONSOLE_TEST_DISTRO, "--", "docker", ...args],
    {encoding: "utf8", timeout: 30000});
}
assert.equal(docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}',
  project + "-db-1").trim(), project);
assert.equal(docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}',
  project + "-worker-1").trim(), project);
function postgres(sql) {
  return execFileSync("wsl", ["-d", process.env.VERITY_CONSOLE_TEST_DISTRO, "--", "docker", "exec", "-i",
    project + "-db-1", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1", "-U", "verity_bootstrap", "-d", "verity"],
    {input: sql + "\n", encoding: "utf8", timeout: 30000}).trim();
}

async function main() {
  const browser = await chromium.launch({channel: "msedge", headless: true});
  let page;
  try {
    const context = await browser.newContext({acceptDownloads: true});
    page = await context.newPage();
    page.setDefaultTimeout(15000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const button = name => page.getByRole("button", {name, exact: true});
    const label = name => page.getByLabel(name, {exact: true});
    const view = name => page.getByRole("heading", {name, exact: true}).waitFor();
    const signIn = async user => {
      await label("Username").fill(user);
      await label("Password").fill(process.env["VERITY_" + accounts[user] + "_PASSWORD"]);
      await label("Password").press("Enter");
      await button("Sign out").waitFor();
    };
    const signOut = () => button("Sign out").click();

    await page.goto(base + "/console/index.html");
    const unauthenticated = await context.request.get(base + "/api/v1/cases");
    assert.ok([401, 403].includes(unauthenticated.status()));
    const ingestor = "Basic " + Buffer.from("ingestor:" + process.env.VERITY_INGEST_PASSWORD).toString("base64");
    // Check only the documented fixture operations on the isolated local project.
    const matrix = await fs.readFile(path.resolve("docs/API-COVERAGE.md"), "utf8");
    const routes = matrix.split("\n").filter(line => /^\| (GET|POST) /.test(line));
    assert.equal(routes.length, 63);
    const probeId = "00000000-0000-4000-8000-000000000001";
    const analystAuth = "Basic " + Buffer.from("analyst:" + process.env.VERITY_ANALYST_PASSWORD).toString("base64");
    const checks = [];
    for (const line of routes) {
      const [, method, raw, , roles] = line.split("|").map(field => field.trim());
      const template = raw.slice(1, -1);
      assert.ok(template.startsWith("/api/v1/") || template === "/actuator/health");
      const target = template.replace("{collection}", "payments").replace(/\{[^}]+\}/g, probeId);
      const send = async headers => {
        const response = await context.request.fetch(base + target, {
          method, headers, maxRedirects: 0, ...(method === "POST" && {data: {}})
        });
        const code = response.status();
        await response.dispose();
        return code;
      };
      const anonymous = await send({});
      const row = {method, template, anonymous};
      if (["/actuator/health", "/api/v1/console/login-mode"].includes(template)) {
        assert.equal(anonymous, 200, template);
      } else if (template === "/api/v1/signed-events") {
        assert.equal(anonymous, 401, template);
      } else {
        assert.ok([401, 403].includes(anonymous), method + " " + template + " anonymous " + anonymous);
        if (template !== "/api/v1/console/identity") {
          row.deniedRole = roles.includes("INGESTOR") ? "ANALYST" : "INGESTOR";
          assert.ok(!roles.includes(row.deniedRole));
          row.denial = await send({Authorization: row.deniedRole === "ANALYST" ? analystAuth : ingestor});
          assert.equal(row.denial, 403, method + " " + template);
        }
      }
      if (anonymous === 401 || anonymous === 403) {
        row.malformed = await send({Authorization: "Basic !!!"});
        assert.equal(row.malformed, 401, method + " " + template + " invalid encoding");
      }
      checks.push(row);
    }
    await fs.writeFile(path.join(evidence, "route-checks.json"), JSON.stringify(checks, null, 2));
    const originTest = {schemaVersion: 1, tenantId: "demo-merchant-01", source: "MERCHANT",
      sourceEventId: "origin-check", sourceRecordId: "origin-check", eventType: "ORDER_CREATED",
      paymentRef: "origin-check", orderRef: "origin-check", amountMinor: 90,
      currency: "INR", occurredAt: "2025-01-01T00:00:00Z"};
    for (const headers of [
      {"Origin": "http://127.0.0.1:1"},
      {"Origin": "null"},
      {"Origin": base + "/"},
      {"Sec-Fetch-Site": "cross-site"},
      {"Origin": base, "Sec-Fetch-Site": "same-site"}
    ]) {
      const denied = await context.request.post(base + "/api/v1/events", {
        headers: {...headers, Authorization: ingestor}, data: originTest
      });
      assert.equal(denied.status(), 403);
    }
    assert.equal(postgres("SELECT count(*) FROM source_events WHERE source_event_id='origin-check'"), "0");
    await label("Username").fill("analyst");
    await label("Password").fill("invalid-fixture-password");
    await button("Sign in").click();
    await page.getByText("Sign-in failed. Check the credentials.").waitFor();
    await signIn("ingestor");
    async function ingest(source, eventType, sourceRecordId, amountMinor, refs = {paymentRef: reference, orderRef: "console-order"}) {
      const event = {schemaVersion: 1, tenantId: "demo-merchant-01", source, eventType, sourceRecordId,
        sourceEventId: sourceRecordId, ...refs, amountMinor,
        currency: "INR", occurredAt: "2025-01-01T00:00:00Z"};
      await label("Synthetic event JSON").fill(JSON.stringify(event));
      const receipt = page.waitForResponse(response => response.url().endsWith("/api/v1/events") && response.request().method() === "POST");
      await button("Submit event").click();
      const response = await receipt;
      assert.equal(response.status(), 202, await response.text());
      const data = await response.json();
      await button("Check processing").waitFor();
      return data.eventId;
    }
    const orderId = await ingest("MERCHANT", "ORDER_CREATED", "console-order", 100);
    const captureId = await ingest("PROCESSOR", "CAPTURE", "console-capture", 90);
    await ingest("PROCESSOR", "CAPTURE", "payout-capture", 100, {paymentRef: "payout-payment", payoutRef: payout});
    await ingest("PROCESSOR", "PAYOUT_DECLARED", "payout-declaration", 100, {payoutRef: payout});
    const bankId = await ingest("BANK", "BANK_SETTLEMENT", "payout-bank", 90, {payoutRef: payout});
    await ingest("BANK", "SOURCE_WINDOW_CLOSED", "payout-closure", 0, {payoutRef: payout});
    await signOut();
    await signIn("analyst");
    const desktop = page.viewportSize();
    await page.setViewportSize({width: 390, height: 844});
    const nav = page.getByRole("navigation", {name: "Operations"});
    const payments = nav.getByRole("button", {name: "Transactions", exact: true});
    const listUrl = "**/api/v1/console/payments?*";
    let unblock;
    const gate = new Promise(resolve => { unblock = resolve; });
    await page.route(listUrl, async route => {
      await gate;
      await route.continue();
    }, {times: 1});
    const pending = page.waitForRequest(listUrl);
    await payments.press("Enter");
    await pending;
    try {
      await page.getByRole("status").filter({hasText: "Loading\u2026"}).waitFor({timeout: 3000});
      assert.equal(await payments.getAttribute("aria-current"), "page");
      assert.equal(await page.evaluate(() => document.activeElement.id), "heading");
      await button("Overview").press("Enter");
      await view("Overview");
    } finally {
      unblock();
    }
    await page.route(listUrl, route => route.fulfill({status: 503}), {times: 1});
    await payments.press("Enter");
    await page.getByText("The service is unavailable. Try again after recovery.").waitFor();
    await payments.press("Enter");
    await page.getByRole("table", {name: "Payment results"}).waitFor();
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.setViewportSize(desktop);
    observed.keyboardRecovery = true;
    await page.getByRole("table", {name: "Payment results"}).waitFor();
    await label("Reference prefix").fill("absent");
    await button("Filter payments").click();
    await page.getByText("No records found.").waitFor();
    await label("Reference prefix").fill("console-");
    await button("Filter payments").click();
    await page.getByRole("table", {name: "Payment results"}).waitFor();
    await label("Reference").fill(reference);
    await button("Find payment").click();
    await view("Payment");
    const payment = JSON.parse(await page.locator("pre").textContent());
    assert.equal(payment.expectedMinor, "100");
    assert.equal(payment.observedMinor, "90");
    assert.equal(BigInt(payment.expectedMinor) - BigInt(payment.observedMinor), 10n);
    const lifecycle = page.getByRole("table", {name: "Evidence lifecycle"});
    await lifecycle.getByRole("cell", {name: "ORDER_CREATED", exact: true}).first().waitFor();
    await lifecycle.getByRole("cell", {name: captureId, exact: true}).first().waitFor();
    await button("Investigations").click();
    const caseButton = button("payment:" + reference);
    for (let attempts = 0; attempts < 15 && !(await caseButton.count()); attempts++) {
      await button("Filter cases").click();
      await page.waitForTimeout(300);
    }
    await caseButton.press("Enter");
    await view("Decision history");
    assert.ok(await page.getByRole("heading", {name: "payment:" + reference, exact: true})
      .evaluate(el => el === document.activeElement));
    await page.getByText("Source evidence for version", {exact: false}).last().click();
    await page.getByText("console-capture", {exact: false}).filter({visible: true}).first().waitFor();
    await label("Note").fill("<b>Tenant-scoped fixture note</b>");
    await button("Add note").click();
    await page.getByRole("cell", {name: "<b>Tenant-scoped fixture note</b>"}).waitFor();
    assert.equal(await page.locator("b").count(), 0);
    const auth = user => ({Authorization: "Basic " +
      Buffer.from(user + ":" + process.env["VERITY_" + accounts[user] + "_PASSWORD"]).toString("base64")});
    const checkQueue = require("./approval-pages.cjs");
    const draftRequest = suffix => page.waitForRequest(req => req.method() === "POST" && req.url().endsWith(suffix));
    const paymentDraft = draftRequest("/investigation/proposals");
    await label("Proposal reason").fill("Order 100 and capture 90");
    await button("Propose resolution").click();
    await page.getByRole("cell", {name: "Order 100 and capture 90"}).waitFor();
    assert.equal(await button("Review proposal").count(), 0);
    const proposalRequest = await context.request.get(base + "/api/v1/payments/" + reference + "/investigation/proposals", {
      headers: {Authorization: "Basic " + Buffer.from("analyst:" + process.env.VERITY_ANALYST_PASSWORD).toString("base64")}
    });
    assert.equal(proposalRequest.status(), 200);
    const [proposal] = await proposalRequest.json();
    const makerReview = await context.request.post(base + "/api/v1/payments/" + reference + "/investigation/proposals/" + proposal.proposalId + "/review", {
      headers: {Authorization: "Basic " + Buffer.from("analyst:" + process.env.VERITY_ANALYST_PASSWORD).toString("base64")},
      data: {expectedVersion: proposal.decisionVersion, verdict: "APPROVED", reason: "Forbidden maker review"}
    });
    assert.equal(makerReview.status(), 403);
    observed.paymentQueue = await checkQueue(context, auth, base, "payment", await paymentDraft);
    await button("Settlements").click();
    await label("Reference").fill(payout);
    await button("Find payout").click();
    await view("Payout");
    const payoutResult = JSON.parse(await page.locator("pre").textContent());
    assert.equal(payoutResult.expectedNetMinor, "100");
    assert.equal(payoutResult.observedNetMinor, "90");
    assert.ok(payoutResult.evidenceEventIds.includes(bankId));
    assert.deepEqual(payoutResult.allocatedEventIds, []);
    await lifecycle.getByRole("cell", {name: bankId, exact: true}).first().waitFor();
    await button("Investigations").click();
    await button(payout).click();
    await label("Evidence receipt").selectOption(bankId);
    const payoutDraft = draftRequest("/resolutions");
    await label("Payout resolution").selectOption("write-off");
    await label("Proposal reason").fill("Bank closed with 10 outstanding");
    await button("Propose resolution").click();
    await page.getByRole("cell", {name: "Bank closed with 10 outstanding"}).waitFor();
    observed.payoutQueue = await checkQueue(context, auth, base, "payout", await payoutDraft);
    const runResult = page.locator("pre");
    const readRun = async () => JSON.parse(await runResult.textContent());
    async function awaitRun(status) {
      for (let attempts = 0; attempts < 40 && (await readRun()).status !== status; attempts++) {
        await button("Refresh run").click();
        await page.waitForTimeout(250);
      }
      const run = await readRun();
      assert.equal(run.status, status);
      return run;
    }
    async function submitRun({window = false} = {}) {
      await button("Reconciliation runs").click();
      if (window) {
        await label("Window start (ISO 8601)").fill("2024-12-31T00:00:00Z");
        await label("Window end (ISO 8601)").fill("2025-01-02T00:00:00Z");
        await label("Run mode").selectOption("RECOMPUTE");
        await label("Policy version for recomputation").fill("1");
      } else {
        await label("Scope reference").fill(reference);
      }
      await label("Historical cutoff (ISO 8601)").fill(new Date(Date.now() - 100).toISOString());
      await button("Run historical review").click();
      await button("Refresh run").waitFor();
    }
    await submitRun();
    const reconciled = await awaitRun("COMPLETED");
    assert.equal(reconciled.summary.resultCount, 1);
    await submitRun({window: true});
    const recomputed = await awaitRun("COMPLETED");
    assert.equal(recomputed.scope.policyVersion, 1);
    assert.equal(recomputed.scope.mode, "RECOMPUTE");
    assert.ok(recomputed.results.some(row => row.reference === reference));
    docker("stop", "-t", "2", project + "-worker-1");
    try {
      await submitRun();
      await button("Cancel run").click();
      const cancelled = await awaitRun("CANCELLED");
      assert.equal(cancelled.summary.actor, "analyst");
      assert.equal(postgres("SELECT count(*) FROM reconciliation_run_outcomes WHERE status='CANCELLED'"), "1");
    } finally {
      docker("start", project + "-worker-1");
    }
    postgres(`CREATE FUNCTION console_fixture_outcome_failure() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN IF NEW.status='COMPLETED' THEN RAISE EXCEPTION USING ERRCODE='23514', MESSAGE='synthetic browser test failure';
      END IF; RETURN NEW; END $$;
      CREATE TRIGGER console_fixture_outcome_failure BEFORE INSERT ON reconciliation_run_outcomes
      FOR EACH ROW EXECUTE FUNCTION console_fixture_outcome_failure()`);
    let failed;
    try {
      await submitRun();
      failed = await awaitRun("FAILED");
      assert.equal(failed.attempts[0].sqlstate, "23514");
    } finally {
      postgres("DROP TRIGGER console_fixture_outcome_failure ON reconciliation_run_outcomes; DROP FUNCTION console_fixture_outcome_failure()");
    }
    await signOut();
    await signIn("reviewer");
    await button("Approvals").click();
    await button("Inspect case").click();
    await button("Review proposal").click();
    await label("Review reason").fill("Confirmed difference of 10 minor units");
    await button("Record review").click();
    await page.getByRole("cell", {name: "APPROVED", exact: true}).waitFor();
    await page.getByRole("cell", {name: "MANUALLY_RESOLVED", exact: true}).waitFor();
    await button("Approvals").click();
    await button("Inspect payout case").click();
    await button("Review proposal").click();
    await page.getByText("Approval posts a shortfall journal for 10 INR minor units.").waitFor();
    await label("Review reason").fill("Confirmed final payout statement");
    await button("Record review").click();
    await page.getByRole("cell", {name: "APPROVED", exact: true}).waitFor();
    assert.equal(postgres("SELECT count(*) FROM payout_resolution_reviews WHERE verdict='APPROVED'"), "1");
    assert.equal(postgres("SELECT count(*) FROM journals WHERE adjustment_id IS NOT NULL"), "1");
    await signOut();
    await signIn("auditor-two");
    await button("Transactions").click();
    await label("Reference").fill(reference);
    await button("Find payment").click();
    await page.getByText("No record found in this tenant.").waitFor();
    await signOut();
    await signIn("administrator");
    await button("Policies").click();
    await label("Reference").fill("1");
    await button("Find policy").click();
    await view("Policy");
    assert.equal(JSON.parse(await page.locator("pre").textContent()).version, 1);
    await label("Current policy version").fill("1");
    const limit = label("Candidate limit");
    const previewPolicy = button("Preview policy");
    const publishPolicy = button("Publish previewed policy");
    const previewUrl = base + "/api/v1/reconciliation/payout-policies/preview";
    await limit.fill("8");
    await label("Preview payout").fill(payout);
    await label("Preview cutoff (ISO 8601)").fill(new Date(Date.now() - 100).toISOString());
    await previewPolicy.click();
    await view("Policy preview");
    await limit.fill("101");
    assert.equal(await publishPolicy.count(), 0);
    await previewPolicy.click();
    await page.getByText("Check the submitted values.", {exact: true}).waitFor();
    assert.equal(await publishPolicy.count(), 0);

    // Deliver the real response only after the administrator has edited the draft.
    await limit.fill("9");
    await page.route(previewUrl, async route => {
      const response = await route.fetch();
      await limit.fill("10");
      await route.fulfill({response});
    }, {times: 1});
    const delayed = page.waitForResponse(previewUrl);
    await previewPolicy.click();
    assert.equal((await delayed).status(), 200);
    await page.locator("button:enabled", {hasText: "Preview policy"}).waitFor();
    assert.equal(await limit.inputValue(), "10");
    assert.equal(await publishPolicy.count(), 0);
    assert.equal(postgres("SELECT max(version) FROM payout_policies"), "1");

    await previewPolicy.click();
    await view("Policy preview");
    // A failed refresh must also discard the previous preview of the same draft.
    await page.route(previewUrl, route => route.fulfill({status: 503}), {times: 1});
    await previewPolicy.click();
    await page.getByText("The service is unavailable. Try again after recovery.", {exact: true}).waitFor();
    assert.equal(await publishPolicy.count(), 0);
    await previewPolicy.click();
    await view("Policy preview");
    await publishPolicy.click();
    await view("Published policy");
    assert.equal(postgres("SELECT max(version) FROM payout_policies"), "2");
    assert.equal(postgres("SELECT max_bank_candidates FROM payout_policies WHERE version=2"), "10");
    await button("Reconciliation runs").click();
    await label("Run ID").fill(failed.runId);
    await button("Find run").click();
    const recoveryResponse = page.waitForResponse(response =>
      response.url().endsWith("/" + failed.runId + "/redrive") && response.request().method() === "POST");
    await button("Recover run").click();
    const acceptedRecovery = await recoveryResponse;
    assert.equal(acceptedRecovery.status(), 202, await acceptedRecovery.text());
    await view("Run " + (await acceptedRecovery.json()).runId);
    const recovered = await awaitRun("COMPLETED");
    assert.equal(recovered.recoveredFrom, failed.runId);
    assert.deepEqual(recovered.scope, failed.scope);
    await button("Administration").click();
    const principals = page.getByRole("table", {name: "Configured local principals"});
    await principals.getByRole("cell", {name: "analyst", exact: true}).waitFor();
    assert.equal(await principals.getByRole("cell", {name: "auditor-two", exact: true}).count(), 0);
    await button("Operations").click();
    await page.getByRole("table", {name: "Tenant worker queue"}).getByRole("cell", {name: "DONE"}).waitFor();
    await button("Sources").click();
    await button("Revoke console-bank").click();
    await button("Confirm revocation").click();
    await page.getByRole("cell", {name: "Revoked", exact: true}).waitFor();
    assert.equal(await page.getByText("other-bank", {exact: true}).count(), 0);
    assert.equal(postgres("SELECT count(*) FROM signed_ingest_revocations WHERE key_id='console-bank'"), "1");
    assert.equal(await button("Ledger").count(), 0);
    await signOut();
    await signIn("auditor");
    await button("Receipt audit").click();
    await label("Action prefix").fill("ACCEPTED");
    await button("Filter audit").click();
    const audit = page.getByRole("table", {name: "Receipt audit events"});
    await audit.getByRole("cell", {name: captureId, exact: true}).waitFor();
    await audit.getByRole("cell", {name: orderId, exact: true}).waitFor();
    await button("Operator audit").click();
    await label("Operator action prefix").fill("PAYOUT_");
    await button("Filter operator audit").click();
    await page.getByRole("cell", {name: "PAYOUT_APPROVED", exact: true}).waitFor();
    const proposed = page.getByRole("cell", {name: "PAYOUT_PROPOSED", exact: true});
    assert.equal(await proposed.count(), 2);
    assert.ok(await proposed.nth(0).isVisible() && await proposed.nth(1).isVisible());
    await button("Ledger").click();
    const journal = page.getByRole("table", {name: "Posted journals"});
    await journal.waitFor();
    const rows = await journal.getByRole("row").allTextContents();
    assert.equal(rows.length, 5);
    assert.match(rows.find(row => row.includes(captureId)), /PROCESSOR_RECEIVABLE.*90.*INR/);
    assert.match(rows.find(row => row.includes("SETTLEMENT_SHORTFALL_EXPENSE")), /PROCESSOR_RECEIVABLE.*10.*INR/);
    await button("Reports").click();
    await button("Run report").click();
    const download = page.waitForEvent("download");
    await button("Download CSV").click();
    const csv = await download;
    await csv.saveAs(path.join(evidence, "integrity.csv"));
    const exported = await fs.readFile(path.join(evidence, "integrity.csv"), "utf8");
    assert.match(exported, /"ledger","PROCESSOR_RECEIVABLE","INR","balanceMinor","90"/);
    assert.match(exported, /"source","MERCHANT","INR","completed","1"/);
    assert.match(exported, /"source","PROCESSOR","INR","completed","3"/);
    assert.match(exported, /"ledger","BANK_CASH","INR","balanceMinor","90"/);
    assert.match(exported, /"ledger","SETTLEMENT_SHORTFALL_EXPENSE","INR","balanceMinor","10"/);
    await page.screenshot({path: path.join(evidence, "report.png"), fullPage: true});
    await page.setViewportSize({width: 390, height: 844});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({path: path.join(evidence, "report-mobile.png"), fullPage: true});
    async function openShortfall(user) {
      await signOut();
      await signIn(user);
      await button("Investigations").click();
      await label("Status").selectOption("MANUALLY_RESOLVED");
      await button("Filter cases").click();
      await button(payout).click();
      await button("Shortfall reversal").click();
      await view("Reverse shortfall of 10 INR minor units");
    }
    await openShortfall("analyst");
    await label("Reversal evidence").selectOption(bankId);
    await label("Current payout policy version").fill("2");
    await label("Reversal reason").fill("Independent review requested");
    await button("Propose reversal").click();
    await view("Reversal proposal");
    await page.getByText("View complete record",{exact:true}).click();
    const reversal = JSON.parse(await page.locator("section pre").filter({visible: true}).last().textContent());
    assert.equal(reversal.maker, "analyst");
    assert.equal(reversal.draft.evidenceId, bankId);
    assert.equal(await button("Approve and post reversal").count(), 0);
    const reversalUrl = base + "/api/v1/payouts/" + payout + "/shortfall-reversals/" + reversal.draft.proposalId;
    const review = {reason: "Reviewed the original shortfall"};
    assert.equal((await context.request.get(reversalUrl, {headers: auth("auditor-two")})).status(), 404);
    assert.equal((await context.request.post(reversalUrl + "/approve",
      {headers: auth("analyst"), data: review})).status(), 403);
    assert.equal(postgres("SELECT count(*) FROM journals"), "4");
    await openShortfall("reviewer");
    assert.equal(await button("Propose reversal").count(), 0);
    await label("Reversal proposal ID").fill(reversal.draft.proposalId);
    await button("Inspect reversal").click();
    await label("Reversal review reason").fill(review.reason);
    await button("Approve and post reversal").click();
    await view("Reversal posted");
    const retry = await context.request.post(reversalUrl + "/approve", {headers: auth("reviewer"), data: review});
    assert.equal(retry.status(), 200);
    assert.equal((await retry.json()).reversingJournalId,
      postgres("SELECT journal_id FROM journals WHERE reversal_of IS NOT NULL"));
    const original = postgres("SELECT journal_id FROM journals WHERE adjustment_id IS NOT NULL");
    assert.equal(reversal.draft.originalJournalId, original);
    assert.equal(postgres("SELECT count(*) FROM journals"), "5");
    assert.equal(postgres(`SELECT l.account_code,l.side,l.amount_minor FROM journals j
      JOIN journal_lines l USING (tenant_id,journal_id,currency)
      WHERE j.reversal_of IS NOT NULL ORDER BY l.account_code`).replaceAll("\r", ""),
      "PROCESSOR_RECEIVABLE|DEBIT|10\nSETTLEMENT_SHORTFALL_EXPENSE|CREDIT|10");
    await signOut();
    await signIn("auditor");
    await button("Ledger").click();
    await journal.getByRole("columnheader", {name: "Reverses journal"}).waitFor();
    await journal.locator("td:last-child").filter({hasText: original}).waitFor();
    assert.equal(await journal.getByRole("row").count(), 6);
    await button("Reports").click();
    await button("Run report").click();
    const afterDownload = page.waitForEvent("download");
    await button("Download CSV").click();
    await (await afterDownload).saveAs(path.join(evidence, "after-reversal.csv"));
    const after = await fs.readFile(path.join(evidence, "after-reversal.csv"), "utf8");
    assert.match(after, /"ledger","PROCESSOR_RECEIVABLE","INR","balanceMinor","100"/);
    assert.match(after, /"ledger","BANK_CASH","INR","balanceMinor","90"/);
    assert.match(after, /"ledger","SETTLEMENT_SHORTFALL_EXPENSE","INR","balanceMinor","0"/);
    // A separate payout fixture starts after the original five-journal checks.
    const alloc = "manual-console";
    const ambiguous = "ambiguous-console";
    const root = base + "/api/v1/payouts/" + alloc;
    const login = async user => { await signOut(); await signIn(user); };
    const ledgerDigest = () => postgres(`SELECT md5(string_agg(row_to_json(x)::text,',' ORDER BY row_to_json(x)::text))
      FROM (SELECT j.*,to_jsonb(l) AS detail FROM journals j JOIN journal_lines l USING (tenant_id,journal_id,currency)) x`);
    const cutoff = () => postgres("SELECT clock_timestamp()::text");
    async function drain() {
      for (let n = 0; n < 30; n++) {
        if (postgres("SELECT count(*) FROM work_items WHERE status <> 'DONE'") === "0") return;
        await page.waitForTimeout(200);
      }
      throw new Error("Allocation evidence did not drain");
    }
    await login("ingestor");
    async function seed(ref, amounts) {
      await ingest("PROCESSOR", "CAPTURE", ref + "-cap", 100, {paymentRef: ref + "-pay", payoutRef: ref});
      const id = await ingest("PROCESSOR", "PAYOUT_DECLARED", ref + "-decl", 100, {payoutRef: ref});
      for (const [i, amount] of amounts.entries()) {
        await ingest("BANK", "BANK_SETTLEMENT", ref + "-bank" + i, amount,
          {payoutRef: ref, ...(i === 0 && {relatedRecordRef: ref + "-decl"})});
      }
      return id;
    }
    const anchor = await seed(alloc, [40, 60]);
    const other = await seed(ambiguous, [40, 60]);
    await drain();
    async function create(ref, id, status) {
      await button("Allocations").click();
      await label("Payout reference").fill(ref);
      await label("Anchor receipt ID").fill(id);
      await label("Payout policy version").fill("2");
      await button("Generate recommendation").press("Enter");
      await view("Recommendation · " + status);
      assert.ok(await page.getByRole("heading", {name: "Recommendation · " + status}).evaluate(h => h === document.activeElement));
      await page.getByRole("cell", {name: id, exact: true}).waitFor();
      await page.getByText("Pinned evidence and search settings").click();
      return JSON.parse(await page.locator("details pre").textContent());
    }
    async function inspect(ref, id, kind) {
      await button("Allocations").click();
      await label("Lookup payout").fill(ref);
      await label("Record ID").fill(id);
      await label("Record type").selectOption(kind);
      await button("Inspect allocation").click();
    }
    await login("analyst");
    const stale = await create(ambiguous, other, "UNIQUE");
    await login("ingestor");
    await ingest("BANK", "BANK_SETTLEMENT", "ambiguous-extra", 100, {payoutRef: ambiguous});
    await drain();
    await login("analyst");
    const abstain = await create(ambiguous, other, "AMBIGUOUS");
    const beforeOwnership = ledgerDigest();
    const unique = await create(alloc, anchor, "UNIQUE");
    assert.equal(unique.outcome.candidates.length, 2);
    const competitor = await create(alloc, anchor, "UNIQUE");
    assert.ok(competitor.overlaps.includes(unique.recommendationId));
    assert.equal(await button("Approve allocation").count(), 0);
    const approve = (item, user = "reviewer") => context.request.post(
      base + "/api/v1/payouts/" + item.payoutRef + "/recommendations/" + item.recommendationId + "/approval",
      {headers: auth(user), data: {expectedRuleVersion: item.ruleVersion, scopeDigest: item.scopeDigest, note: "Reviewed split"}});
    assert.equal((await approve(unique, "analyst")).status(), 403);
    assert.equal((await context.request.get(root + "/recommendations/" + unique.recommendationId,
      {headers: auth("auditor-two")})).status(), 404);
    await login("reviewer");
    for (const rejected of [stale, abstain]) {
      await inspect(ambiguous, rejected.recommendationId, "recommendation");
      await view("Recommendation · " + rejected.outcome.status);
      if (rejected === stale) await page.getByText("Stale evidence. Approval unavailable.").waitFor();
      assert.equal(await button("Approve allocation").count(), 0);
      assert.equal((await approve(rejected)).status(), 409);
    }
    await inspect(alloc, unique.recommendationId, "recommendation");
    await label("Allocation review note").fill("Reviewed split");
    await button("Approve allocation").click();
    await view("Approval history");
    const manualTime = cutoff();
    assert.equal((await approve(unique)).status(), 200);
    assert.equal((await approve(competitor)).status(), 409);
    assert.equal(ledgerDigest(), beforeOwnership);
    await login("analyst");
    await inspect(alloc, unique.recommendationId, "approval");
    await label("Supporting receipt ID").fill(anchor);
    await label("Payout policy version").fill("2");
    await label("Release reason").fill("Release for automatic matching");
    await button("Propose release").click();
    await view("Release proposal");
    const {releaseId} = JSON.parse(await page.locator("pre").textContent());
    assert.equal(await button("Approve release").count(), 0);
    const url = root + "/allocation-releases/" + releaseId;
    assert.equal((await context.request.get(url, {headers: auth("auditor-two")})).status(), 404);
    const releaseReview = {reason: "Checked movement ownership"};
    assert.equal((await context.request.post(url + "/approve", {headers: auth("analyst"), data: releaseReview})).status(), 403);
    await login("reviewer");
    await inspect(alloc, releaseId, "release");
    await label("Release review reason").fill(releaseReview.reason);
    await button("Approve release").click();
    await view("Allocation released");
    const releasedTime = cutoff();
    assert.equal((await context.request.post(url + "/approve", {headers: auth("reviewer"), data: releaseReview})).status(), 200);
    assert.equal(ledgerDigest(), beforeOwnership);
    await login("ingestor");
    await ingest("BANK", "BANK_REVERSAL", "manual-reverse", -60, {payoutRef: alloc, relatedRecordRef: alloc + "-bank1"});
    await ingest("BANK", "BANK_SETTLEMENT", "manual-replacement", 60, {payoutRef: alloc, relatedRecordRef: alloc + "-decl"});
    await ingest("BANK", "SOURCE_WINDOW_CLOSED", "manual-close", 0, {payoutRef: alloc});
    await drain();
    async function owners(at) {
      const res = await context.request.get(base + "/api/v1/matches?asOf=" + encodeURIComponent(new Date(at).toISOString()),
        {headers: auth("auditor")});
      assert.equal(res.status(), 200);
      return (await res.json()).filter(m => m.payoutRef === alloc).map(m => m.ownership);
    }
    assert.deepEqual(await owners(manualTime), ["MANUAL"]);
    assert.deepEqual(await owners(releasedTime), []);
    assert.deepEqual(await owners(cutoff()), ["AUTOMATIC"]);
    observed.allocation = {unique: unique.recommendationId, releaseId, stale: 409, ambiguous: 409,
      competing: 409, history: ["MANUAL", "RELEASED", "AUTOMATIC"], ownershipOnlyDigest: beforeOwnership};
    // Build a real multi-page open case. Wait for each decision to avoid worker batch coalescing.
    const historyRef = "aaa-history";
    const historyButton = "payment:" + historyRef;
    const historyApi = base + "/api/v1/cases/" + encodeURIComponent(historyButton) + "?limit=50";
    await ingest("MERCHANT", "ORDER_CREATED", historyRef, 999, {paymentRef: historyRef, orderRef: historyRef});
    await drain();
    let lastId;
    for (let n = 1; n <= 26; n++) {
      if (n > 24) await login("ingestor");
      lastId = await ingest("PROCESSOR", "CAPTURE", historyRef + "-" + n, n,
        {paymentRef: historyRef, orderRef: historyRef});
      await drain();
      if (n < 24) continue;
      const response = await context.request.get(historyApi, {headers: auth("analyst")});
      assert.equal(response.status(), 200);
      const rows = (await response.json()).history;
      assert.equal(rows.length, n);
      await login("analyst");
      await button("Investigations").click();
      await button(historyButton).click();
      await view("Decision history");
      if (n === 26) {
        assert.equal(await button("Add note").count(), 0);
        await button("More history").press("Enter");
        const section = page.getByRole("region", {name: "Decision history from version " + rows.at(-1).version});
        await section.waitFor();
        assert.ok(await section.evaluate(el => el === document.activeElement));
      }
      await button("Add note").waitFor();
      await button("Propose resolution").waitFor();
      assert.equal(await button("More history").count(), 0);
      await label("Evidence receipt").first().selectOption(lastId);
      if (n === 26) {
        const created = page.waitForResponse(r => r.url().endsWith("/notes") && r.request().method() === "POST");
        await label("Note").fill("Latest page evidence");
        await button("Add note").click();
        const note = await created;
        assert.ok(note.ok());
        assert.equal(note.request().postDataJSON().decisionVersion, rows.at(-1).version);
        await page.getByRole("cell", {name: "Latest page evidence"}).waitFor();
      }
    }
    observed.pagination = await require("./console-pagination.cjs")(context, auth, base, reference, payout);
    await require("./tenant-reads.cjs")(context, auth, base, {
      reference, payout, alloc, receipt: orderId, run: recovered.runId, release: releaseId,
      reversal: reversal.draft.proposalId, recommendation: unique.recommendationId
    }, rows => fs.writeFile(path.join(evidence, "tenant-reads.json"), JSON.stringify(rows, null, 2)));
    // Quiescent synthetic fixture. Compare full rows, including ownership and review links.
    const protectedTables = [
      "source_events", "economic_facts", "journals", "journal_lines", "payout_movement_ownership",
      "payment_case_proposals", "payment_case_reviews", "payment_investigation_notes", "payout_policies",
      "payout_release_proposals", "payout_allocation_releases", "payout_recommendations",
      "payout_recommendation_approvals", "payout_resolution_proposals", "payout_resolution_reviews",
      "shortfall_reversal_proposals", "shortfall_reversal_approvals", "reconciliation_runs", "redrive_requests",
      "provisioned_source_keys", "source_key_rewraps"
    ];
    const snapshot = () => postgres(protectedTables.map(name =>
      `SELECT '${name}',count(*),md5(string_agg(to_jsonb(t)::text, ',' ORDER BY to_jsonb(t)::text)) FROM ${name} t`
    ).join(" UNION ALL ") + " ORDER BY 1");
    const beforeWrites = snapshot();
    assert.equal(beforeWrites.split("\n").length, protectedTables.length);
    await require("./write-boundaries.cjs")(context, auth, base,
      rows => fs.writeFile(path.join(evidence, "write-boundaries.json"), JSON.stringify(rows, null, 2)));
    assert.equal(snapshot(), beforeWrites);
    observed.unchangedTables = protectedTables.length;
    observed.caseHistory = [24, 25, 26];
    assert.deepEqual(errors, []);
    Object.assign(observed, {orderId, captureId, proposalId: proposal.proposalId, journalCount: 5,
      reversalOf: original, reportBeforeReversal: true, reversalMakerDenied: 403, reversalForeignLookup: 404,
      approvalRetry: 200, afterReversal: {receivableMinor: 100, bankMinor: 90, writeOffMinor: 0},
      receivableMinor: 90, bankMinor: 90, writeOffMinor: 10, discrepancyMinor: 10, makerReview: 403,
      foreignLookup: 404, browserWriteDenials: 5, csvVerified: true, publishedPolicy: 2, recoveredRun: recovered.runId});
    await fs.writeFile(path.join(evidence, "browser.json"), JSON.stringify(observed, null, 2));
    console.log(JSON.stringify(observed));
  } catch (error) {
    if (page) {
      console.error("Console status:", await page.locator("#notice").textContent());
      await page.screenshot({path: path.join(evidence, "browser-failure.png"), fullPage: true});
    }
    throw error;
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
