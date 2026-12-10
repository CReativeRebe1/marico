"""Gemini behind a two-method chat interface, so tests can swap in a scripted model."""
from __future__ import annotations

import re
import threading
import time
from app import config
from app.agent.llm import LLMResponse, ToolCall


_rate_lock = threading.Lock()
_next_slot = 0.0


def _throttle() -> None:
    """Spread calls out to GEMINI_RPM per minute (0 means no limit)."""
    global _next_slot
    if config.GEMINI_RPM <= 0:
        return
    with _rate_lock:
        now = time.monotonic()
        wait = max(_next_slot - now, 0)
        _next_slot = max(now, _next_slot) + 60 / config.GEMINI_RPM
    time.sleep(wait)


def _retry_delay(e: Exception, attempt: int) -> float:
    found = re.search(r"retry in ([\d.]+)s", str(e))
    return min(float(found.group(1)) + 1, 65) if found else 2 ** attempt


def with_retry(fn, attempts: int = 4):
    for i in range(attempts):
        _throttle()
        try:
            return fn()
        except Exception as e:
            if i == attempts - 1 or getattr(e, "code", None) not in (429, 500, 503, 504):
                raise
            time.sleep(_retry_delay(e, i))


class GeminiChat:
    def __init__(self, client, model: str, system: str, declarations: list[dict]):
        from google.genai import types
        self.types, self.client, self.model = types, client, model
        self.history: list = []
        self.config = types.GenerateContentConfig(
            system_instruction=system, temperature=0.3,
            thinking_config=types.ThinkingConfig(thinking_level=config.GEMINI_THINKING),
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=d["name"], description=d["description"],
                                          parameters_json_schema=d["parameters"]) for d in declarations])],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))

    def _send(self, content) -> LLMResponse:
        resp = with_retry(lambda: self.client.models.generate_content(
            model=self.model, contents=self.history + [content], config=self.config))
        out = LLMResponse()
        cand = (resp.candidates or [None])[0]
        if not cand or not cand.content or not cand.content.parts:
            return out
        # Keep the model's own content object: it carries thought signatures.
        self.history += [content, cand.content]
        for part in cand.content.parts:
            if part.function_call:
                fc = part.function_call
                out.tool_calls.append(ToolCall(fc.name, dict(fc.args or {}), fc.id))
            elif part.text and not part.thought:
                out.text += part.text
        out.text = out.text.strip()
        return out

    def send_user(self, text: str) -> LLMResponse:
        return self._send(self.types.Content(role="user", parts=[self.types.Part(text=text)]))

    def send_tool_results(self, results: list[tuple[ToolCall, dict]]) -> LLMResponse:
        parts = [self.types.Part(function_response=self.types.FunctionResponse(
            id=call.id, name=call.name, response=result)) for call, result in results]
        return self._send(self.types.Content(role="user", parts=parts))


class GeminiLLM:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        from google import genai
        key = api_key or config.GEMINI_API_KEY
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env and restart.")
        from google.genai import types
        self.client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=30000))
        self.model = model or config.GEMINI_MODEL

    def new_chat(self, system: str, declarations: list[dict]) -> GeminiChat:
        return GeminiChat(self.client, self.model, system, declarations)
