import pytest

from app.agent import tools
from app.agent.engine import CallSession, DncBlocked
from app.agent.llm_gemini import GeminiLLM
from app.store import db
from fakes import FakeLLM, call

VERIFY = call("verify_identity", confirmed=True)


def item(text, raw, **kw):
    return {"product_text": text, "raw_text": raw, **kw}


def add(*items):
    return call("update_cart", items=list(items))


@pytest.fixture(autouse=True)
def clean():
    db.reset()


def session(repo, *script, rid="R002", **kw):
    return CallSession(repo, rid, FakeLLM(*script), **kw)


def test_dnc_block_and_override(repo):
    with pytest.raises(DncBlocked):
        session(repo, rid="R001")
    s = session(repo, rid="R001", override_dnc=True)
    assert db.all_of("audit") and s.dnc_override


def test_verify_and_add_in_one_turn(repo):
    # The model returns the cart call first; priority order still verifies first.
    s = session(repo, [add(item("Parachute 500 ml", "Parachute 500 ml ke 15", qty=15)), VERIFY], "done")
    s.handle("haan bol raha hoon, Parachute 500 ml ke 15 bhej do")
    assert s.verified and s.order.lines["P001"].qty == 15


def test_no_cart_before_identity(repo):
    s = session(repo, [add(item("P001", "5", qty=5))], "who is this?")
    s.handle("5 bhejo")
    assert not s.order.lines


def test_readback_and_confirm_same_turn_rejected(repo):
    s = session(repo,
                [VERIFY, add(item("P001", "10", qty=10))], "ok",
                [call("confirm_order", utterance="yes"), call("read_back_order")], "confirmed!",
                [call("confirm_order", utterance="haan")], "ok")
    s.handle("10 Parachute 500")
    reply = s.handle("read it and confirm")
    assert not s.placed_order and "Parachute Coconut Oil 500 ml" in reply["text"]
    s.handle("haan")
    assert s.placed_order and s.outcome == "ORDER_PLACED"


def test_confirm_with_change_reads_back_again(repo):
    s = session(repo,
                [VERIFY, add(item("P001", "10", qty=10))], "ok",
                [call("read_back_order")], "summary",
                [call("confirm_order", utterance="haan"), add(item("P001", "12 kar do", qty=12))], "confirmed!",
                [call("confirm_order", utterance="haan")], "ok")
    s.handle("10 Parachute 500 ml")
    s.handle("read it")
    reply = s.handle("haan confirm kar do, bas 500 ml ke 12 kar do")
    assert not s.placed_order and "12" in reply["text"]
    s.handle("haan")
    assert [line["qty_units"] for line in s.placed_order["lines"]] == [12]
    assert s.placed_order["oms_ack_id"] and db.all_of("order")


def test_quantity_change_replaces(repo):
    s = session(repo, [VERIFY, add(item("P001", "10", qty=10))], "ok", [add(item("P001", "15", qty=15))], "ok")
    s.handle("10 Parachute 500 ml")
    s.handle("make it 15")
    assert s.order.lines["P001"].qty == 15


@pytest.mark.parametrize("raw,reason", [("2 boxes", "unit_box"), ("send a few more than last time", "vague_qty")])
def test_never_guess(repo, raw, reason):
    s = session(repo, [VERIFY, add(item("Parachute 500 ml", raw, qty=2))], "clarify")
    s.handle("Parachute 500 ml, " + raw)
    assert not s.order.lines
    assert s.tool_log[-1]["result"]["results"][0]["reason"] == reason


@pytest.mark.parametrize("terminal", ["DECLINED", "ALREADY_ORDERED_OFFLINE"])
def test_terminal_lock(repo, terminal):
    s = session(repo, [VERIFY, call("end_call", outcome=terminal)], "bye",
                [add(item("P001", "5", qty=5))], "no")
    s.handle("no")
    s.handle("5")
    assert not s.order.lines and s.outcome == terminal


def test_wrong_party_locks_data(repo):
    s = session(repo, [call("verify_identity", confirmed=False)], "sorry", [VERIFY], "no")
    s.handle("galat number")
    s.handle("actually yes")
    assert not s.verified and s.snapshot()["context"] is None and s.outcome == "WRONG_PARTY"


def test_dnc_flag_persists(repo):
    s = session(repo, [call("set_do_not_call")], "ok")
    s.handle("do not call me again")
    assert s.outcome == "DNC"
    with pytest.raises(DncBlocked):
        session(repo)


def test_callback_and_complaint(repo):
    s = session(repo, [call("schedule_callback", when="after 5 PM")], "ok",
                [call("log_complaint", type="wrong_quantity", details="short supply")], "ok")
    s.handle("busy")
    s.handle("last order was short")
    assert db.all_of("callback") and db.all_of("complaint") and db.all_of("escalation")


def test_model_failure_keeps_call_alive(repo):
    s = session(repo)

    def boom(text):
        raise RuntimeError("boom")

    s.chat.send_user = boom
    events = list(s.turn_events("hello"))
    assert events[0]["type"] == "error" and events[-1]["text"]


def test_oms_idempotent():
    order = {"order_id": "ORD-1"}
    assert db.submit_to_oms(order, "k")["ack_id"] == db.submit_to_oms(order, "k")["ack_id"]


def test_gemini_declarations_are_valid():
    """Builds the real SDK config offline, so a schema mistake fails here and not on a live call."""
    chat = GeminiLLM(api_key="dummy").new_chat("system", tools.DECLARATIONS)
    assert len(chat.config.tools[0].function_declarations) == len(tools.DECLARATIONS)


def test_invented_product_is_rejected(repo):
    """The retailer asked only for Parachute; the model also tries to add Saffola Gold."""
    s = session(repo, [VERIFY, add(item("Parachute 500 ml", "Parachute 500 ml ke 15", qty=15),
                                   item("Saffola Gold 1 litre", "Saffola Gold 1kg", qty=3, source="replenishment"))],
                "ok")
    s.handle("Parachute 500 ml ke 15 bhej do")
    assert list(s.order.lines) == ["P001"]
    assert s.tool_log[-1]["result"]["results"][1]["reason"] == "not_requested"


def test_accepted_suggestion_is_allowed(repo):
    s = session(repo, [VERIFY], "Saffola Oats 1 kg bhi bhej doon?",
                [add(item("Saffola Oats 1 kg", "haan woh bhi", qty=4, source="replenishment"))], "ok")
    s.handle("haan ji")
    s.handle("haan woh bhi bhej do")
    assert s.order.lines["P010"].qty == 4


@pytest.mark.parametrize("confirmed", ["false", False])
def test_identity_string_false_is_not_yes(repo, confirmed):
    s = session(repo, [call("verify_identity", confirmed=confirmed)], "sorry")
    s.handle("galat number")
    assert not s.verified and s.outcome == "WRONG_PARTY"


def test_identity_without_answer_does_nothing(repo):
    s = session(repo, [call("verify_identity", evidence="?")], "ok")
    s.handle("hello")
    assert not s.verified and s.outcome is None
