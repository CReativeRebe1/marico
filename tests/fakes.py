"""A scripted stand-in for Gemini: each entry is what the model returns on one round."""
from app.agent.llm_gemini import LLMResponse, ToolCall


def call(name, **args):
    return ToolCall(name, args)


class FakeLLM:
    def __init__(self, *script):
        self.script = list(script)
        self.results = []

    def new_chat(self, system, declarations):
        return self

    def _next(self):
        step = self.script.pop(0) if self.script else "ok"
        if isinstance(step, str):
            return LLMResponse(text=step)
        return LLMResponse(tool_calls=list(step))

    def send_user(self, text):
        return self._next()

    def send_tool_results(self, results):
        self.results.extend(results)
        return self._next()
