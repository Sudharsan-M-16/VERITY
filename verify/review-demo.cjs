// Browser qualification for the offline, synthetic review. No site or accounts required.
const playwright = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {createHash} = require("node:crypto");
const {execFileSync} = require("node:child_process");
const root = path.resolve(__dirname, "..");

const assets = new Map([["index.html","text/html"],["desk.css","text/css"],
  ["desk.js","text/javascript"],["observations.js","text/javascript"]]);
const engine = process.env.VERITY_DEMO_BROWSER || "chromium";
if (!["chromium","firefox","webkit"].includes(engine))
  throw new Error("VERITY_DEMO_BROWSER must be chromium, firefox or webkit");
const hosted = process.argv[2] === "--http";
if (process.argv[2] && !hosted && process.argv[2] !== "--file" || process.argv.length > 4)
  throw new Error("Usage: node verify/review-demo.cjs [--file|--http [extracted-demo-directory]]");
const demo = path.resolve(process.argv[3] || path.join(root,"demo"));
const revision = execFileSync("git", ["rev-parse", "HEAD"], {cwd:root, encoding:"utf8"}).trim();
assert.deepEqual(fs.readdirSync(demo).sort(), [...assets.keys()].sort(), "Demo must contain exactly the reviewed files");
for (const name of assets.keys()) {
  const payload = execFileSync("git", ["show", revision+":demo/"+name], {cwd:root});
  assert.ok(payload.equals(fs.readFileSync(path.join(demo,name))), "Unverified demo resource "+name);
}

// Serve only the four checked resources. A subdirectory catches root-relative links.
// The loopback listener exists only during this verification.
async function loopback() {
  const routes = new Map([...assets].map(([name, type])=>["/review/"+name,
    {type, bytes:fs.readFileSync(path.join(demo,name))}]));
  const server = require("node:http").createServer((req,res)=>{
    const resource = routes.get(req.url);
    if (req.method !== "GET" || !resource) return res.writeHead(404).end();
    res.writeHead(200, {"Content-Type":resource.type+"; charset=utf-8","X-Content-Type-Options":"nosniff"});
    res.end(resource.bytes);
  });
  await new Promise((resolve,reject)=>server.once("error",reject).listen(0,"127.0.0.1",resolve));
  return server;
}

async function verify(browser, entry) {
  const directory = fs.mkdtempSync(path.join(root, ".local/replay-"));
  console.log("Private results", path.basename(directory));
  const context = await browser.newContext({acceptDownloads:true, reducedMotion:"reduce"});
  const page = await context.newPage();
  await page.addInitScript({path: require.resolve("axe-core/axe.min.js")});
  const failures = [];
  const pages = [];
  const observations = [];
  const resources = new Map([...assets.keys()].map(name=>[new URL(name,entry).href,name]));
  const fetched = new Set();
  const report = {revision, mode:hosted ? "loopback" : "file", engine, [engine]:browser.version(), axe:require("axe-core").version, pages, observations, failures};
  const result = path.join(directory, "result.json");
  page.on("pageerror", error => failures.push(error.message));
  page.on("console", msg => { if (msg.type() === "error") failures.push(msg.text()); });
  page.on("request", request => {
    if (!resources.has(request.url()) || request.method() !== "GET")
      failures.push("unexpected request " + request.url().split(":")[0]);
    else fetched.add(resources.get(request.url()));
  });
  const at = selector => page.locator(selector);
  const click = selector => at(selector).click();
  const key = key => page.keyboard.press(key);
  const button = (name, base = page) => base.getByRole("button", {name});
  const isText = async (selector, pattern) => assert.match(await at(selector).innerText(), pattern);
  const save = () => fs.writeFileSync(result, JSON.stringify(report, null, 2));
  page.setDefaultTimeout(5500);
  async function scan(view, width, screenshot = true) {
    const name = view + "-" + width;
    const dimensions = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    if (dimensions[0] > dimensions[1]) failures.push(name + " page overflow " + dimensions);
    const findings = await page.evaluate(async () => {
      // File URLs disallow a second fetch of the style sheet. Inspect the
      // rendered document with all matching rules and keep the page CSP intact.
      const result = await axe.run(document, {preload:false, runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}});
      return {passes:result.passes.length, manual:result.incomplete.map(x => [x.id,x.nodes.map(n => n.target)]),
        violations:result.violations.map(x => [x.id,x.impact,x.nodes.slice(0,3).map(n => n.target)])};
    });
    if (findings.violations.length) failures.push([name, findings.violations]);
    pages.push({name, ...findings});
    // Playwright injects inline CSS for screenshots. WebKit blocks it under
    // the demo CSP. Keep that policy and all console error checks active.
    if (screenshot && engine !== "webkit") {
      const file = path.join(directory, name + ".png");
      const bytes = await page.screenshot({path:file, fullPage:view !== "report", animations:"disabled"});
      pages.at(-1).sha256 = createHash("sha256").update(bytes).digest("hex");
    }
    save();
  }
  try {
    // WebKit offline emulation also prevents navigation to local files.
    // In that mode intercept and deny everything except the reviewed files.
    if (!hosted && engine !== "webkit") await context.setOffline(true);
    else await context.route("**/*", route=>resources.has(route.request().url())
      && route.request().method() === "GET" ? route.continue() : route.abort());
    await page.goto(entry);
    if (!hosted && engine === "firefox") {
      // Firefox omits file requests from Playwright events. With networking
      // disabled check the actual stylesheet and script URLs in the document.
      const loaded = await page.evaluate(() => [document.URL,
        ...Array.from(document.styleSheets, sheet => sheet.href),
        ...Array.from(document.scripts, script => script.src)]);
      assert.deepEqual(loaded.sort(), [...resources.keys()].sort(), "Missing local demo resources");
      observations.push("Firefox file URLs checked in the document with offline emulation.");
    } else {
      assert.deepEqual([...fetched].sort(), [...assets.keys()].sort(), "Missing demo resources");
      observations.push(hosted ? "Loopback subdirectory. Only four reviewed resources requested."
        : engine === "webkit" ? "Local files with network requests blocked by routing."
        : "Offline emulation. Only four reviewed resources requested.");
    }
    if (engine === "webkit") observations.push("No screenshots under the strict style policy.");
    await at("#workspace").waitFor({state:"visible"});
    for (const width of [1440, 1024, 768, 390, 320, 1920]) {
      await page.setViewportSize({width,height:width <= 768 ? 855 : 990});
      await scan("opening", width);
    }
    assert.deepEqual(failures, []);
    observations.push("No page-level overflow at all six opening widths.");
    for (const width of [1280,360]) {
      await page.setViewportSize({width,height:850});
      await page.reload();
      await isText("#detail", /SET-101/);
      await isText("#detail", /₹980\.00/);
      await isText("#detail", /₹620\.00/);
      await isText("#detail", /₹360\.00/);
      // A pointer click in WebKit does not focus the button. Enter from
      // the keyboard so Escape must return to the actual invoking control.
      if (engine === "webkit") {
        await key("Tab");
        assert.ok(await at("#guide").evaluate(b => b === document.activeElement));
        await key("Enter");
      } else await click("#guide");
      await scan("guide", width, false);
      await key("Escape");
      assert.ok(await at("#guide").evaluate(b => b === document.activeElement));
      await key("Enter");
      await button(/Investigate a disputed debit/).click();
      await isText("#detail", /₹0\.01/);
      await isText("#detail", /₹1,000\.00/);
      await isText("#detail", /₹0\.00/);
      await scan("overlap", width);
      await button(/Inspect snapshot 1/).click();
      await isText("#detail", /debit-105/);
      await button(/^Journal$/).click();
      await isText("#detail", /Chargeback expense/);
      await button(/Late evidence/, at("#stages")).click();
      await button(/SET-107/).click();
      await button(/^Journal$/).click();
      await isText("#detail", /Reversal of BANK:BANK_SETTLEMENT:bank-107/);
      await scan("journal", width);
      await button(/^Evidence$/).click();
      for (const code of [200,202,409]) await isText("#detail", new RegExp(code+" ·"));
      await scan("evidence", width, false);
      await at("#search").fill("missing-key");
      await isText("#results", /No records/);
      await button(/^Clear filters$/).click();
      assert.ok(await at("#search").evaluate(b => b === document.activeElement));
      await at("#search").fill("bank-104-a");
      await isText("#hit-count", /1 of 8/);
      await key("Tab");
      assert.ok(await at("#filters button").first().evaluate(b => b === document.activeElement));
      await key("Tab");
      await key("Enter");
      await button(/SET-104/).focus();
      await key("Enter");
      await isText("#detail", /Ambiguous/);
      await isText("#detail", /Unknown/);
      await scan("ambiguous", width);
      await click("#report");
      await scan("report", width);
      const pending = page.waitForEvent("download");
      await button(/Export all decisions/).click();
      const file = await pending;
      const csv = fs.readFileSync(await file.path(), "utf8").trimEnd().split("\r\n");
      assert.equal(csv.length, 9);
      assert.match(csv[1], /98000,98000,98000,0,"MATCHED"/);
      assert.match(csv[4], /450000,450000,,,"AMBIGUOUS"/);
      assert.match(csv[5], /"REFUND_AND_DISPUTE_EXCEED_CAPTURE",1,/);
      await button(/^PAY-103$/, at("#contents")).click();
      await isText("#detail", /Matched/);
      await button(/Closing review/).click();
      await isText("#detail", /Missing bank/);
      await click("#report");
      const closingDownload = page.waitForEvent("download");
      await button(/Export all decisions/).click();
      const closing = fs.readFileSync(await (await closingDownload).path(), "utf8").trimEnd().split("\r\n");
      // These fixed synthetic cells contain no embedded delimiters.
      const columns = closing[0].split(",").map(cell=>cell.replaceAll('"',""));
      const byColumn = i => Object.fromEntries(closing[i].split(",").map((cell,j)=>[columns[j],cell]));
      assert.equal(byColumn(6).payment,'"PAY-106"');
      assert.equal(byColumn(6).expected_net_paise,"","Missing capture has no expected settlement");
      assert.equal(byColumn(6).processor_subtotal_paise,"0");
      assert.equal(byColumn(3).bank_net_paise,"");
      assert.equal(byColumn(5).expected_net_paise,"-100000");
      assert.equal(byColumn(1).delta_paise,"0");
      await key("Escape");
      await button(/^Review [0-9]/).click();
      await button(/Late evidence/, at("#stages")).click();
      await isText("#selection", /keep PAY-103/);
      await isText("#detail", /SET-103/);
      await isText("#detail", /Matched/);
      await button(/Dispute resolution/).click();
      await button(/SET-108/).click();
      await isText("#detail", /Invalid lifecycle/);
      await click("#report");
      const finalDownload = page.waitForEvent("download");
      await button(/Export all decisions/).click();
      const settled = fs.readFileSync(await (await finalDownload).path(), "utf8").trimEnd().split("\r\n");
      assert.equal(settled[0],closing[0]);
      assert.equal(settled[5].split(",")[columns.indexOf("expected_net_paise")],"0","Known zero must survive export");
      await key("Escape");
      if (width < 768) {
        await button(/Back to records/).click();
        assert.ok(await at("#results button[aria-pressed=true]").evaluate(b => b === document.activeElement));
      }
      observations.push(width + "px: split, missing/late, ambiguous, disputed and reversed, duplicate/conflict, invalid, filters, keyboard, dialog focus, report and CSV");
    }
    assert.deepEqual(failures, []);
  } catch (error) {
    console.error("Observed failures", JSON.stringify(failures).slice(0,1000));
    throw error;
  } finally {
    save();
    await context.close();
  }
  console.log(JSON.stringify({revision, engine, [engine]:report[engine], axe:report.axe, views:pages.length, observations}));
}

(async () => {
  fs.mkdirSync(path.join(root, ".local"), {recursive:true});
  const browser = await playwright[engine].launch({headless:true});
  let server;
  try {
    if (hosted) server = await loopback();
    const entry = hosted ? "http://127.0.0.1:"+server.address().port+"/review/index.html"
      : pathToFileURL(path.join(demo,"index.html")).href;
    await verify(browser, entry);
  } finally {
    if (server) server.close();
    await browser.close();
  }
})().catch(error => { console.error(error.message.slice(0,1000)); process.exitCode = 1; });
