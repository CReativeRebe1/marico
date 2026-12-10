from dataclasses import replace

import pytest

from app.domain import call_planner, i18n, recommender
from app.domain.catalog import mentioned, resolve
from app.domain.order import OrderState
from app.domain.quantity import parse_quantity


@pytest.mark.parametrize("raw,value", [
    ("dedh darjan", 18), ("डेढ़ दर्जन", 18), ("dhai darjan", 30), ("2 dozen", 24), ("ek darjan", 12),
    ("Parachute 500 ml ke 15", 15), ("पंद्रह", 15), ("paanch", 5), ("பத்து", 10),
])
def test_numbers(raw, value):
    q = parse_quantity(raw)
    assert q.status == "OK" and q.value == value


@pytest.mark.parametrize("raw,reason", [
    ("10 boxes", "unit_box"), ("do peti bhejo", "unit_box"), ("2 पेटी", "unit_box"),
    ("thoda zyada bhej do", "vague_qty"), ("send a few more than last time", "vague_qty"),
])
def test_clarify(raw, reason):
    q = parse_quantity(raw, qty=10)
    assert q.status == "CLARIFY" and q.reason == reason


P6, P7 = "P006", "P007"


@pytest.mark.parametrize("history,sku,units", [({P6}, P6, 10), ({P7}, P7, 2)])
def test_volume_by_history(repo, history, sku, units):
    r = resolve(repo, "Saffola Gold", history, qty=10, unit="litre")
    assert (r.status, r.sku, r.qty) == ("OK", sku, units)


@pytest.mark.parametrize("history", [{P6, P7}, set()])
def test_volume_ambiguous(repo, history):
    assert resolve(repo, "Saffola Gold", history, qty=10, unit="litre").status == "AMBIGUOUS"


def test_uneven_volume_rules_out_pack(repo):
    r = resolve(repo, "Saffola Gold", {P6, P7}, qty=7, unit="litre")
    assert (r.sku, r.qty) == (P6, 7)


def test_volume_in_product_text(repo):
    r = resolve(repo, "10 litre Saffola Gold", {P6})
    assert (r.sku, r.qty) == (P6, 10)


@pytest.mark.parametrize("text,sku", [
    ("105 wala Parachute", "P002"), ("Parachute 500 ml", "P001"), ("पैराशूट 500 ml", "P001"),
    ("Parachute jasmine", "P004"), ("masala oats", "P011"), ("Saffola Gold 5 litre", "P007"),
    ("peanut butter", "P020"), ("set wet gel", "P014"), ("P012", "P012"), ("parashoot 1 litre", "P003"),
])
def test_resolve(repo, text, sku):
    r = resolve(repo, text, set())
    assert (r.status, r.sku) == ("OK", sku), r


@pytest.mark.parametrize("text", ["Parachute chhota", "Parachute small bottle", "Parachute", "Livon"])
def test_resolve_ambiguous(repo, text):
    assert resolve(repo, text, set()).status == "AMBIGUOUS"


def test_unknown(repo):
    assert resolve(repo, "Colgate toothpaste", set()).status == "NOT_FOUND"


def retailer_in(repo, did, **changes):
    r = next(r for r in repo.retailers.values() if r.distributor_id == did and not r.dnc)
    return replace(r, **changes)


def test_order_replace_and_cap(repo):
    o = OrderState(repo, retailer_in(repo, "D001"))
    assert o.set_line("P001", 10)["status"] == "OK"
    o.set_line("P001", 15)
    assert o.lines["P001"].qty == 15
    over = o.set_line("P001", 10_000)
    assert over["status"] == "STOCK_LIMIT" and over["max"] == repo.stock_of("D001", "P001")
    assert o.lines["P001"].qty == 15


def test_out_of_stock_offers_alternatives(repo):
    o = OrderState(repo, retailer_in(repo, "D005"))
    res = o.set_line("P006", 5)
    assert res["status"] == "OUT_OF_STOCK" and not o.lines
    assert all(repo.stock_of("D005", a["sku_id"]) > 0 for a in res["alternatives"])


def test_credit_hold(repo):
    o = OrderState(repo, retailer_in(repo, "D001", credit_status="ON_HOLD"))
    assert o.set_line("P001", 1)["status"] == "CREDIT_HOLD" and not o.lines


def test_readback_hash_and_turn(repo):
    o = OrderState(repo, retailer_in(repo, "D001"))
    o.set_line("P001", 10)
    assert o.confirm(turn=1)["gate"] == "readback_required"
    o.mark_read_back(turn=2)
    assert o.confirm(turn=2)["gate"] == "readback_same_turn"
    o.set_line("P001", 12)
    assert o.confirm(turn=3)["gate"] == "readback_stale"
    o.mark_read_back(turn=3)
    assert o.confirm(turn=4)["status"] == "OK"


def test_recommender_guards_and_cap(repo):
    for rid, r in repo.retailers.items():
        for rec in recommender.replenishment(repo, r):
            assert 0.8 <= rec["due_score"] <= 3.0
            assert 0 < rec["qty"] <= repo.stock_of(r.distributor_id, rec["sku_id"])
    assert recommender.due_score(0, 0, 0, 30, 10_000) <= 3.0
    assert recommender.suggest_qty(0, 0, 0, 30, 1, 0) == 0


def test_cross_sell_skips_cart_and_oos(repo):
    for r in repo.retailers.values():
        c = recommender.cross_sell(repo, r, set())
        if c:
            assert repo.stock_of(r.distributor_id, c["sku_id"]) > 0 and c["reason"]


def test_planner_excludes(repo):
    plan = call_planner.plan(repo, open_complaints={"R002"}, dnc={"R003"})
    ids = {p["retailer_id"] for p in plan["queue"]}
    assert not ids & {"R001", "R025", "R082", "R002", "R003"}
    scores = [p["priority"] for p in plan["queue"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.parametrize("raw,context,suggested,reason", [
    ("Parachute 500 ml", "Parachute 500 ml, send a few more than last time", False, "vague_qty"),
    ("Parachute 500 ml", "haan wohi daal do", False, "qty_not_stated"),
    ("Parachute 500 ml", "woh... [noise]... daal do", False, "qty_not_stated"),
])
def test_quantity_must_be_said(raw, context, suggested, reason):
    q = parse_quantity(raw, qty=5, context=context, suggested=suggested)
    assert q.status == "CLARIFY" and q.reason == reason


@pytest.mark.parametrize("context,suggested", [
    ("Parachute 500 ml ke 10", False), ("haan theek hai", True), ("paanch bhej do", False),
    ("ஒரு Parachute 500 ml தாங்க", False),
])
def test_quantity_said_or_accepted(context, suggested):
    assert parse_quantity("Parachute 500 ml", qty=5, context=context, suggested=suggested).status == "OK"


@pytest.mark.parametrize("text,current,expected", [
    ("No, I only need the 6 Parachute 500 ml. I'm not taking any extras.", "hi-IN", "en-IN"),
    ("Can we continue in English please", "ta-IN", "en-IN"),
    ("haan bhai 10 bhej do", "hi-IN", None),
    ("yes", "hi-IN", None),
    ("हाँ ठीक है, भेज दीजिए", "en-IN", "hi-IN"),
    ("Parachute 500 ml के 15 भेज दो", "hi-IN", None),
    ("हो, पाठवा ना लवकर", "mr-IN", None),
    ("எனக்கு பத்து வேண்டும்", "hi-IN", "ta-IN"),
])
def test_detect_switch(text, current, expected):
    assert i18n.detect_switch(text, current) == expected


@pytest.mark.parametrize("lang", sorted(i18n.STRINGS))
def test_greeting_discloses_automated_recorded_call(repo, lang):
    greeting = i18n.t(lang, "greet", distributor="Shree Balaji Distributors", shop="Modern Kirana Store")
    assert "automated call" in greeting
    # The greeting must not look like it names a product, or the cart's said-it-or-no-order rule weakens.
    assert not mentioned(repo, greeting)
