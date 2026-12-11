# Using the ticket tools from VS Code (Copilot Chat agent mode)

TechAssist files tickets through its own MCP server, `spartan-tickets`. The Streamlit app is one client of that server. VS Code is a second one: Copilot Chat in agent mode can call the same tools. It can also call GitHub's remote MCP server, `github`, to read the tickets repo.

Both servers are defined in [`.vscode/mcp.json`](../.vscode/mcp.json):

| Server | How it runs | Sign-in |
|---|---|---|
| `github` | GitHub's remote MCP server at `https://api.githubcopilot.com/mcp/` (HTTP) | OAuth with your GitHub account, through VS Code |
| `spartan-tickets` | `.venv\Scripts\python.exe -m mcp_server.ticket_server` from this folder (stdio) | None. It reads `TICKET_BACKEND`, `GITHUB_TOKEN` and `GITHUB_TICKETS_REPO` from `.env` |

The token never appears in `mcp.json`. VS Code loads `.env` into the server's environment through `"envFile": "${workspaceFolder}/.env"`, and the server also reads `.env` itself if it is started some other way.

## Before you start

- VS Code 1.101 or later (remote MCP servers and OAuth need it).
- GitHub Copilot on your GitHub account. Any plan works, Free included. If your Copilot seat comes from an organization, that organization must allow MCP servers in Copilot.
- The project's virtual environment, with its packages installed. `spartan-tickets` starts from `.venv\Scripts\python.exe`. From the project folder in PowerShell:

  ```powershell
  py -3.12 -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
  ```

  On macOS or Linux, change `command` in `.vscode/mcp.json` to `${workspaceFolder}/.venv/bin/python`.
- `.env` exists (`Copy-Item .env.example .env`).
  - `TICKET_BACKEND=simulated`: tickets go to `data/simulated_tickets.json` with IDs like `SIM-0001`, and every result says SIMULATED.
  - `TICKET_BACKEND=github`: tickets become real issues in `GITHUB_TICKETS_REPO`. You also need `GITHUB_TOKEN`; [SETUP_KEYS.md](SETUP_KEYS.md#2-github-live-tickets) explains how to make a fine-grained token limited to the tickets repo.

## 1. Open the folder and trust it

1. In VS Code, choose File → Open Folder and open the `Spartan-TechAssist` folder (the one with `app.py`).
2. When VS Code asks whether you trust the authors of the files in this folder, choose to trust them. VS Code won't start MCP servers from an untrusted workspace.

## 2. Start both servers

1. Open the Command Palette (Ctrl+Shift+P) and run **MCP: List Servers**.
2. Choose `github`, then **Start**. VS Code asks to sign in with GitHub. Pick your account and allow access in the browser.
3. Run **MCP: List Servers** again, choose `spartan-tickets`, then **Start**.
4. To check that it started, choose `spartan-tickets` → **Show Output**. The log should end with `Connection state: Running` and `Discovered 2 tools`. An error here usually means the `.venv` is missing (see Troubleshooting).

**Screenshot 1:** the `spartan-tickets` output showing `Connection state: Running` and `Discovered 2 tools`. Save it as `docs/screenshots/vscode-mcp-servers.png`.

## 3. Turn on the tools in agent mode

1. Open Copilot Chat (Ctrl+Alt+I).
2. Switch the mode picker next to the chat box to **Agent**.
3. Open the tools picker (the tools button in the chat box, **Configure Tools**) and make sure the `github` and `spartan-tickets` tools are ticked.

## 4. List the issues in the tickets repo (`github` server)

Ask in the chat, using your own tickets repo:

> Use the list_issues tool from the github MCP server, not the terminal, to list the open issues in minchree/spartan-techassist-tickets with their numbers, titles and labels.

Name the tool and say "not the terminal": with a vaguer prompt, Copilot may run the `gh` command line in a terminal instead, which works but doesn't use MCP. The chat should show a `list_issues` call from the `github` server. VS Code asks before running it. Check the repo name and allow it. The answer should list the tickets TechAssist created, labelled with the category code, `priority-<level>` and `techassist`.

**Screenshot 2:** the chat showing the `list_issues` call from the `github` server and the issue list. Save it as `docs/screenshots/vscode-github-list-issues.png`.

## 5. Create a test ticket (`spartan-tickets` server)

Use an invented student, never real details:

> Use the create_ticket tool from the spartan-tickets MCP server, not the terminal, to file a test ticket. Title: "Test ticket from VS Code". Category: CANVAS_SOFTWARE. Description: "Invented student for a class demo: Canvas shows 'Unauthorized' on the BUS4 118S course page." Device and location: "Windows 11 laptop; off campus". Troubleshooting attempted: "Cleared the browser cache". Priority: Low. Next step: "Check the student's course enrollment in Canvas."

VS Code shows the arguments before the call. Check them and allow it. The result has the ticket ID, its URL and its status. With the simulated backend the ID looks like `SIM-0005` and the note says SIMULATED. With the GitHub backend it is the new issue's number, and the issue appears in the tickets repo.

Then ask:

> Check the status of that ticket with get_ticket_status.

**Screenshot 3:** the chat showing the `create_ticket` call from the `spartan-tickets` server and its result. Save it as `docs/screenshots/vscode-spartan-create-ticket.png`.

The server applies the same rules for every client, VS Code included. It removes anything that looks like a password, Duo code or SJSU ID before the ticket is written. It rejects a priority other than High, Medium or Low. If GitHub refuses the call, it returns an error and no ticket ID.

## Troubleshooting

| What you see | What to do |
|---|---|
| `spartan-tickets` won't start, or Show Output says Python can't be found | The `.venv` is missing. Create it and install `requirements.txt` (see Before you start), then **Restart** the server. |
| `create_ticket` fails with "GitHub rejected the token (401)" | `GITHUB_TOKEN` in `.env` is wrong or expired. Make a new one (SETUP_KEYS.md), save `.env`, and **Restart** `spartan-tickets` so it reads the new value. |
| "GitHub says this token can't create issues in ... (403)" or "GitHub can't find ... (404)" | The token must cover the tickets repo, with Issues set to Read and write, and `GITHUB_TICKETS_REPO` must be `owner/name`. |
| `github` keeps asking you to sign in | Run **MCP: List Servers** → `github` → **Authenticate** and finish the browser step. |
| The tools are missing from the chat | Make sure you are in **Agent** mode, both servers are running, and their tools are ticked in the tools picker. |
| Copilot doesn't list MCP servers at all | Your Copilot seat may come from an organization that turned off MCP servers. Use a personal GitHub account with Copilot Free. |

## A note on the config format

VS Code's documentation marks `.vscode/mcp.json` as the format of its Local harness, which it plans to remove in February 2027. The newer workspace-root `.mcp.json` format has no `envFile` and no `${workspaceFolder}` variable. Without those, `spartan-tickets` can't be told to start in this folder or to take its token from `.env`. The build spec also asks for `.vscode/mcp.json`. If the format is removed later, move both servers to `.mcp.json` and keep the token out of the file.
