"""Star ratings that survive a restart of a hosted app.

The app always appends each rating to FEEDBACK_PATH (a local CSV). On Streamlit Community
Cloud that file is wiped whenever the app restarts or sleeps, so with
FEEDBACK_BACKEND=github each rating also becomes a comment on one issue, "TechAssist tester
ratings", in the private GITHUB_TICKETS_REPO. The same token that files tickets writes it.
A comment holds the rating, the category, the route and the time, never anything the
student typed. `python -m eval.pull_ratings` copies the comments back into
eval/results/tester_ratings.csv for the evaluation.
"""

from __future__ import annotations

import csv
import re
import threading
from functools import lru_cache
from pathlib import Path

import httpx

from techassist.turnlog import FEEDBACK_FIELDS, log_feedback

ISSUE_TITLE = "TechAssist tester ratings"
ISSUE_BODY = (
    "Star ratings from Spartan TechAssist (class prototype), one comment per rating. Each "
    "comment holds the rating, the category, the route through the agents and the time. "
    "It never holds anything a student typed.\n\n"
    "Copy them into the evaluation with `python -m eval.pull_ratings`."
)
GITHUB_API_VERSION = "2022-11-28"
PAGE_SIZE = 100
_RATING = re.compile(r"^([1-5]) of 5$")


class RatingsError(Exception):
    """A rating couldn't be saved to or read from GitHub. Safe to show; never holds the token."""


# --- Comment format ----------------------------------------------------------------------


def rating_comment(row: dict) -> str:
    return (f"- Rating: {row['rating']} of 5\n"
            f"- Category: {row.get('category') or ''}\n"
            f"- Route: {row.get('route') or ''}\n"
            f"- Time: {row['time']}\n")


def parse_rating_comment(body: str) -> dict | None:
    """The rating row in a comment, or None for any comment that isn't a rating."""
    values = {}
    for line in (body or "").splitlines():
        key, sep, value = line.strip().removeprefix("- ").partition(":")
        if sep:
            values[key.strip().lower()] = value.strip()
    rating = _RATING.match(values.get("rating", ""))
    if not rating or not values.get("time"):
        return None
    return {"time": values["time"], "rating": int(rating.group(1)),
            "category": values.get("category", ""), "route": values.get("route", "")}


# --- GitHub store ------------------------------------------------------------------------


class GitHubRatings:
    """Ratings as comments on one issue in the tickets repo, through the GitHub REST API."""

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
        self._issue: int | None = None
        self._lock = threading.Lock()  # two students rating at once must not open two issues

    def _request(self, method: str, path: str, **kwargs):
        try:
            with httpx.Client(**self._client_args) as client:
                response = client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise RatingsError(
                f"Couldn't reach GitHub ({type(error).__name__}); the rating wasn't saved there."
            ) from None  # the request object can carry the Authorization header
        if response.status_code in (200, 201):
            return response.json()
        raise RatingsError(
            f"GitHub returned {response.status_code} for the ratings issue in {self.repo}. "
            "The token needs Issues: Read and write on that repository."
        )

    def _pages(self, path: str, **params):
        page = 1
        while True:
            items = self._request("GET", path, params={**params, "per_page": PAGE_SIZE,
                                                       "page": page})
            yield from items
            if len(items) < PAGE_SIZE:
                return
            page += 1

    def _find_issue(self) -> int | None:
        for issue in self._pages(f"/repos/{self.repo}/issues", state="all"):
            if issue.get("title") == ISSUE_TITLE and "pull_request" not in issue:
                return issue["number"]
        return None

    def _issue_number(self) -> int:
        with self._lock:
            if self._issue is None:
                self._issue = self._find_issue() or self._request(
                    "POST", f"/repos/{self.repo}/issues",
                    json={"title": ISSUE_TITLE, "body": ISSUE_BODY})["number"]
            return self._issue

    def add(self, row: dict) -> None:
        self._request("POST", f"/repos/{self.repo}/issues/{self._issue_number()}/comments",
                      json={"body": rating_comment(row)})

    def fetch_all(self) -> list[dict]:
        """Every rating on the ratings issue, oldest first; nothing is created."""
        with self._lock:
            number = self._issue or self._find_issue()
        if number is None:
            return []
        comments = self._pages(f"/repos/{self.repo}/issues/{number}/comments")
        return [row for c in comments if (row := parse_rating_comment(c.get("body", "")))]


@lru_cache(maxsize=4)
def _store(token: str, repo: str, api_url: str) -> GitHubRatings:
    return GitHubRatings(token, repo, api_url)


def github_store(settings) -> GitHubRatings:
    """One store per token and repo, so the issue is looked up once per server process."""
    return _store(settings.github_token, settings.github_tickets_repo, settings.github_api_url)


# --- Recording and copying ratings ---------------------------------------------------------


def record_rating(settings, rating: int, category: str | None, route: list[str]) -> dict:
    """Append the rating to the local file, then to GitHub when FEEDBACK_BACKEND=github.

    The local row is written first, so a GitHub failure (raised as RatingsError) loses
    nothing on a machine that keeps its files.
    """
    row = log_feedback(settings.feedback_path, rating, category, route)
    if settings.feedback_backend == "github":
        github_store(settings).add(row)
    return row


def _key(row: dict) -> tuple[str, ...]:
    return tuple(str(row.get(name, "")) for name in FEEDBACK_FIELDS)


def write_ratings(path: Path, rows: list[dict]) -> int:
    """Add the rows that aren't in the CSV yet, oldest first. Returns how many were added."""
    seen: set[tuple[str, ...]] = set()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as handle:
            seen = {_key(row) for row in csv.DictReader(handle)}
    new = []
    for row in sorted(rows, key=lambda r: str(r["time"])):
        if _key(row) not in seen:
            seen.add(_key(row))
            new.append({name: row.get(name, "") for name in FEEDBACK_FIELDS})
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_header = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FEEDBACK_FIELDS)
            if write_header:
                writer.writeheader()
            writer.writerows(new)
    return len(new)
