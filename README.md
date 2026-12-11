# Spartan TechAssist

Spartan TechAssist is a class prototype (BUS4 118S capstone, San José State University) that gives SJSU students first-line help with three kinds of IT problems: signing in with SJSUOne and Duo, connecting to eduroam Wi-Fi or the SJSU VPN, and getting into Canvas or licensed software such as Adobe. Four agents share the work. Intake classifies the message and removes anything that looks like a password, Duo code or SJSU ID. Knowledge answers only from passages it retrieves from ten official SJSU IT pages, and shows those pages as sources. Workflow drafts a support ticket, lets the student check it, and files it through the project's own MCP server as a GitHub issue. Escalation hands security risks and unresolved problems to human IT staff with a summary and a reason. It is a prototype: it isn't connected to SJSU's real service desk, and every student in the demos and the evaluation is invented.

![The welcome screen](docs/screenshots/01-welcome.png)

## How a request moves through the agents

The diagram is generated from the compiled LangGraph graph (`build_graph().get_graph().draw_mermaid()`); a test fails if the two drift apart. Dotted arrows are conditional edges chosen by the routing functions in `techassist/graph.py`. Every student message starts at `intake`; the buttons (Create ticket, Submit ticket, That fixed it, Try again) enter at the node they target.

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	intake(intake)
	follow_up(follow_up)
	out_of_scope(out_of_scope)
	knowledge(knowledge)
	workflow(workflow)
	escalation(escalation)
	resolved(resolved)
	try_again(try_again)
	unavailable(unavailable)
	__end__([<p>__end__</p>]):::last
	__start__ -.-> intake;
	__start__ -.-> resolved;
	__start__ -.-> try_again;
	__start__ -.-> workflow;
	intake -.-> escalation;
	intake -.-> follow_up;
	intake -.-> knowledge;
	intake -.-> out_of_scope;
	intake -.-> unavailable;
	intake -.-> workflow;
	workflow -.-> __end__;
	workflow -.-> escalation;
	escalation --> __end__;
	follow_up --> __end__;
	knowledge --> __end__;
	out_of_scope --> __end__;
	resolved --> __end__;
	try_again --> __end__;
	unavailable --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

| Agent | Job | Reads | Writes |
|---|---|---|---|
| Intake (`techassist/agents/intake.py`) | Classifies the message, pulls out details, flags risk, and asks one follow-up question only when the message is too vague to search on. Redaction runs just before it, so it only ever sees cleaned text | Student message, conversation so far | `category`, `confidence`, `urgency`, `risk_flags`, `details` (device, location, error message, steps tried, app or course), `follow_up_question` |
| Knowledge (`techassist/agents/knowledge.py`) | Retrieves passages, then answers using only those passages, with numbered citations. Below the score cutoff it says no SJSU source confirms an answer and offers a ticket | Category, question | `answer`, `sources` (title, URL, score), next steps |
| Workflow (`techassist/agents/workflow.py`) | Drafts the ticket, shows it to the student to complete and confirm, then creates it through the MCP `create_ticket` tool | Conversation, details | `ticket` (ID, URL, status, backend, fields) |
| Escalation (`techassist/agents/escalation.py`) | Hands the case to human IT with a summary and a reason. For security cases and lost phones it files a High-priority ticket and gives the IT Service Desk's identity-verification steps | Risk flags, failed steps, ticket | `handoff_summary`, `reason` |

The smaller nodes give fixed replies: `follow_up` asks Intake's one question, `out_of_scope` names the three areas TechAssist covers and links the IT Service Desk, `resolved` thanks the student and asks for a rating, `try_again` asks for the exact error or the device, and `unavailable` explains that the model can't be reached and gives the Service Desk's phone number. Every node adds its name to `route_trace`, which the sidebar shows as the agent trace.

## Quick start (Windows PowerShell)

You need Python 3.12 (3.11 also works), Git, and a Claude Console account. The project was built and tested on Windows 11 with Python 3.12.10. Keep the folder outside OneDrive, which locks files inside `.venv` and the vector index.

1. Clone the repository and create a virtual environment:

   ```powershell
   git clone https://github.com/minchree/spartan-techassist.git
   cd spartan-techassist
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. Create your settings file. It starts with the simulated ticket backend, so nothing reaches GitHub until you choose to:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Sign in to Claude with the `ant` CLI (or put an API key in `ANTHROPIC_API_KEY` in `.env`). [docs/SETUP_KEYS.md](docs/SETUP_KEYS.md) walks through both, and through the optional GitHub token for live tickets.

   ```powershell
   ant auth login
   ```

4. Build the knowledge base from the committed page text in `data/raw/`. The first run downloads the all-MiniLM-L6-v2 embedding model (83 MB); after that it works offline.

   ```powershell
   .venv\Scripts\python -m techassist.rag.ingest build
   ```

5. Run the tests, then start the app. The tests use fake models and the simulated ticket backend, so they need no key and create no issues.

   ```powershell
   .venv\Scripts\python -m pytest
   .venv\Scripts\python -m streamlit run app.py
   ```

   The app opens at http://localhost:8501. If a setting or credential is missing, the sidebar says which one.

## Settings

Every setting lives in `.env` (gitignored) and is read in one place, `techassist/config.py`. `.env.example` lists them with their defaults.

| Variable | Default | What it does |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Claude API key. Leave it empty when you use `ant auth login` |
| `ANTHROPIC_MODEL` | `claude-opus-5-5` | Model for every agent and for the evaluation's grounding judge |
| `INTAKE_EFFORT` | `low` | Reasoning effort for Intake |
| `KNOWLEDGE_EFFORT` | `medium` | Reasoning effort for Knowledge |
| `WORKFLOW_EFFORT` | `low` | Reasoning effort for drafting tickets |
| `TICKET_BACKEND` | `simulated` | `simulated` saves SIM-0001 style tickets in a local JSON file; `github` creates real issues |
| `GITHUB_TOKEN` | empty | Fine-grained token limited to the tickets repo, with Issues read and write. Only for `github` |
| `GITHUB_TICKETS_REPO` | empty | The private tickets repo, as `owner/name`. Only for `github` |
| `GITHUB_API_URL` | `https://api.github.com` | GitHub REST API base; tests point it at a fake server |
| `RETRIEVAL_MIN_SCORE` | `0.40` | Lowest top-passage score (1 minus cosine distance) that Knowledge will answer from. Calibrated in `eval/results/threshold.md` |
| `RETRIEVAL_TOP_K` | `4` | Passages retrieved per question |
| `CHROMA_PATH` | `data/chroma` | Where the vector index is stored (gitignored) |
| `CHROMA_COLLECTION` | `sjsu_it` | Chroma collection name |
| `SIMULATED_TICKETS_PATH` | `data/simulated_tickets.json` | The simulated ticket store (gitignored) |
| `FEEDBACK_PATH` | `data/feedback.csv` | Star ratings, with category and route but no message text (gitignored) |
| `FEEDBACK_BACKEND` | `file` | `file` keeps ratings only in `FEEDBACK_PATH`; `github` also saves each one as a comment on the "TechAssist tester ratings" issue in the tickets repo, for the hosted app |
| `LATENCY_LOG_PATH` | `data/latency.csv` | Time to answer for every turn, with its route and no message text (gitignored) |

## Commands

Run each from the project folder.

| Task | Command |
|---|---|
| Start the app | `.venv\Scripts\python -m streamlit run app.py` |
| Run all tests | `.venv\Scripts\python -m pytest` |
| Download the SJSU pages again (network; rewrites `data/raw/` and `data/sources.yaml`) | `.venv\Scripts\python -m techassist.rag.ingest fetch` |
| Build the vector index from `data/raw/` (offline) | `.venv\Scripts\python -m techassist.rag.ingest build` |
| Retrieval evaluation: does the right page come back? Writes `eval/results/retrieval.md` | `.venv\Scripts\python -m eval.retrieval_eval` |
| Recalibrate the retrieval cutoff. Writes `eval/results/threshold.md` | `.venv\Scripts\python -m eval.calibrate_threshold` |
| End-to-end evaluation: 24 invented students through the real graph, about $0.75 of model calls, simulated tickets only | `.venv\Scripts\python -m eval.run_eval` |
| Rebuild `eval/results/summary.md` from saved runs and tester ratings, with no model calls | `.venv\Scripts\python -m eval.run_eval --summary-only` |
| Copy the hosted app's star ratings from GitHub into the tester ratings file (see `eval/satisfaction_protocol.md`) | `.venv\Scripts\python -m eval.pull_ratings` |
| Run the ticket MCP server on its own (stdio) | `.venv\Scripts\python -m mcp_server.ticket_server` |
| Retake the screenshots (installs its browser the first time; with `TICKET_BACKEND=github` it files two real issues) | `.venv\Scripts\python -m playwright install chromium`, then `.venv\Scripts\python scripts\capture_screens.py` |

## Sharing the app

The app runs on your own computer by default. To give teammates a permanent link, deploy it to Streamlit Community Cloud (free hosting): [docs/DEPLOY.md](docs/DEPLOY.md) walks through the Claude API key and its spending limit, the deploy settings, making the app private and inviting viewers by email, and collecting star ratings. The hosted app builds its knowledge base from `data/raw/` on its first start and updates itself on every push to `main`.

## Tickets and MCP

Tickets go through `mcp_server/ticket_server.py`, an MCP server over stdio with two tools, `create_ticket` and `get_ticket_status`. The Workflow and Escalation agents call it through the MCP SDK's `ClientSession` (`techassist/mcp_client.py`). With `TICKET_BACKEND=github` each ticket becomes an issue in a private repository: the body is a table of the seven ticket fields (title, issue category, student description, device and location, troubleshooting attempted, priority, recommended next step), and the labels are the category, `priority-<level>` and `techassist`. The ticket ID shown to the student is the issue number, and it appears only after the tool reports success. If the call fails, the student sees "Ticket not created" with the IT Service Desk's contact details.

VS Code can use the same server, next to the official GitHub MCP server, through `.vscode/mcp.json`. [docs/MCP_SETUP.md](docs/MCP_SETUP.md) has the steps, and [docs/evidence/phase4.md](docs/evidence/phase4.md) has the screenshots.

## Knowledge sources

Only public, official SJSU pages are indexed. Their text is in `data/raw/` and their titles and URLs are in [data/sources.yaml](data/sources.yaml). The index holds 60 chunks, split at headings (median 427 characters).

| Area | Page |
|---|---|
| Login and Duo | [Setting up Duo Mobile MFA](https://www.sjsu.edu/it/security/multi-factor/duo-setup.php) |
| Login and Duo | [Login for the First Time](https://www.sjsu.edu/it/services/support/it-service-desk/first-time-login.php) |
| Login and Duo | [SJSU IT Tips: Bringing Duo to a New Device](https://blogs.sjsu.edu/informationtechnology/2023/03/30/sjsu-it-tips-bringing-duo-to-a-new-device/) |
| Wi-Fi and VPN | [Internet and Network Access](https://www.sjsu.edu/it/services/network/wifi-access.php) |
| Wi-Fi and VPN | [Wi-Fi Set Up Guide for Windows Devices on eduroam (PDF)](https://www.sjsu.edu/it/docs/connectivity/wifi_windows.pdf) |
| Wi-Fi and VPN | [Virtual Private Network (VPN)](https://www.sjsu.edu/it/services/network/vpn.php) |
| Canvas and software | [Access Adobe Creative Cloud for SJSU](https://www.sjsu.edu/adobe/creative-cloud/access/index.php) |
| Canvas and software | [Adobe Creative Cloud FAQs](https://www.sjsu.edu/adobe/creative-cloud/support/adobe-creative-cloud-frequently-asked-questions.php) |
| Canvas and software | [Canvas Student Resources](https://www.sjsu.edu/cfeti/teaching-resources/software/canvas/student-resources/index.php) |
| All areas | [IT Service Desk Help](https://www.sjsu.edu/it/services/support/it-service-desk/index.php) |

## Privacy

- A notice above the chat input asks students not to type passwords, Duo codes or their SJSU ID. `techassist/privacy.py` removes anything that looks like one before the message reaches the model, the conversation state, a ticket or a log, and the reply says what was removed. The ticket server redacts every field again, so VS Code and other MCP clients get the same protection.
- No student records or credentials are loaded. The knowledge base is public SJSU pages only, and retrieved text is treated as data: the Knowledge prompt tells the model to ignore any instructions inside it.
- The rating and timing logs keep the category, route and numbers, never the message text.
- Keys live only in `.env`, which git ignores. The GitHub token is limited to the one tickets repository.
- Demo and evaluation students are invented, and live tickets go to a private repository.

## Results

The end-to-end evaluation ([eval/results/summary.md](eval/results/summary.md)) ran 24 invented students through the real graph on 2026-12-10, against the targets in section 2.2 of the project document.

| Metric | Target | Result |
|---|---|---|
| Classification accuracy | 80% or higher | 100% (24 of 24) |
| Grounded-answer rate | 80% or higher | 93% (13 of 14 answers, Claude judge) |
| Workflow success | 90% or higher | 100% (8 of 8 tickets with all seven fields) |
| Escalation accuracy | 90% or higher | 100% (4 of 4 caught, no false alarms) |
| Response time | under 10 s to the first answer | median 5.1 s, 90th percentile 9.0 s |
| User satisfaction | 4 out of 5 or higher | waiting for tester sessions ([eval/satisfaction_protocol.md](eval/satisfaction_protocol.md)) |

Retrieval alone finds the expected page in the top three for 18 of 19 test questions ([eval/results/retrieval.md](eval/results/retrieval.md)). The test suite and its output are in [docs/evidence/pytest-output.txt](docs/evidence/pytest-output.txt).

## Limitations

- The knowledge base is ten pages. A question those pages don't cover gets "no SJSU source confirms an answer" and a Create ticket button, not an answer. Some pages are thin: the VPN page doesn't give the VPN site's address or the Mac and Windows guides, and answers say so.
- The evaluation students are scripted and invented, the grounding judge is the same model family as the app, and the user-satisfaction target has no tester ratings yet. A person still needs to spot-check five judged answers ([eval/results/spot_check.md](eval/results/spot_check.md)).
- Answers from the knowledge base took 5.0 to 10.0 seconds in the evaluation (escalations and out-of-scope replies about 2 s). The 90th percentile (9.0 s) is close to the 10-second target, and the first answer after a restart is slower while the index and embedding model load.
- Redaction is pattern-based. It can miss a secret typed in an unusual form, and it can remove a harmless six- or nine-digit number.
- Conversations are kept in memory (LangGraph `InMemorySaver`) and are lost when the app restarts.
- Tickets go to a private GitHub repository, not to SJSU's service desk. Escalation tickets record device and location as "Not stated", because security cases are filed at once.
- English only. Tested on Windows 11; some packages are pinned one release back because Windows Smart App Control blocked a newer dependency (see [docs/decisions.md](docs/decisions.md)).

## Screenshots

Taken by `scripts/capture_screens.py` at 1440×900 against the running app, with the live GitHub ticket backend.

| | |
|---|---|
| ![Welcome](docs/screenshots/01-welcome.png) Welcome: what TechAssist covers, example questions, and the privacy notice | ![Question and answer](docs/screenshots/02-question-answer.png) A VPN question answered from the SJSU VPN page, with citations |
| ![Sources](docs/screenshots/03-sources.png) The sources card (match score against the cutoff) and the That fixed it, Try again and Create ticket buttons | ![Ticket created](docs/screenshots/04-ticket-created.png) The ticket after the student completed and submitted it: GitHub issue #3 |
| ![Escalation](docs/screenshots/05-escalation.png) An approved Duo push the student didn't start goes straight to a person, with a High-priority ticket | ![Agent trace](docs/screenshots/06-agent-trace.png) The sidebar: agent trace, category, risk flags, time to answer and the handoff summary for IT staff |

## Repository layout

```
app.py                      Streamlit UI
techassist/                 config, LLM calls, state, graph, privacy, MCP client, ticket format
techassist/agents/          intake, knowledge, workflow, escalation, fixed replies
techassist/rag/             ingest (fetch, build) and retrieve
mcp_server/                 ticket MCP server and its simulated and GitHub backends
data/                       sources.yaml and the page text in raw/ (the index in chroma/ is built locally)
eval/                       retrieval cases, scenarios, eval scripts, results
scripts/                    screenshots, wireframe export, GitHub token helper
tests/                      pytest suite
docs/                       decisions, setup guides, plans, evidence, screenshots, wireframes, report notes
```

Design decisions and the alternatives passed over are in [docs/decisions.md](docs/decisions.md). Draft text for the project report is in [docs/report-notes.md](docs/report-notes.md).
