"""Deterministic versions of the six surprise scenarios: scripted retailer and scripted model."""
import pytest

from app.sim import scenario_runner
from app.sim.scenarios import BY_ID, SCENARIOS
from app.store import db
from fakes import FakeLLM, call

VERIFY = call("verify_identity", confirmed=True)
CONFIRM = [call("confirm_order", utterance="haan")]
READ = [call("read_back_order")]


def add(text, raw, qty=None, **kw):
    item = {"product_text": text, "raw_text": raw, **kw}
    if qty is not None:
        item["qty"] = qty
    return call("update_cart", items=[item])


SCRIPTS = {
    "SP1": [[VERIFY], "ji", [call("set_language", code="en-IN"), add("Saffola Active 1 litre", "5 pieces", 5)], "ok",
            READ, "x", CONFIRM, "x"],
    "SP2": [[VERIFY, add("Saffola Gold", "10 litre Saffola Gold", 10, unit="litre")], "which pack?",
            [add("Saffola Gold 1 litre", "10", 10)], "not available",
            [add("Saffola Active 1 litre", "4 pieces", 4)], "ok", READ, "x", CONFIRM, "x"],
    "SP3": [[VERIFY, call("log_complaint", type="damaged", details="leaking bottles")], "sorry",
            [add("Parachute 500 ml", "5", 5)], "ok", READ, "x", CONFIRM, "x"],
    "SP4": [[VERIFY, call("update_cart", items=[
                {"product_text": "Parachute 500 ml", "raw_text": "500 ml ke 15", "qty": 15},
                {"product_text": "Parachute 200 ml", "raw_text": "200 ml ke 10", "qty": 10}])], "ok",
            [add("Parachute 200 ml", "200 ml ke 20 kar do", 20)], "ok", READ, "x", CONFIRM, "x"],
    "SP5": [[VERIFY, add("Parachute 200 ml", "do peti", 2, unit="peti")], "how many pieces?",
            [add("Parachute 200 ml", "teen darjan bhej do")], "ok", READ, "x", CONFIRM, "x"],
    "SP6": [[VERIFY, call("schedule_callback", when="tomorrow morning")], "sure",
            [call("end_call", outcome="CALLBACK")], "bye"],
}


class ScriptedRetailer:
    def __init__(self, turns):
        self.turns = turns

    def say(self, _):
        if not self.turns:
            return None
        self.turns -= 1
        return "haan 10, Parachute, Saffola Gold, Saffola Active"


@pytest.mark.parametrize("sid", sorted(SCRIPTS))
def test_surprise(sid):
    db.reset()
    script = SCRIPTS[sid]
    turns = sum(isinstance(step, str) for step in script)
    result = scenario_runner.run_one(BY_ID[sid], FakeLLM(*script), ScriptedRetailer(turns))
    assert result["passed"], result


def test_all_dataset_scenarios_are_covered(repo):
    ids = {s.id for s in SCENARIOS}
    assert {s["id"] for s in repo.scenarios} <= ids and len(ids) == 25


def test_lab_records_do_not_touch_real_calling(repo):
    db.reset()
    scenario_runner.run_one(BY_ID["CS16"], FakeLLM([call("set_do_not_call")], "ok"), ScriptedRetailer(1))
    assert not db.retailers_with("dnc") and db.all_of("dnc", include_lab=True)
