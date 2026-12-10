/* Shell and router. Each view keeps its own DOM, so a live call survives switching pages. */
import { $, api, esc, icon } from "./core.js";
import call from "./views/call.js";
import queue from "./views/queue.js";
import results from "./views/results.js";
import lab from "./views/lab.js";
import business from "./views/business.js";

const VIEWS = {
  call: { label: "Make a call", icon: "phone", view: call },
  list: { label: "Call list", icon: "list", view: queue },
  results: { label: "Orders & follow-ups", icon: "inbox", view: results },
  tests: { label: "Test scenarios", icon: "flask", view: lab },
  business: { label: "Business case", icon: "chart", view: business },
};
const mounted = {};

function route() {
  const [name, query] = location.hash.replace(/^#\/?/, "").split("?");
  const key = VIEWS[name] ? name : "call";
  for (const [k, el] of Object.entries(mounted)) el.hidden = k !== key;
  if (!mounted[key]) {
    const el = document.createElement("div");
    el.className = "view";
    el.id = "view-" + key;
    $("#main").appendChild(el);
    mounted[key] = el;
    VIEWS[key].view.mount(el);
  }
  VIEWS[key].view.show?.(new URLSearchParams(query));
  for (const a of document.querySelectorAll("#nav a")) a.classList.toggle("on", a.dataset.view === key);
  document.title = `${VIEWS[key].label} · Marico Saathi`;
}

async function status() {
  try {
    const c = await api("/api/config");
    const line = (ok, text) => `<div><span class="dot ${ok ? "" : "off"}"></span>${esc(text)}</div>`;
    $("#side-foot").innerHTML = line(c.llm, c.llm ? (c.provider === "sarvam" ? "Sarvam AI brain ready" : "Gemini brain ready") : "AI key missing in .env")
      + line(c.sarvam, c.sarvam ? "Sarvam voice ready" : "Using browser voice");
  } catch {
    $("#side-foot").innerHTML = '<div><span class="dot off"></span>Server not reachable</div>';
  }
}

$("#nav").innerHTML = `<div class="logo"><div class="logo-mark">${icon("phone")}</div><div><strong>Saathi</strong><span>Marico telecalling agent</span></div></div>`
  + Object.entries(VIEWS).map(([k, v]) => `<a href="#/${k}" data-view="${k}">${icon(v.icon)}<span>${v.label}</span>${k === "call" ? '<i class="live-dot" title="Call in progress"></i>' : ""}</a>`).join("")
  + '<div class="side-foot" id="side-foot"></div>';
window.addEventListener("hashchange", route);
route();
status();
