"""When to call: who first, in which slot, and who must not be dialled."""
from __future__ import annotations

from collections import Counter

from app.data.loader import Repo, Retailer
from app.domain import recommender

SEGMENT_WEIGHT = {"high": 1.3, "medium": 1.0, "low": 0.8, "rural / semi-urban": 0.8}
MAX_ATTEMPTS_PER_DAY = 2


def score(repo: Repo, r: Retailer) -> dict:
    due = recommender.replenishment(repo, r)
    value = sum(d["value"] for d in due)
    history = repo.history.get(r.id, [])
    days = min((h.days_since for h in history), default=0)
    recency = min(days / max(r.freq_days, 1), 3.0)
    available = (sum(not d["substitute_for"] for d in due) / len(due)) if due else 0
    weight = SEGMENT_WEIGHT.get(r.segment.lower(), 1.0)
    return {"retailer_id": r.id, "name": r.name, "city": r.city, "language": r.language,
            "segment": r.segment, "window": r.window, "distributor_id": r.distributor_id,
            "due_value": round(value), "due_skus": len(due), "days_since_order": days,
            "priority": round(value * recency * weight * available)}


def _slot(window: str, load: Counter) -> str:
    """Least-loaded half hour inside the preferred window."""
    start, end = (int(x.split(":")[0]) * 60 + int(x.split(":")[1]) for x in window.split("-"))
    slots = [f"{m // 60:02d}:{m % 60:02d}" for m in range(start, end, 30)]
    best = min(slots, key=lambda s: (load[s], s))
    load[best] += 1
    return best


def plan(repo: Repo, open_complaints: set[str] = frozenset(), dnc: set[str] = frozenset()) -> dict:
    queue, excluded = [], []
    for r in repo.retailers.values():
        why = ("Do-Not-Call" if r.dnc or r.id in dnc else
               "Open complaint: a person calls" if r.id in open_complaints else
               "Credit hold" if r.credit_status != "CLEAR" else None)
        if why:
            excluded.append({"retailer_id": r.id, "name": r.name, "reason": why})
        else:
            queue.append(score(repo, r))
    queue.sort(key=lambda x: (-x["priority"], x["retailer_id"]))
    load: Counter = Counter()
    for item in queue:
        item["slot"] = _slot(item["window"], load)
        item["max_attempts"] = MAX_ATTEMPTS_PER_DAY
    return {"queue": queue, "excluded": excluded, "slot_load": dict(sorted(load.items()))}
