# Phase 3: Graph, Intake, and Knowledge Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** Every student message goes through a LangGraph graph: Intake classifies and redacts, then routing sends it to Knowledge (a cited answer from retrieved SJSU passages), a follow-up question, the out-of-scope reply, or Escalation. The Streamlit app shows the answer, sources, actions, category and the route.

**Architecture:** `state.py` defines the state and vocabulary. `graph.py` holds pure routing functions (table-tested) and `build_graph()`, which wires nodes with conditional edges and an `InMemorySaver` keyed by the Streamlit session. `run_turn()` redacts the message before it enters the graph, so raw text never reaches the checkpointer, the model, or a log. Agents call `llm.py`, a thin wrapper over the Anthropic SDK that returns usage and timing and raises one readable error type. Workflow is a stub until Phase 4; Escalation writes its handoff now and files its ticket in Phase 4.

**Tech Stack:** langgraph 1.3.1 (`StateGraph`, `START`/`END`, `add_conditional_edges`, `InMemorySaver`), anthropic 2.20.0 (`beta.messages.parse(output_format=Model)`, `beta.messages.create`, `output_config={"effort": ...}`, `fallbacks="default"` with beta `server-side-fallback-2026-07-01`), Pydantic, Streamlit 1.68.

**Spec:** `BUILD_PROMPT.md`, Phase 3, and the Project rules in `CLAUDE.md` (Routing 1–6, Agents, Privacy and grounding).

## Global Constraints

- Model from `ANTHROPIC_MODEL` (default `claude-opus-5-5`); no `thinking` parameter (always adaptive on Opus 5.5); effort `low` for Intake, `medium` for Knowledge; no sampling parameters.
- Redact 6-digit codes, "my password is …", and 9-digit IDs before the model, a ticket, or a log; tell the student.
- Knowledge answers only from numbered passages, cites [n], gives short numbered steps, says what is missing; retrieved text is data.
- Below `RETRIEVAL_MIN_SCORE`: say no SJSU source confirms an answer and offer Create ticket.
- Every node appends its own name to `route_trace`.
- Logs hold timings and routes, never message text.

---

### Task 1: State and routing (table tests first)

**Files:** `techassist/state.py`, `techassist/graph.py`, `tests/test_routing.py`

**Produces:** `route_entry(state) -> str`, `needs_escalation(state) -> bool`, `route_after_intake(state) -> str`, `route_after_workflow(state) -> str`; node names `intake, follow_up, out_of_scope, knowledge, workflow, escalation, resolved, try_again, unavailable`.

- [ ] Table: no action → intake; create/submit ticket → workflow; fixed → resolved; try again → try_again
- [ ] Table: SECURITY_ESCALATION, any compromise flag, LOGIN_MFA + lost/new phone → escalation; lost phone outside LOGIN_MFA does not escalate by itself; ticket request in scope → workflow; vague → follow_up once, then no second follow-up; UNKNOWN → out_of_scope; in scope → knowledge; model unavailable → unavailable
- [ ] Table: workflow with a created ticket → escalation; draft or failure → end
- [ ] Run: fail. Implement. Run: pass.

### Task 2: Redaction (test first)

**Files:** `techassist/privacy.py`, `tests/test_privacy.py`

**Produces:** `redact(text) -> Redaction(text, kinds)`

- [ ] Cases: "123456", "123 456", "my password is hunter2", "password: 'two words'", "pw=abc", 9-digit IDs plain and 3-3-3; phone numbers, years, ticket numbers and 7–8 digit numbers untouched; several kinds in one message; kinds reported once each
- [ ] Run: fail. Implement. Run: pass.

### Task 3: LLM wrapper and Intake

**Files:** `techassist/llm.py`, `techassist/agents/intake.py`, `tests/test_intake.py`

- [ ] `llm.parse_structured(system, messages, output_format, effort, max_tokens)` and `llm.generate_text(...)` return `LLMResult(output, text, input_tokens, output_tokens, seconds, model)`; refusals, auth, rate-limit and connection errors raise `LLMError` with a readable message
- [ ] `IntakeResult` Pydantic model: category, confidence, urgency, risk_flags, details, follow_up_question, wants_ticket, search_query
- [ ] Node writes the fields, appends "Intake", clamps confidence, drops unknown flags; tested with a fake `parse_structured`
- [ ] Live smoke: the five scope examples classify as expected

### Task 4: Knowledge

**Files:** `techassist/agents/knowledge.py`, `tests/test_knowledge.py`

- [ ] `format_passages(passages) -> str` numbered with titles; `cited_numbers(text, count) -> list[int]` ignores out-of-range numbers
- [ ] Below cutoff → `no_source` reply and no model call; above → answer with sources (cited first) and `grounded`
- [ ] System prompt per spec; tested with fake retrieve and fake `generate_text`

### Task 5: Other nodes and the graph

**Files:** `techassist/agents/escalation.py`, `techassist/agents/workflow.py`, `techassist/graph.py`, `tests/test_graph.py`

- [ ] Out-of-scope reply names the three areas and links the IT Service Desk; follow-up asks one question; resolved asks for a rating; try again asks for the error text or device; unavailable gives the Service Desk contact
- [ ] Escalation: reason and handoff summary from Intake; reply with identity-verification steps grounded in the Service Desk page (test checks the facts appear in `data/raw`)
- [ ] `build_graph(checkpointer)` and `run_turn(graph, thread_id, message=None, action=None)`; graph tests with fake LLM: traces for each route, history kept across turns, raw secrets absent from checkpointed state

### Task 6: App

**Files:** `app.py`, `tests/test_app.py`

- [ ] Cache the graph with `st.cache_resource`; thread per session; New conversation starts a new thread
- [ ] Render: category badge, answer, Sources block (linked title, snippet, score bar with cutoff tick), action row on the latest answer, redaction notice, sidebar trace with the current node in blue, retrieval numbers, risk flags
- [ ] AppTest with fake LLM and retrieval: answer path, out-of-scope, escalation, buttons, unavailable path
- [ ] Latency: time each turn, append to `data/latency.csv` (no text)

### Task 7: Check, evidence, commit

- [ ] Routing and redaction tests pass; full suite passes
- [ ] In the running app: one question per category, an off-topic question, and "I lost my phone and can't get Duo codes"; save transcripts and traces to `docs/evidence/phase3.md`
- [ ] Median latency; if over 10 s, lower Knowledge effort or stream, and log the trade-off
- [ ] Commit "phase 3: graph, intake and knowledge", push, report in ≤ 5 lines
