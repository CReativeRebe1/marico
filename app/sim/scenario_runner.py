"""Run scenarios and save a scorecard.

    python -m app.sim.scenario_runner                 # all 25
    python -m app.sim.scenario_runner CS07 SP5 --repeat 3
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

from app import config
from app.agent.engine import CallSession
from app.data.loader import Repo, load_repo
from app.sim.retailer_sim import SimulatedRetailer
from app.sim.scenarios import BY_ID, SCENARIOS, Scenario

MAX_TURNS = 10
SCORECARD = config.ROOT / "docs" / "scorecard.json"
# Seconds between turns, for free-tier rate limits.
DELAY = float(os.getenv("SIM_DELAY", "0"))


def pick_retailer(repo: Repo, sc: Scenario) -> str:
    pool = [r for r in repo.retailers.values() if r.distributor_id == sc.distributor and not r.dnc]
    return next((r for r in pool if r.language == sc.language), pool[0]).id


def run_one(sc: Scenario, llm, sim=None) -> dict:
    repo = load_repo()
    result = {"id": sc.id, "title": sc.title, "passed": False, "checks": [], "transcript": [], "error": None}
    try:
        session = CallSession(repo, pick_retailer(repo, sc), llm, channel="lab", override_dnc=True)
        sim = sim or SimulatedRetailer(llm, session.retailer.name, session.retailer.language, sc.persona)
        line = session.greeting
        errors = []
        for _ in range(MAX_TURNS):
            said = sim.say(line)
            if said is None:
                break
            events = list(session.turn_events(said))
            errors += [e["message"] for e in events if e["type"] == "error"]
            line = events[-1]["text"]
            if session.ended:
                break
            time.sleep(DELAY)
        checks = [{"name": n, "ok": bool(ok)} for n, ok in sc.checks(session)]
        result.update(checks=checks, passed=all(c["ok"] for c in checks) and not errors,
                      retailer_id=session.retailer.id, outcome=session.outcome, transcript=session.transcript,
                      tools=[{"turn": t["turn"], "name": t["name"], "status": t["result"]["status"]}
                             for t in session.tool_log],
                      error="; ".join(errors[:2]) or None)
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
    return result


def load_scorecard() -> dict:
    return json.loads(SCORECARD.read_text(encoding="utf-8")) if SCORECARD.exists() else {"results": {}}


def save_result(result: dict) -> None:
    card = load_scorecard()
    card["results"][result["id"]] = result
    SCORECARD.parent.mkdir(exist_ok=True)
    SCORECARD.write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    from app.agent.llm import make_llm
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*", choices=[*BY_ID, []])
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    llm = make_llm()
    failed = 0
    for sc in [BY_ID[i] for i in args.ids] or SCENARIOS:
        runs = [run_one(sc, llm) for _ in range(args.repeat)]
        passes = sum(r["passed"] for r in runs)
        worst = next((r for r in runs if not r["passed"]), runs[-1])
        save_result({**worst, "runs": len(runs), "passes": passes})
        failed += passes < len(runs)
        misses = [c["name"] for c in worst["checks"] if not c["ok"]]
        print(f"{sc.id:5} {passes}/{len(runs)}  {sc.title}  {misses or ''} {worst['error'] or ''}", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
