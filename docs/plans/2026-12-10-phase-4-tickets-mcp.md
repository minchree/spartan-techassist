# Phase 4: Tickets over MCP, Workflow, and Escalation Implementation Plan

> **For agentic workers:** Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline in the build session.

**Goal:** A student can turn an unresolved problem into a ticket: Workflow drafts the seven fields, the student checks and completes them, and the ticket is created through our own MCP server (GitHub issue or simulated). Security and lost-phone cases file a High-priority ticket automatically and hand off to a person. VS Code can use the same server.

**Architecture:** `techassist/tickets.py` is pure and shared: the seven-field model, priority rules, the issue body table and labels. `mcp_server/backends.py` has a simulated backend (JSON file, `SIM-0001` IDs) and a GitHub backend (`httpx`, REST). `mcp_server/ticket_server.py` is an `MCPServer` with `create_ticket` and `get_ticket_status`; backend failures become tool errors, never an ID. `techassist/mcp_client.py` runs one long-lived `ClientSession` over `stdio_client` on a dedicated thread with its own event loop (Streamlit runs scripts in worker threads), lists tools at startup, and calls tools from any thread. Workflow drafts on "Create ticket" (structured output, low effort) and files on "Submit ticket"; Escalation then writes the handoff, or files its own High-priority ticket when it comes straight from Intake.

**Tech Stack:** mcp 2.3.0 (`mcp.server.mcpserver.MCPServer`, `ToolError`; client `ClientSession`, `stdio_client`, `StdioServerParameters`; results have `is_error` and `structured_content`), httpx 0.29 (`MockTransport` in tests), GitHub REST `POST /repos/{owner}/{repo}/issues` with `X-GitHub-Api-Version: 2022-11-28`, Pydantic 2, LangGraph 1.3.1, Streamlit 1.68.

**Spec:** `BUILD_PROMPT.md`, Phase 4, and `CLAUDE.md` (Ticket format; Routing rules 2 and 5; Privacy and grounding).

## Global Constraints

- Seven fields: Title, Issue category, Student description, Device and location, Troubleshooting attempted, Priority, Recommended next step.
- Priority: High for security cases, lost devices, deadlines within 24 hours; Low for how-to questions; Medium otherwise.
- Issue body: a markdown table of the fields, then the line "Created by Spartan TechAssist (class prototype)". Labels: the category code, `priority-<level>`, `techassist`. Ticket ID is the issue number; status is the issue state.
- A simulated result says SIMULATED in the tool output and in the UI.
- Show a ticket ID only after the tool reports success. On failure show "Ticket not created" with the IT Service Desk contact details.
- Everything the student types, ticket form edits included, is redacted before the graph, the model, a ticket, or a log.
- The GitHub token lives only in `.env`; error messages never contain it.
- 🛑 Confirm the tickets repo before the first live issue. 🛑 Walk the user through the VS Code steps.

---

### Task 1: Ticket format (test first)

**Files:** `techassist/tickets.py`, `tests/test_tickets.py`

**Produces:** `TicketFields` (Pydantic: `title, category, description, device_location, troubleshooting, priority, next_step`), `TicketResult` (`id, url, status, backend, labels, note, fields`), `priority_for(category, risk_flags, urgency) -> str`, `issue_body(fields) -> str`, `issue_labels(fields) -> list[str]`, `REQUIRED_EDITS`, `missing_edits(draft) -> list[str]`, `fields_from_draft(draft) -> TicketFields`, `display_id(result) -> str`.

- [ ] Table tests for priority (security, compromise flags, lost phone, deadline → High; how-to → Low; else Medium)
- [ ] Exact body for one ticket; pipes and newlines escaped inside cells; labels
- [ ] Draft merge: device + location joined, error added to the description, missing required edits listed
- [ ] Run: fail. Implement. Run: pass.

### Task 2: Backends (test first)

**Files:** `mcp_server/__init__.py`, `mcp_server/backends.py`, `tests/test_ticket_backends.py`, `techassist/config.py` (`GITHUB_API_URL`, `WORKFLOW_EFFORT`)

**Produces:** `SimulatedBackend(path).create(fields) / .status(id)`, `GitHubBackend(token, repo, api_url, transport=None)` with the same methods, `backend_from_settings(settings)`, `TicketBackendError`.

- [ ] Simulated: IDs `SIM-0001`, `SIM-0002` across instances; status lookup; unknown ID and corrupt file raise; note says SIMULATED
- [ ] GitHub with `httpx.MockTransport`: request URL, headers, JSON body (title, body table, labels); 201 → id = issue number, url, state; 401/403/404/410/422 and connection errors → `TicketBackendError` with a readable message and no token
- [ ] Run: fail. Implement. Run: pass.

### Task 3: MCP server and client (integration test)

**Files:** `mcp_server/ticket_server.py`, `techassist/mcp_client.py`, `tests/test_mcp.py`

**Produces:** tools `create_ticket(title, category, description, device_location, troubleshooting, priority, next_step)` and `get_ticket_status(ticket_id)`; `TicketClient(params)` with `tool_names()`, `create_ticket(fields) -> TicketResult`, `ticket_status(id) -> TicketResult`, `close()`; module functions `tool_names()`, `create_ticket(fields)`, `ticket_status(id)`; `TicketError`.

- [ ] Integration: start the real server over stdio with the simulated backend in a temp folder; `create_ticket` and `get_ticket_status` are listed; create returns `SIM-0001` and SIMULATED; status is open
- [ ] GitHub backend pointed at an unreachable API URL → `TicketError`, no ID; invalid priority → `TicketError`
- [ ] Calls work from a thread other than the one that started the client

### Task 4: Workflow and Escalation

**Files:** `techassist/agents/workflow.py`, `techassist/agents/escalation.py`, `techassist/state.py`, `techassist/graph.py` (`run_turn(..., ticket_edits=None)`), `tests/test_workflow.py`, `tests/test_graph.py`

- [ ] Draft (any workflow entry except Submit): structured `TicketDraft` from the redacted conversation (low effort), priority from `priority_for`, reply kind `ticket_draft`, route ends
- [ ] Submit: merge draft and redacted edits, call `mcp_client.create_ticket`; success → `ticket` set, route goes to Escalation (handoff summary, reply kind `ticket_created`); failure → reply kind `ticket_failed` with "Ticket not created" and the Service Desk contact, no ID
- [ ] Escalation straight from Intake files a High-priority ticket itself; on failure it still gives the identity steps and says "Ticket not created"
- [ ] `ticket` resets every turn; `ticket_draft` persists until the next draft
- [ ] Graph test: secrets typed into the ticket form never reach `create_ticket` or the checkpointer

### Task 5: UI

**Files:** `app.py`, `tests/test_app.py`

- [ ] Sidebar lists the MCP tools found (or why the ticket server didn't start)
- [ ] Draft form: read-only title, category, description, priority, next step; editable device, location, error, steps tried; Submit disabled while a required edit is empty (the card is an `st.fragment` with live text inputs, since `st.form` can't disable its own button; see decisions.md); Cancel
- [ ] Ticket card: ID linked to the issue, status, GitHub or SIMULATED badge, priority, the seven fields, Check status (`get_ticket_status`)
- [ ] Escalation card with the ticket; failure card with "Ticket not created" and contact details, plus Submit again
- [ ] AppTest: whole flow on fakes; failure shows no ID

### Task 6: VS Code and docs

**Files:** `.vscode/mcp.json`, `docs/MCP_SETUP.md`, `docs/decisions.md`

- [ ] `github` (remote, `type: http`, OAuth handled by VS Code) and `spartan-tickets` (stdio, venv Python, `-m mcp_server.ticket_server`, `envFile` = `.env`)
- [ ] MCP_SETUP.md: start both servers, sign in, list issues with `github`, create a test ticket with `spartan-tickets`, screenshots to save

### Task 7: Live checks and commit

- [ ] Full test suite
- [ ] 🛑 Confirm the tickets repo and labels with the user; they set `TICKET_BACKEND=github`, `GITHUB_TOKEN` and `GITHUB_TICKETS_REPO` in `.env`
- [ ] One live issue from the UI; a bad token shows the failure card with no ID
- [ ] 🛑 VS Code walkthrough; the user saves the screenshots
- [ ] Evidence in `docs/evidence/phase4.md`; commit "phase 4: tickets over MCP", push, report in five lines
