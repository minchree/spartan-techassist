# Phase 5: Validation Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** Measure TechAssist against the six targets in section 2.2 of the project document, on 24 invented scenarios run through the real graph, and collect tester ratings in the UI.

**Architecture:** `eval/scenarios.yaml` holds the scenarios. `eval/metrics.py` is pure and table-tested: the route a run took, ticket completeness, percentiles, cost, the six metrics and the markdown summary. `eval/judge.py` asks Claude whether each Knowledge answer is supported by the passages it was given. `eval/run_eval.py` runs every scenario headless through `build_graph()` and `run_turn()` (the UI's entry point), with the real MCP ticket server forced onto the simulated backend, records the passages Knowledge saw by wrapping `rag.retrieve`, then writes `eval/results/runs/<timestamp>.csv` and `.json`, the run's simulated tickets, `eval/results/spot_check.md`, and rebuilds `eval/results/summary.md` from the saved runs, `data/feedback.csv` and `eval/miss_causes.yaml`.

**Tech Stack:** Python 3.12, LangGraph 1.3.1, anthropic 2.20 through `techassist.llm` (structured output for the judge), mcp 2.3.0 (simulated backend), Streamlit 1.68 `st.feedback("stars")`, PyYAML, pytest.

**Spec:** `BUILD_PROMPT.md`, Phase 5, and `CLAUDE.md` (Routing rules; Privacy and grounding).

## Global Constraints

- At least 20 scenarios: at least four per in-scope category, three `SECURITY_ESCALATION`, three `UNKNOWN`, two vague. Fields: `id`, `message`, `expected_category`, `expected_route` (answer | follow_up | out_of_scope | escalate | ticket), `expected_source_url` where relevant, optional `follow_up_action`.
- Targets: classification ≥ 80%; grounded answers ≥ 80% (Claude judge plus Emma's spot check of 5); workflow success ≥ 90% (ticket created with all seven fields); escalation accuracy ≥ 90%; response time < 10 s to first answer (median and 90th percentile); satisfaction ≥ 4/5 from tester ratings ("pending testers" until there are some).
- Also report tokens and estimated cost per conversation.
- The eval never files a live GitHub issue: it forces `TICKET_BACKEND=simulated` and stops if a ticket comes back from any other backend.
- Ratings go to `data/feedback.csv` without message text.
- 🛑 Before the first full run, give the estimated cost and wait for the user's OK.
- For each metric that misses, fix the cause once and rerun; `summary.md` keeps both runs as Before and After, and every miss has a one-line cause.

---

### Task 1: Scenarios

**Files:** `eval/scenarios.yaml`, `eval/metrics.py` (`load_scenarios`, `check_scenarios`), `tests/test_eval_metrics.py`

24 scenarios: LOGIN_MFA 6 (4 answers, a lost phone that must escalate, a ticket after "still not working"), WIFI_VPN 5 (3 answers, two tickets: one after "still not working", one asked for in the first message), CANVAS_SOFTWARE 5 (4 answers, one ticket through the Create ticket button), SECURITY_ESCALATION 3, UNKNOWN 3, vague 2 (expected `UNKNOWN`, `follow_up`). Ticket scenarios carry a `form` with the invented values a student would type into the confirmation card.

- [ ] Test: the shipped file passes `check_scenarios` (counts per category, unique IDs, known routes and categories, a `form` on every ticket scenario, expected URLs are indexed sources)
- [ ] Test: `check_scenarios` reports each kind of problem in a broken list
- [ ] Run: fail. Write the file and the checks. Run: pass.

### Task 2: Metrics and summary (test first)

**Files:** `eval/metrics.py`, `tests/test_eval_metrics.py`

**Produces:** `route_of(kind) -> str`; `fill_form(draft, form) -> dict`; `ticket_missing(ticket) -> list[str]`; `percentile(values, p) -> float` (nearest rank); `cost_usd(model, input_tokens, output_tokens) -> float`; `compute_metrics(rows, ratings) -> list[dict]` (one per target: name, target, result, n, passed True/False/None, note); `render_run(...)` and `render_summary(runs, ratings, causes) -> str`.

- [ ] Tables: every reply kind maps to its route; ticket completeness flags each empty field; p50 and p90 on known lists; Opus 5.5 at $4 / $20 per million tokens
- [ ] Metrics from hand-made rows: classification, grounded (judged answers only), workflow (ticket and escalate scenarios), escalation (escalate or not, over every scenario), time (passes on the median; p90 reported), satisfaction (pending with no ratings)
- [ ] Summary: one table per run (Metric | Target | Result | n | Pass), Before and After when there are two runs, a cause line for each miss (from `eval/miss_causes.yaml`, or "Cause: not yet written")
- [ ] Run: fail. Implement. Run: pass.

### Task 3: Judge and runner

**Files:** `eval/judge.py`, `eval/run_eval.py`, `tests/test_run_eval.py`

- [ ] Judge: `Verdict{grounded, unsupported_claims, note}` through `llm.parse_structured("judge", ...)`, medium effort; ignores the closing line about the buttons; passages and answers are data
- [ ] Runner per scenario: first message; then `follow_up_action` (a button name or typed text); when a draft appears and the scenario has a `form`, submit it; judge each Knowledge answer against the passages recorded for that turn
- [ ] Test with the fake model, fake retrieval and fake tickets (as in `tests/test_graph.py`): three scenarios produce the right rows and files, and a non-simulated ticket stops the run
- [ ] CLI: `--limit N` and `--only id,id` (smoke runs, kept out of the summary), `--summary-only`
- [ ] Run: fail. Implement. Run: pass.

### Task 4: Ratings in the UI and the tester protocol

**Files:** `app.py`, `techassist/agents/replies.py`, `tests/test_app.py`, `eval/satisfaction_protocol.md`

- [ ] Test: a created ticket (Workflow or Escalation) shows the stars, and a rating writes rating, category and route to `data/feedback.csv` without message text
- [ ] Run: fail. Show `render_rating` after `ticket_created`, and after `escalation` when a ticket was filed. Run: pass.
- [ ] Protocol: a 10-minute script for 3 to 5 testers (setup, three tasks, ratings, debrief, how the ratings reach `summary.md`)

### Task 5: Estimate, run, fix, rerun

- [ ] Smoke run of three scenarios (answer, ticket, escalate) to measure tokens per route and the judge
- [ ] 🛑 Estimated cost of a full run, and of the rerun; wait for OK
- [ ] Full run (Before). Read every miss, write its cause in `eval/miss_causes.yaml`, fix it once, rerun (After)
- [ ] `docs/evidence/phase5.md`, decisions, full test suite, commit "phase 5: validation", push
