"use strict";
// Record only the synthetic auditor's signed-in tab. Frames go straight to
// a local VP9 encoder. No sign-in, cookies, developer traces or request URLs.
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const fs = require("node:fs");
const {setTimeout: delay} = require("node:timers/promises");
const {createHash} = require("node:crypto");
const {siteBrowser,signOut} = require("./browser.cjs");
const {controls} = require("./journey.cjs");
const {ready} = require("./layout.cjs");

async function record(page,base,filename) {
  assert.match(filename,/\.webm$/);
  assert(!fs.existsSync(filename));
  const fps = 10;
  const encoder = spawn("ffmpeg", [
    "-hide_banner","-loglevel","error","-nostdin","-n","-f","image2pipe","-framerate",String(fps),
    "-vcodec","mjpeg","-i","pipe:0","-an","-pix_fmt","yuv420p","-c:v","libvpx-vp9",
    "-row-mt","1","-threads","2","-tile-columns","1","-deadline","good","-cpu-used","4",
    "-crf","23","-b:v","0",filename
  ],{stdio:["pipe","ignore","inherit"]});
  const closed = once(encoder,"close");
  let encoderError;
  encoder.stdin.on("error",error=>{encoderError=error;});
  const cdp = await page.context().newCDPSession(page);
  const captions = [];
  let count = 0, frame, tick, rejected = false;
  page.on("framenavigated",f=>{if(f===page.mainFrame()) rejected=true;});
  cdp.on("Page.screencastFrame",({data,sessionId})=>{
    cdp.send("Page.screencastFrameAck",{sessionId}).catch(()=>{});
    if (page.url()!==base+"/console/index.html" || rejected) {rejected=true; return;}
    frame = Buffer.from(data,"base64");
  });
  try {
    await cdp.send("Page.startScreencast",{format:"jpeg",quality:94,maxWidth:1440,maxHeight:960});
    for(let i=0;!frame && i<50;i++) await delay(100);
    assert(frame,"No frames");
    tick=setInterval(()=>{
      if (!rejected && !encoderError && count < 120*fps && encoder.stdin.writableLength<8*1024*1024) {
        encoder.stdin.write(frame);
        count++;
      } else rejected=true;
    },1000/fps);
    const chapter = async (title,duration=3000)=>{
      await ready(page);
      assert(!rejected && !encoderError && !await page.locator("#notice.error").count());
      captions.push({second:count/fps,title});
      console.log("Chapter",title);
      await delay(duration);
    };
    const {go,act,grid,label,body,filter,firstColumn} = controls(page);
    await chapter("Overview · INR balances and latest payout decisions",3800);
    await label("Activity window").selectOption("7");
    await page.waitForFunction(()=>document.querySelector(".activity").getAttribute("aria-busy")==="false");
    await chapter("Seven effective days of captures and bank receipts",2000);
    await go("Transactions");
    await chapter("Transactions · decisions and reference search",1600);
    await label("Reference prefix").pressSequentially("TXN-",{delay:140});
    await label("Matching status").selectOption("AMOUNT_MISMATCH");
    await act("Filter payments");
    assert.equal((await firstColumn("Payment results")).length,4);
    await chapter("Four payment amount discrepancies");
    await act("TXN-80405");
    assert.equal(await grid("Reconciliation in INR").locator("tbody tr td").last().innerText(),"−₹250.00");
    await chapter("TXN-80405 · trace the ₹250 capture difference",3400);
    await go("Reconciliation");
    await act("Payouts");
    await filter("payouts","STL-","AMBIGUOUS");
    await chapter("Reconciliation · two ambiguous payouts",2000);
    await act("STL-7418");
    await page.getByText(/Multiple bank movements lack/).waitFor();
    await chapter("STL-7418 · multiple possible credits, no automatic choice");
    await act("Open investigation");
    await grid("Decision history").waitFor();
    await chapter("Inspect the case and decision history");
    await go("Settlements");
    await filter("payouts","STL-7407");
    await act("STL-7407");
    assert.equal(await grid("Reconciliation in INR").locator("tbody tr td").last().innerText(),"₹0.00");
    const events = grid("Evidence lifecycle");
    for(const n of [1,2]) assert(await events.getByText(new RegExp("credit-80407-"+n+"$")).count()>=1);
    await events.evaluate(t=>t.scrollIntoView({block:"center"}));
    await chapter("STL-7407 · two bank credits reconcile exactly",4100);
    await go("Transactions");
    await filter("payments","TXN-80436");
    await act("TXN-80436");
    const capture=grid("Evidence lifecycle").locator("tbody tr").filter({has:page.getByText("CAPTURE",{exact:true})}).first();
    const receipt=capture.locator("td").nth(8).getByRole("button");
    await receipt.scrollIntoViewIfNeeded();
    await chapter("TXN-80436 · follow the capture receipt",2100);
    await receipt.click();
    const posted=grid("Posted journals").locator("tbody tr");
    await posted.waitFor();
    await chapter("One journal for the selected receipt",2000);
    await posted.getByRole("button").first().click();
    const journal = grid("Journal entries");
    await journal.waitFor();
    const amounts = await journal.locator("tbody tr td:last-child").allTextContents();
    assert.equal(amounts.length,2);
    assert.equal(amounts[0],amounts[1]);
    await journal.evaluate(t=>t.scrollIntoView({block:"center"}));
    await chapter("Ledger · equal debit and credit for the capture",4100);
    await go("Reports");
    await act("Run report");
    await grid("Ledger balances").waitFor();
    await body.locator("code.digest").waitFor();
    await chapter("Report · inspect the fixed cutoff and CSV fingerprint",3500);
    await go("Help");
    await chapter("Help · definitions and guided tasks",2300);
  } finally {
    clearInterval(tick);
    encoder.stdin.end();
    await cdp.send("Page.stopScreencast");
    const [exit] = await closed;
    assert.equal(exit,0);
  }
  assert(!encoderError && !rejected);
  return {captions,seconds:count/fps,frames:count,fps,sha256:createHash("sha256").update(fs.readFileSync(filename)).digest("hex")};
}

async function main() {
  const [site,filename,revision] = process.argv.slice(2);
  assert.match(revision,/^[a-f0-9]{40}$/);
  assert.match(filename,/^\.local\/product\/[a-zA-Z0-9-]+\.webm$/);
  assert(!fs.existsSync(filename+".json"));
  const {browser,pageFor,meta,base}=await siteBrowser(site);
  try {
    assert.equal(meta.revision,revision);
    const page = await pageFor("operator-auditor");
    await ready(page);
    await controls(page).go("Overview");
    await page.locator(".activity table").waitFor({state:"attached"});
    const result=await record(page,base,filename);
    await signOut(page,meta.port);
    fs.writeFileSync(filename+".json",JSON.stringify({revision,browser:browser.version(),...result},null,2)+"\n",{flag:"wx"});
    console.log("PASS",result.frames,"frames",result.sha256);
  } finally {await browser.close();}
}

main().catch(error=>{
  console.error(error.name,error.code || "",String(error.stack).match(/walkthrough\.cjs:\d+/)?.[0]);
  process.exitCode=1;
});
