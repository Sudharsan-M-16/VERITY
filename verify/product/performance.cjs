// Local lab comparison. The browser records paint and event timings, never request data.
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const {writeFileSync} = require("node:fs");
const {siteBrowser} = require("./browser.cjs");

function observe() {
  const data = window.lab = {lcp:0, cls:0, interaction:[], click:0};
  let start, last, value;
  const listen = (type, handle, options={}) => new PerformanceObserver(list => {
    for (const item of list.getEntries()) handle(item);
  }).observe({type, buffered:true, ...options});
  listen("largest-contentful-paint", item => data.lcp = item.startTime);
  listen("layout-shift", item => {
    if (item.hadRecentInput) return;
    if (last === undefined || item.startTime-last >= 1000 || item.startTime-start >= 5000) {
      value = 0;
      start = item.startTime;
    }
    last = item.startTime;
    value += item.value;
    data.cls = Math.max(data.cls, value);
  });
  listen("event", item => {
    if (item.interactionId && item.name === "click") data.interaction.push(item.duration);
  }, {durationThreshold:16});
  document.addEventListener("click", event => { data.click = event.timeStamp; }, {capture:true});
}

const pct = (values, p) => [...values].sort((a,b)=>a-b)[Math.ceil(values.length*p)-1];
const stats = values => values.length ? {
  n:values.length, median:pct(values,.5), p95:pct(values,.95), max:Math.max(...values)
} : {n:0};

async function performanceLab() {
  const [, , site, file, revision] = process.argv;
  assert.match(revision,/^[0-9a-f]{40}$/);
  const before = revision === "3630245de3f773c0ed251a48c5421bb66f04a205";
  const {browser, pageFor, meta} = await siteBrowser(site, {before});
  try {
    assert.equal(meta.revision,revision);
    const data = {revision, browser:browser.version(), site, width:1440, height:960, concurrency:1,
      warmups:2, loops:12, observations:[], loads:[], errors:[], stats:{}};
    const page = await pageFor("operator-auditor", {width:data.width,height:data.height}, async page => {
      await page.addInitScript(observe);
    });
    const dev = await page.context().newCDPSession(page);
    await dev.send("Performance.enable");
    page.on("response", response => {
      if (response.status() >= 400) data.errors.push(response.status());
    });
    page.on("pageerror", error => data.errors.push(error.name));
    const body = page.locator("#body");
    const readyOverview = body.getByText(before ? "Ledger balances" : "Recent settlements", {exact:true}).first();
    const nav = name => page.locator("nav").getByRole("button",{name,exact:true});
    const button = name => body.getByRole("button",{name,exact:true});
    const painted = () => page.evaluate(async()=>{
      await document.fonts.ready;
      await new Promise(resolve => requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      return Math.round((performance.now() - window.lab.click)*10)/10;
    });
    // Measure the first authenticated navigation separately from warm authenticated reloads.
    for (let i=0;i<6;i++) {
      if (i) await page.reload();
      await readyOverview.waitFor();
      const ready = await painted();
      await page.waitForTimeout(350);
      const result = await page.evaluate(() => ({
        lcp:window.lab.lcp, cls:window.lab.cls,
        transferred:performance.getEntriesByType("resource").reduce((n,r)=>n+r.transferSize,0),
        resources:performance.getEntriesByType("resource").length
      }));
      assert(result.lcp>0);
      data.loads.push({...result,ready});
    }
    const sample = async () => {
      const {metrics} = await dev.send("Performance.getMetrics");
      const {JSHeapUsedSize, Nodes, TaskDuration, LayoutDuration} =
        Object.fromEntries(metrics.map(({name,value})=>[name,value]));
      return {JSHeapUsedSize,Nodes,TaskDuration,LayoutDuration};
    };
    const containers = () => execFileSync("docker", ["stats","--no-stream","--format",
      "{{.Name}} {{.MemUsage}} {{.CPUPerc}}", ...["db","api","peer","worker"].map(n=>site+"-"+n+"-1")],
      {encoding:"utf8",timeout:20000}).trim().split("\n").sort();
    data.containersBefore = containers();
    for(let i=-data.warmups;i<data.loops;i++) {
      const row = {};
      async function measure(key, control, target) {
        await control.click();
        await target.waitFor();
        row[key] = await painted();
      }
      await measure("transactions",nav(before?"Payments":"Transactions"),button("Next page"));
      const count = await body.locator("tbody tr").count();
      assert.equal(count,25);
      await measure("continuation",button("Next page"),button("First page"));
      await body.getByLabel("Reference prefix").fill("TXN-8040");
      await measure("filter",button("Filter payments"),button("TXN-80401"));
      assert.equal(await body.locator("tbody tr").count(),9);
      await measure("detail",button("TXN-80401"),body.getByText("Evidence lifecycle",{exact:true}).first());
      await measure("ledger",nav("Ledger"),body.getByText("Posted journals",{exact:true}).first());
      await measure("reports",nav("Reports"),button("Run report"));
      await measure("generate",button("Run report"),button("Download CSV"));
      await measure("overview",nav("Overview"),readyOverview);
      if (i<0) {
        await page.evaluate(()=>{ window.lab.interaction = []; });
        continue;
      }
      if (!i) data.containersAfterFirstLoop = containers();
      row.metrics = await sample();
      data.observations.push(row);
    }
    data.interactionsAboveThreshold = stats(await page.evaluate(()=>window.lab.interaction));
    data.cls = await page.evaluate(()=>window.lab.cls);
    data.stats.loadLcp = stats(data.loads.slice(1).map(row=>row.lcp));
    for (const key of Object.keys(data.observations[0]).filter(k=>k!=="metrics"))
      data.stats[key] = stats(data.observations.map(row=>row[key]));
    data.containersAfter = containers();
    writeFileSync(file,JSON.stringify(data,null,2)+"\n",{flag:"wx"});
    console.log(JSON.stringify({...data.stats,cls:data.cls,errors:data.errors}));
    assert.deepEqual(data.errors,[]);
    assert(Math.max(...data.loads.map(row=>row.lcp)) <= 2500);
    assert(Math.max(data.cls,...data.loads.map(row=>row.cls)) <= .1);
    await page.locator("#sign-out").click();
    await page.locator("#oidc-sign-in").waitFor();
  } finally { await browser.close(); }
}

performanceLab().catch(error=>{
  console.error(error.name, error.stack?.split("\n").filter(s=>/\.cjs:\d+/.test(s)));
  process.exitCode=1;
});
