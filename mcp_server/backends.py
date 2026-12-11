"""Where tickets go: a simulated JSON file, or GitHub issues in the private tickets repo.

Both backends turn the seven ticket fields into a `TicketResult` or raise
`TicketBackendError` with a sentence a tester can act on. A failure never produces an ID,
and no error message contains the GitHub token.
"""

from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import get_args

import httpx

from techassist.tickets import (
    FIELD_LABELS,
    Category,
    TicketFields,
    TicketResult,
    issue_body,
    issue_labels,
)

GITHUB_API_VERSION = "2022-11-28"


class TicketBackendError(Exception):
    """The ticket was not created (or could not be read). The message is safe to show."""


class SimulatedBackend:
    """Tickets in a local JSON file, numbered SIM-0001, SIM-0002, ... Used by tests and the eval."""

    NOTE = "SIMULATED ticket: saved in a file on this computer. It was not sent to IT staff."

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock_path = self.path.with_name(self.path.name + ".lock")

    @contextmanager
    def _locked(self, timeout: float = 10.0, stale_after: float = 30.0):
        """One reader or writer at a time, across threads and processes (app and VS Code)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + timeout
        while True:
            try:
                handle = os.open(self._lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except (FileExistsError, PermissionError):
                # Windows reports a lock file that its holder just deleted as PermissionError
                # for a moment ("delete pending"); both mean someone else has the lock.
                pass
            try:
                if time.time() - self._lock_path.stat().st_mtime > stale_after:
                    self._lock_path.unlink(missing_ok=True)  # left by a crashed process
                    continue
            except OSError:
                pass
            if time.monotonic() > deadline:
                raise TicketBackendError("The simulated ticket file is busy; no ticket was created.")
            time.sleep(0.01)
        try:
            yield
        finally:
            os.close(handle)
            self._lock_path.unlink(missing_ok=True)

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))["tickets"]
        except (ValueError, KeyError, TypeError) as error:
            raise TicketBackendError(
                f"The simulated ticket file is damaged ({self.path.name}); no ticket was created."
            ) from error

    def _save(self, tickets: list[dict]) -> None:
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"tickets": tickets}, indent=2), encoding="utf-8")
        for attempt in range(5):  # never leave a half-written file behind
            try:
                os.replace(temporary, self.path)
                return
            except PermissionError:  # Windows: a scanner can hold the file for a moment
                if attempt == 4:
                    raise TicketBackendError(
                        "Couldn't save the simulated ticket file; no ticket was created."
                    ) from None
                time.sleep(0.05)

    def _result(self, record: dict) -> TicketResult:
        return TicketResult(id=record["id"], status=record["status"], backend="simulated",
                            labels=record["labels"], note=self.NOTE,
                            fields=TicketFields(**record["fields"]))

    def create(self, fields: TicketFields) -> TicketResult:
        with self._locked():
            return self._create(fields)

    def _create(self, fields: TicketFields) -> TicketResult:
        tickets = self._load()
        number = 1 + max((int(t["id"].removeprefix("SIM-")) for t in tickets), default=0)
        record = {
            "id": f"SIM-{number:04d}",
            "status": "open",
            "created": datetime.now().isoformat(timespec="seconds"),
            "labels": issue_labels(fields),
            "fields": fields.model_dump(),
        }
        self._save(tickets + [record])
        return self._result(record)

    def status(self, ticket_id: str) -> TicketResult:
        wanted = ticket_id.strip().upper()
        with self._locked():
            tickets = self._load()
        for record in tickets:
            if record["id"] == wanted:
                return self._result(record)
        raise TicketBackendError(f"There is no simulated ticket {ticket_id}.")


class GitHubBackend:
    """Tickets as issues in GITHUB_TICKETS_REPO, through the GitHub REST API."""

    def __init__(self, token: str, repo: str, api_url: str = "https://api.github.com",
                 transport: httpx.BaseTransport | None = None, timeout: float = 15.0):
        self.repo = repo
        self._client_args = dict(
            base_url=api_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": GITHUB_API_VERSION,
            },
            transport=transport,
            timeout=timeout,
        )

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            with httpx.Client(**self._client_args) as client:
                response = client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise TicketBackendError(
                f"Couldn't reach GitHub ({type(error).__name__}); no ticket was created."
            ) from None  # the request object can carry the Authorization header
        if response.status_code in (200, 201):
            return response.json()
        raise TicketBackendError(self._explain(response))

    def _explain(self, response: httpx.Response) -> str:
        code = response.status_code
        try:
            detail = str(response.json().get("message", ""))[:200]
        except ValueError:
            detail = ""
        if code == 401:
            return "GitHub rejected the token (401). Check GITHUB_TOKEN in .env."
        if code == 403:
            return (f"GitHub says this token can't create issues in {self.repo} (403). It needs "
                    "Issues: Read and write on that repository.")
        if code == 404:
            return (f"GitHub can't find {self.repo}, or the token can't see it (404). "
                    "Check GITHUB_TICKETS_REPO and the token's repository access.")
        if code == 410:
            return f"Issues are turned off in {self.repo} (410)."
        if code == 422:
            return f"GitHub rejected the ticket fields (422): {detail or 'validation failed'}."
        return f"GitHub returned an error ({code})."

    def _result(self, issue: dict, fields: TicketFields) -> TicketResult:
        return TicketResult(
            id=str(issue["number"]),
            url=issue.get("html_url"),
            status=issue.get("state", "open"),
            backend="github",
            labels=[label["name"] if isinstance(label, dict) else str(label)
                    for label in issue.get("labels", [])],
            fields=fields,
        )

    def create(self, fields: TicketFields) -> TicketResult:
        issue = self._request("POST", f"/repos/{self.repo}/issues", json={
            "title": fields.title,
            "body": issue_body(fields),
            "labels": issue_labels(fields),
        })
        return self._result(issue, fields)

    def status(self, ticket_id: str) -> TicketResult:
        number = ticket_id.strip().lstrip("#")
        if not number.isdigit():
            raise TicketBackendError(f"A GitHub ticket ID is an issue number, like #14 (got {ticket_id}).")
        issue = self._request("GET", f"/repos/{self.repo}/issues/{number}")
        fields = _fields_from_issue(issue)
        return self._result(issue, fields)


def _fields_from_issue(issue: dict) -> TicketFields:
    """Read the seven fields back from an issue body this server wrote (best effort)."""
    by_label = {label: key for key, label in FIELD_LABELS.items()}
    values = {}
    for line in (issue.get("body") or "").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        if len(cells) == 2 and cells[0] in by_label:
            values[by_label[cells[0]]] = cells[1]
    category = values.get("category", "").split(" ")[0]
    priority = values.get("priority", "")
    missing = "(not recorded)"
    return TicketFields(
        title=issue.get("title") or values.get("title") or missing,
        category=category if category in get_args(Category) else "UNKNOWN",
        description=values.get("description") or missing,
        device_location=values.get("device_location") or missing,
        troubleshooting=values.get("troubleshooting") or missing,
        priority=priority if priority in ("High", "Medium", "Low") else "Medium",
        next_step=values.get("next_step") or missing,
    )


def backend_from_settings(settings) -> SimulatedBackend | GitHubBackend:
    if settings.ticket_backend == "simulated":
        return SimulatedBackend(settings.simulated_tickets_path)
    if settings.ticket_backend == "github":
        if not settings.github_token or not settings.github_tickets_repo:
            raise TicketBackendError(
                "TICKET_BACKEND=github needs GITHUB_TOKEN and GITHUB_TICKETS_REPO in .env "
                "(docs/SETUP_KEYS.md); no ticket was created."
            )
        return GitHubBackend(settings.github_token, settings.github_tickets_repo,
                             settings.github_api_url)
    raise TicketBackendError(
        f"TICKET_BACKEND must be 'simulated' or 'github' (got '{settings.ticket_backend}')."
    )
