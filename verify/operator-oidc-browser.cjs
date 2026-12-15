const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {randomBytes, randomUUID, createHmac, createHash, X509Certificate} = require("node:crypto");
const https = require("node:https");
const {chromium, request} = require(path.resolve(".local/v20-browser/node_modules/playwright-core"));

const [base, evidence] = process.argv.slice(2);
assert.match(base, /^https?:\/\/127\.0\.0\.1:\d+$/);
const peer = process.env.VERITY_FIXTURE_PEER_URL;
const operators = JSON.parse(process.env.VERITY_FIXTURE_OIDC_USERS);
const payment = "oidc-payment";
const pay = "/api/v1/payments/" + payment;

// Simulate elapsed idle time for one test session, without shortening the configured timeout.
async function verifyIdleExpiry(context) {
  const project = process.env.VERITY_CONSOLE_TEST_PROJECT;
  const db = process.env.VERITY_CONSOLE_TEST_CONTAINER;
  assert.match(project, /^verity-console-[a-f0-9]{10}$/);
  assert.equal(db, project + "-db-1");
  const docker = (args, input) => require("node:child_process").execFileSync("wsl",
    ["-d", process.env.VERITY_CONSOLE_TEST_DISTRO, "--", "docker", ...args],
    {encoding: "utf8", input, timeout: 30000, stdio: ["pipe", "pipe", "pipe"]}).trim();
  assert.equal(docker(["inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', db]), project);
  const identity = "/api/v1/console/identity";
  const snapshot = await context.storageState();
  const cookie = snapshot.cookies.find(c => c.name === "JSESSIONID");
  const id = Buffer.from(cookie.value, "base64").toString("ascii");
  assert.ok(/^[0-9a-f-]{36}$/.test(id), "Unexpected session format");
  const clients = await Promise.all([base, peer].map(baseURL =>
    request.newContext({baseURL, storageState: snapshot, ignoreHTTPSErrors: true})));
  try {
    for (const client of clients) assert.equal((await client.get(identity)).status(), 200);
    const sql = "WITH changed AS (UPDATE spring_session SET creation_time=creation_time-901000, " +
      "last_access_time=last_access_time-901000, expiry_time=expiry_time-901000 " +
      "WHERE session_id='" + id + "' AND max_inactive_interval=900 " +
      "AND expiry_time-last_access_time=900000 RETURNING 1) SELECT count(*) FROM changed;";
    assert.equal(docker(["exec", "-i", db, "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
      "-U", "verity_bootstrap", "-d", "verity"], sql), "1");
    const statuses = [];
    for (const client of clients) {
      const response = await client.get(identity, {maxRedirects: 0});
      assert.ok([401, 403].includes(response.status()), "Expired session must be denied");
      statuses.push(response.status());
    }
    return statuses;
  } finally {
    await Promise.all(clients.map(c => c.dispose()));
  }
}

async function main() {
  const ca = peer ? await fs.readFile(path.join(evidence, "https.pem")) : undefined;
  async function verifyTls(url) {
    return new Promise((resolve, reject) => {
      https.get(url, {ca, minVersion: "TLSv1.2", timeout: 10000}, response => {
        assert.equal(response.socket.authorized, true);
        assert.equal(response.statusCode, 200);
        response.resume();
        response.on("end", resolve);
      }).on("timeout", function () { this.destroy(new Error("TLS fixture timeout")); }).on("error", reject);
    });
  }
  if (peer) await Promise.all([verifyTls(base + "/actuator/health"), verifyTls(peer + "/actuator/health")]);
  const certPin = ca && createHash("sha256").update(new X509Certificate(ca).publicKey.export({type:"spki",format:"der"})).digest("base64");
  const browser = await chromium.launch({channel: "msedge", headless: true,
    args: certPin ? ["--ignore-certificate-errors-spki-list=" + certPin] : []});
  const machine = await request.newContext({baseURL: base, ignoreHTTPSErrors: Boolean(peer), extraHTTPHeaders: {
    Authorization: "Basic " + Buffer.from("ingestor:" + process.env.VERITY_INGEST_PASSWORD).toString("base64")
  }});
  const lastOtpWindow = new Map();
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

    async function login(name, expected = true, lowAssurance = false) {
      const context = await browser.newContext({ignoreHTTPSErrors: Boolean(peer)});
      const page = await context.newPage();
      page.setDefaultTimeout(30000);
      const actor = operators.find(candidate => candidate.name === name);
      await page.goto(base + "/console/index.html");
      const link = page.getByRole("link", {name: "Sign in with identity provider"});
      await link.waitFor();
      const target = await link.getAttribute("href");
      assert.equal(target, "/oauth2/authorization/operator");
      const redirect = await context.request.get(base + target, {maxRedirects: 0});
      assert.equal(redirect.status(), 302);
      const provider = new URL(redirect.headers().location);
      if (peer) await verifyTls(provider.origin + "/realms/verity/.well-known/openid-configuration");
      const authorization = provider.searchParams;
      assert.equal(authorization.get("response_type"), "code");
      assert.equal(authorization.get("code_challenge_method"), "S256");
      assert.ok(authorization.get("state") && authorization.get("nonce"));
      if (lowAssurance) authorization.set("acr_values", "1");
      await page.goto(provider.href);
      await page.locator("#username").fill(name);
      await page.locator("#password").fill(actor.password);
      await page.locator("#kc-login").click();
      if (peer && !lowAssurance) {
        const otp = page.locator("#otp");
        await otp.waitFor();
        const previousWindow = lastOtpWindow.get(name);
        if (previousWindow === Math.floor(Date.now() / 30000)) {
          await new Promise(resolve => setTimeout(resolve, (previousWindow + 1) * 30000 - Date.now() + 500));
        }
        const window = Math.floor(Date.now() / 30000);
        lastOtpWindow.set(name, window);
        const counter = Buffer.alloc(8);
        counter.writeBigUInt64BE(BigInt(window));
        const digest = createHmac("sha1", actor.otp).update(counter).digest();
        const code = (digest.readUInt32BE(digest.at(-1) & 15) & 0x7fffffff) % 1000000;
        await otp.fill(String(code).padStart(6, "0"));
        await page.locator("#kc-login").click();
      }
      if (!expected) {
        await page.waitForURL(url => url.origin === base && url.pathname === "/console/index.html");
        const deniedIdentity = await context.request.get(base + "/api/v1/console/identity", {maxRedirects: 0});
        assert.ok([401, 403].includes(deniedIdentity.status()));
        await context.close();
        return;
      }
      try {
        await page.getByRole("button", {name: "Sign out"}).waitFor();
      } catch (error) {
        const identityStatus = await context.request.get(base + "/api/v1/console/identity", {
          maxRedirects: 0, timeout: 5000
        }).then(response => String(response.status()), () => "unavailable");
        throw new Error(`OIDC login did not complete on ${new URL(page.url()).pathname}; identity ${identityStatus}`,
          {cause: error});
      }
      const identity = await (await context.request.get(base + "/api/v1/console/identity")).json();
      assert.equal(identity.tenant, actor.tenant || "demo-merchant-01");
      assert.deepEqual(identity.roles, [typeof expected === "string" ? expected : actor.role]);
      assert.match(identity.username, /^oidc:[a-f0-9-]{36}$/);
      assert.ok(identity.csrfToken);
      const cookie = (await context.cookies(base)).find(item => item.name === "JSESSIONID");
      assert.ok(cookie.httpOnly);
      assert.equal(cookie.sameSite, "Lax");
      if (peer) {
        assert.equal(cookie.secure, true);
        const peerIdentity = await context.request.get(peer + "/api/v1/console/identity");
        assert.equal(peerIdentity.status(), 200);
        assert.equal((await peerIdentity.json()).username, identity.username);
      }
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
    const providerLogout = reviewer.page.waitForRequest(req => new URL(req.url()).pathname.endsWith("/openid-connect/logout"));
    await reviewer.page.getByRole("button", {name: "Sign out", exact: true}).click();
    await providerLogout;
    await reviewer.page.getByRole("link", {name: "Sign in with identity provider"}).waitFor();
    assert.notEqual((await reviewer.context.request.get(base + "/api/v1/console/identity", {maxRedirects: 0})).status(), 200);
    if (peer) {
      assert.notEqual((await reviewer.context.request.get(peer + "/api/v1/console/identity", {maxRedirects: 0})).status(), 200);
      const nextLogin = await reviewer.context.request.get(base + "/oauth2/authorization/operator", {maxRedirects: 0});
      assert.equal(nextLogin.status(), 302);
      await reviewer.page.goto(nextLogin.headers().location);
      await reviewer.page.locator("#username").waitFor();
      await login("operator-admin", false, true);
    }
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
    const grantAction = admin.page.getByRole("button", {name: "Grant operator access"});
    const confirmation = admin.page.getByRole("dialog");
    await grantAction.click();
    await confirmation.getByText(subject, {exact:true}).waitFor();
    await confirmation.getByRole("button", {name:"Cancel"}).click();
    await confirmation.waitFor({state:"hidden"});
    await grantAction.click();
    const [grant] = await Promise.all([
      admin.page.waitForResponse(response =>
        response.request().method() === "POST" && new URL(response.url()).pathname === "/api/v1/admin/operators"),
      confirmation.getByRole("button", {name: "Confirm grant"}).click()
    ]);
    assert.ok(grant.ok(), "Grant operator access returned HTTP " + grant.status());
    await admin.page.getByRole("cell", {name: subject, exact: true}).waitFor();
    const audited = await login("ungranted", "AUDITOR");
    // A direct API probe invalidates its session. Keep an independent session for the UI.
    const revokedBrowser = await login("ungranted", "AUDITOR");
    assert.equal((await audited.context.request.get(base + pay)).status(), 200);
    await admin.page.getByRole("button", {name: "Revoke access to " + subject}).click();
    await confirmation.getByText(subject, {exact:true}).waitFor();
    await confirmation.getByRole("button", {name:"Confirm revocation"}).click();
    await admin.page.getByRole("row").filter({hasText: subject}).getByRole("cell", {name: "Revoked"}).waitFor();
    assert.equal((await audited.context.request.get(base + pay, {maxRedirects: 0})).status(), 401);
    const deniedList = revokedBrowser.page.waitForResponse("**/api/v1/console/payments?*");
    await revokedBrowser.page.getByRole("button", {name: "Transactions", exact: true}).press("Enter");
    assert.equal((await deniedList).status(), 401);
    await revokedBrowser.page.getByText("Sign-in failed. Check the credentials.").waitFor();
    assert.equal(await revokedBrowser.page.getByRole("table", {name: "Payment results"}).count(), 0);
    if (peer) assert.notEqual((await audited.context.request.get(peer + pay, {maxRedirects: 0})).status(), 200);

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
    await require("./operator-boundaries.cjs")(admin, analyst, foreign, subject, base, peer,
      rows => fs.writeFile(path.join(evidence, "operator-boundaries.json"), JSON.stringify(rows, null, 2)));
    async function keyPage(query) {
      const response = await admin.context.request.get(base + "/api/v1/console/admin/signing-keys?" + query);
      try {
        assert.equal(response.status(), 200);
        return await response.json();
      } finally {
        await response.dispose();
      }
    }
    const keyRows = await keyPage("limit=100");
    assert.ok(keyRows.length >= 2);
    assert.deepEqual(await keyPage("limit=1"), keyRows.slice(0, 1));
    assert.deepEqual(await keyPage("limit=1&after=" + encodeURIComponent(keyRows[0].keyId)), keyRows.slice(1, 2));
    assert.deepEqual(await keyPage("after=" + encodeURIComponent(keyRows.at(-1).keyId)), []);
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
    if (peer) {
      const headers = {"X-CSRF-TOKEN": admin.identity.csrfToken};
      const operation = "/api/v1/admin/source-keys/rewrap?targetVersion=next";
      assert.equal((await admin.context.request.post(base + operation, {headers})).status(), 409);
      const rewrap = await admin.context.request.post(peer + operation + "&limit=1", {headers});
      assert.equal(rewrap.status(), 200);
      assert.deepEqual(await rewrap.json(), {changed: 1});
      const remainder = await admin.context.request.post(peer + operation, {headers});
      assert.deepEqual(await remainder.json(), {changed: 1});
      const replay = await admin.context.request.post(peer + operation, {headers});
      assert.deepEqual(await replay.json(), {changed: 0});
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
    const idleDenials = peer ? await verifyIdleExpiry(admin.context) : undefined;
    const result = {idleDenials, oidcCodePkce: true, approved: true, makerDenied: 403, foreignDenied: 404, missingCsrfDenied: 403,
      ungrantedDenied: true, logoutVerified: true, grantAndRevocation: true, managedKeyOverlap: true, keyPaginationRows: keyRows.length, retiredKeyDenied: 401,
      ...(peer && {mfa: true, certificateVerified: true, sharedSession: true, rewrapped: 2})};
    await fs.writeFile(path.join(evidence, "oidc-browser.json"), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally {
    await machine.dispose();
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
