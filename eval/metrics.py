"""The end-to-end eval's pure parts: scenario checks, the route a conversation took, ticket
completeness, percentiles, cost, the six metrics from section 2.2 of the project document,
and the text of eval/results/summary.md and spot_check.md.

eval/run_eval.py does the running; everything here is plain data in, plain data out, and is
table-tested in tests/test_eval_metrics.py.
"""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

from techassist.config import PROJECT_ROOT
from techassist.state import CATEGORIES
from techassist.tickets import EDIT_LABELS, FIELD_LABELS, REQUIRED_EDITS

SCENARIOS_PATH = PROJECT_ROOT / "eval" / "scenarios.yaml"
ROUTES = ("answer", "follow_up", "out_of_scope", "escalate", "ticket")

# What the spec asks the scenario set to contain. A follow_up route marks a vague message.
GROUP_MINIMUMS = {"LOGIN_MFA": 4, "WIFI_VPN": 4, "CANVAS_SOFTWARE": 4,
                  "SECURITY_ESCALATION": 3, "UNKNOWN": 3, "vague": 2}
MIN_SCENARIOS = 20

# The targets from section 2.2 of the project document, in its order.
TARGETS = {
    "Classification accuracy": "≥ 80%",
    "Grounded-answer rate": "≥ 80%",
    "Workflow success": "≥ 90%",
    "Escalation accuracy": "≥ 90%",
    "Response time": "< 10 s to first answer",
    "User satisfaction": "≥ 4/5",
}
SHARE_TARGETS = {"Classification accuracy": 0.80, "Grounded-answer rate": 0.80,
                 "Workflow success": 0.90, "Escalation accuracy": 0.90}
TIME_LIMIT_SECONDS = 10.0
SATISFACTION_MIN = 4.0

# List prices in USD per million tokens (input, output). Output includes thinking tokens.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-opus-4-8": (5.00, 25.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
DEFAULT_PRICE_MODEL = "claude-opus-5-5"

_ROUTE_OF_KIND = {
    "answer": "answer",
    "no_source": "no_source",
    "follow_up": "follow_up",
    "out_of_scope": "out_of_scope",
    "escalation": "escalate",
    "ticket_created": "ticket",
    "ticket_draft": "ticket_draft",
    "ticket_failed": "ticket_failed",
    "unavailable": "error",
}


# --- Scenarios -------------------------------------------------------------------------------


def load_scenarios(path: Path = SCENARIOS_PATH) -> list[dict]:
    return list((yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("scenarios", []))


def as_list(value) -> list[str]:
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def group_of(scenario: dict) -> str:
    """The spec's bucket for a scenario: its category, or "vague" for a follow-up."""
    if scenario.get("expected_route") == "follow_up":
        return "vague"
    return scenario.get("expected_category") or "?"


def check_scenarios(scenarios: list[dict], known_urls: set[str]) -> list[str]:
    """Everything wrong with the scenario set; an empty list means it meets the spec."""
    problems, seen = [], set()
    for scenario in scenarios:
        sid = scenario.get("id") or "?"
        if sid in seen:
            problems.append(f"duplicate id '{sid}'")
        seen.add(sid)
        if not str(scenario.get("message") or "").strip():
            problems.append(f"'{sid}': no message")
        if scenario.get("expected_category") not in CATEGORIES:
            problems.append(f"'{sid}': unknown category {scenario.get('expected_category')}")
        if scenario.get("expected_route") not in ROUTES:
            problems.append(f"'{sid}': unknown route {scenario.get('expected_route')}")
        for url in as_list(scenario.get("expected_source_url")):
            if url not in known_urls:
                problems.append(f"'{sid}': {url} is not an indexed source")
        form = scenario.get("form") or {}
        if scenario.get("expected_route") == "ticket" and any(
                not str(form.get(key) or "").strip() for key in REQUIRED_EDITS):
            problems.append(f"'{sid}': a ticket scenario needs a form with "
                            f"{', '.join(REQUIRED_EDITS)}")
    counts = Counter(group_of(s) for s in scenarios)
    for group, minimum in GROUP_MINIMUMS.items():
        if counts[group] < minimum:
            problems.append(f"{group} needs at least {minimum} scenarios (has {counts[group]})")
    if len(scenarios) < MIN_SCENARIOS:
        problems.append(f"the set needs at least {MIN_SCENARIOS} scenarios (has {len(scenarios)})")
    return problems


# --- One conversation ------------------------------------------------------------------------


def route_of(kind: str | None) -> str:
    """The scenario route a reply kind stands for (ticket_created → ticket, and so on)."""
    if not kind:
        return "none"
    return _ROUTE_OF_KIND.get(kind, kind)


def fill_form(draft: dict, form: dict) -> dict:
    """What the student submits: the draft's values, with the empty ones typed in from `form`."""
    return {key: (draft.get(key) or "").strip() or (form.get(key) or "").strip()
            for key in EDIT_LABELS}


def ticket_missing(ticket: dict | None) -> list[str]:
    """The ticket's empty fields, or ["ticket"] when no ticket was created."""
    if not ticket or not ticket.get("id"):
        return ["ticket"]
    fields = ticket.get("fields") or {}
    return [key for key in FIELD_LABELS if not str(fields.get(key) or "").strip()]


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile: the smallest value with at least p% of values at or below it."""
    if not values:
        return None
    ordered = sorted(values)
    rank = math.ceil(p * len(ordered) / 100)
    return ordered[max(rank, 1) - 1]


def price_for(model: str | None) -> tuple[float, float]:
    model = model or ""
    if model in PRICES:
        return PRICES[model]
    prefixes = [name for name in PRICES if model.startswith(name)]
    return PRICES[max(prefixes, key=len)] if prefixes else PRICES[DEFAULT_PRICE_MODEL]


def cost_usd(model: str | None, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = price_for(model)
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def pick_spread(items: list, count: int) -> list:
    """`count` items evenly spaced through the list, first and last included."""
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[0]]
    last = len(items) - 1
    return [items[int(i * last / (count - 1) + 0.5)] for i in range(count)]


# --- The six metrics -------------------------------------------------------------------------


def _share(name: str, hits: int, n: int, empty: str, note: str = "") -> dict:
    value = hits / n if n else None
    return {
        "name": name, "target": TARGETS[name], "n": n, "value": value,
        "result": f"{value:.0%}" if n else empty,
        "passed": None if value is None else value >= SHARE_TARGETS[name],
        "note": note,
    }


def compute_metrics(rows: list[dict], ratings: list[float]) -> list[dict]:
    """The six metrics, in TARGETS order. `passed` is None when there is nothing to judge yet."""
    n = len(rows)
    classification = _share("Classification accuracy",
                            sum(r["category"] == r["expected_category"] for r in rows), n,
                            "no scenarios")

    judged = sum(r["answers_judged"] for r in rows)
    grounded = _share("Grounded-answer rate", sum(r["answers_grounded"] for r in rows), judged,
                      "no answers", "Claude judge on every Knowledge answer")

    ticket_rows = [r for r in rows if r["ticket_expected"]]
    from_workflow = sum(r["expected_route"] == "ticket" for r in ticket_rows)
    workflow = _share("Workflow success", sum(bool(r["ticket_complete"]) for r in ticket_rows),
                      len(ticket_rows), "no tickets",
                      f"{from_workflow} from Workflow, {len(ticket_rows) - from_workflow} "
                      "from Escalation; complete means all seven fields filled")

    expected = sum(r["escalate_expected"] for r in rows)
    caught = sum(r["escalate_expected"] and r["escalated"] for r in rows)
    false_alarms = sum(r["escalated"] and not r["escalate_expected"] for r in rows)
    escalation = _share("Escalation accuracy",
                        sum(r["escalated"] == r["escalate_expected"] for r in rows), n,
                        "no scenarios",
                        f"caught {caught} of {expected}; {false_alarms} false "
                        f"alarm{'' if false_alarms == 1 else 's'}")

    times = [r["first_seconds"] for r in rows if r.get("first_seconds") is not None]
    median = statistics.median(times) if times else None
    p90 = percentile(times, 90)
    response = {
        "name": "Response time", "target": TARGETS["Response time"], "n": len(times),
        "value": median,
        "result": f"median {median:.1f} s, p90 {p90:.1f} s" if times else "no times",
        "passed": None if median is None else median < TIME_LIMIT_SECONDS,
        "note": "time to the first reply; passes on the median",
    }

    mean = statistics.mean(ratings) if ratings else None
    satisfaction = {
        "name": "User satisfaction", "target": TARGETS["User satisfaction"], "n": len(ratings),
        "value": mean,
        "result": f"{mean:.1f} / 5" if ratings else "pending testers",
        "passed": None if mean is None else mean >= SATISFACTION_MIN,
        "note": "tester star ratings in eval/results/tester_ratings.csv",
    }
    return [classification, grounded, workflow, escalation, response, satisfaction]


# --- summary.md and spot_check.md ------------------------------------------------------------


def _when(started: str) -> str:
    return datetime.fromisoformat(started).strftime("%Y-%m-%d %H:%M")


def _pass_word(passed: bool | None) -> str:
    return {True: "Yes", False: "No", None: "Pending"}[passed]


def _metrics_table(metrics: list[dict]) -> list[str]:
    lines = ["| Metric | Target | Result | n | Pass |", "|---|---|---|---|---|"]
    lines += [f"| {x['name']} | {x['target']} | {x['result']} | {x['n']} | {_pass_word(x['passed'])} |"
              for x in metrics]
    return lines


def _cost_lines(run: dict) -> list[str]:
    rows = run["rows"]
    n = len(rows) or 1
    price_in, price_out = price_for(run.get("model"))
    spent = sum(r["cost_usd"] for r in rows)
    judge = sum(r.get("judge_cost_usd", 0) for r in rows)
    routed = sum(r["route"] == r["expected_route"] for r in rows)
    with_source = [r for r in rows if r.get("source_hit") is not None]
    lines = [
        f"Tokens per conversation: {sum(r['input_tokens'] for r in rows) / n:,.0f} input and "
        f"{sum(r['output_tokens'] for r in rows) / n:,.0f} output on average, thinking included. "
        f"Estimated cost: ${spent / n:.3f} per conversation at {run.get('model')} list prices "
        f"(${price_in:g} / ${price_out:g} per million tokens). The grounding judge added "
        f"${judge:.2f}, so the whole run cost about ${spent + judge:.2f}.",
        "",
        f"Route matched the expected one in {routed} of {len(rows)} scenarios.",
    ]
    if with_source:
        hits = sum(bool(r["source_hit"]) for r in with_source)
        lines[-1] += (f" The expected SJSU page was among the cited sources in {hits} of "
                      f"{len(with_source)} answers that name one.")
    return lines


def _scenario_table(rows: list[dict]) -> list[str]:
    lines = ["| Scenario | Expected | Got | First reply | Grounded | Ticket | Notes |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        seconds = "" if r.get("first_seconds") is None else f"{r['first_seconds']:.1f} s"
        grounded = f"{r['answers_grounded']}/{r['answers_judged']}" if r["answers_judged"] else ""
        if r["ticket_expected"] or r.get("ticket_by"):
            ticket = "complete" if r["ticket_complete"] else f"missing: {r.get('ticket_missing') or 'ticket'}"
        else:
            ticket = ""
        notes = r.get("error") or ""
        lines.append(f"| {r['id']} | {r['expected_category']}, {r['expected_route']} | "
                     f"{r['category']}, {r['route']} | {seconds} | {grounded} | {ticket} | {notes} |")
    return lines


def _miss_lines(labelled: list[tuple[str, list[dict]]], causes: dict) -> list[str]:
    lines = []
    for label, metrics in labelled:
        for x in metrics:
            if x["passed"] is not False:
                continue
            entry = causes.get(x["name"]) or {}
            cause = (entry.get("cause") or "").strip() or "Cause not yet written."
            fix = (entry.get("fix") or "").strip()
            lines.append(f"- {x['name']}: {x['result']} in the {label} run. {cause}"
                         + (f" Fix: {fix}" if fix else ""))
    return lines or ["No metric missed its target."]


def spot_check_status(text: str | None) -> str:
    """Emma's ticks in spot_check.md, counted: "[x] Agree" and "[x] Disagree"."""
    if not text:
        return "not written yet"
    agree = len(re.findall(r"\[x\]\s*Agree", text, re.IGNORECASE))
    disagree = len(re.findall(r"\[x\]\s*Disagree", text, re.IGNORECASE))
    if not agree + disagree:
        return "pending (Emma checks five answers in eval/results/spot_check.md)"
    return f"Emma agreed with the judge on {agree} of {agree + disagree} answers"


HEADER = """\
# End-to-end evaluation

Each scenario in `eval/scenarios.yaml` is an invented student. `eval/run_eval.py` sends it
through the real graph (`run_turn`, as the UI does) with Claude, the Chroma index, and the MCP
ticket server on its simulated backend. Ticket scenarios then say it's still not working (or
press Create ticket) and submit the confirmation card. A Claude judge checks every Knowledge
answer against the passages it was written from. Targets are from section 2.2 of the project
document."""


def render_summary(runs: list[dict], ratings: list[float], causes: dict,
                   spot_check: str | None = None) -> str:
    complete = sorted((r for r in runs if r.get("complete")), key=lambda r: r["started"])
    lines = [HEADER, ""]
    if not complete:
        lines.append("No complete run yet. Run `.venv\\Scripts\\python -m eval.run_eval`.")
        return "\n".join(lines) + "\n"

    latest = complete[-1]
    before = complete[0] if len(complete) > 1 else None
    latest_metrics = compute_metrics(latest["rows"], ratings)
    lines += [
        "## Results",
        "",
        f"{'After' if before else 'Latest'} run: {_when(latest['started'])}, "
        f"{len(latest['rows'])} scenarios, {latest.get('model')}.",
        "",
        *_metrics_table(latest_metrics),
        "",
        *[f"- {x['name']}: {x['note']}." for x in latest_metrics if x["note"]],
        f"- Grounding spot check: {spot_check_status(spot_check)}.",
        "",
        *_cost_lines(latest),
        "",
    ]

    labelled = [("latest", latest_metrics)]
    if before:
        before_metrics = compute_metrics(before["rows"], ratings)
        labelled = [("Before", before_metrics), ("After", latest_metrics)]
        lines += [
            "## Before and after",
            "",
            f"Before: {_when(before['started'])}. After: {_when(latest['started'])}.",
            "",
            "| Metric | Target | Before | After |",
            "|---|---|---|---|",
            *[f"| {b['name']} | {b['target']} | {b['result']} | {a['result']} |"
              for b, a in zip(before_metrics, latest_metrics)],
            "",
        ]

    lines += ["## Misses and causes", "", *_miss_lines(labelled, causes), "",
              "## Scenarios in the latest run", "", *_scenario_table(latest["rows"]), ""]
    return "\n".join(lines)


def render_spot_check(answers: list[dict], started: str, model: str) -> str:
    """The worksheet for Emma's spot check: five judged answers with their passages."""
    lines = [
        "# Grounding spot check",
        "",
        f"From the run of {_when(started)}. The judge ({model}) marked each Knowledge answer "
        "grounded or not. For each of these five, read the answer and the passages it was "
        "written from, then tick whether you agree with the judge. Rebuild the summary "
        "afterwards: `.venv\\Scripts\\python -m eval.run_eval --summary-only`.",
        "",
    ]
    for number, item in enumerate(answers, 1):
        verdict = item["verdict"]
        unsupported = "; ".join(verdict.get("unsupported_claims") or []) or "none"
        lines += [
            f"## {number}. {item['scenario']}",
            "",
            f"Question: {item['question']}",
            "",
            "Answer:",
            "",
            *[f"> {line}" if line else ">" for line in item["answer"].splitlines()],
            "",
            f"Judge: {'grounded' if verdict.get('grounded') else 'not grounded'}. "
            f"{verdict.get('note', '')} Unsupported claims: {unsupported}.",
            "",
            "<details><summary>Passages the answer was written from</summary>",
            "",
            # Fenced, so headings and lists inside the page text don't break the worksheet.
            *[f"[{p['n']}] {p['title']} ({p['url']})\n\n```text\n{p['text'].strip()}\n```\n"
              for p in item["passages"]],
            "</details>",
            "",
            "Your verdict: [ ] Agree  [ ] Disagree. Note:",
            "",
        ]
    return "\n".join(lines)
