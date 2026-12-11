# Phase 6: Evidence, README, and Report Notes Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** Screenshots of real runs, a README that sets the project up from a fresh clone, module docstrings throughout, and draft report text with the build's real numbers.

**Architecture:** `scripts/capture_screens.py` starts its own Streamlit server (the settings in `.env`, so the ticket goes to the live GitHub backend), drives it with Playwright at 1440×900 through real scenarios, saves six PNGs to `docs/screenshots/`, and stops the server. The README's Mermaid diagram comes from `build_graph().get_graph().draw_mermaid()`, and a test keeps the two in step. `docs/report-notes.md` drafts sections 4.1, 4.2, 4.3, 4.6, 5 and 7 of the project document from the evidence files.

**Tech Stack:** Playwright 1.66 for Python (bundled Chromium, or installed Edge), Streamlit 1.68, LangGraph 1.3.1.

**Spec:** `BUILD_PROMPT.md`, Phase 6, and the empty sections of the project document.

## Global Constraints

- Screenshots: `01-welcome.png`, `02-question-answer.png`, `03-sources.png`, `04-ticket-created.png` (live GitHub backend), `05-escalation.png`, `06-agent-trace.png`, at 1440×900.
- Invented students only. The tickets repo is the private one confirmed in Phase 4.
- 🛑 Any screenshot that needs Emma's login (a private issue page) waits for her.
- Report notes: plain sentences, neutral tone, real numbers.
- Check: a fresh clone, set up by following only the README, installs, ingests, passes pytest, and starts the app.

---

### Task 1: Screenshots and saved output

**Files:** `scripts/capture_screens.py`, `docs/screenshots/01..06`, `docs/evidence/pytest-output.txt`, `docs/evidence/eval-output.txt`

- [ ] Script: start the app on a free port, wait for its health check, then welcome → VPN question → answer → sources → Create ticket → complete the card → Submit → ticket card → New conversation → unrecognized Duo push → escalation → sidebar trace. Stop the server in all cases.
- [ ] Run it once (about $0.05 of model calls, two live issues in the private tickets repo), and look at every image.
- [ ] Save `pytest -v` output and the Phase 5 eval console output.

### Task 2: README (test first for the diagram)

**Files:** `README.md`, `tests/test_readme.py`

- [ ] Test: the README's Mermaid block equals `draw_mermaid()` of the compiled graph; every command it lists names a module that exists.
- [ ] Purpose, diagram, agents table, PowerShell quick start, environment variables, commands (ingest, test, evaluate, run, screenshots), MCP setup pointer, sources, privacy, limitations, gallery.

### Task 3: Docstrings

- [ ] Every module starts with a docstring naming its job and, where it has one, its agent; comments say why.

### Task 4: Report notes

**Files:** `docs/report-notes.md`

- [ ] 4.1 Technology Stack, 4.2 Build Sequence, 4.3 RAG Pipeline, 4.6 User Interface, 5 Testing and Validation, 7 Limitations, from the evidence files and `docs/decisions.md`.

### Task 5: Fresh clone

- [ ] Clone into a temporary folder, follow only the README: install, ingest, pytest, start the app (health check). Fix the README for anything it leaves out.
- [ ] `docs/evidence/phase6.md`, commit "phase 6: evidence, README and report notes", push.
- [ ] Final message: the checklist table (Dev 1–10, RAG 1–10, MCP 1–4, UX 1–10, Required screens).
