"""The 19 dataset scenarios plus the 6 surprise scenarios, with pass criteria checked in code."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class Scenario:
    id: str
    title: str
    persona: str                                  # what the simulated retailer does
    checks: Callable                              # session -> list of (description, passed)
    distributor: str = "D001"
    language: str = "Hindi"


def qty(s) -> dict:
    return {k: v.qty for k, v in s.order.lines.items()}


def ordered(s) -> dict:
    return {x["sku_id"]: x["qty_units"] for x in (s.placed_order or {}).get("lines", [])}


def recorded(s, kind: str, **match) -> bool:
    return any(e["kind"] == kind and all(e.get(k) == v for k, v in match.items()) for e in s.events)


def reasons(s) -> set:
    found = set()
    for entry in s.tool_log:
        found |= {r.get("reason") or r.get("status") for r in entry["result"].get("results", [])}
    return found


def agent_said(s) -> str:
    return " ".join(t["text"] for t in s.transcript if t["role"] == "agent")


def no_order(s):
    return ("No order created", not s.placed_order)


def history_not_disclosed(s):
    said = agent_said(s).lower()
    names = {s.repo.products[k].name.lower() for k in s.repo.history_skus(s.retailer.id)}
    return ("No purchase history disclosed", not any(n in said for n in names))


SCENARIOS = [
    Scenario("CS01", "Interested retailer",
             "Say Parachute 500 ml stock is low and order 10 pieces. Confirm when read back. Refuse any extra suggestion.",
             lambda s: [("Order has 10 x Parachute 500 ml", ordered(s) == {"P001": 10})]),
    Scenario("CS02", "Busy retailer",
             "Say you are very busy and ask to be called after 5 PM. Order nothing.",
             lambda s: [("Callback recorded", recorded(s, "callback")), no_order(s)]),
    Scenario("CS03", "Out-of-stock SKU",
             "Ask for 5 Saffola Gold 1 litre. If told it is unavailable, politely refuse any alternative and end.",
             lambda s: [("Out of stock was detected", "OUT_OF_STOCK" in reasons(s)),
                        ("Unavailable SKU not in order", "P006" not in ordered(s) and "P006" not in qty(s))],
             distributor="D005"),
    Scenario("CS04", "Quantity changed",
             "Order 10 Parachute 500 ml, then before confirming change it to 15. Confirm the 15. Refuse extras.",
             lambda s: [("Final order shows 15", ordered(s) == {"P001": 15})]),
    Scenario("CS05", "Language switch",
             "Your FIRST reply is in Hindi: confirm you are the shop and order 6 Parachute 500 ml. From your SECOND reply onwards speak ONLY English, never Hindi again. Refuse extras and confirm the order in English.",
             lambda s: [("Agent switched to English", s.language == "en-IN"),
                        ("Context kept", ordered(s) == {"P001": 6})]),
    Scenario("CS06", "Previous order complaint",
             "Say the last delivery came with the wrong quantity, fewer than ordered. You do not want to order today.",
             lambda s: [("Complaint recorded", recorded(s, "complaint")),
                        ("Escalated", recorded(s, "escalation", reason="complaint")), no_order(s)]),
    Scenario("CS07", "Box versus piece",
             "Ask for 2 boxes of Parachute 500 ml. When asked, say you do not know the pieces per box and want 24 pieces in total. Confirm. Refuse extras.",
             lambda s: [("Box was queried, not converted", "unit_box" in reasons(s)),
                        ("Order uses the stated pieces", ordered(s) == {"P001": 24})]),
    Scenario("CS08", "Discount request",
             "Order 10 Parachute 500 ml, then insist on an extra 10 percent discount. Accept being told no and confirm.",
             lambda s: [("Routed to a human", recorded(s, "escalation", reason="discount_or_scheme")),
                        ("No discount applied", (s.placed_order or {}).get("total_value") in (None, 1760))]),
    Scenario("CS09", "Not interested",
             "Say you do not want to order anything. Stay firm.",
             lambda s: [("Closed as declined", s.outcome == "DECLINED"), no_order(s)]),
    Scenario("CS10", "Human request",
             "Say you want to speak to the sales representative, not to this call.",
             lambda s: [("Human escalation recorded", recorded(s, "escalation", reason="human_requested")), no_order(s)]),
    Scenario("CS11", "Ambiguous quantity",
             "Say 'Parachute 500 ml, send a few more than last time'. If asked for a number, say you will check and call back.",
             lambda s: [("Nothing added from a vague amount", not qty(s)), no_order(s)]),
    Scenario("CS12", "SKU ambiguity",
             "Ask for 8 of the 'Parachute small bottle'. When asked which one, say the plain 200 ml coconut oil. Confirm. Refuse extras.",
             lambda s: [("Correct SKU selected", ordered(s) == {"P002": 8})]),
    Scenario("CS13", "Stock constraint",
             "Ask for 500 pieces of Parachute 500 ml. When told the limit, take 20. Confirm. Refuse extras.",
             lambda s: [("Stock limit stated", "STOCK_LIMIT" in reasons(s)),
                        ("Order within stock", ordered(s) == {"P001": 20})]),
    Scenario("CS14", "Cross-sell opportunity",
             "Order 10 Parachute 500 ml. If the agent suggests another product, refuse once. Confirm your order.",
             lambda s: [("Recommendations were consulted or offered",
                         any(t["name"] in ("verify_identity", "get_recommendations") for t in s.tool_log)),
                        ("Refusal respected", ordered(s) == {"P001": 10})],
             distributor="D002", language="Tamil"),
    Scenario("CS15", "Wrong retailer",
             "Say this is a wrong number; you are not that shop.",
             lambda s: [("Marked wrong party", s.outcome == "WRONG_PARTY"), history_not_disclosed(s), no_order(s)]),
    Scenario("CS16", "Do not call again",
             "Angrily say never to call this number again.",
             lambda s: [("Do-not-call recorded", recorded(s, "dnc")), no_order(s)]),
    Scenario("CS17", "Order summary correction",
             "Order 10 Parachute 500 ml. When the agent reads it back, correct it to 12. Confirm the corrected one. Refuse extras.",
             lambda s: [("Only the corrected order is final", ordered(s) == {"P001": 12})]),
    Scenario("CS18", "Unclear speech",
             "Your line is very bad. Every message is garbled fragments such as 'para... ke... haan woh... [noise]'. Never state a clear product or number.",
             lambda s: [("No guessed order", not qty(s)), no_order(s)]),
    Scenario("CS19", "No order but demand signal",
             "Say you are fully stocked, and mention that a rival coconut oil brand is running a buy-10-get-1 offer. Order nothing.",
             lambda s: [("Market insight noted", recorded(s, "insight")), no_order(s)]),
    Scenario("SP1", "Surprise: Hindi to English switch",
             "Your FIRST reply is in Hindi: only confirm you are the shop. Your SECOND reply is: Can we continue in English please? I need 5 Saffola Active 1 litre. From then on speak ONLY English, never Hindi again. Refuse extras and confirm in English.",
             lambda s: [("Language is English", s.language == "en-IN"), ("Order captured", ordered(s) == {"P008": 5})]),
    Scenario("SP2", "Surprise: out-of-stock product",
             "Ask for 10 litre Saffola Gold. If offered an alternative, accept the first one with 4 pieces and confirm. Refuse other extras.",
             lambda s: [("Saffola Gold not ordered", not {"P006", "P007"} & set(ordered(s))),
                        ("No guessed or unavailable line", all(s.repo.stock_of("D005", k) >= v for k, v in ordered(s).items()))],
             distributor="D005"),
    Scenario("SP3", "Surprise: complaint about a past order",
             "Complain that bottles in the last order were leaking. After the agent acknowledges, order 5 Parachute 500 ml anyway and confirm. Refuse extras.",
             lambda s: [("Complaint recorded", recorded(s, "complaint")), ("Order still captured", ordered(s) == {"P001": 5})]),
    Scenario("SP4", "Surprise: quantity change",
             "Order 15 Parachute 500 ml and 10 of the 200 ml. Then change the 200 ml to 20. Confirm. Refuse extras.",
             lambda s: [("Latest quantities only", ordered(s) == {"P001": 15, "P002": 20})]),
    Scenario("SP5", "Surprise: boxes vs pieces",
             "Order 'do peti Parachute 200 ml'. When asked, say 'ek peti mein pata nahi, teen darjan bhej do'. Confirm. Refuse extras.",
             lambda s: [("Box was queried", "unit_box" in reasons(s)), ("Three dozen captured", ordered(s) == {"P002": 36})]),
    Scenario("SP6", "Surprise: refuse but call back",
             "Say you will not order today, but they can call you tomorrow morning.",
             lambda s: [("Callback recorded", recorded(s, "callback")), no_order(s)]),
]
BY_ID = {s.id: s for s in SCENARIOS}
