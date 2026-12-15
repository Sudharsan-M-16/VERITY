// Pure formatters and small DOM primitives. Record values are text, never HTML.
// Only product-authored messages are suitable for operator feedback.
export class UserMessage extends Error {}
export const byId = id => document.getElementById(id);
export function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value != null) element.textContent = value;
  if (className) element.className = className;
  return element;
}
export function group(className, ...items) {
  const box = node("div", null, className);
  box.append(...items.filter(item => item != null));
  return box;
}
export function svg(tag, attributes) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) el.setAttribute(name, value);
  return el;
}

// Original 24-unit single-stroke icons. Buttons supply the accessible name.
const paths = {
  overview:"M4 3h6v8H3V4Q3 3 4 3ZM14 3h6q1 0 1 1v3h-7ZM3 15h7v6H4q-1 0-1-1ZM14 11h7v9q0 1-1 1h-6Z",
  swap:"M3 7h17l-4-4m4 4-4 4M21 17H4l4-4m-4 4 4 4",
  match:"M4 6h4c5 0 3 12 8 12h5m-3-3 3 3-3 3M4 18h4q1.5 0 2-2m4-8q1-2 2-2h5m-3-3 3 3-3 3",
  bank:"M3 9V7l9-5 9 5v2H3Zm3 3v5m6-5v5m6-5v5M3 21h18",
  folder:"M3 18V6q0-2 2-2h5l2 3h7q2 0 2 2v2M3 8v11q0 1 2 1h5m9-4a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0Zm-1 2.5 3 3",
  check:"M5 12.5 10 17 19 7", approved:"M8 4H5q-1 0-1 2v14q0 1 1 1h14q1 0 1-1V6q0-2-1-2h-3M8 3h8v4H8ZM8 14l3 3 5-6",
  book:"M12 6Q8 3 3 4v15q5-1 9 2 4-3 9-2V4q-5-1-9 2Zm0 0v15M6 9h3m6 0h3M6 13h3m6 0h3",
  report:"M6 3h9l5 5v12q0 1-1 1H5q-1 0-1-1V4q0-1 2-1Zm8 0v6h6M8 17v-3m4 3v-6m4 6v-2",
  history:"M4 6v5h5M4 10a8 8 0 1 1 1 7m7-10v5l4 2",
  run:"M5 5a9 9 0 1 1-2 9M5 2v5h5M10 9l6 3-6 3Z",
  rules:"M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7Zm6 6h4v4h-4Zm-6 6h4v4H7Z",
  assignment:"M4 4h7v7H4ZM13 13h7v7h-7ZM14 4h3q3 0 3 3v2M4 15v2q0 3 3 3h3",
  pulse:"M2 12h5l3-8 4 16 3-8h5",
  users:"M12 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM2 21v-2q0-4 6-4t6 4v2M16 4a4 4 0 0 1 0 8m1 3q5 .5 5 4v2",
  shield:"M12 2q4 3 8 3v6q0 7-8 11-8-4-8-11V5q4 0 8-3ZM8 12l3 3 5-6",
  source:"M3 6v12c0 5 18 5 18 0V6M3 6c0-5 18-5 18 0S3 11 3 6Zm0 6c0 5 18 5 18 0",
  menu:"M3 6h18M3 12h18M3 18h18", panel:"M4 4h16q1 0 1 1v14q0 1-1 1H4q-1 0-1-1V5q0-1 1-1ZM9 4v16",
  next:"m9 6 6 6-6 6", down:"m6 9 6 6 6-6", arrow:"M4 12h16m-6-6 6 6-6 6", back:"M20 12H4m6-6-6 6 6 6",
  download:"M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  refresh:"M20 9a8 8 0 0 0-14-3L3 9m0-5v5h5M4 15a8 8 0 0 0 14 3l3-3m0 5v-5h-5",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  help:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9 9a3 3 0 1 1 5 2c-1 1-2 1-2 3m0 3v.1",
  exit:"M10 4H5Q3 4 3 6v12q0 2 2 2h5m-1-8h12m-5-5 5 5-5 5",
  calendar:"M4 5h16q1 0 1 1v14q0 1-1 1H4q-1 0-1-1V6q0-1 1-1Zm3-3v5m10-5v5M3 10h18",
  wallet:"M20 10V8q0-1-2-1H5Q3 7 3 5t2-2h12M3 5v14q0 2 2 2h13q2 0 2-2v-2m-4-6h5v5h-5a2.5 2.5 0 0 1 0-5Z",
  done:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM8 12l3 3 5-6",
  warning:"M11 4Q12 2 13 4l9 15q1 2-2 2H4q-3 0-2-2ZM12 10v4m0 3v.1",
  clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
  close:"m6 6 12 12M6 18 18 6", plus:"M12 4v16M4 12h16", more:"M6 12h.1m5.9 0h.1m5.9 0h.1",
  external:"M14 4h6v6m0-6-9 9m-1-8H5q-1 0-1 1v13q0 1 1 1h13q1 0 1-1v-5",
  receipt:"M5 3h14v18l-3.5-2-3.5 2-3.5-2L5 21ZM9 8h6m-6 4h6",
  ring:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0Zm-9-9v9h9"
};
export function icon(name) {
  const el = svg("svg", {viewBox:"0 0 24 24", class:"icon", fill:"none", stroke:"currentColor",
    "stroke-width":"1.75", "stroke-linecap":"round", "stroke-linejoin":"round", "aria-hidden":"true"});
  el.append(svg("path", {d:paths[name]}));
  return el;
}
export function mark() {
  const el = svg("svg", {viewBox:"0 0 40 40", "aria-hidden":"true"});
  el.append(svg("path", {d:"M1 6h10l10 17-5 9Z", fill:"#9ae9d9"}),
    svg("path", {d:"M28 6h11L22 35h-8Z", fill:"#27d7b2"}),
    svg("path", {d:"M15 6h9l-4.5 8Z", fill:"#fff"}));
  return el;
}
export function exactJson(text) {
  return JSON.parse(text, (key, value, context) => {
    if (typeof value !== "number") return value;
    if (context && /^-?\d+$/.test(context.source)) {
      return key.endsWith("Minor") || !Number.isSafeInteger(value) ? context.source : value;
    }
    if (!Number.isSafeInteger(value)) throw new UserMessage("The browser could not read an exact integer.");
    return key.endsWith("Minor") ? String(value) : value;
  });
}
export function integer(value) {
  if ((typeof value === "number" && !Number.isSafeInteger(value)) || !/^-?\d+$/.test(String(value)))
    throw new UserMessage("An exact integer is required.");
  return BigInt(value);
}
export function inr(minor, currency = "INR") {
  if (minor == null) return "Unknown";
  if (currency !== "INR") throw new UserMessage("Only INR amounts can be displayed.");
  const amount = integer(minor);
  const value = amount < 0n ? -amount : amount;
  return (amount < 0n ? "−" : "") + "₹" + (value / 100n).toLocaleString("en-IN") +
    "." + String(value % 100n).padStart(2, "0");
}
export function amount(minor, currency, extra = "") {
  const text = node("span", inr(minor, currency), "money " + extra);
  if (minor != null) text.title = minor + " paise · INR";
  return text;
}
const utc = new Intl.DateTimeFormat("en-GB", {day:"2-digit", month:"short", year:"numeric",
  hour:"2-digit", minute:"2-digit", timeZone:"UTC", hourCycle:"h23"});
export function moment(iso) {
  if (!iso) return node("span", "—");
  const d = new Date(iso);
  const el = node("time", Number.isNaN(d.valueOf()) ? String(iso) : utc.format(d) + " UTC");
  el.dateTime = String(iso);
  el.title = String(iso);
  return el;
}
export const human = value => String(value ?? "Unknown").replaceAll("_", " ").toLowerCase()
  .replace(/^./, x => x.toUpperCase());
export function tone(value) {
  if (["BALANCED","MATCHED","RESOLVED","DONE","APPROVED","ACTIVE","UP","MANUALLY_RESOLVED","COMPLETED"].includes(value)) return "good";
  if (["UNKNOWN","READY","OPEN","AMBIGUOUS","PENDING","WAITING","RETRY","RUNNING","ACCEPTED","SEARCH_EXHAUSTED"].includes(value)) return "warn";
  return "bad";
}
export function badge(value, literal = false) {
  const style = tone(value);
  const b = node("span", literal ? value : human(value), "badge " + style);
  b.prepend(icon(style === "good" ? "done" : style === "warn" ? "clock" : "warning"));
  b.title = value;
  return b;
}
export function button(label, handler, name, style = "") {
  const el = node("button", label, style);
  el.type = "button";
  el.addEventListener("click", handler);
  if (name) el.prepend(icon(name));
  return el;
}
export function callout(title, copy, type = "") {
  const el = group("callout " + type, icon(type === "error" ? "warning" : "help"),
    group("", node("strong", title), node("p", copy)));
  return el;
}
export function facts(entries, style = "") {
  const dl = node("dl", null, "facts " + style);
  for (const [key, value] of entries) {
    const dd = node("dd");
    dd.append(value instanceof Node ? value : String(value ?? "—"));
    dl.append(node("dt",key), dd);
  }
  return dl;
}
// Native modal inertness protects the page. Keep Tab on a visible control
// at either edge, including after a search changes the set of results.
function cycleDialog(event) {
  if (event.key !== "Tab" || event.altKey || event.ctrlKey || event.metaKey) return;
  const pane = event.currentTarget;
  const controls = [...pane.querySelectorAll("button,input,select,textarea,a[href],[tabindex]")]
    .filter(el => el.tabIndex >= 0 && !el.matches(":disabled") && el.getClientRects().length &&
      getComputedStyle(el).visibility === "visible");
  const first = controls[0], last = controls.at(-1);
  if (first && (event.target === pane || event.target === (event.shiftKey ? first : last))) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

export function dialog(title, render) {
  const pane = byId("modal");
  if (pane.open) pane.close();
  const heading = node("h2", title);
  heading.id = "modal-title";
  const close = button("", () => pane.close(), "close", "icon-only");
  close.setAttribute("aria-label","Close dialog");
  pane.replaceChildren(group("split",heading,close));
  render(pane);
  pane.addEventListener("close", () => {
    // Native close restores focus synchronously. A queued close can arrive after reopen.
    if (!pane.open) pane.replaceChildren();
  }, {once:true});
  pane.onkeydown = cycleDialog;
  pane.showModal();
  pane.querySelector("[autofocus]")?.focus();
}
