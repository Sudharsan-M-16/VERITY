// Optional Firefox workflow on the local synthetic site. Requires Node 22+ in Fedora.
// The supplied cert9.db is a public trust database from a dedicated Firefox profile.
// Only that database is copied. No existing cookies, passwords or profile settings.
const fs = require("node:fs");
const {spawn, execFileSync} = require("node:child_process");
const {createHmac} = require("node:crypto");
const {homedir} = require("node:os");
const {join} = require("node:path");
const {setTimeout: delay} = require("node:timers/promises");
const {once} = require("node:events");

process.umask(0o077);
const [site, certificates] = process.argv.slice(2);
let stage = "arguments (SITE /path/to/cert9.db)";
function requireCheck(condition) {
  if (!condition) throw new Error("Check failed");
}

async function launch(dir) {
  const profile = join(dir, "profile");
  fs.mkdirSync(profile);
  fs.copyFileSync(certificates, join(profile, "cert9.db"), fs.constants.COPYFILE_EXCL);
  const prefs = {
    "browser.shell.checkDefaultBrowser": false, "browser.aboutwelcome.enabled": false,
    "browser.privatebrowsing.autostart": true, "signon.rememberSignons": false,
    "datareporting.policy.dataSubmissionEnabled": false, "toolkit.telemetry.enabled": false,
    "network.proxy.type": 1, "network.proxy.http": "127.0.0.1", "network.proxy.http_port": 1,
    "network.proxy.ssl": "127.0.0.1", "network.proxy.ssl_port": 1,
    "network.proxy.no_proxies_on": "localhost,127.0.0.1",
    "network.captive-portal-service.enabled": false, "network.connectivity-service.enabled": false
  };
  fs.writeFileSync(join(profile, "user.js"), Object.entries(prefs).map(([k,v]) =>
    'user_pref("' + k + '",' + JSON.stringify(v) + ');\n').join(""));
  const child = spawn("firefox", ["--headless", "-no-remote", "-profile", profile,
    "--remote-debugging-port", "0", "about:blank"], {
    env: {...process.env, HOME: dir, XDG_CACHE_HOME: join(dir, "cache"),
          XDG_CONFIG_HOME: join(dir, "config"), XDG_DATA_HOME: join(dir, "data")},
    stdio: ["ignore", "ignore", "pipe"]
  });
  let endpoint, failed = false;
  child.on("error", () => { failed = true; });
  child.stderr.on("data", chunk => {
    endpoint ??= chunk.toString().match(/WebDriver BiDi listening on (ws:\/\/127\.0\.0\.1:\d+)/)?.[1];
  });
  try {
    for (let i = 0; i < 120 && !endpoint && !failed && child.exitCode === null; i++) await delay(250);
    requireCheck(endpoint);
    const ws = new WebSocket(endpoint + "/session");
    await once(ws, "open", {signal: AbortSignal.timeout(10000)});
    return {ws, child};
  } catch (error) {
    child.kill();
    throw error;
  }
}

function protocol(ws) {
  // Commands are sequential. Never return third-party error strings containing
  // page data, authorization redirects or input fields.
  let counter = 0;
  return function call(method, params = {}) {
    const id = ++counter;
    return new Promise((resolve, reject) => {
      function finish(value) {
        ws.removeEventListener("message", receive);
        clearTimeout(timer);
        if (value?.type === "success") resolve(value.result);
        else reject(new Error("Browser request failed"));
      }
      function receive({data}) {
        const response = JSON.parse(data);
        if (response.id === id) finish(response);
      }
      const timer = setTimeout(finish, 25000);
      ws.addEventListener("message", receive);
      ws.send(JSON.stringify({id, method, params}));
    });
  };
}

async function check(dir, ws, root, port) {
  const call = protocol(ws);
  const session = await call("session.new", {capabilities: {alwaysMatch: {acceptInsecureCerts: false}}});
  requireCheck(session.capabilities.acceptInsecureCerts === false);
  const {context} = (await call("browsingContext.getTree")).contexts[0];
  const go = url => call("browsingContext.navigate", {url, context, wait: "complete"});
  const base = "https://127.0.0.1:" + port;
  const idp = "https://127.0.0.1:" + (port + 2);
  const dashboard = "https://127.0.0.1:" + (port + 3);
  const observations = [];
  async function evaluate(expression) {
    const response = await call("script.evaluate", {expression, target: {context}, awaitPromise: true});
    requireCheck(response.type === "success");
    return response.result.value;
  }
  async function expect(label, expression) {
    stage = label;
    const deadline = Date.now() + 35000;
    do {
      // OIDC navigation can briefly invalidate the previous document.
      if (await evaluate("Boolean(" + expression + ")").catch(() => false)) {
        observations.push(label);
        fs.writeFileSync(join(dir, "steps.json"), JSON.stringify(observations));
        console.log("Verified", label);
        return;
      }
      await delay(300);
    } while (Date.now() < deadline);
    throw new Error("Timed out");
  }
  const click = selector => evaluate('document.querySelector(' + JSON.stringify(selector) + ').click()');
  async function fill(origin, selector, value) {
    const response = await call("script.callFunction", {
      target: {context}, awaitPromise: true,
      functionDeclaration: ((origin, selector, value) => {
        if (location.origin !== origin) return false;
        const field = document.querySelector(selector);
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(field, value);
        field.dispatchEvent(new Event("input", {bubbles: true}));
        field.dispatchEvent(new Event("change", {bubbles: true}));
        return true;
      }).toString(),
      arguments: [origin, selector, value].map(value => ({type: "string", value}))
    });
    requireCheck(response.type === "success" && response.result.value === true);
  }

  stage = "trusted console";
  await go(base + "/console/index.html");
  await expect("OIDC link", "document.querySelector('#oidc-sign-in')?.offsetWidth");
  await click("#oidc-sign-in");
  await expect("login page", "document.querySelector('#username')?.offsetWidth");
  const actors = JSON.parse(fs.readFileSync(join(root, "secrets/people.json")));
  const actor = actors.find(a => a.name === "operator-auditor" && a.role === "AUDITOR");
  await fill(idp, "#username", actor.name);
  await fill(idp, "#password", actor.password);
  await click("#kc-login");
  await expect("TOTP challenge", "document.querySelector('input[name=otp]')?.offsetWidth");
  // Leave each factor single use even immediately after a command-line audit.
  const last = join(root, "last-check-counter-operator-auditor");
  const tick = () => Math.floor(Date.now() / 30000);
  const previous = fs.existsSync(last) ? Number(fs.readFileSync(last)) : -1;
  if (tick() === previous || Date.now() % 30000 > 24000) await delay(31000 - Date.now() % 30000);
  const count = tick();
  fs.writeFileSync(last, String(count));
  const message = Buffer.alloc(8);
  message.writeBigUInt64BE(BigInt(count));
  const hash = createHmac("sha1", actor.otp).update(message).digest();
  const code = (hash.readUInt32BE(hash.at(-1) & 15) & 0x7fffffff) % 1000000;
  await fill(idp, "input[name=otp]", String(code).padStart(6, "0"));
  await click("#kc-login");
  await expect("auditor overview", "document.body.innerText.includes('API status UP') && document.body.innerText.includes('Ledger balances')");
  // The same signed-site check also exercises compatible rollback images.
  const updated = await evaluate("!!document.querySelector('button[data-page=Transactions]')");
  for (const [page, text] of [[updated ? "Transactions" : "Payments","site-smoke-pay"],
                             [updated ? "Settlements" : "Payouts","site-smoke-batch"],
                             ["Ledger","Posted journals"], ["Reports","Run report"]]) {
    await evaluate("[...document.querySelectorAll('nav button')].find(b=>b.textContent==='" + page + "').click()");
    if (text.startsWith("site-smoke-")) {
      // The anchored walkthrough has more than a page of references. Request
      // the smoke records explicitly on both current and rollback layouts.
      await expect(page + " filter", "document.querySelector('#body input[name=prefix]')?.offsetWidth");
      await fill(base, "#body input[name=prefix]", "site-smoke-");
      await evaluate("document.querySelector('#body input[name=prefix]').form.requestSubmit()");
    }
    await expect(page, "document.querySelector('#body').innerText.includes('" + text + "')");
    if (page === "Ledger") await expect("INR ledger", "document.querySelector('#body').innerText.includes('INR')");
  }
  await click("#body form button");
  await expect("financial report", "document.querySelector('#body').innerText.includes('Ledger balances')");
  await click("#sign-out");
  await expect("return to sign-in", "document.querySelector('#oidc-sign-in')?.offsetWidth && !document.querySelector('#sign-out')?.offsetWidth");
  await go(dashboard + "/d/verity-operations");
  await expect("Grafana login", "document.querySelector('input[name=user]')?.offsetWidth");
  await fill(dashboard, "input[name=user]", "admin");
  await fill(dashboard, "input[name=password]", fs.readFileSync(join(root, "secrets/grafana"), "utf8"));
  await click("button[type=submit]");
  await expect("operations dashboard", "document.body.innerText.includes('Queue by state') && document.body.innerText.includes('Oldest eligible receipt')");
  await call("session.end");
  console.log("Browser workflow passed", observations.length, "observations");
}

async function main() {
  requireCheck(process.platform === "linux" && typeof WebSocket === "function");
  requireCheck(/^verity-[a-z][a-z0-9-]{2,28}$/.test(site) && certificates?.endsWith("/cert9.db"));
  stage = "signed site health";
  const root = join(homedir(), ".local/share/verity-sites", site);
  execFileSync("python3", ["-B", join(__dirname, "../scripts/site.py"), site, "health"], {stdio: "inherit"});
  const {port} = JSON.parse(fs.readFileSync(join(root, "site.json")));
  const dir = fs.mkdtempSync(join(root, "firefox-"));
  console.log("Private result", dir.split("/").at(-1) + "/steps.json");
  stage = "isolated Firefox session";
  const {ws, child} = await launch(dir);
  try {
    await check(dir, ws, root, port);
  } finally {
    ws.close();
    child.kill();
  }
}

main().catch(() => {
  console.error("Browser check stopped during", stage);
  process.exitCode = 1;
});
