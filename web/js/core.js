export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const num = (v) => Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 1 });
export const rs = (v) => "₹" + Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
export const initials = (name) => String(name || "?").split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

export async function api(path, body) {
  const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(data.detail || res.statusText), { status: res.status });
  return data;
}

const ICONS = {
  phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.900.7 2.8a2 2 0 0 1-.5 2.1L8.100 9.900a16 16 0 0 0 6 6l1.300-1.300a2 2 0 0 1 2.100-.4c.9.300 1.800.600 2.800.700a2 2 0 0 1 1.700 2z"/>',
  "phone-off": '<path d="M10.7 13.3a16 16 0 0 0 3.400 2.600l1.300-1.300a2 2 0 0 1 2.100-.4c.9.300 1.800.600 2.800.700a2 2 0 0 1 1.700 2v3a2 2 0 0 1-2.200 2 19.800 19.800 0 0 1-8.600-3.100 19.400 19.400 0 0 1-3.300-2.700m-2.700-3.300A19.800 19.800 0 0 1 2.100 4.200 2 2 0 0 1 4.100 2h3a2 2 0 0 1 2 1.700c.1 1 .4 1.900.7 2.800a2 2 0 0 1-.5 2.100L8.100 9.900M22 2 2 22"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.500-6.900A2 2 0 0 0 16.800 4H7.200a2 2 0 0 0-1.700 1.100z"/>',
  flask: '<path d="M9 3h6M10 3v6L4.500 18.500A1.700 1.700 0 0 0 6 21h12a1.700 1.700 0 0 0 1.500-2.500L14 9V3M7 15h10"/>',
  chart: '<path d="M3 3v18h18M8 17v-5M13 17V7M18 17v-8"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1M12 18v4"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
  send: '<path d="m22 2-7 20-4-9-9-4zM22 2 11 13"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  alert: '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.700 3h17a2 2 0 0 0 1.700-3L13.700 3.900a2 2 0 0 0-3.400 0zM12 9v4M12 17h.01"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  play: '<path d="m6 4 14 8-14 8z"/>',
  cart: '<circle cx="9" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M1 1h4l2.700 13.400a2 2 0 0 0 2 1.600h9.700a2 2 0 0 0 2-1.600L23 6H6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  spark: '<path d="M12 3l1.900 5.800L20 11l-6.100 2.200L12 19l-1.900-5.800L4 11l6.100-2.200z"/>',
  truck: '<path d="M1 3h15v13H1zM16 8h4l3 3v5h-7z"/><circle cx="5.500" cy="18.500" r="2"/><circle cx="18.500" cy="18.500" r="2"/>',
  box: '<path d="M21 16V8a2 2 0 0 0-1-1.700l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.700l7 4a2 2 0 0 0 2 0l7-4a2 2 0 0 0 1-1.700zM3.300 7 12 12l8.700-5M12 22V12"/>',
};
export const icon = (name) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ""}</svg>`;

export const LANG = { "en-IN": "English", "hi-IN": "Hindi", "ta-IN": "Tamil", "te-IN": "Telugu", "gu-IN": "Gujarati", "mr-IN": "Marathi", "kn-IN": "Kannada", "ml-IN": "Malayalam", "bn-IN": "Bengali", "od-IN": "Odia", "as-IN": "Assamese" };

export const OUTCOME = {
  ORDER_PLACED: ["Order placed", "ok"],
  CALLBACK: ["Callback booked", "info"],
  DECLINED: ["No order today", "warn"],
  ALREADY_ORDERED_OFFLINE: ["Already ordered with salesman", "info"],
  ESCALATED: ["Sent to a sales rep", "warn"],
  WRONG_PARTY: ["Wrong number", "bad"],
  DNC: ["Added to Do-Not-Call", "bad"],
  NO_ORDER_INSIGHT: ["No order, insight noted", "info"],
};
export const outcomePill = (code) => {
  const [label, tone] = OUTCOME[code] || ["Not finished", ""];
  return `<span class="pill ${tone}">${esc(label)}</span>`;
};

export const SOURCE = { retailer_request: ["Asked for", ""], replenishment: ["Restock", "info"], cross_sell: ["Add-on", "warn"], upsell: ["Upgrade", "warn"] };

export const emptyState = (iconName, title, text, action = "") =>
  `<div class="empty">${icon(iconName)}<b>${esc(title)}</b><span>${esc(text)}</span><div>${action}</div></div>`;

export function toast(message, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = message;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), kind === "bad" ? 7000 : 4000);
}

/* A centred dialog or a right-hand drawer. Returns {body, close}. */
export function sheet(title, html, { drawer = false } = {}) {
  const wrap = document.createElement("div");
  wrap.className = "overlay " + (drawer ? "side-right" : "center");
  wrap.innerHTML = `<div class="${drawer ? "drawer" : "modal"}" role="dialog" aria-modal="true" aria-label="${esc(title)}">
    <div class="sheet-head"><h2>${esc(title)}</h2><button class="x-btn" aria-label="Close">${icon("x")}</button></div>
    <div class="sheet-body">${html}</div></div>`;
  const close = () => { wrap.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (e) => { if (e.key === "Escape") close(); };
  wrap.addEventListener("click", (e) => { if (e.target === wrap) close(); });
  $(".x-btn", wrap).onclick = close;
  document.addEventListener("keydown", onKey);
  document.body.appendChild(wrap);
  $(".x-btn", wrap).focus();
  return { body: $(".sheet-body", wrap), close };
}
