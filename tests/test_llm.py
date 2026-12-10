"""The Sarvam adapter against a fake HTTP server."""
import json

import httpx
import pytest

from app.agent import llm_sarvam, tools


def make(replies):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        status, body = replies.pop(0)
        return httpx.Response(status, json=body)

    llm = llm_sarvam.SarvamLLM(api_key="test")
    llm.client = httpx.Client(transport=httpx.MockTransport(handler))
    return llm.new_chat("system", tools.DECLARATIONS), sent


def message(content="", calls=None):
    return 200, {"choices": [{"message": {"role": "assistant", "content": content, "tool_calls": calls}}]}


def test_tool_round_trip():
    call = {"id": "c1", "type": "function", "function": {"name": "verify_identity", "arguments": '{"confirmed": true}'}}
    chat, sent = make([message(calls=[call]), message("ठीक है")])
    first = chat.send_user("haan")
    assert first.tool_calls[0].name == "verify_identity" and first.tool_calls[0].args == {"confirmed": True}
    assert chat.send_tool_results([(first.tool_calls[0], {"status": "OK"})]).text == "ठीक है"
    assert [m["role"] for m in sent[1]["messages"]] == ["system", "user", "assistant", "tool"]
    assert sent[1]["messages"][-1]["tool_call_id"] == "c1"


def test_bad_arguments_do_not_crash():
    call = {"id": "c1", "type": "function", "function": {"name": "update_cart", "arguments": "{not json"}}
    chat, _ = make([message(calls=[call])])
    assert chat.send_user("x").tool_calls[0].args == {}


def test_retries_then_succeeds(monkeypatch):
    monkeypatch.setattr(llm_sarvam.time, "sleep", lambda s: None)
    chat, sent = make([(429, {}), (503, {}), message("ok")])
    assert chat.send_user("x").text == "ok" and len(sent) == 3


def test_out_of_credits_is_explained():
    chat, _ = make([(402, {})])
    with pytest.raises(llm_sarvam.SarvamError, match="out of credits"):
        chat.send_user("x")
    assert len(chat.messages) == 1  # a failed turn leaves the history unchanged
