import { api, emptyState, esc, icon, outcomePill, sheet, toast } from "../core.js";

let root, data, timer;

const title = (s) => { const t = s.title.replace("Surprise: ", ""); return t.charAt(0).toUpperCase() + t.slice(1); };

function status(s) {
  if (data.current === s.id) return '<span class="pill warn"><span class="spinner" style="width:11px;height:11px"></span>Running</span>';
  if (data.queued.includes(s.id)) return '<span class="pill">Waiting</span>';
  if (!s.result) return '<span class="pill">Not run</span>';
  return s.result.passed ? `<span class="pill ok">${icon("check")}Passed</span>` : `<span class="pill bad">${icon("x")}Failed</span>`;
}

const card = (s) => `
  <article class="card scenario" data-open="${esc(s.id)}" tabindex="0">
    <div class="top"><span class="small mute">${esc(s.id)}</span>${status(s)}</div>
    <h3>${esc(title(s))}</h3>
    <button class="btn sm" data-run="${esc(s.id)}" ${data.running ? "disabled" : ""}>${icon("play")}Run</button>
  </article>`;

function render() {
  const total = data.scenarios.length;
  const run = data.scenarios.filter((s) => s.result);
  const passed = run.filter((s) => s.result.passed).length;
  const failed = run.length - passed;
  const surprise = data.scenarios.filter((s) => s.id.startsWith("SP"));
  const dataset = data.scenarios.filter((s) => !s.id.startsWith("SP"));
  root.innerHTML = `
    <header class="page-head"><div><h1>Test scenarios</h1><p>An AI shopkeeper calls the real agent. Code checks whether the agent did the right thing.</p></div>
      <button class="btn primary big" id="run-all" ${data.running ? "disabled" : ""}>${data.running ? '<span class="spinner"></span>Running…' : icon("play") + "Run all " + total}</button></header>
    <section class="card pad">
      <div class="row" style="justify-content:space-between"><h2>${passed} of ${total} passed</h2><span class="small mute">${failed} failed · ${total - run.length} not run${data.running ? ` · ${data.queued.length} left` : " · a full run takes several minutes and uses API credits"}</span></div>
      <div class="progress" style="margin-top:12px"><i class="p-ok" style="width:${(passed / total) * 100}%"></i><i class="p-bad" style="width:${(failed / total) * 100}%"></i></div>
    </section>
    <h2 class="section-title">Judges' surprise scenarios</h2>
    <div class="scenario-grid">${surprise.map(card).join("")}</div>
    <h2 class="section-title">Scenarios from the dataset</h2>
    <div class="scenario-grid">${dataset.map(card).join("")}</div>`;
}

function open(id) {
  const s = data.scenarios.find((x) => x.id === id);
  const r = s.result;
  sheet(`${s.id} · ${title(s)}`, `
    <div class="callout">${icon("spark")}<div><b>What the AI shopkeeper was told to do</b>${esc(s.persona)}</div></div>
    ${!r ? emptyState("flask", "Not run yet", "Close this and press Run.") : `
      <ul class="checks">${r.checks.map((c) => `<li class="${c.ok ? "yes" : "no"}">${icon(c.ok ? "check" : "x")}${esc(c.name)}</li>`).join("")}</ul>
      ${r.outcome ? `<p>Call result: ${outcomePill(r.outcome)}</p>` : ""}
      ${r.error ? `<div class="callout bad" style="margin-top:10px">${icon("alert")}<div>${esc(r.error)}</div></div>` : ""}
      <h3 style="margin-top:16px">Conversation</h3>
      <div class="replay">${(r.transcript || []).map((t) => `<div class="msg ${esc(t.role)}"><div class="bubble">${esc(t.text)}</div></div>`).join("")}</div>`}`, { drawer: true });
}

async function refresh() {
  clearTimeout(timer);
  try { data = await api("/api/lab"); }
  catch (e) { root.innerHTML = emptyState("alert", "Could not load the tests", e.message); return; }
  render();
  if (data.running && !root.hidden) timer = setTimeout(refresh, 2500);
}

async function start(ids) {
  try { await api("/api/lab/run", { ids }); }
  catch (e) { toast(e.message, "bad"); }
  refresh();
}

export default {
  mount(el) {
    root = el;
    el.addEventListener("click", (e) => {
      const runButton = e.target.closest("[data-run]");
      if (runButton) { start([runButton.dataset.run]); return; }
      if (e.target.closest("#run-all")) { start([]); return; }
      const opened = e.target.closest("[data-open]");
      if (opened) open(opened.dataset.open);
    });
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.dataset.open) open(e.target.dataset.open); });
  },
  show() { refresh(); },
};
