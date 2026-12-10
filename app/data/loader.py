"""Excel workbook + labelled overlay -> typed in-memory repository."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

import openpyxl
import yaml

from app import config


@dataclass(frozen=True)
class Product:
    sku: str
    brand: str
    name: str
    pack: str
    category: str
    mrp: float
    price: float
    unit: str
    moq: int

    @property
    def label(self) -> str:
        return f"{self.name} {self.pack}"


@dataclass(frozen=True)
class History:
    sku: str
    order_date: str
    last_qty: float
    prev_qty: float
    avg_monthly: float
    days_since: int


@dataclass(frozen=True)
class Retailer:
    id: str
    name: str
    city: str
    state: str
    language: str
    outlet_type: str
    segment: str
    distributor_id: str
    distributor_name: str
    contact: str
    monthly_sales: float
    window: str
    brands: tuple[str, ...]
    freq_days: int
    typical_order_value: float
    cross_sell: str
    dnc: bool
    credit_status: str


@dataclass
class Repo:
    products: dict[str, Product]
    retailers: dict[str, Retailer]
    history: dict[str, list[History]]
    stock: dict[tuple[str, str], int]
    scenarios: list[dict]
    colours: dict[str, list[str]]

    def stock_of(self, distributor_id: str, sku: str) -> int:
        return self.stock.get((distributor_id, sku), 0)

    def history_skus(self, retailer_id: str) -> set[str]:
        return {h.sku for h in self.history.get(retailer_id, [])}

    def quality_report(self) -> dict:
        names = Counter(r.name for r in self.retailers.values())
        snapshots = Counter(
            (date.fromisoformat(h.order_date) + timedelta(days=h.days_since)).isoformat()
            for rows in self.history.values() for h in rows)
        return {
            "retailers": len(self.retailers),
            "products": len(self.products),
            "history_rows": sum(len(v) for v in self.history.values()),
            "inventory_rows": len(self.stock),
            "scenarios": len(self.scenarios),
            "languages": dict(Counter(r.language for r in self.retailers.values())),
            "snapshot_dates": dict(snapshots),
            "out_of_stock_rows": sum(1 for v in self.stock.values() if v <= 0),
            "do_not_call": sorted(r.id for r in self.retailers.values() if r.dnc),
            "retailers_sharing_a_name": sum(c for c in names.values() if c > 1),
            "duplicated_names": sum(1 for c in names.values() if c > 1),
        }


def _rows(wb, sheet: str) -> list[dict]:
    it = wb[sheet].iter_rows(values_only=True)
    head = next(it)
    return [dict(zip(head, r)) for r in it if r and r[0] is not None]


@lru_cache(maxsize=1)
def load_repo() -> Repo:
    wb = openpyxl.load_workbook(config.DATA_FILE, data_only=True, read_only=True)
    overlay = yaml.safe_load(config.OVERLAY_FILE.read_text(encoding="utf-8"))
    products = {r["SKU_ID"]: Product(
        r["SKU_ID"], r["Brand"], r["Product_Name"], r["Pack_Size"], r["Category"],
        float(r["MRP_INR"]), float(r["Distributor_Billing_Price_INR"]),
        r["Selling_Unit"], int(r["MOQ_Units"] or 1)) for r in _rows(wb, "Product_Master")}
    prefs = {r["Retailer_ID"]: r for r in _rows(wb, "Retailer_Preferences")}
    retailers = {}
    for r in _rows(wb, "Retailer_Master"):
        rid = r["Retailer_ID"]
        p = prefs.get(rid, {})
        retailers[rid] = Retailer(
            id=rid, name=r["Retailer_Name"], city=r["City"], state=r["State"],
            language=p.get("Preferred_Language") or r["Preferred_Language"],
            outlet_type=r["Outlet_Type"], segment=r["Retailer_Segment"],
            distributor_id=r["Distributor_ID"],
            distributor_name=overlay["distributors"].get(r["Distributor_ID"], r["Distributor_ID"]),
            contact=r["Synthetic_Contact_ID"],
            monthly_sales=float(r["Estimated_Monthly_Sales_INR"] or 0),
            window=p.get("Preferred_Calling_Window") or "10:00-12:00",
            brands=tuple(b.strip() for b in (p.get("Preferred_Brands") or "").split(",") if b.strip()),
            freq_days=int(p.get("Purchase_Frequency_Days") or 30),
            typical_order_value=float(p.get("Typical_Order_Value_INR") or 0),
            cross_sell=p.get("Cross_Sell_Opportunity") or "",
            dnc=str(p.get("Do_Not_Call_Flag", "")).strip().lower() == "yes",
            credit_status=(overlay.get("credit_status") or {}).get(rid, "CLEAR"))
    history: dict[str, list[History]] = {}
    for r in _rows(wb, "Purchase_History"):
        history.setdefault(r["Retailer_ID"], []).append(History(
            r["SKU_ID"], str(r["Order_Date"])[:10], float(r["Last_Order_Quantity_Units"] or 0),
            float(r["Previous_Order_Quantity_Units"] or 0),
            float(r["Average_Monthly_Quantity_Units"] or 0), int(r["Days_Since_Last_Order"] or 0)))
    stock = {(r["Distributor_ID"], r["SKU_ID"]): int(r["Available_Stock_Units"] or 0)
             for r in _rows(wb, "Distributor_Inventory")}
    scenarios = [{"id": r["Scenario_ID"], "name": r["Scenario_Name"],
                  "setup": r["Retailer_Statement_or_Setup"],
                  "expected": r["Expected_Agent_Behaviour"], "pass": r["Pass_Criteria"]}
                 for r in _rows(wb, "Call_Scenarios")]
    wb.close()
    return Repo(products, retailers, history, stock, scenarios, overlay.get("colours", {}))
