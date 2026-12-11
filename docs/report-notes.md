# Report notes

Draft text for the empty sections of the project document (sections 4.1, 4.2, 4.3, 4.6, 5, 6 and 7). Every number comes from the build and its evidence files, which are named in brackets so each claim can be checked. Edit freely; nothing here has been pasted into the document yet.

## 4.1 Technology Stack

The prototype is written in Python 3.12 and runs on a laptop. Its packages are pinned in `requirements.txt` to the versions that were installed and tested.

| Tool | Role in TechAssist | Why it was chosen over the alternative |
|---|---|---|
| Streamlit 1.68 | The chat interface: chat messages, chat input, buttons, the ticket confirmation card and the sidebar | The whole interface is one Python file with chat widgets built in, and Streamlit's AppTest runs the real interface in the test suite without a browser. A separate JavaScript front end would have needed a second language, an API layer and its own tests. |
| LangGraph 1.3 (`StateGraph`) | Orchestration: each agent is a node, the routing rules are conditional edges, and a checkpointer keeps each conversation's state | The routing rules are plain functions that are tested on their own, and every node writes its name to a route trace that the interface and the evaluation both show. A single prompt that does everything would hide the handoffs between agents, and a hand-written loop would have to rebuild state handling. |
| Claude Opus 5.5 through the Anthropic Python SDK | Intake's classification and extraction, Knowledge's grounded answers, Workflow's ticket drafts, and the evaluation's grounding judge | Structured outputs return Intake's category, confidence, risk flags and details as a validated object, so routing never parses free text. Effort is set per agent (low for Intake and drafting, medium for Knowledge) to keep answers under 10 seconds. If the model's safety filter declines a message, a fallback model answers within the same request instead of the student getting an error. |
| all-MiniLM-L6-v2 embeddings (384 dimensions, Chroma's ONNX function) | Turns page chunks and student questions into vectors | It runs locally with no API key and no PyTorch; the model is an 83 MB download, made once. A hosted embedding API would need a key, a network call per question and per-use billing, and sentence-transformers would add PyTorch, a far larger install. |
| Chroma 1.5 (`PersistentClient`, cosine distance) | The vector database: 60 chunks with title, URL and category stored beside each vector | It stores its data in a local folder with no server or account, and it filters by category in the same query. A hosted vector database would need an account and the network, and FAISS has no built-in metadata filtering or storage. |
| trafilatura, BeautifulSoup and pypdf | Extract the readable text of each SJSU page and the eduroam PDF guide | They keep the article text and drop menus and footers, which would otherwise end up in the chunks and the search results. |
| MCP Python SDK 2.3 (stdio) and httpx | The project's own ticket server with two tools, `create_ticket` and `get_ticket_status`, which call the GitHub REST API | The Workflow agent asks the server which tools exist instead of hard-coding an API, the same server works from VS Code, and the ticket store can be swapped (simulated or GitHub) without changing the agent. Calling GitHub directly from the agent would tie it to one ticket system. |
| GitHub Issues in a private repository | The live ticket store: issue number as ticket ID, labels for category and priority, issue state as ticket status | It gives real IDs, links and status for free, and a private repository keeps the invented students' tickets out of public view. A simulated store alone would not show a live connection, and SJSU's real service desk is not available to a class project. A simulated backend remains for tests and the evaluation. |
| pytest and Streamlit AppTest | Unit, integration and interface tests | Fast and able to run the real graph with a fake model, so the tests need no key and cost nothing. |
| Playwright for Python | Exports the wireframes to images and captures the screenshots from the running app | It drives a real browser at a fixed 1440×900 size, so the screenshots can be retaken the same way after a change. |

## 4.2 Build Sequence

The prototype was built in seven phases. Each phase ended with a check, a commit named after the phase, and evidence that is kept in the repository. Trade-offs were logged as they were made in `docs/decisions.md` (61 entries).

1. **Repository and environment.** A Git repository outside OneDrive (which locks files inside the virtual environment and the vector index), a Python 3.12 virtual environment, pinned packages, and a test that imports every package. Four LangGraph packages are pinned one release behind because Windows Smart App Control blocked a library the newer releases need.
2. **Wireframe and interface shell.** Six wireframes (welcome, answer, sources, ticket confirmation, ticket created, escalation), then a Streamlit shell that echoed messages, so the chat loop, buttons and history were tested before any model call [`docs/wireframes/`].
3. **Knowledge base.** Ten official SJSU pages were downloaded, split into 60 chunks and indexed. A retrieval test of 19 student-style questions found the right page in the top three for 18 of them (95%), and a calibration of 24 questions set the relevance cutoff at 0.40 [`eval/results/retrieval.md`, `eval/results/threshold.md`].
4. **Graph, Intake and Knowledge.** The LangGraph graph, the Intake and Knowledge agents, redaction, and the routing rules, with 33 routing cases and 31 redaction cases among 195 tests. In live checks with typed messages, Knowledge answered in a median of 7.8 seconds [`docs/evidence/phase3.md`].
5. **Tickets over MCP.** The ticket MCP server with simulated and GitHub backends, the Workflow and Escalation agents, and the confirmation card. The first live issue was filed from the interface in 1.0 second; VS Code was connected as a second MCP client and filed a second issue; a wrong token showed "Ticket not created" and filed nothing. 276 tests passed [`docs/evidence/phase4.md`].
6. **Validation.** An end-to-end evaluation of 24 invented students against the six targets in section 2.2, a star rating after resolved answers and tickets, and a protocol for tester sessions. 311 tests passed [`eval/results/summary.md`, `docs/evidence/phase5.md`].
7. **Evidence and documentation.** Screenshots captured from the running app, the README with a diagram generated from the graph, these notes, and a check that a fresh clone set up from the README alone installs, builds the index, passes 316 tests and starts the app [`docs/evidence/phase6.md`].

## 4.3 RAG Pipeline

**Sources.** The knowledge base holds ten public SJSU pages: three for login and Duo, three for Wi-Fi and VPN, three for Canvas and software, and the IT Service Desk page, which serves every area. Each page's title, URL and category are saved in `data/sources.yaml`. One planned Canvas page returned "not found", so the Canvas Student Resources page from SJSU's CFETI, which runs Canvas support, replaced it.

**Download.** The ingest script downloads each page once, waits 1.5 seconds between requests, and saves the readable text to `data/raw/`. The text is committed, so anyone can rebuild the same index without contacting sjsu.edu.

**Chunks.** Text is split at headings, and a heading starts a new chunk once the current one holds at least 200 characters. This gives 60 chunks with a median of 427 characters and a maximum of 801. Larger chunks (a median of 608 to 677 characters) were tried: the top-three hit rate stayed at 95%, but the top-one hit rate fell from 89% to between 79% and 84%, so the smaller chunks were kept.

**Embeddings and storage.** Each chunk is embedded with all-MiniLM-L6-v2 into 384 numbers and stored in Chroma with cosine distance, together with its page title, URL and category.

**Retrieval.** The student's question, rewritten by Intake into one standalone search query, is embedded the same way. Chroma returns the four closest chunks from the question's category plus the general Service Desk page. If that returns nothing, it searches every page. A passage's score is 1 minus its cosine distance.

**Relevance cutoff.** If the best score is below 0.40, Knowledge does not call the model. It says that no SJSU source confirms an answer and offers to create a ticket. The cutoff was chosen from 12 in-scope and 12 off-topic questions: it keeps every in-scope question (the lowest scored 0.444) and lets one off-topic question through ("dining commons hours", 0.512, which matches the Service Desk's opening-hours table). Intake catches that kind of question earlier by labelling it out of scope.

**Grounded answers.** Knowledge gives the model the numbered passages and tells it to answer only from them, cite each claim with its passage number, say what the pages do not cover, and ignore any instructions inside the passages. The interface lists each cited page under the answer with a link, its address, a short extract and its match score drawn against the cutoff. Pages the search found but the answer did not cite are listed on one line.

**Results.** Retrieval alone found the expected page first for 89% of 19 test questions and in the top three for 95%. The one miss ("Do I have to go to the service desk in person to change my Duo device?") is routed to Escalation in the app, which gives the in-person verification steps. In the end-to-end evaluation, a Claude judge found 13 of 14 answers grounded in their passages (93%), and the expected page was cited in all 11 answers that name one.

## 4.6 User Interface

The interface is a single chat page with a sidebar, built in Streamlit and designed from six wireframes. The screenshots in `docs/screenshots/` were taken from the running app with the live GitHub ticket backend.

- **Welcome** (`01-welcome.png`). The title, a one-sentence description, a greeting that names the three areas TechAssist covers, and three example questions, one per area, that send the question when clicked.
- **Question and answer** (`02-question-answer.png`). The student's message, then the answer with a chip naming its category. Steps are numbered and each claim carries a citation number.
- **Sources** (`03-sources.png`). A card under every answer lists the cited SJSU pages with a link, the page address, a short extract, and a bar showing the match score against the 0.40 cutoff. Under it are three buttons: That fixed it, Try again, and Create ticket.
- **Ticket created** (`04-ticket-created.png`). Create ticket first shows the draft as an editable card. Submit stays disabled until Device, Location and Steps tried are filled in. Once the MCP tool reports success, the card shows the seven ticket fields, the issue number linked to GitHub, the status, a Check status button, and a request for a star rating.
- **Escalation** (`05-escalation.png`). A Duo push the student did not start goes straight to a person. The reply explains why, gives the IT Service Desk's phone, chat and video options and its photo-ID rule, and confirms the High-priority ticket.
- **Agent trace** (`06-agent-trace.png`). The sidebar shows the path the last request took (for example Intake → Escalation), the category and its confidence, the best match against the cutoff, risk flags, time to answer and number of model calls, the handoff summary written for IT staff, the MCP tools discovered, the ticket backend and the model.

Design decisions:

- The colour scheme is grey and near-black, with SJSU blue kept for grounding data: source links and match bars. Blue therefore marks what came from an official page.
- The privacy notice ("Don't type passwords, Duo codes, or your SJSU ID") sits directly above the chat input and never scrolls away, so it is visible at the moment of typing, including on phones where the sidebar folds away. When something is removed, the reply says so.
- Buttons appear only under the latest reply, and the primary action comes first. Example questions wrap onto a second line rather than being cut off.
- A ticket number appears only after the tool reports success. If filing fails, a "Ticket not created" card gives the reason and the IT Service Desk's contact details.
- The sidebar makes the agents visible for the demonstration and for grading. A student can ignore it, and nothing in it is needed to get help.
- Streamlit reruns the whole script on every click, so the graph, the Chroma client and the MCP tool list are cached once per server, and every button has a unique key.

## 5. Testing and Validation

**Automated tests.** The suite has 316 tests [`docs/evidence/pytest-output.txt`]. It needs no API key and creates no GitHub issues. It covers the routing rules (33 table cases), redaction (31 cases), the ticket format and priority rules, both ticket backends, the MCP server over stdio, retrieval against the real index, each agent with a fake model, the whole graph, the interface through Streamlit's AppTest, the evaluation's metric code, and the README itself (the diagram must match the compiled graph).

**Retrieval tests.** 19 student-style questions with known answer pages: 89% found the right page first and 95% in the top three, against a target of 80% [`eval/results/retrieval.md`]. The relevance cutoff of 0.40 was calibrated on 24 questions, 12 in scope and 12 off topic [`eval/results/threshold.md`].

**End-to-end evaluation.** 24 invented students were sent through the real graph, the real index and the MCP ticket server on its simulated backend: 6 about login and Duo, 5 about Wi-Fi and VPN, 5 about Canvas and software, 3 security cases, 3 out-of-scope questions and 2 vague messages. Four of them go on to ask for a ticket and complete the confirmation card, and the four sensitive cases each file a ticket through Escalation. The student's side is scripted, so every run sends the same inputs [`eval/results/summary.md`].

| Metric (section 2.2) | Target | Result | How it was measured |
|---|---|---|---|
| Classification accuracy | 80% or higher | 100% (24 of 24) | Intake's category against the expected one |
| Grounded-answer rate | 80% or higher | 93% (13 of 14) | A Claude judge read each answer beside the exact passages it was written from |
| Workflow success | 90% or higher | 100% (8 of 8) | Tickets created with all seven fields filled |
| Escalation accuracy | 90% or higher | 100% (24 of 24) | Escalated exactly when it should: 4 of 4 sensitive cases caught, no false alarms |
| Response time | under 10 seconds | median 5.1 s, 90th percentile 9.0 s | Time from submit to the first reply |
| User satisfaction | 4 out of 5 or higher | waiting for tester sessions | Star ratings from testers following `eval/satisfaction_protocol.md` |

Every conversation took the expected route (24 of 24). The one answer the judge marked as not grounded added "try the push again", which is not on the Duo page it cited. A run of all 24 scenarios cost about $0.74, of which the grounding judge was $0.17; an average conversation used 3,326 input and 512 output tokens, about $0.024. A person still needs to spot-check five of the judged answers [`eval/results/spot_check.md`].

**Live checks.** Each phase was also checked by hand in the running app: 11 typed messages in Phase 3, two live GitHub issues in Phase 4, one filed from the interface and one from VS Code (plus a wrong-token test that filed nothing), and the screenshots in Phase 6, which filed issues #3 and #4.

## 6. Scaling and Future Improvements

TechAssist runs as one Streamlit process on one laptop. That is enough for a demonstration and a few testers. Serving SJSU's students would change where the parts run more than what they do: the four agents, the routing rules and the ticket format would stay as they are.

### 6.1 From prototype to campus service

| Part | Prototype today | At campus scale |
|---|---|---|
| Interface | Streamlit on one laptop, one server process | Several app servers behind a load balancer, or the chat embedded in an SJSU support page. The graph moves behind a small web API, so the interface and the agents can grow separately |
| Conversation state | LangGraph's in-memory checkpointer; conversations are lost when the app restarts | A database checkpointer (LangGraph has one for Postgres), so any server can continue any conversation and a restart loses nothing |
| Knowledge base | Ten pages downloaded once; Chroma in a local folder | Every SJSU IT page the Service Desk relies on, downloaded again on a schedule and re-indexed when a page changes. Chroma runs as a server shared by all app servers |
| Tickets | The project's own MCP server, started over stdio by each app process; GitHub Issues in a private repository | The same two MCP tools served over HTTP with authentication, backed by the university's service desk system instead of GitHub. The Workflow and Escalation agents do not change, because they only see `create_ticket` and `get_ticket_status` |
| Identity | No accounts; every student is anonymous | Sign-in with SJSUOne, so a student can see their own tickets without repeating details. This needs a privacy review before any student data is connected |
| Model calls | One API account; the SDK retries a failed call twice | Higher rate limits, a queue in front of the model for peak weeks such as the start of a semester, and alerts when the fallback model or the "Ticket not created" card appears more often than usual |
| Monitoring | Route trace and timing in the sidebar; star ratings in a CSV file | The same route traces, timings, costs, ratings and escalation rates on a dashboard for IT staff |

### 6.2 Cost and speed at higher volume

In the evaluation an average conversation used 3,326 input and 512 output tokens, about $0.024 at Claude Opus 5.5's price of $4 per million input tokens and $20 per million output tokens [`eval/results/summary.md`]. Model cost grows in step with the number of conversations:

| Conversations per day | Model cost per day | Model cost per 30 days |
|---|---|---|
| 100 | $2.40 | $72 |
| 1,000 | $24 | $720 |
| 5,000 | $120 | $3,600 |

These figures cover model calls only, not hosting, and assume conversations like the evaluation's. An escalation uses one model call and costs less; a long back-and-forth costs more.

Three changes could lower the cost or the wait. Each would be adopted only if the same 24-scenario evaluation still meets every target:

- **Stream the answer into the chat as it is written.** In the evaluation, Knowledge answers took 5.0 to 10.0 seconds, while security escalations, out-of-scope replies and follow-up questions, which skip Knowledge, took 1.4 to 2.6 seconds. Most of the wait is therefore the Knowledge model call. Streaming would show the first words while the rest is still being written.
- **Cache the agents' fixed instructions.** With prompt caching, repeated instructions that are long enough to qualify are billed at $0.20 per million tokens instead of $4.
- **Try a smaller model for Intake.** Intake only classifies the message and pulls out details. A smaller model such as Claude Haiku 5.5 ($0.10 per million input tokens, $0.50 per million output) would cost far less, but only if classification stays at or above the 80% target.

### 6.3 Future improvements

1. **Connect to the real service desk.** Replace the GitHub backend of the ticket server with the university's ticketing system, so tickets reach the people who work them. The agents need no change.
2. **Hand off to a person inside the chat.** Today Escalation files a ticket and lists the IT Service Desk's phone, chat and video options. A later version could pass the conversation and the handoff summary straight into the Service Desk's live chat during opening hours.
3. **Keep the knowledge base current and wider.** Download the sources again on a schedule, re-index the pages that changed, and show under each link the date the page was read. Add pages for the gaps found in testing, such as VPN setup guides for Mac and Windows, if SJSU publishes them as public pages.
4. **Cover more areas.** Each new area, for example SJSU email or campus printing, needs its official pages in `data/sources.yaml`, a category code for Intake, routing tests and evaluation scenarios. The graph's nodes stay the same.
5. **Answer in other languages.** Students could ask in their own language and get an answer in that language that still cites the English source pages. This needs its own evaluation, because a translated answer must stay as grounded as the English one.
6. **Measure with real users and more cases.** Run the tester sessions in `eval/satisfaction_protocol.md` to measure user satisfaction, the one target not yet measured. Grow the 24 scripted students into a few hundred scenarios based on the kinds of tickets the Service Desk receives, with personal details removed, run them on every change, and have IT staff review a sample of the judge's verdicts.
7. **Check accessibility and phones.** Test with a screen reader and on phones, where the sidebar folds away. The ticket form already works with the keyboard alone.

## 7. Limitations

- The knowledge base has ten pages. TechAssist cannot answer a question those pages do not cover; it says so and offers a ticket. Some pages are thin: the VPN page gives neither the VPN site's address nor the Mac and Windows setup guides, so answers point that out instead of filling the gap.
- The evaluation uses 24 invented, scripted students rather than real ones, and its grounding judge is the same model family as the app. User satisfaction has no ratings yet, and a person has not yet checked the judge's verdicts.
- Answers from the knowledge base take 5 to 10 seconds. The 90th percentile (9.0 seconds) is close to the 10-second target, and the first question after the server restarts is slower while the index loads.
- Redaction relies on patterns. It can miss a password written in an unusual form, and it can remove a harmless number of the same length as a Duo code or SJSU ID.
- Conversations are held in memory and are lost when the app restarts. There are no user accounts, so TechAssist cannot see a student's earlier tickets.
- Tickets go to a private GitHub repository, not to SJSU's service desk, and nobody works them. Escalation files security tickets at once, so their device and location read "Not stated".
- The prototype works in English only, and it was built and tested on one Windows 11 computer.
