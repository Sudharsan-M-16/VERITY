"use strict";
// Exercise product-demo on an isolated local deployment. Only scenario data is retained.
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const {siteBrowser,signOut} = require("./browser.cjs");
const {ready,recorder} = require("./layout.cjs");
const {dialogCycle} = require("./focus.cjs");

const shared = ["Overview","Help"];
const business = [...shared,"Transactions","Reconciliation","Settlements","Investigations","Allocations"];
const roles = {
  auditor:[...business,"Ledger","Reports","Receipt audit","Operator audit","Reconciliation runs","Policies"],
  analyst:[...business,"Reconciliation runs"],
  reviewer:[...business,"Approvals"],
  admin:[...shared,"Administration","Operations","Sources","Policies","Reconciliation runs"]
};
const compact = {widths:[1440,360]};
const ref = "TXN-80405";
const note = "Compare the merchant order with the processor capture. The difference is INR 250.00.";
const proposal = "Document the INR 250.00 capture shortfall. No ledger adjustment requested.";

function controls(page) {
  const body = page.locator("#body");
  const button = name=>page.locator("#view").getByRole("button",{name,exact:true});
  const label = name=>body.getByLabel(name,{exact:true});
  const grid = name=>body.getByRole("table",{name,exact:true});
  const text = name=>body.getByText(name,{exact:true}).first();
  const go = async name=>{
    if (name==="Help") await page.locator("#guide").click();
    else await page.locator('#navigation [data-page="'+name+'"]').click();
    await ready(page);
    assert.equal(await page.locator("#heading").innerText(),name);
    assert.equal(await page.locator("#rail [aria-current=page]").getAttribute("data-page"),name);
    assert(!await page.locator("#notice.error").count(),name+" failed to load");
  };
  const act = async name=>{ await button(name).click(); await ready(page); };
  const filter = async (name,prefix,status="",sort="reference_asc")=>{
    await label("Reference prefix").fill(prefix);
    await label("Matching status").selectOption(status);
    await label("Sort by").selectOption(sort);
    await act("Filter "+name);
  };
  const firstColumn = name=>grid(name).locator("tbody tr td:first-child").allTextContents();
  return {body,button,label,grid,text,go,act,filter,firstColumn};
}

async function keyboard(page, proof) {
  const key = key=>page.keyboard.press(key);
  const active = async selector=>assert(await page.evaluate(
    str=>!!document.activeElement?.matches(str),selector),"Keyboard focus missed "+selector+" got "+await page.evaluate(()=>document.activeElement.tagName+"#"+document.activeElement.id+"."+document.activeElement.className));
  const seek = async (selector, keyName="Tab", max=40)=>{
    for (let i=0;i<max;i++) {
      if (await page.evaluate(str=>document.activeElement?.matches(str),selector)) return;
      await key(keyName);
    }
    await active(selector);
  };
  await page.setViewportSize({width:1440,height:900});
  await seek("#jump");
  await key("Enter");
  await active("#modal input");
  await dialogCycle(page);
  await page.keyboard.type("no such task");
  await page.getByText("No workspaces found. Try another term.").waitFor();
  await key("Shift+Tab");
  await active("#modal button");
  await key("Escape");
  await page.waitForFunction(()=>!document.querySelector("dialog").open);
  await active("#jump");
  await key("Enter");
  await page.keyboard.type("transactions");
  await key("Enter");
  await page.waitForFunction(()=>document.querySelector("#view").dataset.route==="Transactions");
  await ready(page);
  await active("#heading");
  await key("Tab");
  await active('input[name="prefix"]');
  await page.keyboard.type(ref);
  await key("Enter");
  await ready(page);
  await seek(".ref-link");
  await key("Enter");
  await ready(page);
  await active(".record-title h2");
  await key("Tab");
  assert.equal(await page.evaluate(()=>document.activeElement.textContent.trim()),"Back to results");
  await key("Enter");
  await active(".ref-link");
  assert(await page.evaluate(()=>{
    const el = document.activeElement;
    const box = el.getBoundingClientRect();
    const top = document.querySelector("#top").getBoundingClientRect().bottom;
    return getComputedStyle(el).outlineStyle!=="none" && box.top>=top && box.bottom<=innerHeight;
  }),"The returned focus must be visible");
  await seek("#profile","Shift+Tab");
  await key("Enter");
  await page.locator("#account").waitFor();
  assert(await page.locator("#identity").innerText());
  await key("Escape");
  await active("#profile");
  await page.setViewportSize({width:320,height:256});
  await seek("#nav-toggle","Shift+Tab");
  await key("Enter");
  await active("#modal input");
  await dialogCycle(page);
  await page.keyboard.type("ledger");
  await key("Enter");
  await page.waitForFunction(()=>document.querySelector("#view").dataset.route==="Ledger");
  await ready(page);
  await active("#heading");
  await page.setViewportSize({width:1440,height:960});
  proof.pass("Keyboard workspace search, Escape, filtered detail, return focus, account and narrow menu");
}

async function overview(page,proof) {
  const {body,go,button,grid,text,act,label} = controls(page);
  await go("Overview");
  assert.equal(await body.locator(".metric .money").count(),4);
  await text("Recent settlements").waitFor();
  assert.equal(await grid("Recent settlements").locator("tbody tr").count(),5);
  await proof.record(page,"overview");
  await button("Previous day").click();
  await button("Next day").click();
  const chart = body.locator(".activity");
  const summary = chart.locator("summary");
  for(const days of [30,7,14]) {
    await label("Activity window").selectOption(String(days));
    await page.waitForFunction(()=>document.querySelector(".activity").getAttribute("aria-busy")==="false");
    await summary.click();
    assert.equal(await chart.locator("tbody tr").count(),days);
    assert(await chart.locator("tbody tr td").first().innerText());
    await summary.click();
  }
  await act("Review decisions");
  await grid("Payout results").waitFor();
  await go("Overview");
  await act("View settlements");
  assert.equal(await label("Sort by").inputValue(),"newest");
  await go("Overview");
  await act("View report");
  assert.match(await label("Cutoff (ISO 8601, optional)").inputValue(),/^\d{4}-/);
  proof.pass("Source-backed tiles, recent five, chart windows, table alternatives and cutoff links");
}

async function transactions(page,proof) {
  const {go,button,grid,act,label,filter,firstColumn} = controls(page);
  await go("Transactions");
  await filter("payments","TXN-");
  const first = await firstColumn("Payment results");
  assert.equal(first.length,25);
  await proof.record(page,"transactions");
  await page.setViewportSize({width:360,height:844});
  assert(!await label("From (UTC)").isVisible());
  await act("More filters");
  await label("Matching status").selectOption("AMOUNT_MISMATCH");
  await label("Sort by").selectOption("reference_desc");
  await proof.record(page,"expanded-filters",{widths:[390,360,320],axe:true});
  await act("Hide filters (2)");
  await act("Filter payments");
  assert.equal((await firstColumn("Payment results")).length,4);
  await act("Clear filters");
  assert(await button("More filters").isVisible());
  await page.setViewportSize({width:1440,height:960});
  await filter("payments","TXN-");
  await act("Next page");
  const last = await firstColumn("Payment results");
  assert.deepEqual(first.concat(last),Array.from({length:36},(_,i)=>"TXN-"+(80401+i)));
  await act("First page");
  assert.deepEqual(await firstColumn("Payment results"),first);
  await filter("payments","TXN-","AMOUNT_MISMATCH","reference_desc");
  const mismatches = ["TXN-80433","TXN-80423","TXN-80414",ref];
  assert.deepEqual(await firstColumn("Payment results"),mismatches);
  await act(ref);
  await grid("Evidence lifecycle").waitFor();
  const summary = grid("Reconciliation in INR");
  assert.equal(await summary.locator("tbody tr td").last().innerText(),"−₹250.00");
  await proof.record(page,"payment-evidence",compact);
  await act("Back to results");
  assert.equal(await label("Matching status").inputValue(),"AMOUNT_MISMATCH");
  assert.equal(await label("Sort by").inputValue(),"reference_desc");
  assert.deepEqual(await firstColumn("Payment results"),mismatches);
  await label("From (UTC)").fill("2100-01-02");
  await label("Before (UTC)").fill("2100-01-01");
  await act("Filter payments");
  assert.match(await page.locator("#notice").innerText(),/end date after the start/);
  await proof.record(page,"invalid-range",{...compact,error:true});
  await label("From (UTC)").fill("2099-01-01");
  await act("Filter payments");
  assert.equal(await grid("Payment results").count(),0);
  await page.getByText("No records found.",{exact:true}).waitFor();
  await proof.record(page,"filtered-empty",compact);
  await act("Clear filters");
  await filter("payments","TXN-","","newest");
  const recent = await firstColumn("Payment results");
  await act("Next page");
  const tail = await firstColumn("Payment results");
  assert.deepEqual(recent.concat(tail).sort(),first.concat(last));
  await act("First page");
  await filter("payments","TXN-80436");
  await act("TXN-80436");
  const movements = grid("Evidence lifecycle");
  const capture = movements.locator("tbody tr").filter({has:page.getByText("CAPTURE",{exact:true})}).first();
  const receipt = capture.locator("td").nth(8).getByRole("button");
  const id = await receipt.innerText();
  await receipt.click();
  await ready(page);
  const postings = grid("Posted journals").locator("tbody tr");
  assert.equal(await postings.count(),1);
  assert((await postings.innerText()).includes(id));
  await postings.getByRole("button").first().click();
  const lines = grid("Journal entries");
  const values = await lines.locator("tbody tr td:last-child").allTextContents();
  assert.equal(values.length,2);
  assert.equal(values[0],values[1]);
  assert.equal(await lines.locator("tbody tr td:first-child").first().innerText(),"Debit");
  assert.equal(await lines.locator("tbody tr td:first-child").last().innerText(),"Credit");
  await proof.record(page,"journal-evidence",compact);
  await act("Back to journals");
  await act("All journals");
  await proof.record(page,"ledger");
  await page.getByText("Accounts and normal balances",{exact:true}).click();
  await grid("Accounts").getByRole("button",{name:"BANK_CASH",exact:true}).click();
  await page.getByText("BANK_CASH balance",{exact:true}).waitFor();
  proof.pass("36-row ordered and time-keyset pages, bad date, empty, clear, retained filter and receipt-to-ledger trace");
}

async function settlement(page,proof) {
  const {go,grid,filter,act,label,body,firstColumn} = controls(page);
  await go("Reconciliation");
  assert.equal(await grid("Payment results").locator("tbody tr").count(),25);
  await act("Payouts");
  await filter("payouts","STL-","AMBIGUOUS");
  assert.deepEqual(await firstColumn("Payout results"),["STL-7418","STL-7431"]);
  await proof.record(page,"reconciliation");
  await act("STL-7418");
  await page.getByText(/Multiple bank movements lack/).waitFor();
  await act("Open investigation");
  await grid("Decision history").waitFor();
  await act("Back to investigations");
  await label("Case reference prefix").fill("STL-");
  await label("Focus").selectOption("shortfall");
  await act("Filter cases");
  assert.deepEqual(await firstColumn("Cases"),["STL-7410","STL-7421","STL-7432"]);
  await proof.record(page,"investigations");
  await act("STL-7410");
  assert.match(await body.locator(".amount-summary").innerText(),/−₹125\.00/);
  await proof.record(page,"investigation-detail",compact);
  await act("Back to investigations");
  assert.equal(await label("Focus").inputValue(),"shortfall");
  await go("Reconciliation");
  await act("Movement ownership");
  await grid("Allocated movements").waitFor();
  await proof.record(page,"ownership",compact);
  await go("Settlements");
  await filter("payouts","STL-");
  await proof.record(page,"settlements");
  await act("STL-7407");
  const matching = grid("Reconciliation in INR");
  assert.equal(await matching.locator("tbody tr td").last().innerText(),"₹0.00");
  const linked = grid("Evidence lifecycle");
  for (const part of [1,2]) assert(await linked.getByText(new RegExp("credit-80407-"+part+"$")).count()>=1);
  await proof.record(page,"split-settlement",compact);
  await act("Inspect allocation");
  assert.equal(await label("Lookup payout").inputValue(),"STL-7407");
  await proof.record(page,"allocations",compact);
  proof.pass("Ambiguous, shortfall, history, focus filter, active ownership, two-part bank settlement and allocation context");
}

async function reporting(page,proof) {
  const {go,act,grid,label,body,button} = controls(page);
  await go("Reports");
  const input = label("Cutoff (ISO 8601, optional)");
  await input.fill("2026-10-24");
  await act("Run report");
  assert(!await input.evaluate(el=>el.checkValidity()));
  assert.equal(await button("Download CSV").count(),0);
  await input.fill("");
  await act("Run report");
  await grid("Ledger balances").waitFor();
  const asOf = (await body.locator("h2").filter({hasText:/^As of /}).innerText()).slice(6);
  const digest = await body.locator("code.digest").innerText();
  await input.fill(asOf);
  assert.equal(await button("Download CSV").count(),0);
  await act("Run report");
  assert.equal(await body.locator("code.digest").innerText(),digest);
  await proof.record(page,"reports");
  const saved = page.waitForEvent("download");
  await act("Download CSV");
  const file = await saved;
  const hash = createHash("sha256").update(fs.readFileSync(await file.path())).digest("hex");
  assert.equal(digest,"SHA-256 "+hash);
  await go("Receipt audit");
  await grid("Receipt audit events").waitFor();
  await proof.record(page,"receipt-audit",compact);
  await go("Operator audit");
  await grid("Operator activity").waitFor();
  await proof.record(page,"operator-audit",compact);
  await go("Policies");
  await label("Reference").fill("1");
  await act("Find policy");
  assert.equal(JSON.parse(await body.locator("pre").textContent()).version,1);
  await proof.record(page,"policy",compact);
  await go("Help");
  await proof.record(page,"help");
  await act("Transactions");
  await grid("Payment results").waitFor();
  proof.pass("Invalid cutoff, preview invalidation, stable snapshot CSV, operator and receipt audit, policy and onboarding");
}

const makerRef = process.env.PRODUCT_REVIEW || "TXN-80414";
assert(["TXN-80405","TXN-80414","TXN-80423","TXN-80433"].includes(makerRef));
const reviewText = "Confirmed order and capture. Classification only. No financial adjustment.";

async function role(page, name) {
  await ready(page);
  const routes = await page.locator("#rail [data-page]").evaluateAll(items=>items.map(el=>el.dataset.page));
  assert.deepEqual(routes.sort(),[...roles[name]].sort());
  assert.equal(await page.locator(".metric .money").count(),name!=="auditor" ? 0 : 4);
  assert.equal(await page.evaluate(()=>!!(localStorage.length || sessionStorage.length)),false);
}

async function analyst(page,proof) {
  await role(page,"analyst");
  const {go,act,grid,label,button,body} = controls(page);
  await proof.record(page,"analyst-overview",compact);
  await act("Open investigations");
  await label("Case reference prefix").fill("payment:"+makerRef);
  await act("Filter cases");
  await act("payment:"+makerRef);
  assert.match(await body.locator(".amount-summary").innerText(),/−₹250\.00/);
  assert.equal(await button("Review proposal").count(),0);
  assert.equal(await grid("Proposal history").count(),0,"Use a fresh PRODUCT_REVIEW case");
  if (!await grid("Investigation notes").getByText(note,{exact:true}).count()) {
    await label("Note").fill(note);
    await act("Add note");
    assert.match(await page.locator("#notice").innerText(),/Note added/);
  }
  await grid("Investigation notes").getByText(note,{exact:true}).waitFor();
  await label("Proposal reason").fill(proposal);
  const start = button("Propose resolution");
  await start.scrollIntoViewIfNeeded();
  await proof.record(page,"maker",compact);
  // Hold an ordinary user submission in transit until the second submit attempt.
  let attempts = 0, resume;
  const gate = new Promise(resolve=>{ resume=resolve; });
  const match = "**/proposals";
  const hold = async route=>{
    if(route.request().method()==="POST") { attempts++; await gate; }
    await route.continue();
  };
  await page.route(match,hold);
  const sent = page.waitForRequest(r=>r.method()==="POST" && r.url().endsWith("/proposals"));
  try {
    await start.click();
    await sent;
    assert(await start.isDisabled());
    await label("Proposal reason").evaluate(el=>el.form.requestSubmit());
  } finally { resume(); }
  await ready(page);
  await page.unroute(match,hold);
  assert.equal(attempts,1);
  assert.match(await page.locator("#notice").innerText(),/Proposal submitted/);
  assert.equal(await grid("Proposal history").locator("tbody tr").count(),1);
  assert.equal(await grid("Proposal history").getByText(proposal,{exact:true}).count(),1);
  await go("Reconciliation runs");
  await proof.record(page,"run-form",compact);
  proof.pass("Analyst records a linked note and submits exactly one proposal while in flight");
}

async function reviewer(page,proof,meta) {
  await role(page,"reviewer");
  const {go,act,grid,label,body,button} = controls(page);
  await proof.record(page,"reviewer-overview",compact);
  await act("Open approvals");
  const queue = grid("Pending payment proposals");
  const pending = queue.getByRole("row").filter({hasText:makerRef});
  for(let i=0; i<4 && !await pending.count(); i++) {
    const next = queue.locator("xpath=../../..").getByRole("button",{name:"Next page"}).first();
    assert(await next.count(),"No outstanding proposal for this fixture");
    await next.click();
    await ready(page);
  }
  assert.equal(await pending.count(),1);
  await proof.record(page,"approvals");
  await pending.getByRole("button",{name:"Inspect case"}).click();
  await ready(page);
  await grid("Investigation notes").getByText(note,{exact:true}).waitFor();
  const entry = grid("Proposal history").getByRole("row").filter({hasText:proposal});
  assert.equal(await entry.count(),1);
  const receipt = await entry.locator("td").nth(2).innerText();
  await act("Review proposal");
  const box = body.locator("[data-review]");
  assert((await box.innerText()).includes(receipt));
  assert((await box.innerText()).includes(proposal));
  assert.match(await box.innerText(),/does not post a financial adjustment/);
  await label("Verdict").selectOption("APPROVED");
  await label("Review reason").fill(reviewText);
  await box.scrollIntoViewIfNeeded();
  await proof.record(page,"review-decision",compact);
  let stale;
  if (meta) {
    // Hold another copy of the same review across the committed decision.
    stale = await page.context().newPage();
    stale.setDefaultTimeout(15000);
    await stale.goto(page.url());
    await stale.locator("#view").waitFor();
    const second = controls(stale);
    await second.go("Approvals");
    await second.grid("Pending payment proposals").getByRole("row").filter({hasText:makerRef})
      .getByRole("button",{name:"Inspect case"}).click();
    await ready(stale);
    await second.act("Review proposal");
    await second.label("Verdict").selectOption("REJECTED");
    await second.label("Review reason").fill("Request more evidence before classifying.");
    await page.bringToFront();
  }
  await act("Record review");
  assert.match(await page.locator("#notice").innerText(),/Review recorded .+APPROVED/);
  assert((await entry.innerText()).includes(reviewText));
  assert.equal(await button("Review proposal").count(),0);
  await proof.record(page,"reviewed",compact);
  if (stale) {
    await stale.bringToFront();
    const result = stale.waitForResponse(response=>response.request().method()==="POST" &&
      new URL(response.url()).pathname.endsWith("/review"));
    await controls(stale).act("Record review");
    assert.equal((await result).status(),409);
    assert.match(await stale.locator("#notice.error").innerText(),/Reload before trying again/);
    await proof.record(stale,"stale-review",{...compact,error:true});
    await stale.close();
    await page.bringToFront();
    proof.pass("Second open tab cannot replace a committed decision, HTTP 409 visible");
  }
  await go("Approvals");
  assert.equal(await pending.count(),0);
  proof.pass("Independent review sees original receipt, reason and impact, records classification and clears queue entry");
}

async function admin(page,proof,meta) {
  await role(page,"admin");
  const {go,act,grid,label,body,button} = controls(page);
  await proof.record(page,"admin-overview",compact);
  await act("Open operations");
  await body.getByText("API status UP",{exact:true}).waitFor();
  const queue = grid("Tenant worker queue");
  const done = queue.getByRole("row").filter({has:page.getByText("DONE",{exact:true})});
  assert.match(await done.locator("td").nth(1).innerText(),/^[1-9]\d*$/);
  const dashboard = body.getByRole("link",{name:"Open Grafana"});
  if (meta) {
    const target = new URL(await dashboard.getAttribute("href"));
    assert.equal(target.origin,"https://127.0.0.1:"+(meta.port+3));
    assert.equal(target.pathname,"/d/verity-operations");
    // Follow the actual link in the browser with the enrolled public CA.
    // The standalone Node request client has a separate trust store.
    const opened = page.context().waitForEvent("page");
    await dashboard.click();
    const grafana = await opened;
    try {
      await grafana.locator("input[name=user]").waitFor();
      assert.equal(new URL(grafana.url()).origin,target.origin);
      assert.equal(await grafana.evaluate(()=>window.opener===null && window.isSecureContext),true);
    } finally {
      await grafana.close();
      await page.bringToFront();
    }
  } else assert.equal(await dashboard.count(),0);
  await act("Refresh operations");
  await proof.record(page,"operations");
  await act("Operator guidance");
  await go("Administration");
  if (meta) {
    await grid("Operator access").waitFor();
    await label("Identity provider subject").fill("cancel-only");
    await label("Role").selectOption("AUDITOR");
    await act("Grant operator access");
    const dialog = page.getByRole("dialog");
    await dialog.getByText("cancel-only",{exact:true}).waitFor();
    await dialogCycle(page);
    await proof.record(page,"access-confirmation",{...compact,private:true});
    await page.keyboard.press("Escape");
    assert(await button("Grant operator access").evaluate(el=>document.activeElement===el));
    assert.equal(await grid("Operator access").getByText("cancel-only",{exact:true}).count(),0);
  } else await grid("Configured local principals").waitFor();
  await proof.record(page,"administration",{...compact,private:true});
  await go("Sources");
  if (meta) await grid("Configured signing keys").waitFor();
  await proof.record(page,"sources",{...compact,private:true});
  await go("Policies");
  await label("Reference").fill("1");
  await act("Find policy");
  await proof.record(page,"policy-management",compact);
  await go("Reconciliation runs");
  assert.equal(await button("Run historical review").count(),0);
  proof.pass("Administrator sees queue, monitoring guidance, principals, sources and policy, no financial review action");
}

async function foreign(page,proof) {
  await ready(page);
  const {body,go,filter,grid} = controls(page);
  assert.match(await page.locator("#profile-label").innerText(),/demo-merchant-02/);
  await body.getByText("No payout decisions",{exact:true}).waitFor();
  assert.equal(await body.locator(".metric .missing").count(),4);
  assert.equal(await body.locator(".metric .money").count(),0);
  await proof.record(page,"empty-overview",compact);
  await go("Transactions");
  await filter("payments","TXN-");
  assert.equal(await grid("Payment results").count(),0);
  assert(!((await body.innerText()).includes(ref)));
  await body.getByText("No records found.",{exact:true}).waitFor();
  proof.pass("Separate empty tenant has no primary payment rows or invented zero balances");
}

async function interruptions(page,proof) {
  const {go,act,grid,body} = controls(page);
  const list = "**/api/v1/console/payments?*";
  const request = ()=>page.locator('#navigation [data-page="Transactions"]').click();
  let release;
  const gate = new Promise(resolve=>{ release=resolve; });
  await page.route(list,async route=>{await gate; await route.continue();},{times:1});
  await request();
  try {
    await page.locator("#notice.loading").waitFor();
    await proof.record(page,"pending",{...compact,pending:true});
    await go("Help");
  } finally { release(); }
  assert.equal(await grid("Payment results").count(),0);
  await page.context().setOffline(true);
  try {
    await request();
    await ready(page);
    assert.match(await page.locator("#notice.error").innerText(),/Connection failed/);
    await proof.record(page,"offline",{...compact,error:true});
  } finally { await page.context().setOffline(false); }
  await act("Filter payments");
  await grid("Payment results").waitFor();
  await page.route(list,route=>route.fulfill({status:503,body:"internal fixture detail"}),{times:1});
  await request();
  await ready(page);
  assert.match(await page.locator("#notice.error").innerText(),/service is unavailable/);
  assert(!(await page.locator("body").innerText()).includes("internal fixture detail"));
  await proof.record(page,"unavailable",{...compact,error:true});
  await act("Filter payments");
  assert.equal(await grid("Payment results").locator("tbody tr").count(),25);
  assert(!await page.locator("#notice.error").count());
  assert(await body.locator("table").count());
  proof.pass("Controlled loading, navigation cancellation, offline, simulated 503, redaction and retry");
}

async function accessChange(page,proof,status) {
  const {go,act,grid,filter} = controls(page);
  await go("Transactions");
  await filter("payments",ref);
  assert.equal(await grid("Payment results").locator("tbody tr").count(),1);
  await page.route("**/api/v1/console/payments?*",route=>route.fulfill({status,body:"private detail"}),{times:1});
  await act("Filter payments");
  await page.locator("#login").waitFor();
  for (const id of ["body","identity","navigation","tools","crumbs","profile-label","rail-foot","heading"])
    assert.equal(await page.locator("#"+id).textContent(),"");
  assert(!await page.locator("#view").isVisible());
  assert(!await page.locator("#rail").isVisible());
  assert(!(await page.locator("body").innerText()).includes("private detail"));
  assert.match(await page.locator("#entry-note").innerText(),/session expired or access changed/);
  assert.match(await page.locator("#notice.error").innerText(),status===403 ? /Permission denied/ : /Sign-in failed/);
  await proof.record(page,"access-"+status,{...compact,error:true});
  proof.pass("Simulated HTTP "+status+" clears confidential view, tenant context and navigation");
}

// The staged dispute is optional. Each run observes one real boundary produced
// by site.py dispute-demo. These checks never advance the financial state.
async function dispute(page,proof,stage) {
  const {go,filter,act,body,grid,firstColumn,label,button} = controls(page);
  const [cash,delivery,paise] = {
    open:["₹1,000.00","debit-105","100000"],
    partial:["₹0.01","debit-return-105-a","99999"],
    resolve:["₹0.00","debit-return-105-b","1"]
  }[stage];
  const resolved = stage==="resolve";
  const status = resolved ? "MATCHED" : "STATUS_MISMATCH";
  const ref = "PAY-105";
  await go("Transactions");
  await filter("payments",ref,status);
  assert.deepEqual(await firstColumn("Payment results"),[ref]);
  await act(ref);
  const header = grid("Reconciliation in INR").locator("tbody tr td");
  assert.equal(await header.nth(1).textContent(),status);
  assert.equal(await header.last().textContent(),"₹0.00","Order and capture still agree");
  const exposure = body.locator("dl.facts").filter({hasText:"Debits above capture"});
  assert.equal(await exposure.locator("dd").textContent(),cash);
  if (!resolved) assert.match(await body.innerText(),/linked reversals/);
  await proof.record(page,"debit-"+stage);
  if (!resolved) {
    await act("Open investigation");
  } else {
    await go("Investigations");
    await label("Case reference prefix").fill("payment:"+ref);
    await label("Status").selectOption("RESOLVED");
    await act("Filter cases");
    await act("payment:"+ref);
  }
  const decisions = grid("Decision history").locator("tbody tr");
  assert.equal(await decisions.first().locator("td").nth(1).textContent(),"OPEN");
  assert.equal(await decisions.last().locator("td").nth(1).textContent(),resolved?"RESOLVED":"OPEN");
  assert.equal(await decisions.last().locator("td").nth(3).textContent(),"2");
  const total = body.locator(".split").filter({has:page.getByText("Debits above capture",{exact:true})});
  assert.equal(await total.locator(".money").innerText(),cash);
  await proof.record(page,"dispute-history-"+stage,compact);
  await act("View source record");
  const movements = grid("Evidence lifecycle").locator("tbody tr");
  const event = movements.filter({has:page.getByText(delivery,{exact:true})}).first();
  await event.locator("td").nth(8).getByRole("button").click();
  await ready(page);
  const postings = grid("Posted journals").locator("tbody tr");
  assert.equal(await postings.count(),1);
  await postings.getByRole("button").first().click();
  const entries = grid("Journal entries").locator("tbody tr");
  assert.deepEqual(await entries.locator("td:last-child").allTextContents(),[paise,paise]);
  const debit = ["CHARGEBACK_EXPENSE","PROCESSOR_RECEIVABLE"];
  assert.deepEqual(await entries.locator("td:nth-child(2)").allTextContents(),
    stage==="open" ? debit : debit.reverse());
  await proof.record(page,"dispute-journal-"+stage,compact);
  if (stage!=="open") {
    await act("View original journal");
    await postings.getByRole("button").first().click();
    await body.getByText("debit-105",{exact:true}).waitFor();
    await act("Find compensating entries");
    assert.equal(await postings.count(),resolved ? 2 : 1);
  } else assert.equal(await button("View original journal").count(),0);
  proof.pass("Dispute "+stage+" preserves the order delta and links the excess to its own journal");
}

const groups = {
  auditor:["operator-auditor",async (page,proof)=>{
    await role(page,"auditor");
    for(const journey of [keyboard,overview,transactions,settlement,reporting,interruptions])
      await journey(page,proof);
    await accessChange(page,proof,401);
  }],
  foreign:["second-auditor",foreign],
  analyst:["operator-analyst",analyst],
  reviewer:["operator-reviewer",reviewer],
  admin:["operator-admin",admin],
  denied:["operator-auditor",(page,proof)=>accessChange(page,proof,403)]
};

async function run() {
  const [site,output,revision,...subset] = process.argv.slice(2);
  assert.match(revision,/^[0-9a-f]{40}$/);
  const proof = recorder(output,revision);
  const {browser,pageFor,base,meta} = await siteBrowser(site);
  const errors = [];
  const allowed = [base,"https://127.0.0.1:"+(meta.port+2),"https://127.0.0.1:"+(meta.port+3)];
  const observe = async page=>{
    page.on("pageerror",error=>errors.push(error.name));
    page.on("request",request=>{
      if (/^https?:/.test(request.url()) && !allowed.includes(new URL(request.url()).origin))
        errors.push("External request");
    });
  };
  try {
    assert.equal(meta.revision,revision);
    const requested = subset.length ? subset : Object.keys(groups);
    for (const step of ["open","partial","resolve"]) {
      groups["dispute-"+step]=["operator-auditor",(page,proof)=>dispute(page,proof,step)];
    }
    Object.assign(proof.report,{browser:browser.version(),site,requested,makerRef});
    const welcome = await pageFor(null,undefined,observe);
    await welcome.locator("#oidc-sign-in").waitFor();
    await proof.record(welcome,"sign-in");
    await welcome.context().close();
    for (const scope of requested) {
      assert(Object.hasOwn(groups,scope));
      console.log("Starting",scope);
      const [actor,journey] = groups[scope];
      const page = await pageFor(actor,undefined,observe);
      await ready(page);
      await journey(page,proof,meta);
      assert.equal(new URL(page.url()).origin,base);
      assert(!new URL(page.url()).search && !new URL(page.url()).hash);
      if (await page.locator("#view").isVisible()) {
        await signOut(page,meta.port);
        assert(!await page.locator("#view").isVisible());
        assert.equal(await page.locator("#body").textContent(),"");
      }
      await page.context().close();
    }
    assert.deepEqual(errors,[]);
    proof.finish();
  } finally {
    proof.save();
    await browser.close();
  }
}

if (require.main===module) run().catch(error=>{
  const stack = String(error.stack).split("\n").filter(line=>line.includes("journey.cjs:"))
    .map(line=>line.slice(line.lastIndexOf("journey.cjs:")));
  console.error(error.name,error.code||"",stack.join(", "));
  process.exitCode=1;
});

module.exports = {controls,overview,keyboard,transactions,settlement,reporting,analyst,reviewer,admin,
  foreign,interruptions,denied:groups.denied[1],expired:(page,proof)=>accessChange(page,proof,401)};
