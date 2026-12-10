"""Tool schemas and implementations. Every business decision is made here or in app/domain."""
from __future__ import annotations

from app.agent import gates
from app.domain import catalog, escalation, i18n, recommender
from app.domain.quantity import parse_quantity, plain_script
from app.store import db

OUTCOMES = ["ORDER_PLACED", "CALLBACK", "DECLINED", "ALREADY_ORDERED_OFFLINE", "ESCALATED",
            "WRONG_PARTY", "DNC", "NO_ORDER_INSIGHT"]
STR, NUM, BOOL = {"type": "string"}, {"type": "number"}, {"type": "boolean"}


def _fn(name, description, props=None, required=()):
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": props or {}, "required": list(required)}}


DECLARATIONS = [
    _fn("verify_identity", "Record whether this is the right shop. Returns the retailer's context card.",
        {"confirmed": BOOL, "evidence": STR}, ["confirmed"]),
    _fn("set_language", "Switch the call language.", {"code": {**STR, "enum": sorted(i18n.STRINGS)}}, ["code"]),
    _fn("update_cart", "Set or remove items. Put every item of the sentence in one call.",
        {"items": {"type": "array", "items": {"type": "object", "properties": {
            "product_text": {**STR, "description": "Product as the retailer said it, incl. pack size, colour or MRP"},
            "qty": {**NUM, "description": "Omit if not clearly stated"},
            "unit": {**STR, "description": "piece, litre, dozen, box ..."},
            "raw_text": {**STR, "description": "The retailer's exact words for this item"},
            "action": {**STR, "enum": ["set", "remove"]},
            "unclear": {**BOOL, "description": "True if you could not clearly make out this item or its quantity"},
            "source": {**STR, "enum": ["retailer_request", "replenishment", "cross_sell", "upsell"]}},
            "required": ["product_text", "raw_text"]}}}, ["items"]),
    _fn("unclear_speech", "Call when the retailer's speech is garbled or fragmentary and you cannot be sure what they said."),
    _fn("search_products", "Look up products, prices, pack sizes and stock.", {"query": STR}, ["query"]),
    _fn("get_recommendations", "Due replenishment and one cross-sell, with reasons."),
    _fn("read_back_order", "Get the exact order summary to say before confirming."),
    _fn("confirm_order", "Place the order. Only after the retailer says yes to the read-back.",
        {"utterance": {**STR, "description": "The retailer's words of agreement"}}, ["utterance"]),
    _fn("schedule_callback", "Record a callback.", {"when": STR}, ["when"]),
    _fn("log_complaint", "Record a complaint for a human to follow up.",
        {"type": {**STR, "description": "wrong_quantity, damaged, late, other"}, "details": STR}, ["type", "details"]),
    _fn("request_human", "Hand over to a sales representative.",
        {"reason": {**STR, "enum": sorted(escalation.RULES)}, "details": STR}, ["reason"]),
    _fn("set_do_not_call", "The retailer does not want to be called again."),
    _fn("log_market_insight", "Record competitor or demand information.", {"text": STR}, ["text"]),
    _fn("end_call", "Close the call with its outcome.", {"outcome": {**STR, "enum": OUTCOMES}}, ["outcome"]),
]

# Calls in one model turn run in this order, one after another.
PRIORITY = {"unclear_speech": 0, "verify_identity": 0, "set_language": 0, "update_cart": 1, "search_products": 1,
            "get_recommendations": 1, "read_back_order": 2, "confirm_order": 3, "schedule_callback": 4,
            "log_complaint": 4, "request_human": 4, "set_do_not_call": 4, "log_market_insight": 4, "end_call": 5}


def _product(s, sku):
    p = s.repo.products[sku]
    return {"sku_id": sku, "name": p.label, "price": p.price, "mrp": p.mrp, "unit": p.unit,
            "stock": s.repo.stock_of(s.retailer.distributor_id, sku)}


def context_card(s) -> dict:
    r = s.retailer
    return {"shop": r.name, "segment": r.segment, "distributor": r.distributor_name, "window": r.window,
            "credit_status": r.credit_status, "preferred_brands": list(r.brands),
            "history": [{"sku_id": h.sku, "name": s.repo.products[h.sku].label, "last_qty": h.last_qty,
                         "days_since": h.days_since} for h in s.repo.history.get(r.id, [])],
            "due": recommender.replenishment(s.repo, r, 3),
            "cross_sell": recommender.cross_sell(s.repo, r, set(s.order.lines)),
            "open_complaints": [c.get("details") for c in db.all_of("complaint", r.id)][:3],
            "callbacks": [c.get("when") for c in db.all_of("callback", r.id)][:3]}


def verify_identity(s, confirmed: bool | None = None, evidence: str = "", **_):
    if isinstance(confirmed, str):
        confirmed = {"true": True, "yes": True, "false": False, "no": False}.get(confirmed.strip().lower())
    if confirmed is None:
        return {"status": "ERROR", "message": "confirmed is required",
                "instruction": "Call verify_identity again with confirmed true or false."}
    if s.outcome == "WRONG_PARTY":
        return {"status": "NOT_ALLOWED", "gate": "wrong_party"}
    if not confirmed:
        s.verified = False
        s.order.lines.clear()
        s.close("WRONG_PARTY")
        s.record("escalation", reason="wrong_party", details=evidence, priority="normal")
        return {"status": "OK", "instruction": "Apologise and end. Share no shop data."}
    s.verified = True
    s.stage = "Discover"
    return {"status": "OK", "context": context_card(s)}


def unclear_speech(s, **_):
    return {"status": "OK", "instruction": s.asr_failed(count_only=True)}


def set_language(s, code: str, **_):
    s.language = i18n.code(code)
    return {"status": "OK", "language": s.language}


def _was_named(s, skus: list[str], suggested: bool) -> bool:
    """Did anyone actually name this product on the call? Stops the model inventing items."""
    wanted = set(skus)
    if wanted & set(s.order.lines):
        return True
    said = lambda role: " . ".join(t["text"] for t in s.transcript if t["role"] == role)
    if wanted & catalog.mentioned(s.repo, said("retailer")):
        return True
    named_now = catalog.mentioned(s.repo, s.last_text)
    # "Haan, woh bhi bhej do" may accept something the agent offered.
    if (suggested or not named_now) and wanted & catalog.mentioned(s.repo, said("agent")):
        return True
    # The product names we know are complete for Latin and Devanagari only; elsewhere, trust the model.
    return not named_now and not plain_script(s.last_text)


def _update_item(s, item: dict, history: set[str]) -> dict:
    text, raw = item.get("product_text", ""), item.get("raw_text", "")
    res = catalog.resolve(s.repo, text, history, item.get("qty"), item.get("unit"))
    if res.status == "NOT_FOUND":
        return {"status": "NEEDS_CLARIFICATION", "reason": "unknown_product", "said": text}
    if item.get("action") == "remove":
        in_cart = [x for x in ([res.sku] if res.sku else res.candidates) if x in s.order.lines]
        if len(in_cart) == 1:
            return s.order.remove(in_cart[0])
        return {"status": "NEEDS_CLARIFICATION", "reason": "which_item_to_remove", "said": text}
    suggested = (item.get("source") or "retailer_request") != "retailer_request"
    if not _was_named(s, [res.sku] if res.sku else res.candidates, suggested):
        return {"status": "REJECTED", "reason": "not_requested", "said": text,
                "instruction": "The shopkeeper never asked for this. It was NOT added. Do not mention it as added."}
    # A box or vague amount is raised before pack ambiguity: neither may be guessed.
    if item.get("unclear"):
        return {"status": "NEEDS_CLARIFICATION", "reason": "asr_uncertain", "said": raw}
    qty = parse_quantity(raw or text, item.get("qty"), item.get("unit"),
                         context=s.last_text, suggested=suggested)
    if qty.status == "CLARIFY" and qty.reason != "no_qty":
        return {"status": "NEEDS_CLARIFICATION", "reason": qty.reason, "said": raw}
    if res.status == "AMBIGUOUS":
        # If only one candidate is already in the cart, "make it 15" refers to it.
        in_cart = [x for x in res.candidates if x in s.order.lines]
        if len(in_cart) != 1 or res.reason != "sku_ambiguous":
            return {"status": "NEEDS_CLARIFICATION", "reason": res.reason, "said": text,
                    "options": [_product(s, x) for x in res.candidates]}
        res = catalog.Resolution("OK", in_cart[0])
    value = res.qty if res.qty is not None else qty.value
    if value is None:
        return {"status": "NEEDS_CLARIFICATION", "reason": "no_qty", "product": _product(s, res.sku)}
    out = s.order.set_line(res.sku, value, item.get("source") or "retailer_request")
    if out["status"] == "CREDIT_HOLD":
        s.record_once("escalation", "credit_hold", reason="credit_hold", priority="high",
                      details="Order blocked by credit hold")
    return out


def update_cart(s, items: list, **_):
    history = s.repo.history_skus(s.retailer.id)
    results = [_update_item(s, item, history) for item in items or []]
    if s.order.lines:
        s.stage = "Build cart"
    statuses = {r["status"] for r in results}
    status = "OK" if statuses == {"OK"} else "PARTIAL" if "OK" in statuses else next(iter(statuses), "OK")
    return {"status": status, "results": results, "cart": s.order.rows(), "total": s.order.total}


def search_products(s, query: str, **_):
    res = catalog.resolve(s.repo, query, set())
    skus = [res.sku] if res.sku else res.candidates
    if not skus:
        words = query.lower().split()
        skus = [p.sku for p in s.repo.products.values()
                if any(w in f"{p.label} {p.category}".lower() for w in words)]
    return {"status": "OK" if skus else "NOT_FOUND", "products": [_product(s, x) for x in skus[:6]]}


def get_recommendations(s, **_):
    s.stage = "Recommend"
    due = [d for d in recommender.replenishment(s.repo, s.retailer) if d["sku_id"] not in s.order.lines]
    return {"status": "OK", "replenishment": due[:3],
            "cross_sell": recommender.cross_sell(s.repo, s.retailer, set(s.order.lines))}


def read_back_order(s, **_):
    if not s.order.lines:
        return {"status": "NOT_ALLOWED", "gate": "empty_cart",
                "instruction": "The order is empty: nothing has been added. Call update_cart first."}
    s.order.mark_read_back(s.turn)
    s.must_say = i18n.read_back(s.language, s.order.rows(), s.order.total)
    s.stage = "Read back"
    return {"status": "OK", "summary": s.must_say, "hash": s.order.read_back_hash}


def confirm_order(s, utterance: str = "", **_):
    if s.placed_order and s.order.confirmed:
        return {"status": "OK", "order_id": s.placed_order["order_id"], "note": "already placed"}
    out = s.order.confirm(s.turn)
    if out["status"] != "OK":
        if out["gate"] in ("readback_required", "readback_stale", "readback_same_turn"):
            out["read_back"] = read_back_order(s).get("summary")
        return out
    order = s.build_order(utterance)
    ack = db.submit_to_oms(order, idempotency_key=f"{s.id}:{s.order.hash()}")
    order["oms_ack_id"] = ack["ack_id"]
    db.put("order", {**order, "lab": s.lab}, s.retailer.id, s.id, id=order["order_id"])
    s.placed_order = order
    s.outcome, s.stage = "ORDER_PLACED", "Confirmed"
    s.must_say = i18n.t(s.language, "done", distributor=s.retailer.distributor_name)
    if "large_order" in order["flags"]:
        s.record("escalation", reason="large_order", priority="low", details=f"Value {order['total_value']}")
    return {"status": "OK", "order_id": order["order_id"], "oms_ack_id": ack["ack_id"],
            "total": order["total_value"], "say": s.must_say}


def schedule_callback(s, when: str, **_):
    s.record("callback", when=when, status="open")
    s.set_outcome("CALLBACK")
    return {"status": "OK", "when": when}


def log_complaint(s, type: str = "other", details: str = "", **_):
    s.record("complaint", type=type, details=details, status="open")
    s.record("escalation", reason="complaint", priority="high", details=details)
    s.set_outcome("ESCALATED")
    return {"status": "OK", "instruction": "Say a person from the distributor will follow up. Do not pitch."}


def request_human(s, reason: str = "human_requested", details: str = "", **_):
    s.record("escalation", reason=reason, priority=escalation.priority(reason), details=details)
    # A discount question does not end the sales conversation.
    if reason in ("human_requested", "anger"):
        s.set_outcome("ESCALATED")
    return {"status": "OK", "instruction": "Say a sales representative will call back. Promise nothing else."}


def set_do_not_call(s, **_):
    s.record("dnc", status="open")
    s.order.lines.clear()
    s.close("DNC")
    return {"status": "OK"}


def log_market_insight(s, text: str, **_):
    s.record("insight", text=text)
    s.insight = True
    return {"status": "OK"}


def end_call(s, outcome: str, **_):
    if outcome not in OUTCOMES:
        return {"status": "ERROR", "message": "unknown outcome"}
    if outcome == "ORDER_PLACED" and not s.placed_order:
        return {"status": "NOT_ALLOWED", "gate": "no_confirmed_order"}
    s.close(outcome)
    return {"status": "OK", "outcome": s.outcome}


IMPL = {d["name"]: globals()[d["name"]] for d in DECLARATIONS}


def execute(s, name: str, args: dict) -> dict:
    fn = IMPL.get(name)
    if not fn:
        return {"status": "ERROR", "message": f"unknown tool {name}"}
    blocked = gates.check(s, name)
    if blocked:
        out = {"status": "NOT_ALLOWED", "gate": blocked}
        if blocked == "identity_not_verified":
            out["instruction"] = ("Nothing happened. If the shopkeeper has confirmed who they are, call "
                                  "verify_identity with confirmed=true, then call this again.")
        return out
    try:
        return fn(s, **(args or {}))
    except (TypeError, KeyError, ValueError, AttributeError) as e:
        return {"status": "ERROR", "message": f"bad arguments: {e}"}
