"""Commercial, scale and roadmap content. The Business Case page and the deck both read from here."""
from __future__ import annotations

from statistics import median

from app.data.loader import Repo

# Every value is an editable ASSUMPTION unless the label says otherwise. None is a vendor quote.
ASSUMPTIONS = [
    {"key": "outlets", "label": "Outlets covered by Saathi", "value": 100000},
    {"key": "calls_per_month", "label": "Connected calls per outlet per month", "value": 2},
    {"key": "conversion", "label": "Order conversion of connected calls (%) · vendor POC reported about 12", "value": 12},
    {"key": "aov", "label": "Average order value (₹) · default is the synthetic data median", "value": 0},
    {"key": "incrementality", "label": "Share of orders that would otherwise be lost (%)", "value": 40},
    {"key": "minutes", "label": "Minutes per connected call", "value": 2.5},
    {"key": "ai_cost_min", "label": "AI cost per minute: telephony, STT, TTS, LLM (₹)", "value": 3.5},
    {"key": "human_salary", "label": "Telecaller cost per month, loaded (₹)", "value": 25000},
    {"key": "human_calls_day", "label": "Telecaller connected calls per day", "value": 80},
]


def assumptions(repo: Repo) -> list[dict]:
    aov = round(median(r.typical_order_value for r in repo.retailers.values()))
    return [{**a, "value": aov} if a["key"] == "aov" else dict(a) for a in ASSUMPTIONS]


def impact(v: dict) -> dict:
    """Monthly figures. web/business.html mirrors these formulas."""
    calls = v["outlets"] * v["calls_per_month"]
    orders = calls * v["conversion"] / 100
    sales = orders * v["aov"]
    ai_cost = calls * v["minutes"] * v["ai_cost_min"]
    human_per_call = v["human_salary"] / (v["human_calls_day"] * 25)
    return {"calls": calls, "orders": orders, "order_value": sales,
            "incremental_sales": sales * v["incrementality"] / 100, "ai_cost": ai_cost,
            "ai_cost_per_call": v["minutes"] * v["ai_cost_min"], "human_cost_per_call": human_per_call,
            "ai_cost_per_order": ai_cost / orders if orders else 0,
            "human_cost_same_calls": calls * human_per_call,
            "cost_pct_of_order_value": 100 * ai_cost / sales if sales else 0}


def sizing(calls: int = 500_000, minutes: float = 2.5, peak_share: float = 0.4, peak_hours: float = 2,
           burst: float = 1.3, answer_low: float = 0.55, answer_high: float = 0.65) -> dict:
    concurrent = calls * minutes * peak_share / (peak_hours * 60)
    return {"connected_calls_per_day": calls, "minutes_per_day": calls * minutes,
            "avg_peak_concurrency": round(concurrent), "burst_concurrency": round(concurrent * burst),
            "connected_per_second_peak": round(calls * peak_share / (peak_hours * 3600)),
            "dials_per_day": [round(calls / answer_high), round(calls / answer_low)],
            "dials_per_second_peak": round(calls / answer_low * peak_share / (peak_hours * 3600))}


FRAMING = ("Marico Saathi is an AI order-taking layer for Project SETU's expanded reach. It covers missed beats "
           "and long-tail outlets, and it adds to the field force; it does not replace it.")

EVIDENCE = [
    {"claim": "Marico management (Nov 2026): SETU phase 1 about 70% complete, direct distribution up more than 1.5x, "
              "1-2% extra structural growth; SETU 2.0 to use technology and AI-enabled execution.",
     "source": "https://www.multibagg.ai/market-pulse/articles/marico-setu-structural-growth-india-concall-cmw4wn5x5001n2bmv1b7iz4r1",
     "note": "Secondary report of the earnings call"},
    {"claim": "Bizom x SquadStack voice-AI proof of concept: 14,000+ outlets dialled, 88% connected, 1,500+ orders "
              "worth ₹16 lakh in one month, 12.2% outlet conversion.",
     "source": "https://cxotoday.com/media-coverage/bizom-partners-with-squadstack-ai-to-bring-voice-ai-ordering-to-indias-kirana-stores/",
     "note": "Vendor-announced, OTC healthcare brand, not audited"},
]

ARCHITECTURE = [
    ("Campaign orchestrator", "Kafka or Pub/Sub; planner priority, calling windows, retry and opt-out rules"),
    ("Telephony", "SIP trunks from Indian providers; answering-machine and caller-tune detection before any AI spend"),
    ("Media pipeline", "LiveKit or Pipecat on Kubernetes; streaming audio, barge-in"),
    ("Speech", "Streaming Indic STT and TTS; self-hosted models once volume justifies it"),
    ("Conversation", "Flash-class LLM with context caching; tools only, no business decisions"),
    ("Decision services", "Catalogue, quantity, stock, credit, recommendation: deterministic and tested (this prototype)"),
    ("Data", "Redis for live sessions, Postgres for orders, warehouse for analytics"),
    ("DMS integration", "Stock, credit and outstanding check, idempotent order push, delivery status"),
    ("Quality", "LLM-judge review of every call, human sampling, dashboards and alerting"),
]

COMPLIANCE = [
    "Treat calls as promotional (140-series) until counsel confirms otherwise. We could not confirm that an FMCG "
    "company may use the 1600/1601 service series.",
    "Declare auto-dialled and AI-voice campaigns and their numbers to the telecom provider before launch.",
    "TCCCPR Third Amendment (reported dated 18 Sep 2026, commencement unconfirmed) reportedly acts on 3 unique "
    "complaints in 10 days for AI-flagged numbers. Check the gazette text before the pilot.",
    "Recorded onboarding consent, recording disclosure and purpose limits under DPDP; instant opt-out across all numbers.",
    "Done in the prototype: every greeting says the call is automated and recorded, in the retailer's language.",
]

ROADMAP = [
    ("Pilot · 8 weeks", "1 distributor, Hindi plus 1 South Indian language, A/B against human calling",
     "Connect rate, conversion, order value, lines per order, cost per order, complaint rate"),
    ("Regional · 6 months", "10-20 distributors, all dataset languages, live DMS integration",
     "Incremental sales per outlet, order accuracy, escalation rate"),
    ("National · 12 months+", "Campaign orchestrator, self-hosted speech, SETU 2.0 dashboards",
     "Coverage, cost to serve, retention, field-force time freed"),
]

RISKS = [
    ("Mis-captured orders", "Code-level read-back and confirmation gate; order slip with a modify reply"),
    ("Retailer annoyance or spam flags", "Calling windows, attempt caps, instant opt-out, complaint monitoring"),
    ("Channel conflict with field reps", "Call only missed beats and long tail; credit orders to the rep's territory"),
    ("Noisy shops and dialects", "Keyterm biasing, clarify twice then hand to a person, DTMF fallback"),
    ("Stale stock or credit data", "Check at confirmation time against the DMS; never promise delivery dates"),
    ("Vendor or model outage", "Provider fallback; queue the callback instead of dropping the outlet"),
]


def case(repo: Repo) -> dict:
    values = assumptions(repo)
    return {"framing": FRAMING, "assumptions": values, "impact": impact({a["key"]: a["value"] for a in values}),
            "sizing": sizing(), "evidence": EVIDENCE, "architecture": ARCHITECTURE, "compliance": COMPLIANCE,
            "roadmap": ROADMAP, "risks": RISKS}
