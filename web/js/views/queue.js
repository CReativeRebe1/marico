import { $, api, emptyState, esc, icon, initials, num, rs } from "../core.js";

let root, plan;

function chart(load) {
  const slots = Object.entries(load);
  const max = Math.max(...slots.map(([, n]) => n), 1);
  return `<div class="chart" role="img" aria-label="Calls per half-hour slot">${slots.map(([slot, n]) =>
    `<div class="bar-col" tabindex="0"><span class="tip">${esc(slot)} · ${n} calls</span><span class="bar-val">${n}</span><div class="bar" style="height:${(n / max) * 78}%"></div></div>`).join("")}</div>
    <div class="axis">${slots.map(([slot]) => `<span>${esc(slot)}</span>`).join("")}</div>`;
}

function rows() {
  const q = $("#q-search", root).value.trim().toLowerCase();
  const language = $("#q-lang", root).value;
  const segment = $("#q-seg", root).value;
  const top = Math.max(...plan.queue.map((r) => r.priority), 1);
  const list = plan.queue.map((r, i) => ({ ...r, rank: i + 1 })).filter((r) =>
    (!language || r.language === language) && (!segment || r.segment === segment)
    && (!q || `${r.name} ${r.city} ${r.retailer_id}`.toLowerCase().includes(q)));
  $("#q-table", root).innerHTML = !list.length ? emptyState("search", "No shop matches", "Clear a filter to see more.") : `
    <table><thead><tr><th>#</th><th>Shop</th><th>Language</th><th>Call at</th><th class="n">Items due</th><th class="n">Value due</th><th>Priority</th><th></th></tr></thead>
    <tbody>${list.map((r) => `<tr>
      <td class="mute">${r.rank}</td>
      <td><div class="row" style="flex-wrap:nowrap"><span class="avatar">${esc(initials(r.name))}</span><div><b>${esc(r.name)}</b><div class="small mute">${esc(r.city)} · ${esc(r.segment)}</div></div></div></td>
      <td>${esc(r.language)}</td>
      <td><b>${esc(r.slot)}</b><div class="small mute">window ${esc(r.window)}</div></td>
      <td class="n">${r.due_skus}</td>
      <td class="n"><b>${rs(r.due_value)}</b></td>
      <td><div class="meter" title="Score ${num(r.priority)}"><i style="width:${Math.max(4, (r.priority / top) * 100)}%"></i></div></td>
      <td class="n"><a class="btn sm" href="#/call?shop=${encodeURIComponent(r.retailer_id)}">${icon("phone")}Call</a></td>
    </tr>`).join("")}</tbody></table>`;
}

async function load() {
  try { plan = await api("/api/planner"); }
  catch (e) { root.innerHTML = emptyState("alert", "Could not load the call list", e.message); return; }
  const unique = (key) => [...new Set(plan.queue.map((r) => r[key]))].sort();
  const options = (values) => values.map((v) => `<option>${esc(v)}</option>`).join("");
  const value = plan.queue.reduce((sum, r) => sum + r.due_value, 0);
  root.innerHTML = `
    <header class="page-head"><div><h1>Call list</h1><p>Who to call today, with the most urgent restock first. Data as of 20 Nov 2026.</p></div></header>
    <div class="stack">
      <div class="stats">
        <div class="card stat"><span>${icon("phone")}Shops to call</span><b>${plan.queue.length}</b></div>
        <div class="card stat"><span>${icon("cart")}Restock value due</span><b>${rs(value)}</b></div>
        <div class="card stat"><span>${icon("lock")}Not being called</span><b>${plan.excluded.length}</b></div>
      </div>
      <section class="card pad"><h3>Calls by time of day</h3><p class="small mute">Spread across each shop's preferred window to avoid an evening rush.</p>${chart(plan.slot_load)}</section>
      <section class="card">
        <div class="filters">
          <label class="search">${icon("search")}<input id="q-search" type="search" placeholder="Search shop, city or ID" aria-label="Search"></label>
          <select id="q-lang" aria-label="Language"><option value="">All languages</option>${options(unique("language"))}</select>
          <select id="q-seg" aria-label="Segment"><option value="">All segments</option>${options(unique("segment"))}</select>
        </div>
        <div class="table-wrap" id="q-table" style="max-height:560px"></div>
      </section>
      <details class="card fold"><summary>Shops we do not call (${plan.excluded.length})</summary><div>${plan.excluded.map((r) => `<p style="padding:4px 0"><b>${esc(r.name)}</b> <span class="mute">${esc(r.retailer_id)}</span> <span class="pill bad">${esc(r.reason)}</span></p>`).join("")}</div></details>
      <details class="card fold"><summary>How the ranking works</summary><div><p>Priority = value of items due for restock × how overdue the shop is (capped at 3) × segment weight × share of those items in stock. Shops on Do-Not-Call, with an open complaint or on credit hold are left out.</p></div></details>
      <details class="card fold"><summary>When a person takes over</summary><div>${plan.escalation_rules.map((r) => `<p style="padding:4px 0"><span class="pill ${r.priority === "high" ? "bad" : r.priority === "normal" ? "warn" : ""}">${esc(r.priority)}</span> ${esc(r.when)}</p>`).join("")}</div></details>
    </div>`;
  for (const id of ["#q-search", "#q-lang", "#q-seg"]) $(id, root).oninput = rows;
  rows();
}

export default {
  mount(el) { root = el; },
  show() { load(); },
};
