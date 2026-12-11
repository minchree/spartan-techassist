"""Save the GitHub ticket settings to .env without the token showing on screen.

Run from the project folder:

    .venv\\Scripts\\python scripts\\set_github_token.py [owner/repo]

It asks for a fine-grained token (what you paste stays hidden; press Enter on an empty line
to use the token on your clipboard instead) and checks that the token can read the tickets
repo's issues. Then it sets TICKET_BACKEND=github, GITHUB_TICKETS_REPO and
GITHUB_TOKEN in .env, creating .env from .env.example first if there is none. Nothing is
written if the check fails. The token is never printed.
"""

import getpass
import re
import shutil
import subprocess
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
ENV, EXAMPLE = ROOT / ".env", ROOT / ".env.example"
DEFAULT_REPO = "minchree/spartan-techassist-tickets"
# Fine-grained tokens start github_pat_, classic ones ghp_; both use only letters, digits and _.
TOKEN_PATTERN = re.compile(r"github_pat_[A-Za-z0-9_]+|ghp_[A-Za-z0-9]+")


def set_values(text: str, values: dict[str, str]) -> str:
    """Set KEY=value lines in .env text: replace a key's line in place, or append it."""
    for key, value in values.items():
        line = f"{key}={value}"
        pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
        if pattern.search(text):
            text = pattern.sub(lambda _match: line, text, count=1)
        else:
            text = (text.rstrip("\n") + "\n" if text.strip() else "") + line + "\n"
    return text


def find_token(text: str) -> str:
    """The GitHub token in what was pasted, without anything a terminal added around it."""
    match = TOKEN_PATTERN.search(text)
    return match.group(0) if match else ""


def from_clipboard() -> str:
    """The text on the Windows clipboard, or "" if it can't be read."""
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip()


def check(token: str, repo: str) -> str | None:
    """None if the token can list the repo's issues, otherwise why it can't."""
    try:
        response = httpx.get(
            f"https://api.github.com/repos/{repo}/issues", params={"per_page": 1}, timeout=15,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28"},
        )
    except httpx.HTTPError as error:
        return f"couldn't reach GitHub ({type(error).__name__})"
    reasons = {
        200: None,
        401: "GitHub rejected the token (401). Copy it again, or make a new one",
        403: f"the token isn't allowed to read issues in {repo} (403)",
        404: f"the token can't see {repo} (404). Give it access to that repository",
    }
    return reasons.get(response.status_code, f"GitHub returned an error ({response.status_code})")


def main() -> int:
    repo = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REPO
    print(f"Tickets repo: {repo}")
    token = getpass.getpass("Paste your fine-grained GitHub token and press Enter (nothing shows "
                            "while you paste).\nOr copy the token and just press Enter: ")
    token = find_token(token)
    if not token:
        token = find_token(from_clipboard())
        if not token:
            print("No token pasted, and the clipboard doesn't hold a GitHub token. "
                  ".env was not changed.")
            return 1
        print("Using the token on your clipboard.")
    problem = check(token, repo)
    if problem:
        print(f"Not saved: {problem}. .env was not changed.")
        return 1
    if not ENV.exists():
        shutil.copyfile(EXAMPLE, ENV)
        print("Created .env from .env.example.")
    text = ENV.read_text(encoding="utf-8")
    ENV.write_text(set_values(text, {"TICKET_BACKEND": "github", "GITHUB_TICKETS_REPO": repo,
                                     "GITHUB_TOKEN": token}), encoding="utf-8")
    print(f"Token checked against {repo} and saved. .env now has TICKET_BACKEND=github, "
          f"GITHUB_TICKETS_REPO={repo} and GITHUB_TOKEN.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
