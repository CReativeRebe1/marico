"""HTTP API and static pages."""
from __future__ import annotations

import csv
import io
import json
import mimetypes
import queue
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import business, config
from app.agent.engine import CallSession, DncBlocked
from app.agent.llm import make_llm
from app.data.loader import load_repo
from app.domain import call_planner, escalation, i18n, recommender
from app.sim import scenario_runner
from app.sim.scenarios import BY_ID, SCENARIOS
from app.store import db
from app.voice import sarvam

# Some Windows registries map .js to text/plain, which stops the browser loading ES modules.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")

MAX_SESSIONS = 200
MAX_AUDIO_BYTES = 5_000_000
sessions: OrderedDict[str, CallSession] = OrderedDict()
_llm = None

SLIP = {"en-IN": ("Order slip", "Total", "Reply 1 to modify"),
        "hi-IN": ("ऑर्डर पर्ची", "कुल", "बदलने के लिए 1 भेजें"),
        "mr-IN": ("ऑर्डर पावती", "एकूण", "बदलण्यासाठी 1 पाठवा"),
        "gu-IN": ("ઓર્ડર સ્લિપ", "કુલ", "બદલવા માટે 1 મોકલો"),
        "ta-IN": ("ஆர்டர் சீட்டு", "மொத்தம்", "மாற்ற 1 அனுப்பவும்"),
        "te-IN": ("ఆర్డర్ స్లిప్", "మొత్తం", "మార్చడానికి 1 పంపండి"),
        "kn-IN": ("ಆರ್ಡರ್ ಚೀಟಿ", "ಒಟ್ಟು", "ಬದಲಿಸಲು 1 ಕಳುಹಿಸಿ"),
        "ml-IN": ("ഓർഡർ സ്ലിപ്പ്", "ആകെ", "മാറ്റാൻ 1 അയയ്ക്കുക"),
        "bn-IN": ("অর্ডার স্লিপ", "মোট", "বদলাতে 1 পাঠান"),
        "od-IN": ("ଅର୍ଡର ସ୍ଲିପ୍", "ମୋଟ", "ବଦଳାଇବାକୁ 1 ପଠାନ୍ତୁ"),
        "as-IN": ("অৰ্ডাৰ স্লিপ", "মুঠ", "সলনি কৰিবলৈ 1 পঠিয়াওক")}


def get_llm():
    global _llm
    if _llm is None:
        _llm = make_llm()
    return _llm


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_repo()
    threading.Thread(target=sarvam.render_fillers, daemon=True).start()
    yield


app = FastAPI(title="Marico Saathi", lifespan=lifespan)


class StartCall(BaseModel):
    retailer_id: str
    override_dnc: bool = False
    voice: bool = False


class Turn(BaseModel):
    text: str
    detected: str | None = None
    voice: bool = False


def slip(order: dict) -> str:
    title, total, modify = SLIP.get(order["language"], SLIP["en-IN"])
    lines = [f"{title} {order['order_id']}", f"{order['distributor_name']} → {order['retailer_name']}", ""]
    lines += [f"{x['qty_units']} × {x['name']} {x['pack']}  ₹{i18n.money(x['line_value'])}" for x in order["lines"]]
    return "\n".join(lines + ["", f"{total}: ₹{i18n.money(order['total_value'])}", modify])


def session_or_404(call_id: str) -> CallSession:
    s = sessions.get(call_id)
    if not s:
        raise HTTPException(404, "Call not found. Start a new call.")
    return s


@app.get("/api/config")
def get_config():
    gemini = config.LLM_PROVIDER == "gemini"
    return {"llm": bool(config.GEMINI_API_KEY if gemini else config.SARVAM_LLM_API_KEY),
            "provider": config.LLM_PROVIDER,
            "model": config.GEMINI_MODEL if gemini else config.SARVAM_LLM_MODEL,
            "sarvam": sarvam.enabled()}


@app.get("/api/planner")
def planner():
    repo = load_repo()
    out = call_planner.plan(repo, db.retailers_with("complaint"), db.retailers_with("dnc"))
    out["escalation_rules"] = [{"reason": k, "when": v[0], "priority": v[1]} for k, v in escalation.RULES.items()]
    return out


@app.get("/api/retailers/{retailer_id}")
def retailer(retailer_id: str):
    repo = load_repo()
    r = repo.retailers.get(retailer_id)
    if not r:
        raise HTTPException(404, "Unknown retailer")
    profile = {"id": r.id, "name": r.name, "city": r.city, "state": r.state, "language": r.language,
               "segment": r.segment, "window": r.window, "distributor": r.distributor_name,
               "dnc": r.dnc or r.id in db.retailers_with("dnc"), "credit_hold": r.credit_status != "CLEAR"}
    return {"retailer": profile, "recommendations": recommender.replenishment(repo, r, 5),
            "cross_sell": recommender.cross_sell(repo, r, set())}


@app.get("/api/business")
def business_case():
    return business.case(load_repo())


@app.get("/api/data-quality")
def data_quality():
    return load_repo().quality_report()


@app.post("/api/calls")
def start_call(body: StartCall):
    repo = load_repo()
    if body.retailer_id not in repo.retailers:
        raise HTTPException(404, "Unknown retailer")
    try:
        s = CallSession(repo, body.retailer_id, get_llm(), override_dnc=body.override_dnc)
    except DncBlocked:
        raise HTTPException(409, "DNC: this retailer is flagged Do-Not-Call.")
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    sessions[s.id] = s
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    audio = sarvam.tts(s.greeting, s.language) if body.voice else None
    return {"call_id": s.id, "greeting": s.greeting, "lang": s.language,
            "audio": audio and audio["audio"], "state": s.snapshot()}


def _run_turn(s: CallSession, produce) -> StreamingResponse:
    """Run the turn on its own thread so a dropped connection cannot leave it half done."""
    if not s.lock.acquire(blocking=False):
        raise HTTPException(409, "The previous turn is still running.")
    events: queue.Queue = queue.Queue()

    def work():
        try:
            for event in produce():
                events.put(event)
        except Exception as e:
            events.put({"type": "error", "message": f"{type(e).__name__}: {e}"})
        finally:
            s.lock.release()
            events.put(None)

    threading.Thread(target=work, daemon=True).start()

    def stream():
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")


def _agent_events(s: CallSession, text: str, detected: str | None, voice: bool, stt_ms: int | None = None):
    for event in s.turn_events(text, detected):
        if event["type"] != "reply":
            yield event
            continue
        if event["state"]["order"]:
            event["slip"] = slip(event["state"]["order"])
        audio = sarvam.tts(event["text"], event["lang"]) if voice else None
        event["audio"] = audio and audio["audio"]
        event["latency"] = {"stt_ms": stt_ms, "llm_ms": event.pop("llm_ms"), "tts_ms": audio and audio["ms"]}
        yield event


@app.post("/api/calls/{call_id}/turn")
def turn(call_id: str, body: Turn):
    s = session_or_404(call_id)
    text = body.text.strip()[:1000]
    if not text:
        raise HTTPException(422, "Empty message")
    return _run_turn(s, lambda: _agent_events(s, text, body.detected, body.voice))


@app.post("/api/calls/{call_id}/audio")
def audio_turn(call_id: str, file: UploadFile = File(...)):
    s = session_or_404(call_id)
    data = file.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording too long")
    name, kind = file.filename or "turn.webm", file.content_type or "audio/webm"

    def produce():
        heard = sarvam.stt(data, name, kind)
        if heard is None:
            yield {"type": "stt_unavailable"}
            return
        if not heard["transcript"]:
            reply = s.asr_failed()
            audio = sarvam.tts(reply, s.language)
            yield {"type": "reply", "text": reply, "lang": s.language, "audio": audio and audio["audio"],
                   "state": s.snapshot(), "latency": {"stt_ms": heard["ms"], "llm_ms": [], "tts_ms": None}}
            return
        yield {"type": "stt", "text": heard["transcript"], "lang": heard["language"]}
        yield from _agent_events(s, heard["transcript"], heard["language"], True, heard["ms"])

    return _run_turn(s, produce)


@app.post("/api/calls/{call_id}/hangup")
def hangup(call_id: str):
    s = session_or_404(call_id)
    with s.lock:
        if not s.ended:
            s.close(s.outcome or ("NO_ORDER_INSIGHT" if s.insight else "DECLINED"))
            s.save()
    return s.snapshot()


class Gloss(BaseModel):
    text: str


@app.post("/api/gloss")
def gloss(body: Gloss):
    """English gloss for the transcript. Best effort: failures return nothing."""
    try:
        chat = get_llm().new_chat("Translate the phone-call line into plain English. Output only the translation.", [])
        return {"english": chat.send_user(body.text[:600]).text}
    except Exception:
        return {"english": None}


@app.get("/api/outcomes")
def outcomes():
    orders = db.all_of("order")
    for o in orders:
        o["slip"] = slip(o)
    calls = [{k: c.get(k) for k in ("id", "retailer_id", "retailer_name", "outcome", "language", "turn", "created_at")}
             for c in db.all_of("call")]
    return {"orders": orders, "calls": calls,
            **{k + "s": db.all_of(k) for k in ("callback", "complaint", "escalation", "dnc", "insight", "audit")}}


@app.get("/api/orders.csv")
def orders_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["order_id", "call_id", "retailer_id", "distributor_id", "sku_id", "name", "pack", "qty_units",
                "unit_price", "line_value", "source", "oms_ack_id", "created_at"])
    for o in db.all_of("order"):
        for x in o["lines"]:
            w.writerow([o["order_id"], o["call_id"], o["retailer_id"], o["distributor_id"], x["sku_id"], x["name"],
                        x["pack"], x["qty_units"], x["unit_price"], x["line_value"], x["source"],
                        o.get("oms_ack_id"), o["created_at"]])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=orders.csv"})


@app.post("/api/oms/orders")
def oms_orders(order: dict, idempotency_key: str = Header(..., alias="Idempotency-Key")):
    if not order.get("order_id") or not order.get("lines"):
        raise HTTPException(422, "order_id and lines are required")
    return db.submit_to_oms(order, idempotency_key)


lab_state = {"running": False, "current": None, "queued": []}
lab_lock = threading.Lock()


class LabRun(BaseModel):
    ids: list[str] = []


@app.get("/api/lab")
def lab():
    card = scenario_runner.load_scorecard()["results"]
    return {**lab_state, "scenarios": [{"id": s.id, "title": s.title, "persona": s.persona,
                                        "result": card.get(s.id)} for s in SCENARIOS]}


@app.post("/api/lab/run")
def lab_run(body: LabRun):
    chosen = [BY_ID[i] for i in body.ids if i in BY_ID] or SCENARIOS
    try:
        llm = get_llm()
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    with lab_lock:
        if lab_state["running"]:
            raise HTTPException(409, "A run is already in progress.")
        lab_state.update(running=True, queued=[s.id for s in chosen])

    def work():
        try:
            for sc in chosen:
                lab_state["current"] = sc.id
                scenario_runner.save_result(scenario_runner.run_one(sc, llm))
                lab_state["queued"] = lab_state["queued"][1:]
        finally:
            lab_state.update(running=False, current=None, queued=[])

    threading.Thread(target=work, daemon=True).start()
    return {"started": len(chosen)}


app.mount("/", StaticFiles(directory=config.WEB_DIR, html=True), name="web")
