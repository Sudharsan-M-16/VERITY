"use strict";
const assert = require("node:assert/strict");
const axe = require("axe-core");
const {join} = require("node:path");
const {mkdirSync,writeFileSync} = require("node:fs");
const {createHash} = require("node:crypto");

const widths = [1440,1280,1920,1024,768,390,360,320];
const height = width => width <= 390 ? 844 : width === 768 ? 1024 : width === 1920 ? 1080 : 960;

async function ready(page,pending=false) {
  if (!pending) await page.waitForFunction(()=>document.querySelector("#view")?.getAttribute("aria-busy")!=="true");
  await page.evaluate(async()=>{
    await document.fonts.ready;
    await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
  });
}

// Check painted controls, not just the width of the outer document. A table
// and the compact navigation have their own, deliberately bounded, scroll.
function geometry() {
  const visible = el => el.checkVisibility({visibilityProperty:true}) &&
    (!el.closest("details:not([open])") || el.tagName==="SUMMARY");
  const spills = [];
  for (const item of document.querySelectorAll("td button,td .money,td time,td .badge,.metrics .money,.bar-values .money")) {
    if (!visible(item)) continue;
    const cell = item.closest("td,.metric,.bar-values");
    const bounds = cell.getBoundingClientRect();
    const rect = item.getBoundingClientRect();
    if (rect.left < bounds.left-1 || rect.right > bounds.right+1 ||
        item.clientWidth && item.scrollWidth>item.clientWidth+1)
      spills.push([item.tagName,cell.cellIndex,Math.ceil(rect.width),Math.ceil(bounds.width)]);
  }
  const controls = [...document.querySelectorAll(
    "button:not([disabled]),a[href],input,textarea,select,summary")].filter(visible);
  const unnamed = [], small = [];
  for (const el of controls) {
    const rect = el.getBoundingClientRect();
    if ((rect.width<24 || rect.height<24) && !el.classList.contains("skip"))
      small.push([el.tagName,el.className,Math.floor(rect.width),Math.floor(rect.height)]);
    if (!(el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") ||
          el.innerText.trim() || el.labels?.length)) unnamed.push(el.tagName);
  }
  const profile = document.querySelector("#profile");
  if (visible(profile)) {
    const normalize = text=>text.toLowerCase().trim().replaceAll(/\s+/g," ");
    const label = normalize(profile.getAttribute("aria-label") || "");
    if (![profile.innerText,profile.textContent].every(part=>label.includes(normalize(part))))
      unnamed.push("Missing visible account label");
  }
  const overflow = document.documentElement.scrollWidth - innerWidth;
  const loose = [...document.querySelectorAll(".panel,.table-block,.titlebar,form,.actions,.split,#view,#login")]
    .filter(item=>visible(item) && item.scrollWidth>item.clientWidth+2)
    .map(item=>item.className || item.tagName);
  const strip = document.querySelector("#navigation");
  const selected = strip?.querySelector("[aria-current]");
  if (visible(strip) && selected && innerWidth<=900) {
    const bounds = strip.getBoundingClientRect(), item = selected.getBoundingClientRect();
    if (item.left < bounds.left-1 || item.right > bounds.right+1) loose.push("Current navigation");
  }
  const headerless = [...document.querySelectorAll("table")].filter(t=> !t.getAttribute("aria-label")
    || !t.querySelector("th[scope=col]") || !t.closest("[role=region][tabindex]")).length;
  return {overflow,spills,loose,controls:controls.length,small,unnamed,headerless};
}

async function accessibility(page, label) {
  // Inspect the running DOM through browser automation. No application script
  // tag, policy override or change to the browser's security settings.
  if (!await page.evaluate(()=>!!window.axe)) await page.evaluate(axe.source);
  const scanned = await page.evaluate(async()=>{
    const result = await window.axe.run(document,{elementRef:true,runOnly:{type:"tag",
      values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa","best-practice"]}});
    // The experimental speech-input rule isn't part of axe's default WCAG tags.
    const speech = await window.axe.run(document,{runOnly:{type:"rule",values:["label-content-name-mismatch"]}});
    for (const key of ["violations","incomplete","passes"]) {
      if (!result[key].some(check=>check.id==="label-content-name-mismatch"))
        result[key].push(...speech[key]);
    }
    // Do not persist dynamic element text, addresses, usernames or selectors.
    const summary = items => items.map(({id,impact,nodes})=>({id,impact,count:nodes.length}));
    const uncertain = result.incomplete.map(({id,impact,nodes})=>{
      // A partially clipped scroll item or SVG still requires inspection.
      // Retain plain, opaque style pairs for the reviewer without node text.
      const causes = {}, colors = {}, regions = {};
      // Explain incomplete checks with geometry only. An opaque style pair
      // cannot prove the contrast of overlaid text or complex graphics.
      function region(el) {
        if (!el) return "unavailable";
        const modal = document.querySelector("dialog:modal");
        if (modal && !modal.contains(el)) return "behind modal";
        const box = el.getBoundingClientRect();
        const strip = el.closest("#navigation");
        if (strip) {
          const area = strip.getBoundingClientRect();
          if (box.right<=area.left || box.left>=area.right) return "outside navigation scrollport";
          if (box.left<area.left || box.right>area.right) return "partly in navigation scrollport";
          return "navigation";
        }
        if (el instanceof SVGElement) return "SVG";
        if (box.bottom<=0 || box.top>=innerHeight || box.left>=innerWidth || box.right<=0)
          return "outside viewport";
        const atCenter = document.elementFromPoint(box.left+box.width/2,box.top+box.height/2);
        if (atCenter && !el.contains(atCenter)) return "covered center";
        if (el.closest("dialog")) return "dialog";
        if (el.closest("table")) return "table";
        return "other visible";
      }
      function swatch(el) {
        if (!el) return "unavailable";
        const style = getComputedStyle(el);
        const fg = el instanceof SVGElement ? style.fill : style.color;
        let backdrop;
        for (let p=el;p;p=p.parentElement) {
          const layer=getComputedStyle(p);
          if (layer.opacity!=="1" || layer.backgroundImage!=="none") return "composite";
          if (layer.backgroundColor.startsWith("rgb(")) {
            backdrop=layer.backgroundColor;
            break;
          }
          if (layer.backgroundColor!=="rgba(0, 0, 0, 0)") return "composite";
        }
        if (!backdrop || !fg.startsWith("rgb(")) return "composite";
        const hex = color=>"#"+color.match(/\d+/g).map(n=>Number(n).toString(16).padStart(2,"0")).join("");
        return hex(fg)+" on "+hex(backdrop);
      }
      for(const item of nodes) {
        const msg = item.failureSummary || "";
        const group = msg.includes("partially obscured") ? "obscured" :
          msg.includes("image node") ? "graphic" : "other";
        causes[group]=(causes[group] || 0)+1;
      }
      if (id==="color-contrast") {
        for (const {element} of nodes) {
          const area=region(element);
          regions[area]=(regions[area] || 0)+1;
          const name=swatch(element);
          colors[name]=(colors[name] || 0)+1;
        }
      }
      return {id,impact,count:nodes.length,causes,colors,regions};
    });
    return {engine:result.testEngine.version,passes:result.passes.length,
      incomplete:uncertain,violations:summary(result.violations)};
  });
  for (const item of scanned.incomplete.filter(x=>x.id==="color-contrast")) {
    item.ratios = Object.fromEntries(Object.keys(item.colors).map(pair=>[pair,styleContrast(pair)]));
  }
  return {label,...scanned};
}

// WCAG relative luminance for observed opaque sRGB pairs only. Check
// unrounded values. Keep composite and image results open for human review.
function styleContrast(pair) {
  if (!/^#[\da-f]{6} on #[\da-f]{6}$/.test(pair)) return null;
  const luminance = hex=>{
    const [r,g,b] = hex.match(/[\da-f]{2}/g).map(part=>{
      const value = parseInt(part,16)/255;
      return value<=0.04045 ? value/12.92 : ((value+0.055)/1.055)**2.4;
    });
    return 0.2126*r+0.7152*g+0.0722*b;
  };
  const [a,b] = pair.split(" on ").map(luminance);
  return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
}

function recorder(output, revision) {
  const report={revision,layouts:[],checks:[],flows:[],screenshots:[]};
  mkdirSync(output);
  function save() {
    writeFileSync(join(output,"browser.json"),JSON.stringify(report,null,2)+"\n");
  }
  function pass(name) {
    report.flows.push(name);
    console.log("PASS",name);
    save();
  }
  async function record(page,label,options={}) {
    const initial = page.viewportSize();
    if (!options.error && !options.pending) {
      assert(!await page.locator("#notice.error").count(),label+" failed to render");
      if (await page.locator("#view").isVisible()) {
        assert(await page.locator("#body").innerText(), label+" missing workspace");
        assert(!await page.locator("#view[aria-busy=true]").count(), label+" still loading");
      } else assert(await page.locator("#login").isVisible(), "No sign-in or workspace");
    }
    for (const width of options.widths || widths) {
      await page.setViewportSize({width,height:height(width)});
      await ready(page,options.pending);
      const item = {label,width,...await page.evaluate(geometry)};
      report.layouts.push(item);
      if (width===1440 || width===360 || options.axe) {
        const check = await accessibility(page,label+"-"+width);
        report.checks.push(check);
        if (check.violations.length) console.error("AXE",check.label,check.violations);
      }
      if (!options.private) {
        const name = label+"-"+width+".png";
        const bytes = await page.screenshot({path:join(output,name), animations:"disabled"});
        report.screenshots.push({name,sha256:createHash("sha256").update(bytes).digest("hex")});
      }
      if (item.overflow || item.loose.length || item.spills.length ||
          item.unnamed.length || item.headerless || item.small.length)
        console.error("GEOMETRY",JSON.stringify(item).slice(0,480));
      save();
    }
    await page.setViewportSize(initial);
    await ready(page,options.pending);
  }
  function finish() {
    save();
    assert(report.layouts.length>0 && report.checks.length>0);
    assert(report.layouts.every(x=>x.overflow===0 && !x.loose.length && !x.spills.length &&
      !x.unnamed.length && !x.small.length && !x.headerless),"Unexpected layout/label defect");
    assert(report.checks.every(x=>x.violations.length===0),"Resolve axe violations");
    assert(report.checks.every(x=>x.incomplete.every(i=>i.id==="color-contrast")),
      "Investigate additional unresolved axe checks");
    for (const check of report.checks) {
      for (const item of check.incomplete) {
        assert.equal(Object.values(item.regions).reduce((a,b)=>a+b,0),item.count);
        for (const [pair,ratio] of Object.entries(item.ratios))
          assert(ratio!==null && ratio>=4.5,check.label+" needs contrast review for "+pair);
      }
    }
    console.log("PASS",report.layouts.length,"layouts,",report.checks.length,"axe checks,",report.flows.length,"flows");
  }
  return {report,save,record,pass,finish};
}

module.exports = {widths,height,ready,geometry,accessibility,recorder};
