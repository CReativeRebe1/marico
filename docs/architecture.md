# Architecture

## Principle
The model holds the conversation. Code makes every decision: product and quantity resolution, stock, credit, price, cart changes and confirmation.

## Prototype

```
Browser (push-to-talk, audio queue)
   │ audio or text            ▲ newline-delimited events: transcript, tool calls, reply, audio
FastAPI ──► Sarvam STT/TTS (fallback: browser speech, typing)
   │
Agent engine ◄──► Sarvam-105B conversations (function calling; Gemini optional)
   │ tools, run one at a time in fixed priority
Safety gates ─► Domain core (catalogue, quantity, order, recommender, planner, escalation)
   │
SQLite ──► mock distributor OMS (idempotent) ──► CSV / JSON export
```

| Folder | Responsibility |
|---|---|
| `app/domain` | Business rules, no I/O, unit tested |
| `app/agent` | Prompt, tools, gates, turn loop, Gemini client |
| `app/voice` | Sarvam clients and filler clips |
| `app/store` | Records and mock OMS |
| `app/sim` | Simulated retailer and scenario runner |

## Safety gates
| Gate | Where |
|---|---|
| Do-Not-Call blocks the call; a demo override is logged | `agent/engine.py` |
| No cart or history before identity; wrong party locks the call | `agent/gates.py`, `agent/tools.py` |
| No product enters the cart unless someone named it on the call, and no quantity unless it was said | `agent/tools.py`, `domain/quantity.py` |
| Confirm needs a matching read-back from an earlier turn | `domain/order.py` |
| No order after decline, opt-out, wrong party or offline order | `agent/gates.py` |
| No line above distributor stock; nothing on credit hold | `domain/order.py` |

## Scaling to 5 lakh connected calls a day
- 5 lakh × 2.5 minutes = 12.5 lakh voice minutes a day.
- With 40% in the 17:00-19:00 peak: about 4,170 concurrent calls, 5,400 with a 1.3× burst, 28 connected calls a second.
- At a 55-65% answer rate: 7.7-9.1 lakh dials a day, about 50 a second at peak.
- Spreading calls across preferred windows lowers the peak; detecting answering machines and caller tunes avoids paying for STT and LLM time on them.

| Layer | Production choice |
|---|---|
| Campaign orchestrator | Kafka or Pub/Sub; priority, windows, retries, opt-outs |
| Telephony | SIP trunks from Indian providers |
| Media | LiveKit or Pipecat on Kubernetes, streaming with barge-in |
| Speech | Streaming Indic STT/TTS; self-hosted once volume justifies it |
| LLM | Flash-class with context caching |
| Data | Redis sessions, Postgres orders, warehouse |
| DMS | Stock, credit and outstanding check, order push, delivery status |
| Quality | LLM-judge review of every call, human sampling, dashboards |

## Prototype limits
- Sessions live in memory in one process; restarting the server ends live calls.
- No telephony: the browser stands in for the phone.
- No sentence-level TTS streaming and no hands-free mode (planned).
- Sarvam has no Assamese voice. The agent listens in Assamese and offers Hindi or English.
- The OMS, WhatsApp slip, distributor names and credit status are simulated.
