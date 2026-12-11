# Phase 6 evidence: screenshots, README and report notes

Run 2026-12-10 on Windows 11, Python 3.12.10, claude-opus-5-5.

## The Phase 6 checks

| Check | Result | Evidence |
|---|---|---|
| `scripts/capture_screens.py` drives the app with Playwright at 1440×900 through real scenarios and saves six screenshots | Done, against the live GitHub backend. One run made four model calls and filed [issue #3](https://github.com/minchree/spartan-techassist-tickets/issues/3) (VPN, Medium) and [issue #4](https://github.com/minchree/spartan-techassist-tickets/issues/4) (unrecognized Duo push, High), both with the seven-field table, the footer line and the category, priority and `techassist` labels | `docs/screenshots/01-welcome.png` to `06-agent-trace.png` |
| pytest and eval output saved | 316 passed, 1 warning (the existing PySocks `DependencyWarning` from urllib3) in 70 s. The retrieval eval and the summary rebuild reproduce the committed results exactly | `docs/evidence/pytest-output.txt`, `docs/evidence/eval-output.txt` |
| README | Purpose, a Mermaid diagram generated from the compiled graph, the agents table, a PowerShell quick start, every setting, the commands, the MCP pointer, sources, privacy, results, limitations and a screenshot gallery. `tests/test_readme.py` (5 tests) fails if the diagram drifts from the graph or if a module, file, setting or screenshot it names is missing | `README.md`, `tests/test_readme.py` |
| Module docstrings | All 31 modules in `app.py`, `techassist/`, `mcp_server/`, `eval/` and `scripts/` start with a docstring naming the job, and the agent modules name their agent; all 22 test modules (other than the empty `tests/__init__.py`) do too. No change was needed | the files themselves |
| Report notes | Draft text for sections 4.1, 4.2, 4.3, 4.6, 5 and 7, with the evidence file behind each number | `docs/report-notes.md` |
| Fresh clone set up from the README alone | Passed: installed, built the index (60 chunks from 10 sources), 316 tests passed, and the app started and answered a question | below |

## How the screenshots were taken

| Screenshot | What the script did |
|---|---|
| `01-welcome.png` | Opened the app and waited until the sidebar's last line and the three example questions were drawn |
| `02-question-answer.png` | Typed "I can't connect to the SJSU VPN off campus." and waited for the answer; Intake → Knowledge, best match 0.70 |
| `03-sources.png` | Scrolled so the sources card and the That fixed it, Try again and Create ticket buttons sit above the privacy notice |
| `04-ticket-created.png` | Clicked Create ticket, filled the empty fields on the confirmation card (device, steps tried), clicked Submit ticket; issue #3 |
| `05-escalation.png` | New conversation, then "I got a Duo push I didn't start and I approved it by mistake."; Intake → Escalation in 5.3 s, issue #4 |
| `06-agent-trace.png` | The sidebar after that escalation, with the window stretched to the sidebar's height so the MCP tools, backend and model fit |

Two trial runs on the simulated backend came first, so the selector and scrolling fixes cost no live issues. A first welcome screenshot was blank, because the app starts the MCP server before it draws the chat; the script now waits for the last things drawn, and `--first 1` retook only that screen.

## Fresh clone

A clone of commit `3e08fa5` into an empty temporary folder, set up with the README's quick-start commands and nothing else:

| README step | Command | Result |
|---|---|---|
| 1. Clone and install | `git clone …`, `py -3.12 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt` | Installed every pinned package in 393 s, exit 0 |
| 2. Settings | `Copy-Item .env.example .env` | Simulated ticket backend, no keys in the file |
| 3. Claude sign-in | `ant auth login` | Already signed in on this PC (`ant auth status` shows an active profile), so the step was not repeated |
| 4. Knowledge base | `.venv\Scripts\python -m techassist.rag.ingest build` | 60 chunks from 10 sources, the same counts as the working copy |
| 5. Tests | `.venv\Scripts\python -m pytest` | 316 passed, 1 warning, in 70 s |
| 5. App | `.venv\Scripts\python -m streamlit run app.py` | Health check `ok`; the welcome screen and example questions drew with no warnings in the sidebar; "Is Adobe Creative Cloud free for students?" was answered by Intake → Knowledge in 8.3 s (2 model calls, best match 0.87), citing the Adobe FAQ page |

Two differences from a grader's run, neither of which changes what was installed: the commit was cloned from the local repository because it had not been pushed yet, and the app ran on port 8503 without opening a browser because the development copy was already using 8501. The temporary folder was deleted afterwards.

## Waiting for Emma

- The tester sessions for User satisfaction and the five-answer grounding spot check, as in `docs/evidence/phase5.md`.
- Pasting the report notes into the project document.
