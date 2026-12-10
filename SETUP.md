# Marico Saathi

An AI telecalling sales agent for Marico's General Trade: it calls a retailer, verifies them, speaks their language, takes and confirms an order, and handles complaints, callbacks, opt-outs and escalation.

## Run it
1. Copy `.env.example` to `.env` and fill in:
   - `SARVAM_LLM_API_KEY`: the agent's brain (Sarvam `sarvam-105b-conversations`)
   - `SARVAM_API_KEY`: speech to text and text to speech
2. Run `run.bat`, or `pip install -r requirements.txt` then `python -m uvicorn app.main:app --port 8000`.
3. Open http://localhost:8000 in Chrome.

Without a voice key the app uses the browser's speech recognition and voices; typing always works.
To use Gemini instead, set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`.

## Screens
| Screen | What it is for |
|---|---|
| Make a call | Pick a shop, talk or type, watch the order build, see the result |
| Call list | Who to call today, ranked, with call times |
| Orders & follow-ups | Orders, order slips, callbacks, complaints, opt-outs, CSV export |
| Test scenarios | 19 dataset scenarios and 6 surprise scenarios against an AI shopkeeper |
| Business case | Impact calculator, sizing, architecture, rollout, risks |

## Test
- `python -m pytest`: offline, uses a scripted model.
- `python -m app.sim.scenario_runner --repeat 3`: live, uses Sarvam credits. Writes `docs/scorecard.json`.
- `python deck/build_deck.py`: rebuilds the submission decks, `deck/Marico_Saathi_Solution.pptx` (5 slides) and `deck/Marico_Saathi_Scalability.pptx` (3 slides). PDF copies sit next to them.

## Docs
- [Architecture and scale](docs/architecture.md)
- [Business logic](docs/business_logic.md)
- [Commercial case, compliance and roadmap](docs/commercial.md)
- [Demo script](docs/demo_script.md)
- [Build log and decisions](decision.md)

Data in the workbook is synthetic. `app/data/overlay.yaml` adds assumed distributor names, credit status and pack colours.
