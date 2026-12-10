"""One call: its state, and the turn loop between the retailer, the model and the tools."""
from __future__ import annotations

import threading
import time
from typing import Iterator

from app.agent import prompts, tools
from app.data.loader import Repo
from app.domain import escalation, i18n
from app.domain.order import OrderState
from app.store import db

MAX_ROUNDS = 4


class DncBlocked(Exception):
    pass


class CallSession:
    def __init__(self, repo: Repo, retailer_id: str, llm, channel: str = "console", override_dnc: bool = False):
        self.repo = repo
        self.retailer = repo.retailers[retailer_id]
        self.id = db.new_id("CALL")
        self.channel = channel
        self.lab = channel == "lab"
        flagged = self.retailer.dnc or retailer_id in db.retailers_with("dnc")
        if flagged and not override_dnc:
            raise DncBlocked(retailer_id)
        self.dnc_override = flagged
        self.language = i18n.code(self.retailer.language)
        self.order = OrderState(repo, self.retailer)
        self.lock = threading.Lock()   # one turn at a time
        self.verified = False
        self.turn = 0
        self.asr_failures = 0
        self.last_text = ""
        self.stage = "Greet"
        self.outcome: str | None = None
        self.ended = False
        self.insight = False
        self.must_say: str | None = None
        self.placed_order: dict | None = None
        self.transcript: list[dict] = []
        self.tool_log: list[dict] = []
        self.events: list[dict] = []
        self._once: set[str] = set()
        self.greeting = i18n.t(self.language, "greet", distributor=self.retailer.distributor_name,
                               shop=self.retailer.name)
        self.chat = llm.new_chat(prompts.system_prompt(self.retailer, self.greeting), tools.DECLARATIONS)
        self.transcript.append({"role": "agent", "text": self.greeting, "lang": self.language})
        if self.dnc_override:
            self.record("audit", action="dnc_override", details="Demo override of Do-Not-Call")
        self.save()

    # ---- state helpers used by tools ----
    def record(self, kind: str, **data) -> dict:
        rec = db.put(kind, {**data, "lab": self.lab}, self.retailer.id, self.id)
        self.events.append({"kind": kind, **data})
        return rec

    def record_once(self, kind: str, key: str, **data) -> None:
        if key not in self._once:
            self._once.add(key)
            self.record(kind, **data)

    def set_outcome(self, outcome: str) -> None:
        if self.outcome not in ("ORDER_PLACED", "DNC", "WRONG_PARTY"):
            self.outcome = outcome

    def close(self, outcome: str) -> None:
        # A placed order stays the outcome; DNC and wrong party are still recorded as flags.
        if not self.placed_order and self.outcome not in ("DNC", "WRONG_PARTY"):
            self.outcome = outcome
        self.ended = True
        self.stage = self.outcome.replace("_", " ").title()

    def build_order(self, utterance: str) -> dict:
        rows = self.order.rows()
        flags = []
        if escalation.large_order(self.order.total, self.retailer.typical_order_value):
            flags.append("large_order")
        if self.dnc_override:
            flags.append("dnc_override")
        return {"order_id": db.new_id("ORD"), "call_id": self.id, "channel": self.channel,
                "language": self.language, "created_at": db.now(), "confirmation_status": "CONFIRMED",
                "confirmation_utterance": utterance, "retailer_id": self.retailer.id,
                "retailer_name": self.retailer.name, "distributor_id": self.retailer.distributor_id,
                "distributor_name": self.retailer.distributor_name,
                "lines": [{k: r[k] for k in ("sku_id", "name", "pack", "qty_units", "unit_price",
                                             "line_value", "mrp", "source")} for r in rows],
                "total_value": self.order.total,
                "mrp_value": sum(r["mrp"] * r["qty_units"] for r in rows),
                "credit_check": self.retailer.credit_status, "flags": flags}

    def snapshot(self) -> dict:
        return {"call_id": self.id, "retailer_id": self.retailer.id, "retailer_name": self.retailer.name,
                "language": self.language, "verified": self.verified, "stage": self.stage,
                "outcome": self.outcome, "ended": self.ended, "turn": self.turn,
                "cart": self.order.rows(), "total": self.order.total, "order": self.placed_order,
                "context": tools.context_card(self) if self.verified else None,
                "events": self.events}

    def save(self) -> None:
        data = {k: v for k, v in self.snapshot().items() if k != "context"}
        db.put("call", {**data, "lab": self.lab, "transcript": self.transcript, "tool_log": self.tool_log},
               self.retailer.id, self.id, id=self.id)

    def asr_failed(self, count_only: bool = False) -> str:
        """Nothing intelligible was heard. Ask again; the second time, bring in a person (CS18)."""
        self.asr_failures += 1
        if self.asr_failures >= 2:
            self.record_once("escalation", "asr_failure", reason="asr_failure", priority="normal",
                             details="Speech not understood twice")
        if count_only:
            return "Ask the retailer to repeat. Add nothing to the cart from what was heard."
        reply = i18n.t(self.language, "again")
        self.transcript.append({"role": "agent", "text": reply, "lang": self.language})
        self.save()
        return reply

    # ---- the turn ----
    def _state_note(self, detected: str | None, switched: str | None = None) -> str:
        cart = ", ".join(f"{r['sku_id']}x{r['qty_units']}" for r in self.order.rows()) or "empty"
        heard = f"; speech language detected: {detected}" if detected else ""
        if switched:
            heard += f"; the retailer switched to {i18n.LANG_NAME[switched]}, reply in {i18n.LANG_NAME[switched]}"
        return (f"[call state: language={self.language}; identity={'verified' if self.verified else 'unverified'};"
                f" cart={cart}; outcome={self.outcome or 'open'}{heard}]")

    def turn_events(self, text: str, detected: str | None = None) -> Iterator[dict]:
        """Yields tool_start / tool / error events as they happen, then one reply event."""
        self.turn += 1
        self.last_text = text
        self.must_say = None
        switched = i18n.detect_switch(text, self.language)
        if switched:
            self.language = switched
        self.transcript.append({"role": "retailer", "text": text, "lang": detected or self.language})
        timings: list[int] = []
        reply = ""

        def timed(send, arg):
            started = time.perf_counter()
            out = send(arg)
            timings.append(int((time.perf_counter() - started) * 1000))
            return out

        try:
            resp = timed(self.chat.send_user, f"{self._state_note(detected, switched)}\n{text}")
            for _ in range(MAX_ROUNDS):
                if not resp.tool_calls:
                    break
                ordered = sorted(enumerate(resp.tool_calls),
                                 key=lambda c: (tools.PRIORITY.get(c[1].name, 9), c[0]))
                results = []
                for index, call in ordered:
                    yield {"type": "tool_start", "name": call.name}
                    result = tools.execute(self, call.name, call.args)
                    entry = {"turn": self.turn, "name": call.name, "args": call.args, "result": result}
                    self.tool_log.append(entry)
                    results.append((index, call, result))
                    yield {"type": "tool", **entry}
                reply = resp.text or reply
                resp = timed(self.chat.send_tool_results,
                             [(c, r) for _, c, r in sorted(results, key=lambda x: x[0])])
            reply = resp.text or reply
        except Exception as e:  # a model outage must not drop the call
            yield {"type": "error", "message": f"{type(e).__name__}: {e}"}
            reply = ""
        # The retailer must hear the exact summary that confirm_order will check.
        if self.must_say:
            reply = self.must_say
        if not reply:
            reply = i18n.t(self.language, "bye" if self.ended else "again")
        self.transcript.append({"role": "agent", "text": reply, "lang": self.language,
                                "llm_ms": timings, "script_ok": i18n.script_ok(reply, self.language)})
        self.save()
        yield {"type": "reply", "text": reply, "lang": self.language, "llm_ms": timings,
               "state": self.snapshot()}

    def handle(self, text: str, detected: str | None = None) -> dict:
        return list(self.turn_events(text, detected))[-1]
