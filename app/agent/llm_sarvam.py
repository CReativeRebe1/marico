"""Sarvam's chat model (OpenAI-style API) behind the agent's chat interface."""
from __future__ import annotations

import json
import re
import time

import httpx

from app import config
from app.agent.llm import LLMResponse, ToolCall

RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 4


class SarvamError(RuntimeError):
    pass


class SarvamChat:
    def __init__(self, client: httpx.Client, model: str, system: str, declarations: list[dict]):
        self.client, self.model = client, model
        self.messages: list[dict] = [{"role": "system", "content": system}]
        self.tools = [{"type": "function", "function": d} for d in declarations]

    def _post(self, body: dict) -> dict:
        for attempt in range(ATTEMPTS):
            try:
                resp = self.client.post(config.SARVAM_LLM_URL, json=body)
            except httpx.TransportError as e:
                if attempt == ATTEMPTS - 1:
                    raise SarvamError(f"Could not reach Sarvam: {e}") from e
            else:
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code == 402:
                    raise SarvamError("The Sarvam LLM account is out of credits.")
                if resp.status_code not in RETRY_STATUS or attempt == ATTEMPTS - 1:
                    raise SarvamError(f"Sarvam returned {resp.status_code}: {resp.text[:200]}")
            time.sleep(2 ** attempt)
        raise SarvamError("Sarvam did not respond.")

    def _send(self, new_messages: list[dict]) -> LLMResponse:
        body = {"model": self.model, "messages": self.messages + new_messages,
                "temperature": 0.1, "max_tokens": 800, "reasoning_effort": None}
        if self.tools:
            body["tools"] = self.tools
        message = self._post(body)["choices"][0]["message"]
        calls, stored_calls = [], []
        for i, raw in enumerate(message.get("tool_calls") or []):
            fn = raw.get("function") or {}
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            call_id = raw.get("id") or f"call-{len(self.messages)}-{i}"
            args = args if isinstance(args, dict) else {}
            calls.append(ToolCall(fn.get("name", ""), args, call_id))
            stored_calls.append({"id": call_id, "type": "function",
                                 "function": {"name": fn.get("name", ""),
                                              "arguments": json.dumps(args, ensure_ascii=False)}})
        text = re.sub(r"<think>.*?</think>", "", message.get("content") or "", flags=re.S).strip()
        reply = {"role": "assistant", "content": text}
        if stored_calls:
            reply["tool_calls"] = stored_calls
        self.messages += new_messages + [reply]
        return LLMResponse(text=text, tool_calls=calls)

    def send_user(self, text: str) -> LLMResponse:
        return self._send([{"role": "user", "content": text}])

    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> LLMResponse:
        return self._send([{"role": "tool", "tool_call_id": call.id,
                            "content": json.dumps(result, ensure_ascii=False)} for call, result in results])


class SarvamLLM:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        key = api_key or config.SARVAM_LLM_API_KEY
        if not key:
            raise RuntimeError("SARVAM_LLM_API_KEY is not set. Add it to .env and restart.")
        self.model = model or config.SARVAM_LLM_MODEL
        self.client = httpx.Client(timeout=30, headers={"api-subscription-key": key,
                                                        "Authorization": f"Bearer {key}"})

    def new_chat(self, system: str, declarations: list[dict]) -> SarvamChat:
        return SarvamChat(self.client, self.model, system, declarations)
