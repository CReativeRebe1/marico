"""The cart. Stock, credit, pricing and the read-back/confirm gate live here."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.data.loader import Repo, Retailer
from app.domain.catalog import alternatives


@dataclass
class Line:
    sku: str
    qty: int
    source: str = "retailer_request"   # replenishment | retailer_request | cross_sell | upsell


class OrderState:
    def __init__(self, repo: Repo, retailer: Retailer):
        self.repo, self.retailer = repo, retailer
        self.lines: dict[str, Line] = {}
        self.read_back_hash: str | None = None
        self.read_back_turn: int | None = None
        self.confirmed = False

    def hash(self) -> str:
        body = "|".join(f"{s}:{self.lines[s].qty}" for s in sorted(self.lines))
        return hashlib.sha1(body.encode()).hexdigest()[:12]

    def set_line(self, sku: str, qty: float, source: str = "retailer_request") -> dict:
        """Replace (never add to) the quantity of one SKU."""
        p = self.repo.products[sku]
        if self.retailer.credit_status != "CLEAR":
            return {"status": "CREDIT_HOLD", "sku_id": sku}
        if qty != int(qty) or qty < 1:
            return {"status": "NEEDS_CLARIFICATION", "reason": "fractional_qty", "sku_id": sku}
        qty = int(qty)
        stock = self.repo.stock_of(self.retailer.distributor_id, sku)
        if stock <= 0:
            return {"status": "OUT_OF_STOCK", "sku_id": sku, "name": p.label,
                    "alternatives": [{"sku_id": a.sku, "name": a.label, "price": a.price,
                                      "stock": self.repo.stock_of(self.retailer.distributor_id, a.sku)}
                                     for a in alternatives(self.repo, sku, self.retailer.distributor_id)]}
        if qty > stock:
            return {"status": "STOCK_LIMIT", "sku_id": sku, "name": p.label, "requested": qty, "max": stock}
        qty = max(qty, p.moq)
        if sku in self.lines:
            source = self.lines[sku].source
        self.lines[sku] = Line(sku, qty, source)
        self.confirmed = False
        return {"status": "OK", "sku_id": sku, "name": p.label, "qty": qty,
                "unit_price": p.price, "line_value": p.price * qty}

    def remove(self, sku: str) -> dict:
        removed = self.lines.pop(sku, None)
        self.confirmed = False
        return {"status": "OK" if removed else "NOT_IN_CART", "sku_id": sku, "removed": bool(removed)}

    def mark_read_back(self, turn: int) -> None:
        self.read_back_hash, self.read_back_turn = self.hash(), turn

    def confirm(self, turn: int) -> dict:
        gate = None
        if not self.lines:
            gate = "empty_cart"
        elif self.retailer.credit_status != "CLEAR":
            gate = "credit_hold"
        elif self.read_back_hash is None:
            gate = "readback_required"
        elif self.read_back_hash != self.hash():
            gate = "readback_stale"
        elif self.read_back_turn >= turn:
            gate = "readback_same_turn"
        if gate:
            return {"status": "NOT_ALLOWED", "gate": gate}
        self.confirmed = True
        return {"status": "OK"}

    def rows(self) -> list[dict]:
        out = []
        for line in self.lines.values():
            p = self.repo.products[line.sku]
            out.append({"sku_id": p.sku, "name": p.name, "pack": p.pack, "qty_units": line.qty,
                        "unit": p.unit, "unit_price": p.price, "line_value": p.price * line.qty,
                        "mrp": p.mrp, "source": line.source,
                        "stock": self.repo.stock_of(self.retailer.distributor_id, p.sku)})
        return out

    @property
    def total(self) -> float:
        return sum(r["line_value"] for r in self.rows())
