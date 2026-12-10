"""What to recommend and how much, with a stated reason for each suggestion."""
from __future__ import annotations

from app.data.loader import Repo, Retailer
from app.domain.catalog import alternatives

EPS = 1e-6
DUE_THRESHOLD = 0.8
CROSS_SELL_FIELD = {
    "saffola gold replenishment": ["P006", "P007"],
    "livon / set wet personal care cross-sell": ["P013", "P012", "P014", "P015"],
    "saffola oats cross-sell": ["P009", "P010", "P011"],
    "parachute 200 ml to 500 ml trade-up": ["P001"],
}


def expected_cycle_qty(avg_monthly: float, freq_days: float) -> float:
    return avg_monthly * freq_days / 30


def due_score(last_qty: float, prev_qty: float, avg_monthly: float, freq_days: float, days_since: float) -> float:
    eff_last = max(last_qty, 0.5 * expected_cycle_qty(avg_monthly, freq_days))
    cycle_days = 30 * eff_last / max(avg_monthly, EPS)
    if cycle_days <= 0:
        return 0.0
    return min(days_since / cycle_days, 3.0)


def suggest_qty(last_qty: float, prev_qty: float, avg_monthly: float, freq_days: float, moq: int, stock: int) -> int:
    top = max(last_qty, prev_qty)
    blended = (expected_cycle_qty(avg_monthly, freq_days) + last_qty) / 2
    if top > 0:
        blended = min(max(blended, 0.5 * top), 1.5 * top)
    qty = max(round(blended), moq)
    return max(min(qty, stock), 0)


def replenishment(repo: Repo, r: Retailer, limit: int | None = None) -> list[dict]:
    out, used = [], set()
    for h in repo.history.get(r.id, []):
        score = due_score(h.last_qty, h.prev_qty, h.avg_monthly, r.freq_days, h.days_since)
        if score < DUE_THRESHOLD:
            continue
        sku, substitute_for = h.sku, None
        if repo.stock_of(r.distributor_id, sku) <= 0:
            alts = [a for a in alternatives(repo, sku, r.distributor_id, 4) if a.sku not in used]
            if not alts:
                continue
            sku, substitute_for = alts[0].sku, h.sku
        p = repo.products[sku]
        qty = suggest_qty(h.last_qty, h.prev_qty, h.avg_monthly, r.freq_days, p.moq,
                          repo.stock_of(r.distributor_id, sku))
        if qty <= 0 or sku in used:
            continue
        used.add(sku)
        reason = f"Last ordered {h.last_qty:g} units {h.days_since} days ago; sells about {h.avg_monthly:g} a month."
        if substitute_for:
            reason += f" {repo.products[substitute_for].label} is out of stock, so this is the substitute."
        out.append({"sku_id": sku, "name": p.label, "qty": qty, "price": p.price, "value": qty * p.price,
                    "due_score": round(score, 2), "substitute_for": substitute_for, "reason": reason})
    out.sort(key=lambda x: -x["due_score"] * x["value"])
    return out[:limit] if limit else out


def _peer_share(repo: Repo, segment: str, sku: str) -> float:
    peers = [r.id for r in repo.retailers.values() if r.segment == segment]
    return sum(sku in repo.history_skus(i) for i in peers) / max(len(peers), 1)


def cross_sell(repo: Repo, r: Retailer, cart: set[str]) -> dict | None:
    """One pitch. Returns None when the retailer's record shows no opportunity."""
    key = r.cross_sell.strip().lower()
    cands = [s for s in CROSS_SELL_FIELD.get(key, [])
             if s not in cart and repo.stock_of(r.distributor_id, s) > 0]
    if not cands:
        return None
    history = repo.history_skus(r.id)
    best = max(cands, key=lambda s: (_peer_share(repo, r.segment, s)
                                     + 0.3 * (repo.products[s].brand in r.brands) + 0.2 * (s in history)))
    p = repo.products[best]
    kind = "upsell" if "trade-up" in key else "cross_sell"
    share = round(100 * _peer_share(repo, r.segment, best))
    if kind == "upsell":
        reason = "The 500 ml pack is a trade-up from the 200 ml this shop sells."
    else:
        reason = f"{share}% of {r.segment} outlets like this one stock it; it is in stock with the distributor."
    return {"sku_id": best, "name": p.label, "price": p.price, "mrp": p.mrp, "kind": kind, "reason": reason}
