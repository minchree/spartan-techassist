# Phase 4 evidence: tickets over MCP, Workflow and Escalation

Run on 2026-12-10 in the running app (`streamlit run app.py`, http://localhost:8501), with
`claude-opus-5-5` (Intake `low`, Knowledge `medium`, Workflow `low`). Every student is invented.
The first checks used the simulated backend; the GitHub checks used the private repo
`minchree/spartan-techassist-tickets` with a fine-grained token limited to its Issues.

## The Phase 4 checks

| Check | Result | Evidence |
|---|---|---|
| The ticket-format tests pass | 25 tests on the seven fields, priority rules, the markdown table, escaping, the footer line and the labels all pass | `tests/test_tickets.py` |
| An integration test starts the real server over stdio with the simulated backend, finds `create_ticket`, and gets a `SIM-` ID back | Passes, with 8 more over the same real server: status lookup, server-side redaction, calls from another thread, an invalid priority, an unknown ID, unreachable GitHub (no token in the error), a server that fails to start, and `.vscode/mcp.json` starting the server the way VS Code does | `tests/test_mcp.py` |
| One live issue has been created from the UI | [Issue #1](https://github.com/minchree/spartan-techassist-tickets/issues/1), filed from the confirmation card in 1.0 s with no model call | `docs/evidence/phase4-github-ticket-card.jpg` |
| A bad token shows the failure card with no ID | "Ticket not created", the reason "GitHub rejected the token (401)", the IT Service Desk phone, chat and video options, and a Submit ticket button to try again; no issue was created | `docs/evidence/phase4-ticket-failed.jpg` |

`pytest`: 276 passed. Phase 4 added `test_tickets.py` (25), `test_ticket_backends.py` (15,
including 16 threads creating tickets at once with no repeated ID), `test_mcp.py` (9),
`test_workflow.py` (5), `test_set_github_token.py` (6), and ticket tests in `test_graph.py`
and `test_app.py`. The tests never reach GitHub: the repo had 0 issues before and after a full
run with `TICKET_BACKEND=github` in `.env`.

## Live checks

| Check | Student message or action | Route trace | Result | Time |
|---|---|---|---|---|
| Draft, then file with a secret in the form (simulated) | VPN example, Create ticket, then "my password is Fake123! and code 551288" typed into a field | Workflow → Escalation | Notice "I removed a password and a Duo code from your ticket before using it."; card "Ticket SIM-0001 created" with Open and SIMULATED; the secrets are in neither the tickets file, the server log nor the latency log | draft 3.4 s, filing 0.1 s |
| Lost phone (simulated) | I lost my phone yesterday and now I can't approve Duo to sign in to SJSUOne. | Intake → Escalation | Identity-verification steps and a High-priority ticket, SIM-0002, filed with no form; the IT handoff summary names the ticket | 3.1 s, 1 model call |
| Keyboard order and card order (simulated) | Adobe example, Create ticket, fields filled with Tab only | Workflow → Escalation | Tab goes Device → Location → Exact error → Steps tried; the card shows the ticket, then the reply, then Check status; the handoff uses the ticket's device and location | draft 3.5 s |
| Submit stays disabled (simulated) | VPN example, Create ticket | Workflow | Submit disabled while Device and Steps tried were empty (Location came prefilled), with "Fill in Steps tried to submit." under the fields once Device was filled; Submit enabled 250 ms after typing stopped, with the cursor still in the field; SIM-0004 filed | draft 2.4 s |
| First live GitHub issue | eduroam keeps disconnecting on my phone in the Student Union. Then Create ticket | Intake → Knowledge, then Workflow → Escalation | Issue #1: the seven-field table, the footer line, labels `WIFI_VPN`, `priority-medium`, `techassist`; the card links `#1` to the issue; Check status said "open" | draft 2.9 s, filing 1.0 s |
| Draft after the prompt fix | the same eduroam question, Create ticket, then Cancel | Workflow | The description reports only what the student said, with no "model … not provided"; Cancel replied "no ticket was created" | |
| Bad token | Canvas says Unauthorized when I open my BUS4 118S course page. Please create a ticket. (a second copy of the app on port 8502 with a fake `GITHUB_TOKEN`) | Intake → Workflow | The failure card above; the repo still had only issue #1 | 0.4 s |

A direct call to the real ticket server with a fake token gave the tool error "GitHub rejected
the token (401). Check GITHUB_TOKEN in .env." The token was not in the message, and no issue
was created.

## VS Code as a second MCP client

`.vscode/mcp.json` defines `github` (GitHub's remote MCP server, OAuth) and `spartan-tickets`
(this repo's server over stdio, token from `.env` through `envFile`). Steps are in
`docs/MCP_SETUP.md`.

| Step | Result | Screenshot |
|---|---|---|
| Start `spartan-tickets` | Output log: `Connection state: Running`, `Discovered 2 tools` | `docs/screenshots/vscode-mcp-servers.png` |
| Start `github`, sign in, and list the tickets repo's issues | Output log: `Starting server github`, OAuth discovery against github.com, `Connection state: Running`, `Discovered 46 tools`. Asked to use `list_issues` from the `github` MCP server, Copilot listed #2 and #1 with their labels (the tool-call line is folded under "Completed 3 steps in 9s"). A first, vaguer prompt made Copilot run the `gh` command line in a terminal instead, so `docs/MCP_SETUP.md` now names the tool | `docs/screenshots/vscode-github-list-issues.png` |
| Create a test ticket with `spartan-tickets` from Copilot Chat agent mode | "Ran Create an IT support ticket – spartan-tickets (MCP Server)", then [issue #2](https://github.com/minchree/spartan-techassist-tickets/issues/2) with labels `CANVAS_SOFTWARE`, `priority-low`, `techassist`; the server log shows GitHub's `201 Created` | `docs/screenshots/vscode-spartan-create-ticket.png` |
