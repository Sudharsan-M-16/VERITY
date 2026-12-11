const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {randomBytes, randomUUID, createHmac} = require("node:crypto");
const {chromium, request} = require(path.resolve(".local/v20-browser/node_modules/playwright-core"));

const [base, evidence] = process.argv.slice(2);
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const operators = JSON.parse(process.env.VERITY_FIXTURE_OIDC_USERS);
const payment = "oidc-payment";
const pay = "/api/v1/payments/" + payment;

async function main() {
  const browser = await chromium.launch({channel: "msedge", headless: true});
  const machine = await request.newContext({baseURL: base, extraHTTPHeaders: {
    Authorization: "Basic " + Buffer.from("ingestor:" + process.env.VERITY_INGEST_PASSWORD).toString("base64")
  }});
  try {
    const fixture = {schemaVersion: 1, tenantId: "demo-merchant-01", paymentRef: payment,
      orderRef: "oidc-order", currency: "INR", occurredAt: "2025-01-01T00:00:00Z"};
    const receipts = [];
    for (const [source, eventType, id, amountMinor] of [
      ["MERCHANT", "ORDER_CREATED", "oidc-order", 100], ["PROCESSOR", "CAPTURE", "oidc-capture", 90]
    ]) {
      const response = await machine.post("/api/v1/events", {
        data: {...fixture, source, eventType, sourceRecordId: id, sourceEventId: id, amountMinor}
      });
      assert.equal(response.status(), 202, await response.text());
      receipts.push((await response.json()).eventId);
    }
    for (const id of receipts) {
      let status;
      for (let i = 0; i < 60 && status !== "DONE"; i++) {
        status = (await (await machine.get("/api/v1/events/" + id)).json()).processingStatus;
        if (status !== "DONE") await new Promise(resolve => setTimeout(resolve, 200));
      }
      assert.equal(status, "DONE");
    }

    async function login(name, expected = true) {
      const context = await browser.newContext();
      const page = await context.newPage();
      page.setDefaultTimeout(15000);
      const actor = operators.find(candidate => candidate.name === name);
      await page.goto(base + "/console/index.html");
      const link = page.getByRole("link", {name: "Sign in with identity provider"});
      await link.waitFor();
      const target = await link.getAttribute("href");
      assert.equal(target, "/oauth2/authorization/operator");
      const redirect = await context.request.get(base + target, {maxRedirects: 0});
      assert.equal(redirect.status(), 302);
      const provider = new URL(redirect.headers().location);
      const authorization = provider.searchParams;
      assert.equal(authorization.get("response_type"), "code");
      assert.equal(authorization.get("code_challenge_method"), "S256");
      assert.ok(authorization.get("state") && authorization.get("nonce"));
      await page.goto(provider.href);
      await page.locator("#username").fill(name);
      await page.locator("#password").fill(actor.password);
      await page.locator("#kc-login").click();
      if (!expected) {
        await page.waitForURL(url => url.origin === base && url.pathname === "/console/index.html");
        const deniedIdentity = await context.request.get(base + "/api/v1/console/identity", {maxRedirects: 0});
        assert.ok([401, 403].includes(deniedIdentity.status()));
        await context.close();
        return;
      }
      await page.getByRole("button", {name: "Sign out"}).waitFor();
      const identity = await (await context.request.get(base + "/api/v1/console/identity")).json();
      assert.equal(identity.tenant, actor.tenant || "demo-merchant-01");
      assert.deepEqual(identity.roles, [typeof expected === "string" ? expected : actor.role]);
      assert.match(identity.username, /^oidc:[a-f0-9-]{36}$/);
      assert.ok(identity.csrfToken);
      const cookie = (await context.cookies(base)).find(item => item.name === "JSESSIONID");
      assert.ok(cookie.httpOnly);
      assert.equal(cookie.sameSite, "Lax");
      return {context, page, identity};
    }
    const analyst = await login("operator-analyst");
    await analyst.page.getByRole("button", {name: "Investigations", exact: true}).click();
    await analyst.page.getByRole("button", {name: "payment:" + payment, exact: true}).click();
    const proposalForm = analyst.page.locator("form").filter({
      has: analyst.page.getByRole("button", {name: "Propose resolution", exact: true})
    });
    await proposalForm.getByLabel("Evidence receipt", {exact: true}).selectOption(receipts[1]);
    await analyst.page.getByLabel("Proposal reason").fill("Independent synthetic capture discrepancy");
    await analyst.page.getByRole("button", {name: "Propose resolution", exact: true}).click();
    await analyst.page.getByRole("cell", {name: "Independent synthetic capture discrepancy"}).waitFor();
    const [proposal] = await (await analyst.context.request.get(base + pay + "/investigation/proposals")).json();
    const review = base + pay + "/investigation/proposals/" + proposal.proposalId + "/review";
    const verdict = {expectedVersion: proposal.decisionVersion, reason: "Confirmed synthetic evidence", verdict: "APPROVED"};
    const denied = await analyst.context.request.post(review, {
      headers: {"X-CSRF-TOKEN": analyst.identity.csrfToken}, data: verdict
    });
    assert.equal(denied.status(), 403);

    const foreign = await login("foreign-reviewer");
    const invisible = await foreign.context.request.get(base + pay);
    assert.equal(invisible.status(), 404);
    const crossTenant = await foreign.context.request.post(review, {
      headers: {"X-CSRF-TOKEN": foreign.identity.csrfToken}, data: verdict
    });
    assert.equal(crossTenant.status(), 404);

    const reviewer = await login("operator-reviewer");
    const missingCsrf = await reviewer.context.request.post(review, {data: verdict});
    assert.equal(missingCsrf.status(), 403);
    await reviewer.page.getByRole("button", {name: "Approvals", exact: true}).click();
    await reviewer.page.getByRole("button", {name: "Inspect case", exact: true}).click();
    await reviewer.page.getByRole("button", {name: "Review proposal", exact: true}).click();
    await reviewer.page.getByLabel("Review reason").fill(verdict.reason);
    await reviewer.page.getByRole("button", {name: "Record review", exact: true}).click();
    await reviewer.page.getByRole("cell", {name: "APPROVED", exact: true}).waitFor();
    const [approved] = await (await reviewer.context.request.get(base + pay + "/investigation/proposals")).json();
    assert.equal(approved.reviewer, reviewer.identity.username);
    assert.equal(approved.maker, analyst.identity.username);
    await reviewer.page.getByRole("button", {name: "Sign out", exact: true}).click();
    await reviewer.page.getByRole("link", {name: "Sign in with identity provider"}).waitFor();
    assert.notEqual((await reviewer.context.request.get(base + "/api/v1/console/identity", {maxRedirects: 0})).status(), 200);
    await login("ungranted", false);

    const admin = await login("operator-admin");
    const adminReview = await admin.context.request.post(review, {
      headers: {"X-CSRF-TOKEN": admin.identity.csrfToken}, data: verdict
    });
    assert.equal(adminReview.status(), 403);
    const subject = operators.find(actor => actor.name === "ungranted").subject;
    await admin.page.getByRole("button", {name: "Administration", exact: true}).click();
    await admin.page.getByLabel("Identity provider subject").fill(subject);
    await admin.page.getByLabel("Role", {exact: true}).selectOption("AUDITOR");
    await admin.page.getByRole("button", {name: "Grant operator access"}).click();
    await admin.page.getByRole("cell", {name: subject, exact: true}).waitFor();
    const audited = await login("ungranted", "AUDITOR");
    assert.equal((await audited.context.request.get(base + pay)).status(), 200);
    await admin.page.getByRole("button", {name: "Revoke access to " + subject}).click();
    await admin.page.getByRole("row").filter({hasText: subject}).getByRole("cell", {name: "Revoked"}).waitFor();
    assert.equal((await audited.context.request.get(base + pay, {maxRedirects: 0})).status(), 401);

    const keys = [randomBytes(32), randomBytes(32)];
    await admin.page.getByRole("button", {name: "Sources", exact: true}).click();
    await admin.page.getByLabel("New key ID").fill("managed-console-bank");
    await admin.page.getByLabel("Source", {exact: true}).selectOption("BANK");
    await admin.page.getByLabel("Producer key (base64)").fill(keys[0].toString("base64"));
    await admin.page.getByRole("button", {name: "Provision source key"}).click();
    await admin.page.getByRole("button", {name: "Rotate managed-console-bank", exact: true}).click();
    const rotation = admin.page.locator("[data-key-rotation]");
    await rotation.getByLabel("New key ID").fill("replacement-console-bank");
    await rotation.getByLabel("Producer key (base64)").fill(keys[1].toString("base64"));
    await rotation.getByRole("button", {name: "Create replacement"}).click();
    await admin.page.getByRole("cell", {name: "replacement-console-bank", exact: true}).waitFor();
    async function signed(keyId, secret, suffix, tenant = "demo-merchant-01") {
      const timestamp = String(Math.floor(Date.now() / 1000));
      const nonce = randomUUID();
      const row = {schemaVersion: 1, tenantId: tenant, source: "BANK", sourceEventId: "oidc-bank-" + suffix,
        sourceRecordId: "oidc-bank-" + suffix, eventType: "SOURCE_WINDOW_CLOSED", payoutRef: "oidc-empty-" + suffix,
        amountMinor: 0, currency: "INR", occurredAt: "2025-01-01T00:00:00Z"};
      const data = JSON.stringify(row);
      const signature = createHmac("sha256", secret)
        .update(["verity-ingest-v1", keyId, "demo-merchant-01", "BANK", timestamp, nonce, ""].join("\n"))
        .update(data).digest("hex");
      return machine.post("/api/v1/signed-events", {data, headers: {"Content-Type": "application/json",
        "X-Verity-Key": keyId, "X-Verity-Timestamp": timestamp, "X-Verity-Nonce": nonce,
        "X-Verity-Signature": signature}});
    }
    for (const [index, keyId] of ["managed-console-bank", "replacement-console-bank"].entries()) {
      const accepted = await signed(keyId, keys[index], "overlap-" + index);
      assert.equal(accepted.status(), 202, await accepted.text());
    }
    await admin.page.getByRole("button", {name: "Revoke managed-console-bank", exact: true}).click();
    await admin.page.getByRole("button", {name: "Confirm revocation"}).click();
    await admin.page.getByRole("row").filter({hasText: "managed-console-bank"}).getByRole("cell", {name: "Revoked"}).waitFor();
    assert.equal((await signed("managed-console-bank", keys[0], "retired")).status(), 401);
    assert.equal((await signed("replacement-console-bank", keys[1], "foreign", "demo-merchant-02")).status(), 403);
    const persisted = await signed("replacement-console-bank", keys[1], "replacement");
    assert.equal(persisted.status(), 202, await persisted.text());
    const newReceipt = await persisted.json();
    let replacementStatus;
    for (let i = 0; i < 60; i++) {
      const lookup = await machine.get("/api/v1/events/" + newReceipt.eventId);
      replacementStatus = (await lookup.json()).processingStatus;
      if (replacementStatus === "DONE") break;
      await new Promise(resolve => setTimeout(resolve, 200));
    }
    assert.equal(replacementStatus, "DONE");
    const result = {oidcCodePkce: true, approved: true, makerDenied: 403, foreignDenied: 404, missingCsrfDenied: 403,
      ungrantedDenied: true, logoutVerified: true, grantAndRevocation: true, managedKeyOverlap: true, retiredKeyDenied: 401};
    await fs.writeFile(path.join(evidence, "oidc-browser.json"), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally {
    await machine.dispose();
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
