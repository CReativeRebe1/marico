import { api, emptyState, esc, icon, LANG, outcomePill, rs, sheet, SOURCE } from "../core.js";

let root, data, tab = "orders";

const when = (iso) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const shop = (r) => {
  const found = data.calls.find((c) => c.retailer_id === r.retailer_id);
  return `<b>${esc(found?.retailer_name || r.retailer_id)}</b><div class="small mute">${esc(r.retailer_id)}</div>`;
};
const table = (rows, columns, empty) => !rows.length ? emptyState("inbox", empty, "It will show up here after a call.", '<a class="btn primary" href="#/call">Make a call</a>')
  : `<div class="table-wrap"><table><thead><tr>${columns.map(([h]) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${columns.map(([, cell]) => `<td>${cell(r)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

const followUps = () => [
  ...data.callbacks.map((r) => ({ ...r, kind: ["Callback", "info"], note: r.when })),
  ...data.complaints.map((r) => ({ ...r, kind: ["Complaint", "bad"], note: r.details })),
  ...data.escalations.filter((r) => r.reason !== "complaint").map((r) => ({ ...r, kind: ["Needs a person", "warn"], note: `${r.reason.replaceAll("_", " ")}${r.details ? ": " + r.details : ""}` })),
].sort((a, b) => b.created_at.localeCompare(a.created_at));

const TABS = {
  orders: ["Orders", () => data.orders.length, () => !data.orders.length
    ? emptyState("cart", "No orders yet", "Confirmed orders appear here.", '<a class="btn primary" href="#/call">Make a call</a>')
    : `<div class="order-grid">${data.orders.map((o, i) => `
      <article class="order-card">
        <div><b>${esc(o.retailer_name)}</b><div class="small mute">${esc(o.distributor_name)} · ${when(o.created_at)}</div></div>
        <ul>${o.lines.map((l) => `<li><span>${l.qty_units} × ${esc(l.name)} ${esc(l.pack)} ${l.source !== "retailer_request" ? `<span class="pill ${SOURCE[l.source]?.[1] || ""}">${SOURCE[l.source]?.[0] || ""}</span>` : ""}</span><span>${rs(l.line_value)}</span></li>`).join("")}</ul>
        <div class="foot"><b>${rs(o.total_value)}</b><button class="btn sm" data-slip="${i}">View slip</button></div>
        <div class="small mute">Sent to distributor · ${esc(o.oms_ack_id)}</div>
      </article>`).join("")}</div>`],
  followups: ["Follow-ups", () => followUps().length, () => table(followUps(), [
    ["Shop", shop], ["Type", (r) => `<span class="pill ${r.kind[1]}">${r.kind[0]}</span>`], ["Details", (r) => esc(r.note)], ["Logged", (r) => when(r.created_at)]], "No follow-ups")],
  dnc: ["Do-Not-Call", () => data.dncs.length, () => table(data.dncs, [["Shop", shop], ["Requested", (r) => when(r.created_at)]], "No opt-outs")],
  insights: ["Market insights", () => data.insights.length, () => table(data.insights, [["Shop", shop], ["What they said", (r) => esc(r.text)], ["Logged", (r) => when(r.created_at)]], "No insights yet")],
  calls: ["All calls", () => data.calls.length, () => table(data.calls, [
    ["Shop", shop], ["Result", (r) => outcomePill(r.outcome)], ["Language", (r) => esc(LANG[r.language] || r.language)], ["Turns", (r) => r.turn], ["When", (r) => when(r.created_at)]], "No calls yet")],
};

function render() {
  const value = data.orders.reduce((sum, o) => sum + o.total_value, 0);
  root.innerHTML = `
    <header class="page-head"><div><h1>Orders &amp; follow-ups</h1><p>Everything that came out of the calls.</p></div>
      <a class="btn" href="api/orders.csv">${icon("download")}Download orders</a></header>
    <div class="stack">
      <div class="stats">
        <div class="card stat"><span>${icon("phone")}Calls</span><b>${data.calls.length}</b></div>
        <div class="card stat"><span>${icon("check")}Orders</span><b>${data.orders.length}</b></div>
        <div class="card stat"><span>${icon("cart")}Order value</span><b>${rs(value)}</b></div>
        <div class="card stat"><span>${icon("clock")}Follow-ups</span><b>${followUps().length}</b></div>
      </div>
      <section class="card">
        <div class="tabs">${Object.entries(TABS).map(([k, [label, count]]) => `<button data-tab="${k}" class="${k === tab ? "on" : ""}">${label}<span class="n">${count()}</span></button>`).join("")}</div>
        ${TABS[tab][2]()}
      </section>
    </div>`;
}

export default {
  mount(el) {
    root = el;
    el.addEventListener("click", (e) => {
      const t = e.target.closest("[data-tab]");
      if (t) { tab = t.dataset.tab; render(); }
      const s = e.target.closest("[data-slip]");
      if (s) sheet("WhatsApp order slip", `<div class="slip">${esc(data.orders[s.dataset.slip].slip)}</div><p class="small mute" style="margin-top:10px">Simulated preview. Nothing is sent.</p>`);
    });
  },
  async show() {
    try { data = await api("/api/outcomes"); render(); }
    catch (e) { root.innerHTML = emptyState("alert", "Could not load results", e.message); }
  },
};
