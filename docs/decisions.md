# Decisions

One line per trade-off: what was chosen, why, and the alternative that was passed over.

| Phase | Choice | Why | Alternative |
|---|---|---|---|
| 0 | Project lives in `%USERPROFILE%\dev\Spartan-TechAssist`, outside OneDrive | OneDrive syncs thousands of `.venv` files and can lock Chroma's SQLite file mid-write | Keep it in the OneDrive Desktop folder |
| 0 | Python 3.12.10 from python.org (installed with winget) | Matches the stack spec; the Microsoft Store 3.13 build redirects some AppData writes, which confuses tools that cache downloads | Use the Store Python 3.13 already on the PC |
| 0 | Pin `langgraph` 1.3.1, `langgraph-sdk` 0.4.15, `langsmith` 0.16.10, `langchain-core` 1.9.3 (one release behind) | The next releases switched to `meteorjson`, whose DLL Windows Smart App Control blocked; these use `orjson` and install on PCs with Smart App Control on or off | Latest releases, which need Smart App Control turned off on every PC that runs the app |
| 0 | `requirements.txt` pins only the packages we import, with `==` | Readable for graders, and avoids Windows-only sub-dependencies (such as `pywin32`) that break installs elsewhere | A full `pip freeze` or a lock file |
| 0 | `TICKET_BACKEND` defaults to `simulated` | A fresh clone, the tests, and the eval run with no GitHub key; live issues are opt-in | Default to `github` |
| 0 | Claude credentials: `ant auth login` first, API key in `.env` as the alternative; `config.py` only checks that a credential exists | No long-lived key to leak; the SDK reads the profile itself; the UI can still say what's missing | Require `ANTHROPIC_API_KEY` |
| 0 | Playwright uses its bundled Chromium, falling back to Edge (`channel="msedge"`) | Smart App Control blocked the bundled browser at first; Edge is signed and ships with Windows | Edge only, which ties screenshots to Windows |
| 0 | `RETRIEVAL_MIN_SCORE` starts at 0.35 as a placeholder | Phase 2 calibrates it from in-scope vs off-topic score distributions | Hard-code a guess |
