import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.store import db
from app.voice import sarvam
from fakes import FakeLLM, call


@pytest.fixture
def client(monkeypatch):
    db.reset()
    monkeypatch.setattr(sarvam, "enabled", lambda: False)
    fake = FakeLLM(
        [call("verify_identity", confirmed=True),
         call("update_cart", items=[{"product_text": "Parachute 500 ml", "raw_text": "15", "qty": 15}])], "added",
        [call("read_back_order")], "x",
        [call("confirm_order", utterance="haan")], "x")
    monkeypatch.setattr(main, "get_llm", lambda: fake)
    with TestClient(main.app) as c:
        yield c


def events(response):
    return [json.loads(line) for line in response.text.splitlines()]


def test_order_end_to_end(client):
    start = client.post("/api/calls", json={"retailer_id": "R002"}).json()
    for text in ("haan, Parachute 500 ml ke 15 bhejo", "padhiye", "haan"):
        out = events(client.post(f"/api/calls/{start['call_id']}/turn", json={"text": text}))
    reply = out[-1]
    assert reply["state"]["outcome"] == "ORDER_PLACED" and "₹2,640" in reply["slip"]
    outcomes = client.get("/api/outcomes").json()
    assert outcomes["orders"][0]["oms_ack_id"]
    assert "P001" in client.get("/api/orders.csv").text


def test_dnc_and_unknown(client):
    assert client.post("/api/calls", json={"retailer_id": "R001"}).status_code == 409
    assert client.post("/api/calls", json={"retailer_id": "R999"}).status_code == 404
    assert client.post("/api/calls/nope/turn", json={"text": "hi"}).status_code == 404


def test_pages_and_planner(client):
    assert "Marico Saathi" in client.get("/").text
    for asset in ("js/app.js", "js/core.js", "js/views/call.js", "js/views/queue.js", "js/views/results.js",
                  "js/views/lab.js", "js/views/business.js"):
        res = client.get("/" + asset)
        assert res.status_code == 200 and "javascript" in res.headers["content-type"], asset
    profile = client.get("/api/retailers/R001").json()["retailer"]
    assert profile["dnc"] and profile["name"]
    assert client.get("/api/planner").json()["queue"]
