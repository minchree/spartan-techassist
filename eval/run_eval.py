"""End-to-end eval: every scenario through the real graph, scored against section 2.2.

    .venv\\Scripts\\python -m eval.run_eval                 # full run: calls Claude, costs money
    .venv\\Scripts\\python -m eval.run_eval --limit 3       # first three scenarios (a smoke run)
    .venv\\Scripts\\python -m eval.run_eval --only a,b      # chosen scenarios (a smoke run)
    .venv\\Scripts\\python -m eval.run_eval --summary-only  # rebuild summary.md: new ratings,
                                                          # causes, or spot-check ticks

Each scenario is one conversation through `run_turn`, the UI's entry point: its message, then
its `follow_up_action` (a button or a typed reply), then, when a ticket draft appears, the
confirmation card submitted with the scenario's `form`. Satisfaction comes from the tester
ratings in eval/results/tester_ratings.csv. Tickets go through the real MCP server
on the simulated backend, whatever .env says. The passages each Knowledge call received are
recorded, and the judge (eval/judge.py) checks every answer against them.

Writes eval/results/runs/<stamp>.csv (one row per scenario), <stamp>.json (rows and judged
answers), <stamp>-tickets.json (the simulated tickets), spot_check.md, and summary.md. Smoke
runs are saved as <stamp>-partial.* and never reach the summary.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import yaml

from eval import metrics as m
from eval.judge import judge_answer
from techassist import llm, mcp_client
from techassist.config import PROJECT_ROOT, load_settings
from techassist.graph import build_graph, run_turn
from techassist.rag import retrieve as rag
from techassist.rag.ingest import load_sources
from techassist.state import ACTIONS

RESULTS_DIR = PROJECT_ROOT / "eval" / "results"
RUNS_DIR = RESULTS_DIR / "runs"
SUMMARY_PATH = RESULTS_DIR / "summary.md"
SPOT_CHECK_PATH = RESULTS_DIR / "spot_check.md"
# Ratings from the tester sessions (eval/satisfaction_protocol.md). The app writes them here
# when FEEDBACK_PATH points at this file, so ratings from building and testing never count;
# `python -m eval.pull_ratings` adds the hosted app's ratings from GitHub.
TESTER_RATINGS_PATH = RESULTS_DIR / "tester_ratings.csv"
CAUSES_PATH = PROJECT_ROOT / "eval" / "miss_causes.yaml"
SPOT_CHECK_SIZE = 5

CSV_FIELDS = [
    "id", "expected_category", "category", "expected_route", "route", "trace", "turns",
    "escalate_expected", "escalated", "first_seconds", "total_seconds", "answers_judged",
    "answers_grounded", "judge_notes", "expected_source_url", "cited_urls", "source_hit",
    "ticket_expected", "ticket_by", "ticket_id", "ticket_complete", "ticket_missing",
    "input_tokens", "output_tokens", "cost_usd", "judge_input_tokens", "judge_output_tokens",
    "judge_cost_usd", "error",
]


def force_simulated(tickets_path: Path) -> None:
    """Send every ticket to a fresh simulated file, whatever .env says.

    The values are set directly in the environment; loading .env later never overrides a
    variable that is already set, so the GitHub token stays blank for the whole run."""
    os.environ["TICKET_BACKEND"] = "simulated"
    os.environ["SIMULATED_TICKETS_PATH"] = str(tickets_path)
    os.environ["GITHUB_TOKEN"] = ""


class PassageRecorder:
    """Stands in for rag.retrieve and keeps the passages each Knowledge call was given."""

    def __init__(self, retrieve):
        self.retrieve = retrieve
        self.calls: list[list] = []

    def __call__(self, *args, **kwargs):
        passages = self.retrieve(*args, **kwargs)
        self.calls.append(list(passages))
        return passages


def _kind(state: dict) -> str | None:
    return (state.get("reply") or {}).get("kind")


def _tokens(calls: list[dict]) -> tuple[int, int, float]:
    tokens_in = sum(c.get("input_tokens", 0) for c in calls)
    tokens_out = sum(c.get("output_tokens", 0) for c in calls)
    cost = sum(m.cost_usd(c.get("model"), c.get("input_tokens", 0), c.get("output_tokens", 0))
               for c in calls)
    return tokens_in, tokens_out, cost


def run_scenario(graph, scenario: dict, recorder: PassageRecorder, judge) -> tuple[dict, list[dict]]:
    """One conversation. Returns its row and the judged answers (for the spot check)."""
    thread = f"eval-{scenario['id']}-{uuid.uuid4().hex[:8]}"
    turns: list[tuple] = []  # (Turn, the passages Knowledge saw in that turn, or None)

    def step(**kwargs) -> dict:
        seen = len(recorder.calls)
        turn = run_turn(graph, thread, **kwargs)
        turns.append((turn, recorder.calls[-1] if len(recorder.calls) > seen else None))
        return turn.state

    state = step(message=scenario["message"])
    action = scenario.get("follow_up_action")
    if action:
        state = step(action=action) if action in ACTIONS else step(message=action)
    if _kind(state) == "ticket_draft" and state.get("ticket_draft") and scenario.get("form"):
        step(action="submit_ticket", ticket_edits=m.fill_form(state["ticket_draft"], scenario["form"]))

    states = [turn.state for turn, _ in turns]
    ticket, ticket_by = None, ""
    for s in states:
        made = s.get("ticket")
        if made and made.get("id"):
            if made.get("backend") != "simulated":
                raise RuntimeError(
                    f"Scenario {scenario['id']} got a ticket from the {made.get('backend')} "
                    "backend. The eval only files simulated tickets, so it stopped.")
            ticket, ticket_by = made, ("Escalation" if _kind(s) == "escalation" else "Workflow")

    answers, errors, judge_calls = [], [], []
    first_answer = None
    for turn, passages in turns:
        s = turn.state
        if _kind(s) != "answer" or not passages:
            continue
        first_answer = first_answer or s
        question, text = s.get("user_message") or "", s["reply"]["text"]
        try:
            result = judge(question, text, passages)
        except llm.LLMError as error:
            errors.append(f"judge failed: {error}")
            continue
        judge_calls.append(result.call)
        answers.append({
            "scenario": scenario["id"], "question": question, "answer": text,
            "verdict": result.verdict,
            "passages": [{"n": n, "title": p.title, "url": p.url, "text": p.text}
                         for n, p in enumerate(passages, 1)],
        })
    errors += [s["reply"]["text"][:160] for s in states if _kind(s) == "unavailable"]

    expected_urls = m.as_list(scenario.get("expected_source_url"))
    cited = [src["url"] for src in (first_answer or {}).get("sources") or [] if src.get("cited")]
    source_hit = None if not expected_urls else any(url in cited for url in expected_urls)
    missing = m.ticket_missing(ticket)
    tokens_in, tokens_out, cost = _tokens([c for s in states for c in s.get("llm_calls") or []])
    judge_in, judge_out, judge_cost = _tokens(judge_calls)

    row = {
        "id": scenario["id"],
        "expected_category": scenario["expected_category"],
        "category": states[0].get("category") or "",
        "expected_route": scenario["expected_route"],
        "route": m.route_of(_kind(states[-1])),
        "trace": " | ".join(" > ".join(s.get("route_trace") or []) for s in states),
        "turns": len(states),
        "escalate_expected": scenario["expected_route"] == "escalate",
        "escalated": any(_kind(s) == "escalation" for s in states),
        "first_seconds": round(turns[0][0].seconds, 2),
        "total_seconds": round(sum(turn.seconds for turn, _ in turns), 2),
        "answers_judged": len(answers),
        "answers_grounded": sum(bool(a["verdict"].get("grounded")) for a in answers),
        "judge_notes": " | ".join(a["verdict"].get("note", "") for a in answers
                                  if not a["verdict"].get("grounded")),
        "expected_source_url": " ".join(expected_urls),
        "cited_urls": " ".join(cited),
        "source_hit": source_hit,
        "ticket_expected": scenario["expected_route"] in ("ticket", "escalate"),
        "ticket_by": ticket_by,
        "ticket_id": (ticket or {}).get("id") or "",
        "ticket_complete": not missing,
        "ticket_missing": ", ".join(missing),
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "cost_usd": round(cost, 5),
        "judge_input_tokens": judge_in,
        "judge_output_tokens": judge_out,
        "judge_cost_usd": round(judge_cost, 5),
        "error": " | ".join(errors),
    }
    return row, answers


def run_all(scenarios: list[dict], judge=judge_answer, progress=None) -> tuple[list[dict], list[dict]]:
    """Run every scenario with the passage recorder in place; retrieval is restored after."""
    original = rag.retrieve
    recorder = PassageRecorder(original)
    rag.retrieve = recorder
    rows, answers = [], []
    try:
        graph = build_graph()
        for index, scenario in enumerate(scenarios, 1):
            row, judged = run_scenario(graph, scenario, recorder, judge)
            rows.append(row)
            answers += judged
            if progress:
                progress(index, len(scenarios), row)
    finally:
        rag.retrieve = original
    return rows, answers


# --- Files ------------------------------------------------------------------------------------


def write_run(run: dict, runs_dir: Path, stamp: str) -> dict[str, Path]:
    """The run's CSV and JSON. The JSON keeps passage titles and links; their text goes only
    into spot_check.md, to keep the saved runs small."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    csv_path, json_path = runs_dir / f"{stamp}.csv", runs_dir / f"{stamp}.json"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(run["rows"])
    slim = dict(run, answers=[
        dict(a, passages=[{k: p[k] for k in ("n", "title", "url")} for p in a["passages"]])
        for a in run.get("answers", [])
    ])
    json_path.write_text(json.dumps(slim, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"csv": csv_path, "json": json_path}


def load_runs(runs_dir: Path) -> list[dict]:
    runs = []
    for path in sorted(runs_dir.glob("*.json")):
        if path.name.endswith("-tickets.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "rows" in data:
            runs.append(data)
    return runs


def load_ratings(path: Path) -> list[float]:
    """Star ratings from the feedback log (1 to 5); anything else is skipped."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        ratings = []
        for row in csv.DictReader(handle):
            try:
                value = float(row.get("rating") or "")
            except ValueError:
                continue
            if 1 <= value <= 5:
                ratings.append(value)
    return ratings


def load_causes(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def rebuild_summary(runs_dir: Path = RUNS_DIR, summary_path: Path = SUMMARY_PATH,
                    feedback_path: Path = TESTER_RATINGS_PATH, causes_path: Path = CAUSES_PATH,
                    spot_check_path: Path = SPOT_CHECK_PATH) -> Path:
    spot_check = spot_check_path.read_text(encoding="utf-8") if spot_check_path.exists() else None
    text = m.render_summary(load_runs(runs_dir), load_ratings(feedback_path),
                            load_causes(causes_path), spot_check)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(text, encoding="utf-8")
    return summary_path


# --- Command line -------------------------------------------------------------------------------


def _print_progress(index: int, total: int, row: dict) -> None:
    right = row["route"] == row["expected_route"] and row["category"] == row["expected_category"]
    print(f"[{index:2}/{total}] {row['id']}: {row['category'] or '-'}, {row['route']} "
          f"({row['first_seconds']:.1f} s) {'ok' if right else 'MISS'}"
          + (f"  {row['error']}" if row["error"] else ""), flush=True)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Run the end-to-end eval.")
    parser.add_argument("--limit", type=int, help="run only the first N scenarios")
    parser.add_argument("--only", help="run only these scenario IDs, comma-separated")
    parser.add_argument("--summary-only", action="store_true",
                        help="rebuild summary.md from the saved runs without running anything")
    args = parser.parse_args(argv)

    if args.summary_only:
        print(f"Wrote {rebuild_summary().relative_to(PROJECT_ROOT)}")
        return 0

    scenarios = m.load_scenarios()
    problems = m.check_scenarios(scenarios, {s["url"] for s in load_sources()})
    if problems:
        print("Fix eval/scenarios.yaml first:\n- " + "\n- ".join(problems))
        return 1
    selected = scenarios
    if args.only:
        wanted = [x.strip() for x in args.only.split(",") if x.strip()]
        unknown = set(wanted) - {s["id"] for s in scenarios}
        if unknown:
            print(f"No scenario called: {', '.join(sorted(unknown))}")
            return 1
        selected = [s for s in scenarios if s["id"] in wanted]
    if args.limit:
        selected = selected[: args.limit]
    partial = len(selected) < len(scenarios)

    started = datetime.now()
    stamp = started.strftime("%Y%m%d-%H%M%S") + ("-partial" if partial else "")
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    force_simulated(RUNS_DIR / f"{stamp}-tickets.json")
    settings = load_settings()
    if settings.problems():
        print("Setup problems:\n- " + "\n- ".join(settings.problems()))
        return 1

    print(f"Running {len(selected)} scenario(s) with {settings.anthropic_model}; tickets go to "
          "the simulated backend.", flush=True)
    try:
        rows, answers = run_all(selected, progress=_print_progress)
    finally:
        mcp_client.close()
    run = {"started": started.isoformat(timespec="seconds"), "model": settings.anthropic_model,
           "complete": not partial, "rows": rows, "answers": answers}
    paths = write_run(run, RUNS_DIR, stamp)
    if not partial:
        picked = m.pick_spread(answers, SPOT_CHECK_SIZE)
        if picked:
            SPOT_CHECK_PATH.write_text(
                m.render_spot_check(picked, run["started"], run["model"]), encoding="utf-8")
        rebuild_summary()

    print()
    print("\n".join(m._metrics_table(m.compute_metrics(rows, load_ratings(TESTER_RATINGS_PATH)))))
    spent = sum(r["cost_usd"] + r["judge_cost_usd"] for r in rows)
    print(f"\nRun cost about ${spent:.2f}. Rows: {paths['csv'].relative_to(PROJECT_ROOT)}"
          + ("" if partial else f"; summary: {SUMMARY_PATH.relative_to(PROJECT_ROOT)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
