import { $, $$, api, emptyState, esc, icon, num, rs } from "../core.js";

let root, data;
const RANGE = {
  outlets: [1000, 500000, 1000], calls_per_month: [1, 8, 1], conversion: [1, 40, 1], aov: [500, 20000, 100],
  incrementality: [0, 100, 5], minutes: [0.5, 6, 0.5], ai_cost_min: [1, 10, 0.5], human_salary: [10000, 60000, 1000],
  human_calls_day: [30, 150, 5],
};
const crore = (v) => "₹" + num(v / 1e7) + " cr";
const stat = (label, value, note = "") => `<div class="card stat"><span>${esc(label)}</span><b>${esc(value)}</b><small>${esc(note)}</small></div>`;

/* Mirrors impact() in app/business.py. */
function recalc() {
  const v = Object.fromEntries($$("input[type=number][data-key]", root).map((i) => [i.dataset.key, Math.max(0, Number(i.value) || 0)]));
  const calls = v.outlets * v.calls_per_month, orders = calls * v.conversion / 100, sales = orders * v.aov;
  const aiCost = calls * v.minutes * v.ai_cost_min;
  const aiCall = v.minutes * v.ai_cost_min, humanCall = v.human_salary / Math.max(v.human_calls_day * 25, 1);
  const max = Math.max(aiCall, humanCall, 1);
  $("#b-out", root).innerHTML = stat("Extra sales a month", crore(sales * v.incrementality / 100), "orders that would have been lost")
    + stat("Order value a month", crore(sales), `${num(Math.round(orders))} orders`)
    + stat("AI running cost", crore(aiCost), `${num(sales ? 100 * aiCost / sales : 0)}% of order value`)
    + stat("Cost per order", rs(orders ? aiCost / orders : 0), `${num(calls)} calls a month`);
  $("#b-compare", root).innerHTML = "<h3>Cost of one call</h3>" + [["Saathi", aiCall], ["Person", humanCall]].map(([label, cost]) =>
    `<div class="line"><span>${label}</span><span class="track"><span class="fill" style="width:${(cost / max) * 100}%"></span></span><b>₹${num(cost)}</b></div>`).join("");
}

function render() {
  const s = data.sizing;
  const list = (rows, columns) => `<div class="card table-wrap"><table><thead><tr>${columns.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td>${i ? esc(c) : `<b>${esc(c)}</b>`}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  root.innerHTML = `
    <header class="page-head"><div><h1>Business case</h1><p>What Saathi is worth, and how it grows from a pilot to 5 lakh outlets a day.</p></div></header>
    <div class="hero"><h2>${esc(data.framing)}</h2>
      <div class="evidence">${data.evidence.map((e) => `<div>${esc(e.claim)}<small>${esc(e.note)} · <a href="${esc(e.source)}" target="_blank" rel="noopener">Source</a></small></div>`).join("")}</div></div>

    <h2 class="section-title">Try your own numbers</h2>
    <div class="calc">
      <section class="card pad">${data.assumptions.map((a) => {
        const [min, max, step] = RANGE[a.key] || [0, a.value * 3, 1];
        return `<div class="field"><label for="n-${a.key}"><span>${esc(a.label)}</span><input id="n-${a.key}" type="number" step="any" data-key="${a.key}" value="${a.value}"></label><input type="range" min="${min}" max="${max}" step="${step}" value="${a.value}" data-slide="${a.key}" aria-label="${esc(a.label)}"></div>`;
      }).join("")}<p class="small mute">All figures are assumptions for illustration, not quotes.</p></section>
      <div class="stack">
        <div class="stats" id="b-out" style="grid-template-columns:1fr 1fr"></div>
        <section class="card pad compare" id="b-compare"></section>
      </div>
    </div>

    <h2 class="section-title">At 5 lakh connected calls a day</h2>
    <div class="stats">
      ${stat("Voice minutes a day", num(s.minutes_per_day))}
      ${stat("Calls at once, evening peak", num(s.avg_peak_concurrency), `${num(s.burst_concurrency)} with bursts`)}
      ${stat("Numbers dialled a day", `${num(Math.round(s.dials_per_day[0] / 1e4) / 10)}–${num(Math.round(s.dials_per_day[1] / 1e4) / 10)} lakh`)}
      ${stat("Dials per second at peak", num(s.dials_per_second_peak))}
    </div>

    <h2 class="section-title">Production architecture</h2>
    ${list(data.architecture, ["Layer", "What we would use"])}

    <h2 class="section-title">Rollout plan</h2>
    <div class="timeline">${data.roadmap.map(([stage, scope, kpis]) => `<article class="card"><h3>${esc(stage)}</h3><p>${esc(scope)}</p><p class="small mute"><b>Measure:</b> ${esc(kpis)}</p></article>`).join("")}</div>

    <h2 class="section-title">Risks and how we handle them</h2>
    ${list(data.risks, ["Risk", "Mitigation"])}

    <h2 class="section-title">Compliance before a real pilot</h2>
    <section class="card pad stack">${data.compliance.map((c) => `<div class="row" style="flex-wrap:nowrap;align-items:flex-start">${icon("alert")}<span>${esc(c)}</span></div>`).join("")}</section>`;
  recalc();
}

export default {
  async mount(el) {
    root = el;
    el.addEventListener("input", (e) => {
      const slide = e.target.dataset.slide, key = e.target.dataset.key;
      if (slide) $(`#n-${slide}`, root).value = e.target.value;
      if (key) $(`[data-slide="${key}"]`, root).value = e.target.value;
      if (slide || key) recalc();
    });
    try { data = await api("/api/business"); render(); }
    catch (e) { root.innerHTML = emptyState("alert", "Could not load the business case", e.message); }
  },
};
