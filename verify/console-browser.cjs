const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {chromium} = require(path.resolve(".local/v20-browser/node_modules/playwright-core"));

const [base, evidence] = process.argv.slice(2);
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const reference = "console-payment";
const observed = {};
const accounts = {
  ingestor: "INGEST", analyst: "ANALYST", reviewer: "REVIEWER",
  auditor: "AUDIT", "auditor-two": "SECOND_AUDIT", administrator: "ADMIN"
};

async function main() {
  const browser = await chromium.launch({channel: "msedge", headless: true});
  try {
    const context = await browser.newContext({acceptDownloads: true});
    const page = await context.newPage();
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
    await label("Username").fill("analyst");
    await label("Password").fill("invalid-fixture-password");
    await button("Sign in").click();
    await page.getByText("Sign-in failed. Check the credentials.").waitFor();
    await signIn("ingestor");
    async function ingest(source, eventType, sourceRecordId, amountMinor) {
      const event = {schemaVersion: 1, tenantId: "demo-merchant-01", source, eventType, sourceRecordId,
        sourceEventId: sourceRecordId, paymentRef: reference, orderRef: "console-order", amountMinor,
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
    await signOut();
    await signIn("analyst");
    await button("Payments").click();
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
    await button("Investigations").click();
    const caseButton = button("payment:" + reference);
    for (let attempts = 0; attempts < 15 && !(await caseButton.count()); attempts++) {
      await button("Filter cases").click();
      await page.waitForTimeout(300);
    }
    await caseButton.click();
    await view("Decision history");
    await page.getByText("Source evidence for version", {exact: false}).last().click();
    await page.getByText("console-capture", {exact: false}).filter({visible: true}).first().waitFor();
    await label("Note").fill("<b>Tenant-scoped fixture note</b>");
    await button("Add note").click();
    await page.getByRole("cell", {name: "<b>Tenant-scoped fixture note</b>"}).waitFor();
    assert.equal(await page.locator("b").count(), 0);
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
    await button("Reconciliation runs").click();
    await label("Scope reference").fill(reference);
    await label("Historical cutoff (ISO 8601)").fill(new Date(Date.now() - 100).toISOString());
    await button("Run historical review").click();
    await button("Refresh run").waitFor();
    const runResult = page.locator("pre");
    for (let attempts = 0; attempts < 12 && !((await runResult.textContent()).includes('"COMPLETED"')); attempts++) {
      await button("Refresh run").click();
      await page.waitForTimeout(250);
    }
    const reconciled = JSON.parse(await runResult.textContent());
    assert.equal(reconciled.status, "COMPLETED");
    assert.equal(reconciled.summary.resultCount, 1);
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
    await page.getByText("No records found.").waitFor();
    await signOut();
    await signIn("auditor-two");
    await button("Payments").click();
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
    assert.equal(await button("Ledger").count(), 0);
    await signOut();
    await signIn("auditor");
    await button("Receipt audit").click();
    await label("Action prefix").fill("ACCEPTED");
    await button("Filter audit").click();
    const audit = page.getByRole("table", {name: "Receipt audit events"});
    await audit.getByRole("cell", {name: captureId, exact: true}).waitFor();
    await audit.getByRole("cell", {name: orderId, exact: true}).waitFor();
    await button("Ledger").click();
    const journal = page.getByRole("table", {name: "Posted journals"});
    await journal.waitFor();
    const rows = await journal.getByRole("row").allTextContents();
    assert.equal(rows.length, 2);
    assert.match(rows[1], /PROCESSOR_RECEIVABLE.*90.*INR/);
    assert.match(rows[1], new RegExp(captureId));
    await button("Reports").click();
    await button("Run report").click();
    const download = page.waitForEvent("download");
    await button("Download CSV").click();
    const csv = await download;
    await csv.saveAs(path.join(evidence, "integrity.csv"));
    const exported = await fs.readFile(path.join(evidence, "integrity.csv"), "utf8");
    assert.match(exported, /"ledger","PROCESSOR_RECEIVABLE","INR","balanceMinor","90"/);
    assert.match(exported, /"source","MERCHANT","INR","completed","1"/);
    assert.match(exported, /"source","PROCESSOR","INR","completed","1"/);
    await page.screenshot({path: path.join(evidence, "report.png"), fullPage: true});
    await page.setViewportSize({width: 390, height: 844});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
    await page.screenshot({path: path.join(evidence, "report-mobile.png"), fullPage: true});
    assert.deepEqual(errors, []);
    Object.assign(observed, {orderId, captureId, proposalId: proposal.proposalId, journalCount: 1,
      receivableMinor: 90, discrepancyMinor: 10, makerReview: 403, foreignLookup: 404, csvVerified: true});
    await fs.writeFile(path.join(evidence, "browser.json"), JSON.stringify(observed, null, 2));
    console.log(JSON.stringify(observed));
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
