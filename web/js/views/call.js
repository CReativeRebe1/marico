import { $, $$, api, emptyState, esc, icon, initials, LANG, OUTCOME, rs, sheet, SOURCE, toast } from "../core.js";

const DEMOS = [
  { id: "R002", icon: "cart", title: "Take an order", hint: "Hindi shop. Order, change it, confirm" },
  { id: "R041", icon: "box", title: "Out of stock", hint: "Ask for 10 litre Saffola Gold" },
  { id: "R010", icon: "globe", title: "Another language", hint: "The agent opens in Tamil" },
  { id: "R001", icon: "lock", title: "Do-Not-Call", hint: "See the compliance block" },
];

let root, setupEl, liveEl;
let config = { llm: true, sarvam: true };
let shops = [];           // planner queue followed by excluded shops
let selected = null;
let detail = null;
let mode = "sarvam";      // sarvam | browser | text
let call = null;          // the call on screen, live or just ended

/* ================= audio ================= */
const player = { chain: Promise.resolve(), generation: 0, current: null, pending: 0 };

function enqueue(play) {
  const gen = player.generation;
  player.pending++;
  player.chain = player.chain
    .then(() => { if (gen !== player.generation) return null; setStatus("speaking"); return play(); })
    .catch(() => {})
    .then(() => { if (gen === player.generation && --player.pending === 0) setStatus(); });
}
function stopAudio() {
  player.generation++;
  player.pending = 0;
  if (player.current) { player.current.pause(); player.current.dispatchEvent(new Event("ended")); player.current = null; }
  window.speechSynthesis?.cancel();
  player.chain = Promise.resolve();
}
function playUrl(url) {
  return new Promise((done) => {
    const audio = new Audio(url);
    player.current = audio;
    audio.addEventListener("ended", done);
    audio.onerror = done;
    audio.play().catch(done);
  });
}
function speakWithBrowser(text, code) {
  return new Promise((done) => {
    if (!window.speechSynthesis) return done();
    const voice = speechSynthesis.getVoices().find((v) => v.lang.replace("_", "-").startsWith(code.slice(0, 2)));
    if (!voice && !code.startsWith("en")) { toast(`This browser has no ${LANG[code] || code} voice.`); return done(); }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = code;
    if (voice) utterance.voice = voice;
    utterance.onend = utterance.onerror = done;
    speechSynthesis.speak(utterance);
  });
}
function speak(text, code, audio) {
  if (mode === "text") return;
  enqueue(() => (audio ? playUrl("data:audio/wav;base64," + audio) : speakWithBrowser(text, code)));
}
function playFiller(code) {
  if (mode !== "sarvam" || code === "as-IN") return;
  enqueue(() => playUrl(`audio/${code}_${1 + Math.floor(Math.random() * 3)}.wav`));
}

/* ================= setup screen ================= */
async function loadShops() {
  const [cfg, plan] = await Promise.all([api("/api/config"), api("/api/planner")]);
  config = cfg;
  if (!cfg.sarvam) mode = "browser";
  shops = [...plan.queue.map((s, i) => ({ ...s, rank: i + 1 })), ...plan.excluded.map((s) => ({ ...s, blocked: s.reason }))];
}

function renderSetup() {
  setupEl.innerHTML = `
    <header class="page-head"><div><h1>Make a call</h1>
      <p>Pick a shop. Saathi calls them, takes the order and records what happened.</p></div></header>
    ${config.llm ? "" : `<div class="callout bad" style="margin-bottom:16px">${icon("alert")}<div><b>The AI key is missing</b>Add SARVAM_LLM_API_KEY to the .env file and restart.</div></div>`}
    <div class="demo-row">${DEMOS.map((d) => `<button class="demo" data-shop="${d.id}"><span class="ico">${icon(d.icon)}</span><span><strong>${d.title}</strong><small>${d.hint}</small></span></button>`).join("")}</div>
    <div class="setup-grid">
      <section class="card picker">
        <div class="picker-tools">
          <label class="search">${icon("search")}<input id="shop-search" type="search" placeholder="Search shop, city or ID" aria-label="Search shops"></label>
          <select id="shop-lang" aria-label="Language"><option value="">All languages</option>${[...new Set(shops.map((s) => s.language).filter(Boolean))].sort().map((l) => `<option>${esc(l)}</option>`).join("")}</select>
        </div>
        <div class="shop-list" id="shop-list"></div>
      </section>
      <section class="card detail" id="shop-detail">${emptyState("phone", "Choose a shop", "Their details will appear here.")}</section>
    </div>`;
  $("#shop-search", setupEl).oninput = renderShopList;
  $("#shop-lang", setupEl).onchange = renderShopList;
  renderShopList();
}

function renderShopList() {
  const q = $("#shop-search", setupEl).value.trim().toLowerCase();
  const language = $("#shop-lang", setupEl).value;
  const rows = shops.filter((s) => (!language || s.language === language)
    && (!q || `${s.name} ${s.city || ""} ${s.retailer_id}`.toLowerCase().includes(q)));
  $("#shop-list", setupEl).innerHTML = rows.length ? rows.map((s) => `
    <button class="shop ${s.retailer_id === selected ? "on" : ""}" data-shop="${esc(s.retailer_id)}">
      <span class="avatar">${esc(initials(s.name))}</span>
      <span class="grow"><strong>${esc(s.name)}</strong><small>${s.blocked ? esc(s.retailer_id) : `${esc(s.city)} · ${esc(s.language)} · ${esc(s.retailer_id)}`}</small></span>
      <span class="right">${s.blocked ? `<span class="pill bad">${esc(s.blocked.split(":")[0])}</span>` : `<b>${rs(s.due_value)}</b><small>due now</small>`}</span>
    </button>`).join("") : emptyState("search", "No shop found", "Try a different name or city.");
}

async function selectShop(id, reveal = false) {
  selected = id;
  $$(".shop", setupEl).forEach((b) => b.classList.toggle("on", b.dataset.shop === id));
  const row = $(`.shop[data-shop="${id}"]`, setupEl), list = $("#shop-list", setupEl);
  // Scroll only the list, never the page.
  if (reveal && row) list.scrollTop += row.getBoundingClientRect().top - list.getBoundingClientRect().top - list.clientHeight / 3;
  try {
    const data = await api(`/api/retailers/${encodeURIComponent(id)}`);
    if (selected !== id) return;
    detail = data;
    renderDetail();
  } catch (e) { toast(e.message, "bad"); }
}

function renderDetail() {
  const r = detail.retailer;
  const due = detail.recommendations.slice(0, 3);
  const cross = detail.cross_sell;
  const modes = [["sarvam", "mic", "Voice"], ["browser", "globe", "Browser voice"], ["text", "send", "Type only"]]
    .filter(([m]) => m !== "sarvam" || config.sarvam);
  $("#shop-detail", setupEl).innerHTML = `
    <div class="detail-head"><span class="avatar lg">${esc(initials(r.name))}</span>
      <div><h2>${esc(r.name)}</h2><p class="mute">${esc(r.city)}, ${esc(r.state)} · ${esc(r.id)}</p></div></div>
    <div class="chips">
      <span class="pill info">${icon("globe")}${esc(r.language)}</span>
      <span class="pill">${icon("clock")}Best time ${esc(r.window)}</span>
      <span class="pill">${icon("truck")}${esc(r.distributor)}</span>
      <span class="pill">${esc(r.segment)} segment</span>
      ${r.credit_hold ? '<span class="pill bad">Credit hold</span>' : ""}
    </div>
    ${r.dnc ? `<div class="callout bad" style="margin-bottom:16px">${icon("alert")}<div><b>This shop asked not to be called</b>Saathi will block the call unless you override it for a demo.</div></div>` : ""}
    <h3>Likely to need today</h3>
    ${due.length ? `<ul class="due">${due.map((d) => `<li><div><b>${esc(d.name)}</b><small>${esc(d.reason)}</small></div><span class="qty">${d.qty} pcs<small>${rs(d.value)}</small></span></li>`).join("")}</ul>` : '<p class="mute">Nothing is due yet.</p>'}
    ${cross ? `<div class="idea">${icon("spark")}<div><b>Add-on idea: ${esc(cross.name)}</b><br><span class="small">${esc(cross.reason)}</span></div></div>` : ""}
    <div class="start-bar">
      <div class="segmented" role="group" aria-label="How to talk">${modes.map(([m, i, label]) => `<button data-mode="${m}" class="${mode === m ? "on" : ""}">${icon(i)}${label}</button>`).join("")}</div>
      <button class="btn primary big" id="start">${icon("phone")}Start call</button>
    </div>`;
  $("#start", setupEl).onclick = () => startCall(false);
}

async function startCall(override) {
  const button = $("#start", setupEl);
  button.disabled = true;
  button.innerHTML = '<span class="spinner"></span>Calling…';
  stopAudio();
  try {
    const res = await api("/api/calls", { retailer_id: selected, override_dnc: override, voice: mode === "sarvam" });
    enterLive(res);
  } catch (e) {
    if (e.status === 409) confirmOverride();
    else toast(e.message, "bad");
  }
  button.disabled = false;
  button.innerHTML = `${icon("phone")}Start call`;
}

function confirmOverride() {
  const box = sheet("Call blocked", `
    <div class="callout bad">${icon("lock")}<div><b>${esc(detail.retailer.name)} is on the Do-Not-Call list</b>Saathi never calls these shops.</div></div>
    <p class="mute" style="margin:14px 0">For the demo you can override this. The override is written to the audit log.</p>
    <div class="row"><button class="btn danger" id="override">Override for demo</button><button class="btn primary" id="keep">Keep blocked</button></div>`);
  $("#override", box.body).onclick = () => { box.close(); startCall(true); };
  $("#keep", box.body).onclick = box.close;
}

/* ================= live call ================= */
function enterLive(res) {
  const r = detail.retailer;
  call = { id: res.call_id, lang: res.lang, state: res.state, started: Date.now(), busy: false, ended: false, slip: null, timer: null };
  setupEl.hidden = true;
  liveEl.hidden = false;
  root.classList.add("call-live");
  document.body.classList.add("on-call");
  liveEl.innerHTML = `
    <div class="card call-bar">
      <span class="avatar">${esc(initials(r.name))}</span>
      <div class="who"><strong>${esc(r.name)}</strong><span id="who-sub"></span></div>
      <span class="status" id="status">Your turn</span>
      <span class="timer" id="timer">00:00</span>
      <label class="toggle"><input type="checkbox" id="english">Show English</label>
      <select id="mode" aria-label="Voice">${config.sarvam ? '<option value="sarvam">Sarvam voice</option>' : ""}<option value="browser">Browser voice</option><option value="text">Sound off</option></select>
      <button class="btn danger" id="end">${icon("phone-off")}End call</button>
    </div>
    <ol class="stepper" id="stepper"></ol>
    <div class="live-grid">
      <section class="card convo">
        <div class="messages" id="messages" aria-live="polite"></div>
        <div class="result" id="result" hidden></div>
        <div class="composer" id="composer">
          <div class="suggest" id="suggest"></div>
          <div class="input-row">
            <button class="mic" id="mic" aria-label="Start talking">${icon("mic")}</button>
            <input id="text" placeholder="…or type what the shopkeeper says" autocomplete="off" aria-label="Message">
            <button class="btn primary send" id="send" aria-label="Send">${icon("send")}</button>
          </div>
          <p class="hint" id="hint">Tap the mic and speak as the shopkeeper, tap again to send. You can also hold Space.</p>
        </div>
      </section>
      <aside class="side">
        <section class="card order" id="order"></section>
        <section class="card panel">
          <div class="tabs"><button class="on" data-tab="insights">Shop insights</button><button data-tab="activity">What Saathi did</button></div>
          <div class="tab-body" id="insights"></div>
          <div class="tab-body" id="activity" hidden><ul class="feed" id="feed"></ul><div id="feed-empty">${emptyState("list", "Nothing yet", "Each check and decision shows up here.")}</div></div>
        </section>
      </aside>
    </div>`;
  $("#mode", liveEl).value = mode;
  $("#mode", liveEl).onchange = (e) => { mode = e.target.value; stopAudio(); setStatus(); };
  $("#end", liveEl).onclick = endCall;
  $("#send", liveEl).onclick = sendTyped;
  $("#text", liveEl).onkeydown = (e) => { if (e.key === "Enter") sendTyped(); };
  $("#mic", liveEl).onclick = () => (mic.active ? stopTalking() : startTalking());
  call.timer = setInterval(() => {
    const s = Math.floor((Date.now() - call.started) / 1000);
    const el = $("#timer", liveEl);
    if (el) el.textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  }, 1000);
  addMessage("agent", res.greeting, res.lang);
  renderState(res.state);
  speak(res.greeting, res.lang, res.audio);
}

function setStatus(kind) {
  const el = $("#status", liveEl);
  if (!el) return;
  const state = call?.ended ? "done" : kind || (mic.active ? "listening" : call?.busy ? "thinking" : "");
  el.className = "status " + state;
  el.textContent = { done: "Call ended", listening: "Listening…", thinking: "Saathi is thinking…", speaking: "Saathi is speaking" }[state] || "Your turn";
}

function addMessage(role, text, code, seconds) {
  const box = $("#messages", liveEl);
  const el = document.createElement("div");
  el.className = "msg " + role;
  const who = role === "agent" ? "Saathi" : "Shopkeeper";
  el.innerHTML = `<span class="avatar">${role === "agent" ? "S" : esc(initials(detail.retailer.name))}</span>
    <div><div class="bubble">${esc(text)}</div><div class="meta">${who}${code ? " · " + esc(LANG[code] || code) : ""}${seconds ? ` · replied in ${seconds.toFixed(1)} s` : ""}</div></div>`;
  box.insertBefore(el, $(".msg.pending", box));
  box.scrollTop = box.scrollHeight;
  if ($("#english", liveEl).checked && code !== "en-IN") {
    api("/api/gloss", { text }).then((r) => {
      if (r.english) { $(".bubble", el).insertAdjacentHTML("beforeend", `<span class="english">${esc(r.english)}</span>`); box.scrollTop = box.scrollHeight; }
    }).catch(() => {});
  }
}
function showTyping(on) {
  const box = $("#messages", liveEl);
  $(".msg.pending", box)?.remove();
  if (!on) return;
  box.insertAdjacentHTML("beforeend", '<div class="msg agent pending"><span class="avatar">S</span><div class="bubble typing" aria-label="Saathi is typing"><i></i><i></i><i></i></div></div>');
  box.scrollTop = box.scrollHeight;
}

function renderState(state) {
  call.state = state;
  call.lang = state.language;
  $("#who-sub", liveEl).textContent = `${detail.retailer.city} · speaking ${LANG[state.language] || state.language} · ${state.verified ? "identity confirmed" : "identity not confirmed"}`;
  renderStepper(state);
  renderOrder(state);
  renderInsights(state);
  renderSuggestions(state);
  if (state.ended) showResult(state);
}

function renderStepper(state) {
  const labels = ["Confirm the shop", "Take the order", "Read it back", "Order placed"];
  let now = state.verified ? 1 : 0;
  if (state.stage === "Read back") now = 2;
  if (state.order) now = 4;
  $("#stepper", liveEl).innerHTML = labels.map((label, i) =>
    `<li class="${i < now ? "done" : i === now ? "now" : ""}"><span class="num">${i < now ? icon("check") : i + 1}</span><span>${label}</span></li>`).join("");
}

function renderOrder(state) {
  const items = state.cart;
  $("#order", liveEl).innerHTML = `
    <div class="card-head"><h3>Order</h3><span class="pill ${state.order ? "ok" : ""}">${state.order ? "Confirmed" : `${items.length} item${items.length === 1 ? "" : "s"}`}</span></div>
    ${items.length ? `<ul class="lines">${items.map((i) => {
      const [label, tone] = SOURCE[i.source] || SOURCE.retailer_request;
      return `<li><span class="qty-box">${i.qty_units}</span><div class="grow"><b>${esc(i.name)} ${esc(i.pack)}</b><small>${rs(i.unit_price)} each · ${i.stock} in stock</small>${tone ? `<span class="pill ${tone}">${label}</span>` : ""}</div><span class="amount">${rs(i.line_value)}</span></li>`;
    }).join("")}</ul><div class="total"><span class="mute">Total</span><b>${rs(state.total)}</b></div>`
    : emptyState("cart", "No items yet", "They appear here as the shopkeeper orders.")}`;
}

function renderInsights(state) {
  const c = state.context;
  $("#insights", liveEl).innerHTML = !c
    ? emptyState("lock", "Shop data is locked", "It unlocks once the shopkeeper confirms who they are.")
    : `<h3>Due for restock</h3>${c.due.length ? `<ul class="due">${c.due.map((d) => `<li><div><b>${esc(d.name)}</b><small>${esc(d.reason)}</small></div><span class="qty">${d.qty} pcs</span></li>`).join("")}</ul>` : '<p class="mute">Nothing due.</p>'}
       ${c.cross_sell ? `<div class="idea">${icon("spark")}<div><b>Add-on idea: ${esc(c.cross_sell.name)}</b><br><span class="small">${esc(c.cross_sell.reason)}</span></div></div>` : ""}`;
}

function suggestionsFor(state) {
  const hindi = state.language === "hi-IN";
  const pick = (hi, en) => (hindi ? hi : en);
  if (!state.verified) return pick(["हाँ, बोल रहा हूँ", "गलत नंबर है", "अभी busy हूँ, शाम 5 बजे call करना"], ["Yes, speaking", "Sorry, wrong number", "I'm busy, call me after 5 PM"]);
  if (state.stage === "Read back") return pick(["हाँ, confirm कर दो", "नहीं, 12 कर दो"], ["Yes, confirm it", "No, make it 12"]);
  if (state.cart.length) return pick(["200 ml के भी 10 कर दो", "बस इतना ही, order पढ़कर सुनाइए", "कुछ discount मिलेगा?"], ["Also add 10 Parachute 200 ml", "That's all, read it back", "Can I get a discount?"]);
  return pick(["Parachute 500 ml के 15 भेज दो", "दो पेटी Parachute 200 ml", "10 litre Saffola Gold चाहिए", "पिछली बार माल कम आया था"], ["Send 15 Parachute 500 ml", "2 boxes of Parachute 200 ml", "I need 10 litre Saffola Gold", "My last delivery was short"]);
}
function renderSuggestions(state) {
  $("#suggest", liveEl).innerHTML = "<span>Try saying:</span>" + suggestionsFor(state).map((s) => `<button data-say="${esc(s)}">${esc(s)}</button>`).join("");
}

/* Turns each tool call into one plain sentence. */
function describe(e) {
  const r = e.result, a = e.args || {};
  if (r.status === "NOT_ALLOWED") {
    const why = { identity_not_verified: "Held back: the shop is not confirmed yet", readback_required: "Held the order: it must be read back first", readback_stale: "Order changed, so it must be read back again", readback_same_turn: "Waiting for the shopkeeper to hear the order", empty_cart: "Nothing in the order yet", wrong_party: "Blocked: wrong number" }[r.gate];
    return [["bad", why || "Blocked by a safety rule"]];
  }
  if (r.status === "ERROR") return [["bad", "Something went wrong with that step"]];
  switch (e.name) {
    case "verify_identity": return [a.confirmed === false ? ["bad", "Wrong number: all shop data locked"] : ["ok", "Confirmed this is the right shop"]];
    case "set_language": return [["ok", `Switched to ${LANG[r.language] || r.language}`]];
    case "update_cart": return (r.results || []).map((x) => {
      if (x.status === "OK") return ["ok", x.removed ? "Removed an item" : `Added ${x.qty} × ${x.name}`];
      if (x.status === "STOCK_LIMIT") return ["warn", `Only ${x.max} of ${x.name} in stock, asked for a new quantity`];
      if (x.status === "OUT_OF_STOCK") return ["warn", `${x.name} is out of stock, offered ${(x.alternatives || []).map((y) => y.name).join(" or ") || "no alternative"}`];
      if (x.status === "CREDIT_HOLD") return ["bad", "Shop is on credit hold, no order taken"];
      if (x.reason === "not_requested") return ["bad", `Ignored "${x.said}": the shopkeeper never asked for it`];
      const ask = { unit_box: "Asked how many pieces (boxes are not guessed)", vague_qty: "Asked for an exact number", no_qty: "Asked for the quantity", qty_not_stated: "Asked for the quantity (never assumed)", asr_uncertain: "Did not catch it, asked again", unknown_product: "Product not recognised, asked again" }[x.reason];
      return ["warn", ask || `Asked which one: ${(x.options || []).map((o) => o.name).join(" or ") || "which product"}`];
    });
    case "search_products": return [["ok", "Looked up products and prices"]];
    case "get_recommendations": return [["ok", "Checked what is due for restock"]];
    case "read_back_order": return [["ok", "Read the order back"]];
    case "confirm_order": return [["ok", "Order confirmed and sent to the distributor"]];
    case "schedule_callback": return [["ok", `Booked a callback: ${r.when}`]];
    case "log_complaint": return [["warn", "Logged a complaint for a person to follow up"]];
    case "request_human": return [["warn", "Flagged for a sales representative"]];
    case "set_do_not_call": return [["bad", "Added to the Do-Not-Call list"]];
    case "log_market_insight": return [["ok", "Noted market information"]];
    case "unclear_speech": return [["warn", "Did not catch it, asked again"]];
    case "end_call": return [["ok", "Closed the call"]];
    default: return [["ok", e.name]];
  }
}
function logActivity(e) {
  $("#feed-empty", liveEl).hidden = true;
  const lines = describe(e);
  $("#feed", liveEl).insertAdjacentHTML("afterbegin", lines.map(([tone, text], i) =>
    `<li><span class="mark ${tone === "ok" ? "" : tone}">${icon(tone === "ok" ? "check" : "alert")}</span><div>${esc(text)}${i === 0 ? `<details><summary>Technical detail</summary><pre>${esc(e.name)} ${esc(JSON.stringify({ args: e.args, result: e.result }, null, 1))}</pre></details>` : ""}</div></li>`).join(""));
}

function showResult(state) {
  if (call.ended) return;
  call.ended = true;
  clearInterval(call.timer);
  document.body.classList.remove("on-call");
  stopTalking(true);
  const [label, tone] = OUTCOME[state.outcome] || ["Call ended", "info"];
  const order = state.order;
  const el = $("#result", liveEl);
  el.hidden = false;
  el.innerHTML = `
    <div class="result-head"><span class="result-ico ${tone === "ok" ? "" : tone === "bad" ? "bad" : "warn"}">${icon(tone === "ok" ? "check" : tone === "bad" ? "x" : "clock")}</span>
      <div><h2>${esc(label)}</h2><p class="mute">${order ? `${rs(order.total_value)} sent to ${esc(order.distributor_name)} · reference ${esc(order.oms_ack_id)}` : "The result is saved under Orders & follow-ups."}</p></div></div>
    ${call.slip ? `<div class="slip">${esc(call.slip)}</div><p class="small mute" style="margin-top:6px">Preview of the WhatsApp order slip (simulated)</p>` : ""}
    <div class="row"><button class="btn primary" id="again">${icon("phone")}Call another shop</button><a class="btn" href="#/results">See all results</a></div>`;
  $("#composer", liveEl).hidden = true;
  $("#end", liveEl).hidden = true;
  $("#again", liveEl).onclick = backToSetup;
  setStatus();
}

async function backToSetup() {
  stopAudio();
  call = null;
  liveEl.hidden = true;
  liveEl.innerHTML = "";
  setupEl.hidden = false;
  root.classList.remove("call-live");
  try { await loadShops(); renderShopList(); } catch (e) { toast(e.message, "bad"); }
  if (selected) selectShop(selected);
}

async function endCall() {
  if (!call || call.ended) return;
  stopAudio();
  stopTalking(true);
  try { renderState(await api(`/api/calls/${call.id}/hangup`, {})); }
  catch (e) { toast(e.message, "bad"); }
}

/* ---------- one turn ---------- */
async function consume(response, active) {
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || response.statusText);
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let buffer = "", filled = false;
  const handle = (e) => {
    if (call !== active) return;
    if (e.type === "stt") addMessage("retailer", e.text, e.lang);
    else if (e.type === "stt_unavailable") { mode = "browser"; $("#mode", liveEl).value = mode; toast("Speech recognition failed. Switched to browser voice, please say it again.", "bad"); }
    else if (e.type === "tool_start" && !filled) { filled = true; playFiller(active.lang); }
    else if (e.type === "tool") logActivity(e);
    else if (e.type === "error") toast("The AI had a problem: " + e.message, "bad");
    else if (e.type === "reply") {
      showTyping(false);
      const l = e.latency;
      const ms = l ? (l.stt_ms || 0) + l.llm_ms.reduce((a, b) => a + b, 0) + (l.tts_ms || 0) : 0;
      if (e.slip) active.slip = e.slip;
      addMessage("agent", e.text, e.lang, ms / 1000);
      speak(e.text, e.lang, e.audio);
      renderState(e.state);
    }
  };
  for (;;) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    lines.filter(Boolean).forEach((line) => handle(JSON.parse(line)));
    if (done) break;
  }
}

function setBusy(on) {
  if (!call) return;
  call.busy = on;
  for (const el of $$("#send, #text, #mic, #suggest button", liveEl)) el.disabled = on;
  showTyping(on);
  setStatus();
}

async function runTurn(request) {
  const active = call;
  if (!active || active.busy || active.ended) return;
  setBusy(true);
  try { await consume(await request(active.id), active); }
  catch (e) { toast(e.message, "bad"); }
  if (call === active) setBusy(false);
}

function sendText(text, detected) {
  text = text.trim();
  if (!text || !call || call.busy || call.ended) return;
  stopAudio();
  addMessage("retailer", text, detected);
  runTurn((id) => fetch(`/api/calls/${id}/turn`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, detected, voice: mode === "sarvam" }) }));
}
function sendTyped() {
  const input = $("#text", liveEl);
  if (!input.value.trim() || call?.busy) return;
  sendText(input.value);
  input.value = "";
}

/* ---------- microphone ---------- */
const mic = { active: false, recorder: null, recognition: null, stream: null, discard: false };

function micUi() {
  const button = $("#mic", liveEl);
  if (!button) return;
  button.classList.toggle("rec", mic.active);
  button.innerHTML = icon(mic.active ? "stop" : "mic");
  button.setAttribute("aria-label", mic.active ? "Stop and send" : "Start talking");
  setStatus();
}

async function startTalking() {
  if (!call || call.busy || call.ended || mic.active) return;
  stopAudio();
  mic.active = true;
  mic.discard = false;
  micUi();
  try {
    if (mode === "sarvam") {
      mic.stream ||= await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (!mic.active) return;             // released while the permission prompt was open
      const chunks = [];
      const recorder = new MediaRecorder(mic.stream);
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = () => {
        if (mic.discard) return;
        const blob = new Blob(chunks, { type: recorder.mimeType });
        if (blob.size < 1500) { toast("That was too short. Tap, speak, then tap again."); return; }
        const form = new FormData();
        form.append("file", blob, "turn.webm");
        runTurn((id) => fetch(`/api/calls/${id}/audio`, { method: "POST", body: form }));
      };
      mic.recorder = recorder;
      recorder.start();
    } else {
      const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!Recognition) throw new Error("This browser cannot recognise speech. Use Chrome, or type instead.");
      const recognition = new Recognition();
      const language = call.lang;
      let heard = "";
      recognition.lang = language;
      recognition.continuous = true;
      recognition.onresult = (e) => { heard = [...e.results].map((r) => r[0].transcript).join(" "); };
      recognition.onend = () => { mic.active = false; micUi(); if (!mic.discard) sendText(heard, language); };
      mic.recognition = recognition;
      recognition.start();
    }
  } catch (e) {
    mic.active = false;
    micUi();
    toast("Microphone unavailable: " + e.message, "bad");
  }
}
function stopTalking(discard = false) {
  if (!mic.active) return;
  mic.active = false;
  mic.discard = discard;
  if (mic.recorder?.state === "recording") mic.recorder.stop();
  mic.recorder = null;
  mic.recognition?.stop();
  mic.recognition = null;
  micUi();
}

/* Hold Space to talk, only while a call is on screen and the user is not typing. */
function spaceKey(e) {
  if (e.code !== "Space" || !call || call.ended || root.hidden || document.querySelector(".overlay")) return;
  if (["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName) && e.target.type !== "checkbox") return;
  e.preventDefault();
  if (e.type === "keydown" && !e.repeat) startTalking();
  if (e.type === "keyup") stopTalking();
}

/* ================= view ================= */
let ready;
export default {
  mount(el) {
    root = el;
    el.innerHTML = '<div id="setup"></div><div class="live" id="live" hidden></div>';
    setupEl = $("#setup", el);
    liveEl = $("#live", el);
    el.addEventListener("click", (e) => {
      const shop = e.target.closest("[data-shop]");
      if (shop) selectShop(shop.dataset.shop, shop.classList.contains("demo"));
      const modeButton = e.target.closest("[data-mode]");
      if (modeButton) { mode = modeButton.dataset.mode; renderDetail(); }
      const say = e.target.closest("[data-say]");
      if (say) sendText(say.dataset.say);
      const tab = e.target.closest("[data-tab]");
      if (tab) {
        $$("[data-tab]", liveEl).forEach((b) => b.classList.toggle("on", b === tab));
        for (const id of ["insights", "activity"]) $("#" + id, liveEl).hidden = id !== tab.dataset.tab;
      }
    });
    document.addEventListener("keydown", spaceKey);
    document.addEventListener("keyup", spaceKey);
    ready = loadShops().then(() => { renderSetup(); }).catch((e) => {
      setupEl.innerHTML = emptyState("alert", "Could not load the shops", e.message);
    });
  },
  async show(params) {
    await ready;
    const wanted = params.get("shop");
    if (wanted && call && !call.ended) { toast("Finish the current call first."); return; }
    if (wanted && call?.ended) await backToSetup();
    if (!call && wanted) selectShop(wanted, true);
    else if (!call && !selected) {
      const first = shops.find((s) => s.language === "Hindi" && !s.blocked) || shops[0];
      if (first) selectShop(first.retailer_id);
    }
  },
};
