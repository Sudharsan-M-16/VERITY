import {byId, node, icon, mark, group, facts, button, dialog, human, svg} from "./ui.js";

const groups = [
  ["Workspace", [
    ["Overview","overview","Track financial activity and the latest reconciliation decisions."],
    ["Transactions","swap","Review merchant orders against their recorded processor events."],
    ["Reconciliation","match","Compare payment and payout decisions with their supporting evidence."],
    ["Settlements","bank","Compare expected net payouts with recorded bank movements."],
    ["Investigations","folder","Review discrepancies and trace the decisions behind each case."],
    ["Approvals","approved","Review the original evidence before making an independent decision."],
    ["Intake","receipt","Submit a single synthetic record and follow its receipt."]
  ]],
  ["Financial records",[
    ["Ledger","book","Inspect the journal entries behind each account balance."],
    ["Reports","report","Preview and export a tenant snapshot at a fixed cutoff."],
    ["Receipt audit","history","Trace processing in ascending receipt audit order."],
    ["Operator audit","users","Review operator decisions and access changes, newest first."]
  ]],
  ["Controls",[
    ["Allocations","assignment","Inspect bank movement ownership, approvals and releases."],
    ["Reconciliation runs","run","Review or recompute decisions at a historical cutoff."],
    ["Policies","rules","Inspect the versioned payout matching rules."],
    ["Administration","users","Manage operator access for the current tenant."],
    ["Sources","source","Manage signing keys for financial sources."],
    ["Operations","pulse","Check application availability and tenant processing progress."]
  ]]
];

export function shell(openPage) {
  document.querySelectorAll(".symbol").forEach(holder => holder.append(mark()));
  const art = svg("svg", {viewBox:"0 0 700 860",preserveAspectRatio:"xMidYMid slice",fill:"none"});
  for (let i = 0; i < 44; i++) {
    const y = 22 + 6*i;
    art.append(svg("path", {d:"M-70 "+y+" Q160 "+(y+34)+" 284 "+(426-i*1.7)+
        " S620 "+(175+3*i)+" 790 "+(40+5*i), stroke:i % 5 ? "#42c7bb" : "#93ffe0",
      "stroke-opacity": String(.12 + i*.007),"stroke-width":i % 5 ? "1" : "1.5"}));
  }
  document.querySelector(".weave").append(art);
  const rail = byId("rail"), nav = byId("navigation");
  const profile = byId("profile"), account = byId("account");
  const toggle = byId("nav-toggle");
  const small = matchMedia("(max-width: 900px)");
  const label = name => name === "Help" ? ["Help","help","A guide to the workflows and terms available to your role."]
    : groups.flatMap(([,rows]) => rows).find(row => row[0] === name);
  let available = [], collapsed = false;
  const closeProfile = () => { account.hidden = true; profile.setAttribute("aria-expanded","false"); };
  function arrange() {
    document.body.classList.toggle("compact", !small.matches && collapsed);
    toggle.replaceChildren(icon(small.matches ? "menu" : "panel"));
    toggle.setAttribute("aria-label", small.matches ? "Show all workspaces" :
      collapsed ? "Expand navigation" : "Collapse navigation");
    toggle.title = toggle.getAttribute("aria-label");
    if (small.matches) toggle.removeAttribute("aria-expanded");
    else toggle.setAttribute("aria-expanded", String(!collapsed));
  }
  // Keep the current section in the narrow scroll strip when the viewport rotates.
  function alignNavigation() {
    const selected = nav.querySelector("[aria-current]");
    if (!small.matches || !selected) return;
    const rail = nav.getBoundingClientRect();
    const item = selected.getBoundingClientRect();
    if (item.left < rail.left || item.right > rail.right)
      nav.scrollLeft += item.left - rail.left - (rail.width - item.width) / 2;
  }
  new ResizeObserver(alignNavigation).observe(nav);
  function findWorkspace() {
    dialog("Find a workspace", pane => {
      const search = node("input");
      search.type = "search";
      search.setAttribute("aria-label","Search workspaces");
      search.placeholder = "Search by name or task";
      search.autofocus = true;
      const result = group("jump-list");
      function show() {
        const matches = available.filter(name =>
          (name + " " + label(name)[2]).toLowerCase().includes(search.value.trim().toLowerCase()));
        result.replaceChildren(...matches.map(name => button(name, () => {
          pane.close();
          openPage(name);
        }, label(name)[1], "quiet")));
        if (!matches.length) result.append(node("p","No workspaces found. Try another term."));
      }
      search.oninput = show;
      search.onkeydown = event => { if (event.key === "Enter") result.querySelector("button")?.click(); };
      show();
      pane.append(search,result);
    });
  }
  toggle.onclick = () => {
    if (small.matches) return findWorkspace();
    collapsed = !collapsed;
    arrange();
  };
  arrange();
  small.addEventListener("change",arrange);
  byId("jump").append(icon("search"));
  byId("jump").title = "Find a workspace";
  byId("jump").onclick = findWorkspace;
  byId("sign-out").append(icon("exit"));
  byId("guide").append(icon("help"));
  byId("guide").title = "Help and onboarding";
  byId("guide").onclick = () => openPage("Help");
  profile.append(icon("down"));
  profile.onclick = () => {
    if (!account.hidden) return closeProfile();
    profile.setAttribute("aria-expanded","true");
    account.hidden = false;
  };
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !account.hidden) { closeProfile(); profile.focus(); }
  });
  for (const name of ["click","focusin"]) document.addEventListener(name, event => {
    if (!account.contains(event.target) && !profile.contains(event.target)) closeProfile();
  });

  function entry(name, symbol) {
    const item = button("", () => openPage(name), symbol);
    item.append(node("span",name));
    item.title = name;
    item.dataset.page = name;
    return item;
  }
  function signedIn(session, allowed) {
    available = allowed;
    nav.replaceChildren();
    for (const [title, pages] of groups) {
      const shown = pages.filter(([name]) => allowed.includes(name));
      if (!shown.length) continue;
      const box = group("routes", node("p",title,"section-label"), ...shown.map(([name, symbol]) => entry(name,symbol)));
      box.dataset.group = title;
      nav.append(box);
    }
    const role = session.roles.map(human).join(", ");
    const tenant = session.tenant;
    const short = role.slice(0,2).toUpperCase();
    profile.querySelector(".avatar").textContent = short;
    profile.setAttribute("aria-label",short + " " + role + " " + tenant + " · Operator account");
    byId("profile-label").replaceChildren(node("strong",role)," ",node("small",tenant));
    byId("identity").replaceChildren(facts([["Role",role],["Tenant",tenant],["Operator",session.username],
      ["Sign-in",session.oidc ? "Identity provider" : "Local credentials"]]));
    byId("rail-foot").replaceChildren(entry("Help","help"),
      group("site-note",icon("shield"),node("span","Synthetic INR")));
    document.body.classList.add("signed-in");
    byId("top").hidden = byId("sign-out").hidden = rail.hidden = false;
  }
  function current(name) {
    if (!available.includes(name)) throw new Error("Permission denied for this operation.");
    closeProfile();
    byId("modal").close();
    let parent;
    for (const item of rail.querySelectorAll("button[data-page]")) {
      if (item.dataset.page === name) {
        item.setAttribute("aria-current","page");
        parent = item.parentElement.dataset.group;
        if (small.matches) alignNavigation();
      } else item.removeAttribute("aria-current");
    }
    const crumbs = byId("crumbs");
    crumbs.replaceChildren(node("span",parent || "Workspace"), icon("next"), node("strong",name));
    document.title = name + " · Verity";
    byId("heading").textContent = name;
    byId("description").textContent = label(name)[2];
    byId("tools").replaceChildren();
    byId("view").dataset.route = name;
    byId("heading").focus({preventScroll:true});
    window.scrollTo(0,0);
  }
  function clear() {
    available = [];
    closeProfile();
    byId("modal").close();
    for (const id of ["identity","profile-label","crumbs","rail-foot","tools","navigation","heading","description"])
      byId(id).replaceChildren();
    profile.querySelector(".avatar").textContent = "";
    byId("sign-out").hidden = rail.hidden = byId("top").hidden = true;
    profile.removeAttribute("aria-label");
    document.title = "Verity · Financial operations";
    document.body.classList.remove("signed-in");
  }
  return {signedIn, current, clear};
}
