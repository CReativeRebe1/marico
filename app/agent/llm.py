"""The model interface the agent uses, and the factory that picks a provider.

Every provider offers `new_chat(system, declarations)`, and a chat offers
`send_user(text)` and `send_tool_results(results)`, both returning an LLMResponse.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app import config


@dataclass
class ToolCall:
    name: str
    args: dict
    id: str | None = None


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


def make_llm():
    """Raises RuntimeError with a readable message when the chosen provider has no key."""
    if config.LLM_PROVIDER == "gemini":
        from app.agent.llm_gemini import GeminiLLM
        return GeminiLLM()
    from app.agent.llm_sarvam import SarvamLLM
    return SarvamLLM()
