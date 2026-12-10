# Marico Saathi: build log and decisions

Entries are in the order the work happened.

## 1. Read the plan and the data (2026-12-09)
- Implementing plan v3.1.
- Workbook sheets: Retailer_Master, Product_Master, Purchase_History, Distributor_Inventory, Retailer_Preferences, Call_Scenarios (19 rows).
- Python 3.12 is installed, Node is not, so the frontend is plain HTML/JS/CSS.
- No Gemini or Sarvam keys in the environment. They go in `.env`.

## 2. Checked the vendor docs
- Sarvam STT: `saaras:v4` is the default model; `keyterms` is a JSON array in one form field (max 50); WebM/Opus is accepted, so no client-side WAV conversion is needed.
- Sarvam TTS: `bulbul:v3` and `bulbul:v4-flash`, 11 languages, no Assamese. Keeping `bulbul:v3` as default; the model is configurable per language.
- Gemini: latest stable Flash is `gemini-3.8-flash`. It is the default in `.env.example`.

## 3. Scaffold and data loader
- `app/config.py` fixes "today" at 2026-11-20, the date every history row points to.
- `app/data/overlay.yaml` holds the synthetic gaps (distributor names, credit status, SKU colours), labelled as assumptions.
- The data-quality report matches the plan: 200 inventory rows, 19 scenarios, R001/R025/R082 are Do-Not-Call, 42 retailers share a name with someone else.

## 4. Domain core (tests written first, 42 passing)
- `quantity.py`: boxes and vague amounts override whatever number the LLM passes.
- `catalog.py`: alias families, MRP ("105 wala"), colour, fuzzy matching, volume-to-pack by purchase history.
- `order.py`: an over-stock request is rejected rather than silently capped, so the retailer chooses the new quantity (CS13). Confirm needs a matching read-back from an earlier turn.
- `recommender.py`, `call_planner.py`, `escalation.py`: formulas as in the plan.
- Choice: a size word ("chhota") resolves through history when only one candidate was ever bought; the read-back catches a wrong guess.

## 5. Agent engine, store, mock OMS (58 tests passing)
- Tool calls run one at a time in priority order: identity/language, cart, read-back, confirm, outcomes, end.
- When `read_back_order` runs, the engine speaks the code-generated summary instead of the model's wording, so the retailer hears exactly what gets confirmed. A rejected confirm triggers a fresh read-back the same way.
- A model failure produces a "please repeat" reply instead of dropping the call.
- Store: plain `sqlite3` with one JSON table, not SQLAlchemy. There is nothing relational to model here.
- Tests use a scripted fake model. One test builds the real Gemini config offline to catch schema mistakes.
- Not yet verified: a live Gemini call (no API key yet).

## 6. Voice and Call Console
- Each turn streams newline-delimited events over plain HTTP, not a websocket. The browser only needs server-to-client updates within one request.
- A turn runs on its own thread, so a dropped connection cannot leave it half done; a second turn while one is running is rejected.
- The client audio queue plays the filler, then the reply. A new push-to-talk clears it.
- Sarvam failure falls back to browser speech. WebM is sent as recorded.
- Not yet verified: live Sarvam STT/TTS, microphone capture, latency target.

## 7. Scenario Lab (69 tests passing)
- 19 dataset scenarios plus 6 surprise scenarios, pass criteria checked in code; the 6 surprise ones also have scripted tests.
- Lab records are flagged and ignored by real calling, so the "do not call" scenario does not block a retailer.
- Not yet run: the live Lab (needs the Gemini key). Expect some prompt tuning after the first run.

## 8. Research that changed the plan
- SETU: by November 2026 phase 1 was about 70% complete and SETU 2.0 is AI-enabled. Saathi is now framed for the expanded reach and SETU 2.0, not the original 1M to 1.5M expansion.
- TRAI: no primary text could be read. Rules are marked unconfirmed and the conservative 140-series is assumed.

## 9. P1 pages, deck and docs
- Mistake fixed: writing `README.md` overwrote the original `readme.md` (Windows ignores case). The original text was restored and the setup guide is now `SETUP.md`.
- Outcomes, Call Planner, Business Case pages; `app/business.py` feeds both the page and the deck.
- `deck/build_deck.py` (13 slides), `docs/`, `SETUP.md`.
- Checked the pages in headless Edge with the scripted model: a full order completes in the console. The deck was generated but not visually checked.

## Open
- Add keys, run the live Lab, tune prompts until all 25 pass repeatedly.
- Manual voice test in Chrome and latency measurement.
- Have a native speaker check the fixed sentences in `app/domain/i18n.py`.
- The greeting does not yet say the call is automated and recorded.
- P2: hands-free mode, sentence streaming if latency needs it, backup video.

## 10. First live run (keys added)
- Model choice: `gemini-3.8-flash` timed out on this key (504/503) and `gemini-3.6-flash` was slow with default thinking. Default is now `gemini-3.5-flash-lite` (about 1 s a call); thinking is set to low (`GEMINI_THINKING`).
- The key is on the Gemini free tier: 15 requests a minute and a small daily cap per model. Added `GEMINI_RPM` (set to 14 in `.env`), retry that honours the server's "retry in Ns", and a 30 s request timeout.
- Sarvam verified live: Hindi and Tamil TTS about 1 s, STT read the Hindi audio back correctly in 0.4 s; 30 filler clips rendered at startup; the greeting returns Tamil audio for R010; R001 returns the Do-Not-Call block.
- First full Lab run (before fixes): 17/25. Of the 8 failures, 5 were simulator ending early (the simulated retailer said "done" before confirming), 1 was a wrong scenario brief (CS07: the retailer stated 24 pieces per box, so 48 was correct), and 2 were real agent bugs:
  - CS11: the model copied a quantity from purchase history for "a few more than last time".
  - CS18: it added an item from garbled speech after a half-heard "haan".
- Fixes: a code check that the quantity must appear in what the retailer said (or be a suggestion they accepted), a per-item `unclear` flag and an `unclear_speech` tool, prompt rules, an empty-reply retry in the simulator, a clearer CS07 brief. 76 offline tests pass.
- After the fixes only CS01 and CS02 re-ran live (both pass) before the key's daily quota ran out for both Flash models. The other scenarios are NOT re-verified.
- Next: re-run the Lab with a billing-enabled key (or after the daily reset); expect more prompt tuning for CS04, CS05, CS12, CS18, SP1, SP3.

## 11. Sarvam as the agent's brain (2026-12-10)
- Added `app/agent/llm_sarvam.py`; `LLM_PROVIDER` picks Sarvam whenever `SARVAM_LLM_API_KEY` is set. Gemini remains as an option. The voice key (`SARVAM_API_KEY`) is unchanged.
- Model: `sarvam-105b-conversations`. In a bare probe it claimed to add items without calling the tool, but with the real agent prompt it was far better than `sarvam-105b`, at about 0.5 s a call.
- First live Lab run: 23/25.
- Repeating one order conversation exposed that only 2 of 6 runs placed the right order. Causes: the model did not know it had already greeted, and it invented products (and the retailer's words for them).
- Fixes: the greeting is now in the system prompt; a code rule rejects any product nobody named on the call; clearer tool errors; temperature 0.1. Result: 8 of 8.
- Language switching is now detected in code (the model kept replying in Hindi after the retailer moved to English).
- Prompt: suggest due items once only, nothing after a complaint.
- Two test briefs fixed because the simulated retailer was not performing the scenario (SP3 accepted extras; CS05/SP1 did not stay in English).
- Last full run: 23/25, both misses in language-switch briefs. After rewording them: SP1 3/3, CS05 2/3 (the miss was the simulated retailer hanging up before saying yes).

## 12. Web app redesign
- Replaced five separate pages with one app (sidebar, hash routes), so a live call survives switching screens. Still plain HTML/JS/CSS, no build step, no CDN.
- Call screen: searchable shop list with demo shortcuts, progress steps, live order, "Try saying" chips, tap-to-talk, plain-English activity feed (technical detail folded away), result card with order slip.
- Checked in headless Edge with the live model: full order, Do-Not-Call block, all screens, 390 px phone width, and voice input through a fake microphone (4.8 s from end of speech to spoken reply).
- 93 offline tests pass.

## 13. Submission decks (2026-12-10)
- Replaced the 13-slide table deck with the two decks the submission asks for: `Marico_Saathi_Solution.pptx` (5 slides: overview, architecture, call logic, tech stack, integrations) and `Marico_Saathi_Scalability.pptx` (3 slides: staged roadmap, 5-lakh sizing, production architecture). PDF copies exported through PowerPoint.
- Still built by `deck/build_deck.py` with python-pptx (no Node here). Native charts; diagrams are editable shapes. Figures come from the workbook, `app/business.py` and `docs/scorecard.json`.
- Concurrency by calling window uses the dataset's own window preferences (12/29/19/40%).
- Pilot and regional outlet counts and the stage gates (e.g. order accuracy 99%+) are proposals, labelled as such on the slide.
- Checked by rendering every slide through PowerPoint; both decks pass the OOXML validator.

## 13. Call disclosure
- The greeting now says the call is automated and being recorded, in all 11 languages, before the identity question. A test checks every language.
- Note: the prototype stores the text transcript of a call, not the audio.
- The translated sentences should be checked by native speakers along with the other fixed lines.
