"use strict";
// Authenticated snapshots share the site's temporary trust profile. Communicate
// with Chromium over pipes, and retain only static audit IDs and scores.
const assert = require("node:assert/strict");
const {writeFileSync} = require("node:fs");
const {join} = require("node:path");
const {pathToFileURL} = require("node:url");
const {siteProfile,signOut} = require("./browser.cjs");

const load = name=>import(pathToFileURL(require.resolve(name)).href);

async function inspect() {
  const [site,path,revision] = process.argv.slice(2);
  const {launch,login,base,meta,home} = siteProfile(site);
  assert.equal(meta.revision,revision);
  const {snapshot} = await load("lighthouse");
  const puppeteer = await load("puppeteer-core");
  const browser = await puppeteer.launch({...launch,pipe:true,userDataDir:join(home,"profile"),
    defaultViewport:{width:1440,height:960}});
  try {
    const page = await browser.newPage();
    const results = {revision,site,browser:await browser.version(),views:[]};
    const run = async name=>{
      await page.evaluate(async()=>{
        await document.fonts.ready;
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
      });
      const {lhr} = await snapshot(page,{flags:{onlyCategories:["accessibility"],disableStorageReset:true,
        screenEmulation:{disabled:true},formFactor:"desktop",logLevel:"error"}});
      const category = lhr.categories.accessibility;
      const failed = [], manual = [], incomplete = [];
      let passes = 0, excluded = 0;
      for(const {id} of category.auditRefs) {
        const entry = lhr.audits[id];
        if (entry.scoreDisplayMode==="notApplicable") excluded++;
        else if (entry.scoreDisplayMode==="manual") manual.push(id);
        else if (entry.score===1) passes++;
        else if (entry.score!=null) failed.push(id);
        else incomplete.push(id);
      }
      results.lighthouse = lhr.lighthouseVersion;
      results.views.push({name,score:category.score,passes,excluded,manual,incomplete,failed});
      console.log(name,"passes",passes,"score",category.score,"failed",failed,"indeterminate",incomplete);
      writeFileSync(path,JSON.stringify(results,null,2)+"\n");
    };
    await page.goto(base+"/console/index.html");
    await page.waitForSelector("#oidc-sign-in",{visible:true});
    await run("Sign in");
    await login(page,"operator-auditor");
    for(const [name,selector] of [
      ["Overview",".activity table"],["Transactions","table tbody tr"],
      ["Investigations","table tbody tr"],["Ledger","table tbody tr"],
      ["Reports","form"],["Help",".glossary"]
    ]) {
      if (name==="Help") await page.locator("#guide").click();
      else if (name!=="Overview") await page.locator('#navigation [data-page="'+name+'"]').click();
      await page.waitForSelector('#view[data-route="'+name+'"][aria-busy="false"] #body '+selector);
      assert.equal(await page.$("#notice.error"),null);
      await run(name);
    }
    await signOut(page,meta.port);
    console.log("PASS provider logout, anonymous identity and cleared workspace");
    assert(results.views.every(v=>v.passes>0 && !v.failed.length && !v.incomplete.length));
  } finally { await browser.close(); }
}
inspect().catch(error=>{
  const stack = String(error.stack).split("\n").filter(line=>line.includes("lighthouse.cjs:"))
    .map(line=>line.slice(line.lastIndexOf("lighthouse.cjs:")));
  console.error(error.name,error.code||"",stack.join(", "));
  process.exitCode=1;
});
