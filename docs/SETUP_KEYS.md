# Setting up keys (Windows PowerShell)

Spartan TechAssist needs two credentials: one for Claude (Anthropic) and, for live tickets, one for GitHub. Keys go only in `.env`, which git ignores. Never paste a key into a chat, an issue, or a commit.

Start from the template:

```powershell
Copy-Item .env.example .env
```

## 1. Anthropic (Claude)

### Recommended: sign in with `ant auth login`

The `ant` CLI signs you in through the browser and stores a profile that the Python SDK picks up automatically, so no key has to be created or stored in `.env`. This uses a Claude Console account (platform.claude.com), which is separate from a claude.ai account and has its own billing.

1. Download `ant_<version>_windows_amd64.zip` from https://github.com/anthropics/anthropic-cli/releases (pick the newest release).
2. Unzip it and put `ant.exe` in a folder on your PATH, for example:

   ```powershell
   New-Item -ItemType Directory -Force "$HOME\bin"
   Expand-Archive "$HOME\Downloads\ant_*_windows_amd64.zip" -DestinationPath "$HOME\bin\ant-cli" -Force
   Copy-Item "$HOME\bin\ant-cli\ant.exe" "$HOME\bin\ant.exe"
   [Environment]::SetEnvironmentVariable("Path", "$([Environment]::GetEnvironmentVariable('Path','User'));$HOME\bin", "User")
   ```

   Open a new PowerShell window so the PATH change takes effect.
3. Sign in, and approve in the browser tab that opens:

   ```powershell
   ant auth login
   ```

4. Check it:

   ```powershell
   ant auth status
   ant models list
   ```

   `ant auth status` should show an `(active)` profile row under **Credentials**. `ant models list` costs nothing and proves the sign-in is accepted.

Leave `ANTHROPIC_API_KEY=` empty in `.env` when you use the sign-in. The profile is stored under `%APPDATA%\Anthropic`; don't copy or commit those files. The sign-in expires after some weeks; run `ant auth login` again when the app says credentials are missing or rejected.

If you use Claude Code on the same machine: when Claude Code warns that its own login is expiring or has ended, run `/login` in Claude Code before continuing. Otherwise it can switch to this Console sign-in and bill the conversation to the Console organization.

### Alternative: an API key in `.env`

1. Create a key at https://platform.claude.com/keys/api-keys.
2. Open `.env` in an editor and set:

   ```
   ANTHROPIC_API_KEY=<your key>
   ```

A key in `.env` overrides the `ant` sign-in.

### Model

`ANTHROPIC_MODEL` defaults to `claude-opus-5-5`. Change it in `.env` only if your instructor asks for a different model.

## 2. GitHub (live tickets)

Only needed when `TICKET_BACKEND=github`. The simulated backend, the tests, and the eval need no GitHub key.

### Sign in the GitHub CLI (to create the repos)

```powershell
gh auth login
gh auth status
```

Choose GitHub.com, HTTPS, and "Login with a web browser".

### Create a fine-grained token for the ticket tool

The ticket MCP server uses its own narrow token, not your `gh` sign-in.

1. Go to https://github.com/settings/personal-access-tokens/new (Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token).
2. **Token name:** `spartan-techassist-tickets`. **Expiration:** the end of the semester.
3. **Resource owner:** your account.
4. **Repository access:** *Only select repositories* → `spartan-techassist-tickets`.
5. **Permissions → Repository permissions → Issues:** *Read and write*. (Metadata: Read-only is added automatically.) Leave everything else at *No access*.
6. Generate the token and copy it.
7. Save it to `.env` with the helper script. It hides what you paste, checks that the token can read the repo's issues, and only then writes the three settings (creating `.env` from `.env.example` if needed):

   ```powershell
   .venv\Scripts\python scripts\set_github_token.py <your-github-username>/spartan-techassist-tickets
   ```

   Or open `.env` in an editor and set them yourself:

   ```
   TICKET_BACKEND=github
   GITHUB_TOKEN=<your token>
   GITHUB_TICKETS_REPO=<your-github-username>/spartan-techassist-tickets
   ```

## 3. Check everything

```powershell
.venv\Scripts\python -c "from techassist.config import load_settings; print(load_settings().problems() or 'All settings OK')"
```

The app shows the same list at the top of the page when something is missing.
