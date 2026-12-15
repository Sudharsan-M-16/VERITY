"use strict";
const assert = require("node:assert/strict");

// Test both ends on the live page, including clipped, scrollable dialog content.
// Native Escape and focus restoration are tested by the calling workflow.
async function dialogCycle(page) {
  const pane = page.getByRole("dialog");
  const choices = pane.locator("button:visible:enabled,input:visible:enabled");
  const on = async target=>assert(await target.evaluate(el=>{
    const rect = el.getBoundingClientRect();
    return el===document.activeElement && el.matches(":focus-visible") &&
      getComputedStyle(el).outlineStyle!=="none" &&
      el.contains(document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2));
  }),"Tab cycle must keep a visible focus inside the dialog");
  await page.keyboard.press("Shift+Tab");
  await on(choices.first());
  await page.keyboard.press("Shift+Tab");
  await on(choices.last());
  await page.keyboard.press("Tab");
  await on(choices.first());
  await page.keyboard.press("Tab");
  await on(choices.nth(1));
}

module.exports={dialogCycle};

// A standalone component check before packaging. No application or identity
// endpoints are involved. The origin is fulfilled entirely in the browser.
if (require.main===module) (async()=>{
  const {chromium}=require("playwright-core");
  const {join}=require("node:path");
  const browser=await chromium.launch({chromiumSandbox:true,headless:true,
    ...process.platform==="win32"?{channel:"chrome"}:{executablePath:"/usr/bin/chromium-browser"},
    args:["--disable-background-networking","--proxy-server=http://127.0.0.1:1"]});
  try {
    const page=await browser.newPage({reducedMotion:"reduce"});
    await page.route("**/*",route=>{
      const url=new URL(route.request().url());
      if (url.origin!=="http://127.0.0.1") return route.abort();
      if (url.pathname==="/") return route.fulfill({contentType:"text/html",
        body:'<!doctype html><link rel="stylesheet" href="console.css"><button id="open">Open</button><dialog id="modal" aria-labelledby="modal-title"></dialog>'});
      if (!["/ui.js","/console.css","/InterVariable.woff2"].includes(url.pathname)) return route.abort();
      return route.fulfill({path:join(__dirname,"../../src/main/resources/static/console",url.pathname)});
    });
    await page.goto("http://127.0.0.1/");
    await page.evaluate(async()=>{
      const {dialog,node}=await import("./ui.js");
      document.querySelector("#open").onclick=()=>dialog("Search",pane=>{
        const search=node("input");
        search.autofocus=true;
        const results=node("div");
        search.oninput=()=>results.replaceChildren();
        pane.append(search,results);
        for(let i=0;i<18;i++) results.append(node("button","Result "+i));
        const blocked=node("button","Pending");
        blocked.disabled=true;
        const concealed=node("button","Hidden");
        concealed.hidden=true;
        pane.append(blocked,concealed);
      });
      await document.fonts.ready;
    });
    await page.keyboard.press("Tab");
    for(const viewport of [{width:320,height:256},{width:1440,height:960}]) {
      await page.setViewportSize(viewport);
      await page.keyboard.press("Enter");
      await dialogCycle(page);
      await page.keyboard.type("No matches");
      await dialogCycle(page);
      await page.keyboard.press("Escape");
      assert(await page.locator("#open").evaluate(el=>el===document.activeElement));
      console.log("PASS",browser.version(),viewport.width,viewport.height,"dialog edges, dynamic filtering and Escape");
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e.name,e.message.slice(0,150));process.exitCode=1;});
