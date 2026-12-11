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
| 0 | Commits use the GitHub no-reply address, set in this repo's git config only | Keeps a personal email out of a public repo's history; global git config untouched | The account email, or a global git identity |
| 1 | UI style "achromatic ledger" (design-taste-frontend app style, seed 1799393611): ink and grey chrome, near-black primary button, SJSU blue only on grounding data | Colour then means "this came from an official source"; a student reads the answer, not the chrome | SJSU blue and gold across the header, buttons and sidebar |
| 1 | Privacy notice pinned with `st.bottom` directly above the chat input | It stays visible at the moment of typing and never scrolls away; also works on phones where the sidebar folds | A banner under the title (scrolls off) or a sidebar note (hidden on phones) |
| 1 | Wireframes have six frames: ticket confirmation is split from ticket created | The seven-field ticket and the editable form don't fit one frame at readable size | Five frames with a cramped ticket frame |
| 1 | Example questions in a wrapping row of content-width buttons with `wrap=True` | Every example shows its whole question at 1440px and on a phone | Three equal columns, which truncated the text |
| 1 | Geist loaded from Google Fonts via `config.toml` | One theme line, no font files in the repo | Self-hosting the font files, which avoids the student's browser contacting Google |
| 1 | Phase 1 responder is an echo stub that labels itself "UI shell, no agents yet" | Proves the chat loop, buttons and history work before any model call | Wiring the model first and testing the UI and agents together |
| 2 | Canvas source: CFETI "Canvas Student Resources" replaces the seed "Academics & Classes FAQs" | The seed page and the spare eCampus FAQ both return 404 (checked 2026-12-10); CFETI runs Canvas support and its student page was updated Aug 2026 | Keeping CANVAS_SOFTWARE to the two Adobe pages only |
| 2 | Two-step ingest: `fetch` (network) writes `data/raw/*.txt` and `sources.yaml`; `build` (offline) indexes them | The committed text lets anyone rebuild the same index without touching sjsu.edu | One step that downloads and indexes together |
| 2 | Chunks follow headings (a heading closes a chunk once it holds 200+ characters); median 427, max 801 characters | Tried merging sections to a median of 608–677: hit@3 stayed at 95%, hit@1 fell from 89% to 79–84% | Fixed 800-character windows that ignore headings |
| 2 | Chroma telemetry off, plain browser user agent, 1.5 s between requests | Nothing about the app's use or its author leaves the machine; polite to sjsu.edu | Library defaults |
| 2 | Retrieval cases may list two acceptable pages where SJSU repeats the same steps (Duo setup is on both the Duo page and the first-time login guide) | Either page answers the student; counting one as a miss would measure page duplication, not retrieval | Exactly one expected URL per question |
| 2 | Calibration scores off-topic questions with no category filter | That is their highest possible score, so the cutoff holds even if Intake misfiles them | Scoring them with a guessed category |
| 2 | `RETRIEVAL_MIN_SCORE` = 0.40, replacing the 0.35 placeholder | Separates 23 of 24 calibration questions; the one off-topic pass ("dining commons hours") matches the Service Desk hours table and is caught earlier by Intake | 0.35, which would also pass 3 more off-topic questions (0.342–0.352) |
