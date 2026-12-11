# Phase 0: Repository and Environment Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** A git repo outside OneDrive with a pinned Python 3.12 venv, the project rules in `CLAUDE.md`, every environment variable documented, and one `config.py` that reads them all.

**Architecture:** Plain Python package `techassist/` plus top-level `app.py`, `mcp_server/`, `eval/`, `scripts/`, `tests/`. Settings load once from `.env` via python-dotenv into a frozen dataclass; the UI asks `config` what is missing instead of catching stack traces.

**Tech Stack:** Python 3.12.10 (python.org build via winget), pip + venv, git, gh CLI.

**Spec:** `BUILD_PROMPT.md` (Phase 0) and the project document `BUS4 118s Capstone Project Document.pdf`.

## Global Constraints

- Keys live only in `.env`; never in code, chat, or commits.
- Project folder: `%USERPROFILE%\dev\Spartan-TechAssist` (moved out of OneDrive at the Phase 0 checkpoint).
- `.gitignore` covers `.env`, `.venv/`, `data/chroma/`, `__pycache__/`, `data/simulated_tickets.json`, `data/feedback.csv`.
- `requirements.txt` pins the versions actually installed.
- Repos are created only after the user confirms names and visibility.

---

### Task 1: Repo skeleton and ignore rules

**Files:** Create `.gitignore`, package folders with `__init__.py` (`techassist/`, `techassist/agents/`, `techassist/rag/`, `mcp_server/`), data/eval/docs/scripts/tests folders.

- [ ] `git init -b main`
- [ ] Write `.gitignore`
- [ ] Verify: `git check-ignore .env` prints `.env`

### Task 2: Virtual environment and pinned requirements

- [ ] Create `.venv` from Python 3.12, upgrade pip
- [ ] Install streamlit, langgraph, anthropic, chromadb, mcp, httpx, python-dotenv, pyyaml, trafilatura, beautifulsoup4, pypdf, pytest, playwright
- [ ] Write `requirements.txt` with `==` pins for each top-level package from `pip show`
- [ ] `playwright install chromium`

### Task 3: Config module (test first)

**Files:** Create `techassist/config.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `Settings` (frozen dataclass), `load_settings(env: Mapping[str, str] | None = None) -> Settings`, `Settings.problems() -> list[str]` (human-readable setup problems for the UI), `anthropic_credentials_source(env) -> str | None` (`"api_key"`, `"profile"`, or `None`).

- [ ] Write failing tests: defaults, bad `TICKET_BACKEND`, missing GitHub token when backend is `github`, numeric parsing of `RETRIEVAL_MIN_SCORE`, empty `ANTHROPIC_API_KEY` treated as unset
- [ ] Run: `.venv\Scripts\python -m pytest tests/test_config.py -v` and watch them fail
- [ ] Implement `config.py`
- [ ] Re-run and watch them pass

### Task 4: Docs

**Files:** `CLAUDE.md` (Project rules verbatim), `.env.example`, `docs/SETUP_KEYS.md`, `docs/decisions.md`

- [ ] Copy the Project rules section into `CLAUDE.md`
- [ ] `.env.example`: every variable `config.py` reads, each with a comment
- [ ] `SETUP_KEYS.md`: PowerShell steps for `ant auth login` (API key as the alternative) and a fine-grained GitHub token limited to the tickets repo with Issues read/write

### Task 5: Import check, first commit, remotes

**Files:** `tests/test_imports.py`

- [ ] Test imports every stack package and `techassist.config`
- [ ] Commit `phase 0: repository and environment`
- [ ] 🛑 Propose `spartan-techassist` (code) and `spartan-techassist-tickets` (private); create with `gh` only after confirmation, then push
