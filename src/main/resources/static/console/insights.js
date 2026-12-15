import {UserMessage, byId, node, svg, group, integer, inr, amount, moment, human, icon, button, badge, callout} from "./ui.js";

const count = value => integer(value).toLocaleString("en-IN");
const dayLabel = day => new Intl.DateTimeFormat("en-GB", {day:"numeric",month:"short",timeZone:"UTC"})
  .format(new Date(day + "T00:00:00Z"));
const asMoney = value => value == null ? "No postings" : inr(value);
const dayColors = ["#007e6b","#6573cf"];
const countColors = ["#008773","#bd7717","#7282a1"];

function empty(title, copy) {
  return group("empty",icon("report"),node("h3",title),node("p",copy));
}
function title(name, caption, control) {
  return group("panel-head",group("",node("h2",name),node("p",caption)),control);
}
function legend(name, series) {
  return group("legend",node("span",null,"series s" + series),node("span",name));
}
function label(container, value, x, y, size = 12, anchor = "middle", color = "#52637a") {
  const text = svg("text",{x,y,"font-size":size,fill:color,"text-anchor":anchor});
  text.textContent = value;
  container.append(text);
}

// All monetary coordinates are ratios of posted integers. Only bounded display
// coordinates reach the SVG. No posting or matching calculation runs here.
export function scaleFor(values) {
  const peak = values.reduce((max,n) => n == null || integer(n) < max ? max : integer(n),0n);
  if (peak === 0n) return null;
  const step = (peak + 3n)/4n;
  const base = 10n ** BigInt(String(step).length - 1);
  const unit = [1n, 2n, 3n, 4n, 5n, 6n, 8n, 10n].map(m => m * base).find(n => n >= step);
  return {unit, height:n => n == null ? 0 : Number(integer(n) * 18000n / (4n * unit)) / 100};
}
function tick(minor) {
  const suffixes = [["Cr",1000000000n],["L",10000000n],["k",100000n]];
  for (const [label,divisor] of suffixes) {
    if (minor >= divisor && minor % divisor === 0n) return "₹" + count(minor/divisor) + label;
  }
  return inr(minor).replace(/\.00$/,"");
}

function bars(rows) {
  const scale = scaleFor(rows.flatMap(r => [r.capturedMinor,r.receiptsMinor]));
  if (!scale) return empty("No inflows recorded","Choose a longer window or inspect the journals for other postings.");
  const region = group("bar-region");
  const readout = group("bar-values");
  const previous = button("",()=>show(selected-1),"back","icon-only");
  const next = button("",()=>show(selected+1),"arrow","icon-only");
  previous.setAttribute("aria-label","Previous day");
  next.setAttribute("aria-label","Next day");
  const date = node("strong");
  const first = node("span",null,"money"), second = node("span",null,"money");
  readout.append(group("actions",previous,date,next),legend("Captured",0),first,legend("Bank receipts",1),second);
  const spoken = node("p",null,"sr-only");
  spoken.setAttribute("aria-live","polite");
  let selected = rows.findLastIndex(r => r.capturedMinor != null || r.receiptsMinor != null);
  let spacing;
  const start = 57;
  function show(i) {
    if (i<0 || i>=rows.length) return;
    selected = i;
    const r = rows[i];
    date.textContent = dayLabel(r.day);
    first.textContent = asMoney(r.capturedMinor);
    second.textContent = asMoney(r.receiptsMinor);
    spoken.textContent = r.day + ", captured " + first.textContent + ", bank receipts " + second.textContent;
    previous.disabled = i === 0;
    next.disabled = i === rows.length-1;
    indicator.setAttribute("x",start + spacing*i);
  }
  const indicator = svg("rect",{x:0,y:4,width:0,height:193,rx:4,fill:"#e8f3f4"});
  let measured;
  const fit = new ResizeObserver(entries=>{
    const width = Math.floor(entries[0].contentRect.width);
    if (!region.isConnected) {fit.disconnect();return;}
    if (width === measured || width < 1) return;
    measured = width;
    const small = width < 480;
    const plot = width-start-12;
    spacing = plot/rows.length;
    const barWidth = Math.min(18,spacing*.36);
    const gap = Math.min(.9,spacing*.1);
    const chart = svg("svg",{viewBox:"0 0 "+width+" 230",class:"bars","aria-hidden":"true"});
    indicator.setAttribute("width",spacing);
    chart.append(indicator);
    for (let i = 0; i <= 4; i++) {
      const y = 195 - 45 * i;
      const text = tick(scale.unit * BigInt(i));
      label(chart,text,start-7,y+4,Math.min(12,85/text.length),"end");
      chart.append(svg("line",{x1:start,y1:y,x2:width-8,y2:y,stroke:i ? "#dce6ed" : "#bfccd9","stroke-dasharray":i ? "4 4" : "0"}));
    }
    rows.forEach((r,i) => {
      const x = start + (i+.5)*spacing;
      [r.capturedMinor,r.receiptsMinor].forEach((n,j) => {
        const height = scale.height(n);
        if (height) chart.append(svg("rect",{x:x+(j ? gap : -barWidth-gap),y:195-height,
          width:barWidth,height,rx:Math.min(2,height/3),fill:dayColors[j]}));
      });
      const every = Math.ceil(rows.length/(small ? (width < 310 ? 3 : 4) : 7));
      if ((rows.length - i - 1) % every === 0) label(chart,dayLabel(r.day),Math.min(x,width-26),219,11.5);
      const hit = svg("rect",{x:start+spacing*i,y:0,width:spacing,height:205,fill:"transparent"});
      hit.onpointerenter = hit.onclick = () => show(i);
      chart.append(hit);
    });
    region.replaceChildren(chart);
    show(selected);
  });
  fit.observe(region);
  return group("plot",readout,spoken,region);
}

export function payoutCounts(rows) {
  const counts = [0n,0n,0n];
  for (const row of rows) {
    if (row.currency !== "INR") throw new UserMessage("Only INR payout decisions can be shown.");
    counts[row.status === "MATCHED" ? 0 : row.status === "PENDING" ? 2 : 1] += integer(row.payouts);
  }
  return counts;
}

function ring(payouts) {
  const values = payoutCounts(payouts);
  const total = values.reduce((a,b)=>a+b);
  if (!total) return empty("No payout decisions","A payout appears when the worker evaluates its evidence.");
  const circle = svg("svg",{viewBox:"0 0 174 174",class:"ring","aria-hidden":"true"});
  const list = group("ring-list");
  let end = 0n;
  values.forEach((n,i) => {
    const from = end;
    end += n;
    const length = end*100000n/total - from*100000n/total;
    if (length) circle.append(svg("circle",{cx:87,cy:87,r:73,fill:"none",stroke:countColors[i],
      "stroke-width":16,pathLength:100000,"stroke-dasharray":length+" 100000",
      "stroke-dashoffset":String(-(from*100000n/total)),transform:"rotate(-90 87 87)"}));
    list.append(group("split",legend(["Matched","Exceptions","Pending"][i],i+2),node("strong",count(n))));
  });
  // Separate adjacent ranges against white. A zero-count segment has no mark.
  if (values.filter(n=>n>0n).length>1) {
    let cursor = 0n;
    for (const n of values) {
      if (!n) continue;
      const angle = Number(cursor*100000n/total) * Math.PI/50000;
      // Avoid obscuring a real, very small slice with a wide divider.
      if (values.every(x=>!x || x*1000n>=total*5n))
        circle.append(svg("line",{x1:87+64*Math.sin(angle),y1:87-64*Math.cos(angle),
          x2:87+82*Math.sin(angle),y2:87-82*Math.cos(angle),stroke:"white","stroke-width":1.5}));
      cursor += n;
    }
  }
  const tenths = values[0]*1000n/total;
  const shown = tenths/10n + (tenths%10n ? "." + tenths%10n : "") + "%";
  label(circle,shown,87,88,27,"middle","#17263b");
  label(circle,"Matched",87,107,12);
  const caption = node("span", count(values[0]) + " of " + count(total) + " matched. " + shown + " rounded down.", "sr-only");
  return group("ring-content",circle,group("ring-summary",caption,list));
}

export function insights({body,api,params,has,openPage,table,action,form,say}) {
  const health = async signal => {
    const response = await fetch("/actuator/health",{cache:"no-store",credentials:"omit",redirect:"error",signal});
    const value = await response.json();
    if (value.status === "UP" && response.ok) return "UP";
    return value.status === "DOWN" ? "DOWN" : "UNKNOWN";
  };

  function metrics(data) {
    const balance = name => {
      const row = data.balances.find(r => r.accountCode === name && r.currency === "INR");
      return row ? amount(row.balanceMinor,row.currency) : node("span","No postings","missing");
    };
    const cards = group("metrics");
    for (const [name,code,symbol,note] of [
      ["Captured","SALES_REVENUE","wallet","Gross sales credits"],
      ["Bank cash","BANK_CASH","bank","After bank reversals"],
      ["Processing fees","PROCESSING_FEE_EXPENSE","receipt","Processor charges"],
      ["Receivable","PROCESSOR_RECEIVABLE","clock","Net processor balance"]
    ]) {
      const heading = node("h2",name);
      const metric = group("panel metric",group("split",heading,group("tile",icon(symbol))),
        balance(code),node("p",note));
      cards.append(metric);
    }
    // An exact long balance must not break mid-digit group at phone widths.
    if ([...cards.querySelectorAll(".money")].some(value=>value.textContent.length > 15))
      cards.classList.add("wide");
    return cards;
  }

  function activity(report, signal) {
    const panel = group("table-block activity");
    const range = node("select");
    range.setAttribute("aria-label","Activity window");
    for (const n of [7,14,30]) range.append(new Option(n + " days",n));
    range.value = report.activity.length;
    const container = group("activity-body");
    const date = node("p");
    const update = rows => {
      const more = node("details");
      more.append(node("summary","View daily amounts"));
      table("Gross inflows by UTC day",["Effective date","Captured","Bank receipts"],
        rows.map(r => [r.day,r.capturedMinor == null ? "No posting" : amount(r.capturedMinor,r.currency),
          r.receiptsMinor == null ? "No posting" : amount(r.receiptsMinor,r.currency)]),more);
      more.append(node("p","Each pair shows captures on the left and bank receipts on the right. INR sales credits and bank debits posted by this cutoff. Reversals are excluded. A capture and its settlement can fall on different days. The final day is partial.","fine-print"));
      date.textContent = dayLabel(rows[0].day) + " – " + dayLabel(rows.at(-1).day) + " · Effective dates, UTC";
      container.replaceChildren(bars(rows),more);
    };
    panel.append(group("panel-head",group("",node("h2","Payment activity"),date),range),container);
    update(report.activity);
    let lastRange = range.value;
    range.onchange = async () => {
      range.disabled = true;
      panel.setAttribute("aria-busy","true");
      try {
        const snapshot = await api("reports/integrity?" + params({asOf:report.asOf,activityDays:range.value}),{signal});
        if (signal.aborted) return;
        if (snapshot.csvSha256 !== report.csvSha256) throw new Error();
        update(snapshot.activity);
        lastRange = range.value;
      } catch {
        range.value = lastRange;
        if (!signal.aborted) say("Could not apply the new window. The previous chart is still shown. Refresh the overview.",true);
      } finally {
        range.disabled = false;
        panel.setAttribute("aria-busy","false");
      }
    };
    return panel;
  }

  function decisions(data) {
    const counts = payoutCounts(data.payouts);
    const total = counts.reduce((a,b)=>a+b);
    return group("table-block mix", title("Reconciliation",count(total) + " latest payout decisions"),
      ring(data.payouts),group("mix-foot",node("p","Exceptions include ambiguous and missing evidence, even after manual review."),
        button("Review decisions", () => openPage("Reconciliation",{scope:"payouts"}),"arrow","link")));
  }

  function balances(data) {
    const panel = node("details");
    panel.append(node("summary","Ledger balances · Sources and definitions"));
    table("Account balances at the cutoff",["Account","INR balance","Exact paise"],
      data.balances.map(row => [row.accountCode,
        amount(row.balanceMinor,row.currency),row.balanceMinor]),panel);
    panel.append(node("p","Each tile uses the cumulative account balance, with both effective time and posting time at or before the cutoff. An absent account has no postings in this snapshot. The processor balance can include several types of movement. It is not a list of open exceptions.","fine-print"));
    return panel;
  }

  function recent(rows) {
    const box = group("recent");
    const block = table("Recent settlements",["Payout","Decision time","Expected net","Observed net","Difference","Status"],
      rows.map(r => [button(r.reference, () => openPage("Settlements",{ref:r.reference}),null,"link"),
        moment(r.decidedAt),amount(r.expectedMinor,r.currency),amount(r.observedMinor,r.currency),
        amount(r.deltaMinor,r.currency),badge(r.status)]),box);
    block.firstChild.replaceWith(title("Recent settlements","Live · latest five decisions by time",
      button("View settlements", () => openPage("Settlements",{sort:"newest"}),"arrow","link")));
    return box;
  }

  async function overview(signal) {
    const tools = byId("tools");
    const state = health(signal).catch(()=>"UNKNOWN");
    tools.append(button("Refresh",()=>openPage("Overview"),"refresh"));
    if (!has("AUDITOR")) {
      const status = await state;
      if (signal.aborted) return;
      tools.prepend(serviceBadge(status));
      const tasks = [
        ["ANALYST","Investigations","Investigate exceptions","Check the decision history and record evidence before proposing a resolution.","folder"],
        ["REVIEWER","Approvals","Review proposals","Compare the original evidence with the latest decision before approving.","approved"],
        ["ADMIN","Operations","Inspect processing","Check current queue status and pending age. Follow the recovery guidance for stalled work.","pulse"],
        ["ADMIN","Administration","Review access","Check the scope and current status of operator grants.","users"],
        ["INGESTOR","Intake","Submit an event","Record one synthetic event and follow its processing receipt.","receipt"]
      ];
      const entry = group("task-grid");
      for (const [role,name,heading,copy,symbol] of tasks) {
        if (has(role)) entry.append(group("panel task",icon(symbol),node("h2",heading),node("p",copy),
          button("Open " + name.toLowerCase(),()=>openPage(name),"arrow","link")));
      }
      byId("description").textContent = "Your assigned workflows in " + byId("profile-label").querySelector("small").textContent + ".";
      body.append(entry);
      if (has("REVIEWER","ANALYST")) {
        const rows = await api("cases?status=OPEN&limit=5",{signal});
        if (!signal.aborted) table("Open investigations",["Reference","Reason","Recorded difference","Last decision"],
          rows.map(r=>[button(r.caseId,()=>openPage("Investigations",{id:r.caseId}),null,"link"),
            human(r.reason),amount(r.deltaMinor,r.currency),moment(r.decidedAt)]));
      }
      return;
    }
    const [data,latest,status] = await Promise.all([api("reports/integrity?activityDays=14",{signal}),
      api("console/payouts?sort=newest&limit=5",{signal}),state]);
    if (signal.aborted) return;
    tools.prepend(serviceBadge(status));
    tools.append(button("View report",()=>openPage("Reports",{asOf:data.asOf}),"report","primary"));
    byId("description").replaceChildren("Account balances · INR · As of ",moment(data.asOf));
    body.append(metrics(data),group("visuals",activity(data,signal),decisions(data)),recent(latest),balances(data));
  }
  function serviceBadge(status) {
    const el = badge(status);
    el.lastChild.textContent = "API status " + status;
    return el;
  }

  function reporting(signal, {asOf=""}={}) {
    const result = group("stack");
    let generation = 0;
    const input = form([["asOf","Cutoff (ISO 8601, optional)",{required:false,max:40,
      initial:asOf,placeholder:"2026-12-01T18:30:00Z"}]],"Run report",({asOf},next)=>run(asOf.trim(),next));
    const stamp = input.elements.asOf;
    function invalidate() {
      generation++;
      stamp.setCustomValidity("");
      result.replaceChildren();
    }
    stamp.addEventListener("input",invalidate);
    input.className = "cutoff";
    body.append(group("panel stack",node("h2","Integrity snapshot"),
      node("p","Cumulative through the selected instant. Leave blank to use the database clock. Include Z or a UTC offset for a historical report.","muted"),input),result);
    async function run(value,next) {
      invalidate();
      const ticket = generation;
      if (value && (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d{1,9})?)?(?:Z|[+-]\d\d:\d\d)$/.test(value)
          || Number.isNaN(Date.parse(value)))) {
        stamp.setCustomValidity("Use a time with an offset, for example 2026-12-01T18:30:00Z.");
        stamp.reportValidity();
        return;
      }
      const query = value ? "?" + params({asOf:value}) : "";
      const data = await api("reports/integrity"+query,{signal:next});
      if (next.aborted || ticket !== generation) return;
      const download = action("Download CSV",async request => {
        const blob = await api("reports/integrity.csv?" + params({asOf:data.asOf}), {signal:request,csv:true});
        const digest = await crypto.subtle.digest("SHA-256",await blob.arrayBuffer());
        const hex = Array.from(new Uint8Array(digest),byte=>byte.toString(16).padStart(2,"0")).join("");
        if (request.aborted || ticket !== generation || !result.isConnected) return;
        if (hex !== data.csvSha256)
          throw new UserMessage("The report changed before export. Refresh the report and review the totals before downloading.");
        const link = node("a");
        link.href = URL.createObjectURL(blob);
        link.download = "verity-integrity.csv";
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),1000);
        say("CSV verified. Download started.");
      },"download","primary");
      const title = node("h2","As of " + data.asOf);
      title.tabIndex = -1;
      result.append(group("panel stack",group("split",title,download),
        node("p","CSV values are in exact minor units. Compare the file checksum with this preview before sharing.","muted"),
        node("code","SHA-256 " + data.csvSha256,"digest")));
      if (!data.sources.length) result.append(callout("Empty snapshot","No source receipts were visible at this time. The export contains the header only."));
      table("Source and queue totals",["Source","Currency","Received","Completed","Pending","Quarantined"],
        data.sources.map(r=>[r.source,r.currency,r.received,r.completed,r.pending,r.quarantined]),result);
      table("Payout totals",["Decision","Currency","Count","Closed windows","Expected","Known observed","Known absolute gaps"],
        data.payouts.map(r=>[badge(r.status),r.currency,r.payouts,r.completeWindows,amount(r.expectedMinor,r.currency),
          amount(r.observedMinor,r.currency),r.status === "MATCHED" ? "—" : amount(r.unresolvedAbsoluteDeltaMinor,r.currency)]),result);
      result.append(node("p","Known amounts omit unknown observations. Gaps are absolute differences for non-matched decisions before manual review. These are not outstanding debts.","hint"));
      table("Ledger balances",["Account","Currency","Balance","Exact paise"],
        data.balances.map(r=>[r.accountCode,r.currency,amount(r.balanceMinor,r.currency),r.balanceMinor]),result);
      table("Shortfall adjustments",["Currency","Count","Original posted amount"],
        data.adjustments.map(r=>[r.currency,r.adjustments,amount(r.amountMinor,r.currency)]),result);
      result.append(node("p","Adjustment totals describe original entries. The ledger reflects any compensating reversals visible by the cutoff.","hint"),
        group("actions",button("Inspect journals",()=>openPage("Ledger"),"book"),button("Review recorded actions",()=>openPage("Operator audit"),"history")));
      if (!asOf || value !== asOf) title.focus();
    }
    if (asOf) return run(asOf, signal);
  }

  return {overview,reporting,health};
}
