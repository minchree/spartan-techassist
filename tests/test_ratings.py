"""Tests for techassist.ratings: star ratings that survive a restart of a hosted app.

With FEEDBACK_BACKEND=github each rating also becomes a comment on one issue, "TechAssist
tester ratings", in GITHUB_TICKETS_REPO. `eval.pull_ratings` copies them back into
eval/results/tester_ratings.csv for the evaluation.
"""

import csv
import json

import httpx
import pytest

from eval import pull_ratings
from techassist import ratings
from techassist.config import load_settings
from techassist.ratings import (
    ISSUE_TITLE,
    GitHubRatings,
    RatingsError,
    parse_rating_comment,
    rating_comment,
    record_rating,
    write_ratings,
)

TOKEN = "github_pat_test_value_not_real"
ROW = {"time": "2026-12-11T10:00:00", "rating": 4, "category": "WIFI_VPN",
       "route": "Intake > Knowledge"}


# --- Comment format ----------------------------------------------------------------------


def test_a_rating_round_trips_through_a_comment():
    body = rating_comment(ROW)
    assert "Rating: 4 of 5" in body
    assert parse_rating_comment(body) == {**ROW, "rating": 4}


def test_comments_that_are_not_ratings_are_skipped():
    assert parse_rating_comment("Thanks, looks good!") is None
    assert parse_rating_comment("Rating: lots\nCategory: WIFI_VPN") is None
    assert parse_rating_comment("Rating: 9 of 5\nCategory: WIFI_VPN") is None


# --- GitHub store ------------------------------------------------------------------------


class FakeGitHub:
    """Enough of the GitHub issues API for the ratings store, with a request log."""

    def __init__(self, issues=None, comments=None):
        self.issues = issues or []
        self.comments = comments or {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path, params = request.url.path, request.url.params
        if request.method == "GET" and path == "/repos/student/tickets/issues":
            page, per_page = int(params["page"]), int(params["per_page"])
            assert params["state"] == "all"
            return httpx.Response(200, json=self.issues[(page - 1) * per_page: page * per_page])
        if request.method == "POST" and path == "/repos/student/tickets/issues":
            number = len(self.issues) + 1
            self.issues.append({"number": number, **json.loads(request.content)})
            return httpx.Response(201, json=self.issues[-1])
        if path.endswith("/comments"):
            number = int(path.split("/")[-2])
            if request.method == "POST":
                self.comments.setdefault(number, []).append(json.loads(request.content))
                return httpx.Response(201, json={"id": 1})
            page, per_page = int(params["page"]), int(params["per_page"])
            return httpx.Response(200, json=self.comments.get(number, [])[(page - 1) * per_page:
                                                                       page * per_page])
        return httpx.Response(404, json={"message": "Not Found"})


def store(fake) -> GitHubRatings:
    return GitHubRatings(TOKEN, "student/tickets", "https://api.github.test",
                         transport=httpx.MockTransport(fake))


def test_the_first_rating_creates_the_ratings_issue_then_comments_on_it():
    fake = FakeGitHub(issues=[{"number": 1, "title": "SJSU VPN won't connect"}])
    s = store(fake)
    s.add(ROW)
    s.add({**ROW, "rating": 5})
    created = [r for r in fake.requests if r.method == "POST" and r.url.path.endswith("/issues")]
    assert len(created) == 1  # one issue for every rating
    assert fake.issues[-1]["title"] == ISSUE_TITLE
    assert "never" in fake.issues[-1]["body"]  # says it holds nothing a student typed
    assert [parse_rating_comment(c["body"])["rating"] for c in fake.comments[2]] == [4, 5]
    lookups = [r for r in fake.requests if r.method == "GET"]
    assert len(lookups) == 1  # the issue number is remembered
    assert fake.requests[0].headers["Authorization"] == f"Bearer {TOKEN}"


def test_an_existing_ratings_issue_is_found_and_reused_across_pages():
    tickets = [{"number": n, "title": f"Ticket {n}"} for n in range(1, 101)]
    pull_request = {"number": 101, "title": ISSUE_TITLE, "pull_request": {}}
    fake = FakeGitHub(issues=tickets + [pull_request, {"number": 102, "title": ISSUE_TITLE}])
    store(fake).add(ROW)
    assert list(fake.comments) == [102]
    assert not [r for r in fake.requests if r.method == "POST" and r.url.path.endswith("/issues")]


def test_fetch_all_reads_every_page_and_skips_other_comments():
    bodies = [{"body": rating_comment({**ROW, "rating": n % 5 + 1})} for n in range(150)]
    bodies.insert(3, {"body": "A note from the team, not a rating."})
    fake = FakeGitHub(issues=[{"number": 7, "title": ISSUE_TITLE}], comments={7: bodies})
    rows = store(fake).fetch_all()
    assert len(rows) == 150
    assert {row["rating"] for row in rows} == {1, 2, 3, 4, 5}


def test_fetch_all_with_no_ratings_issue_is_empty_and_creates_nothing():
    fake = FakeGitHub(issues=[{"number": 1, "title": "A ticket"}])
    assert store(fake).fetch_all() == []
    assert all(r.method == "GET" for r in fake.requests)


def test_github_errors_are_explained_without_the_token():
    def refuse(request):
        return httpx.Response(401, json={"message": "Bad credentials"})

    with pytest.raises(RatingsError) as error:
        GitHubRatings(TOKEN, "student/tickets", "https://api.github.test",
                      transport=httpx.MockTransport(refuse)).add(ROW)
    assert "401" in str(error.value)
    assert TOKEN not in str(error.value)


def test_unreachable_github_is_a_ratings_error_without_the_token():
    def down(request):
        raise httpx.ConnectError("no route", request=request)

    with pytest.raises(RatingsError) as error:
        GitHubRatings(TOKEN, "student/tickets", "https://api.github.test",
                      transport=httpx.MockTransport(down)).add(ROW)
    assert TOKEN not in str(error.value)


# --- Recording a rating from the app -------------------------------------------------------


def settings_for(tmp_path, backend):
    return load_settings({"ANTHROPIC_CONFIG_DIR": str(tmp_path / "anthropic"),
                          "FEEDBACK_BACKEND": backend, "FEEDBACK_PATH": str(tmp_path / "f.csv"),
                          "GITHUB_TOKEN": TOKEN, "GITHUB_TICKETS_REPO": "student/tickets"})


def test_file_backend_writes_only_the_local_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ratings, "github_store", lambda *a: pytest.fail("GitHub was called"))
    record_rating(settings_for(tmp_path, "file"), 5, "LOGIN_MFA", ["Intake", "Knowledge"])
    rows = list(csv.DictReader((tmp_path / "f.csv").open(encoding="utf-8")))
    assert [r["rating"] for r in rows] == ["5"]


def test_github_backend_keeps_the_local_file_and_adds_a_comment(tmp_path, monkeypatch):
    added = []

    class Store:
        def add(self, row):
            added.append(row)

    monkeypatch.setattr(ratings, "github_store", lambda *a: Store())
    record_rating(settings_for(tmp_path, "github"), 3, "WIFI_VPN", ["Workflow", "Escalation"])
    assert (tmp_path / "f.csv").exists()
    assert added[0]["rating"] == 3 and added[0]["route"] == "Workflow > Escalation"


def test_a_github_failure_still_keeps_the_local_rating(tmp_path, monkeypatch):
    class Broken:
        def add(self, row):
            raise RatingsError("GitHub is down")

    monkeypatch.setattr(ratings, "github_store", lambda *a: Broken())
    with pytest.raises(RatingsError):
        record_rating(settings_for(tmp_path, "github"), 2, "WIFI_VPN", ["Intake"])
    assert (tmp_path / "f.csv").exists()


# --- Copying ratings back for the evaluation -----------------------------------------------


def test_write_ratings_merges_with_the_file_without_duplicates(tmp_path):
    path = tmp_path / "tester_ratings.csv"
    local = {**ROW, "time": "2026-12-11T09:00:00", "rating": 5}
    write_ratings(path, [local])
    added = write_ratings(path, [ROW, local])  # GitHub holds both; one is already here
    assert added == 1
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert [r["time"] for r in rows] == ["2026-12-11T09:00:00", "2026-12-11T10:00:00"]
    assert list(rows[0]) == ["time", "rating", "category", "route"]


def test_pull_ratings_copies_github_ratings_into_the_eval_file(tmp_path, monkeypatch, capsys):
    class Store:
        def fetch_all(self):
            return [ROW, {**ROW, "time": "2026-12-11T11:00:00", "rating": 5}]

    monkeypatch.setattr(ratings, "github_store", lambda *a: Store())
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    monkeypatch.setenv("GITHUB_TICKETS_REPO", "student/tickets")
    out = tmp_path / "tester_ratings.csv"
    assert pull_ratings.main(["--out", str(out)]) == 0
    assert "2 new" in capsys.readouterr().out
    assert pull_ratings.main(["--out", str(out)]) == 0  # a second pull adds nothing
    assert "0 new" in capsys.readouterr().out
    assert len(list(csv.DictReader(out.open(encoding="utf-8")))) == 2


def test_pull_ratings_needs_the_github_settings(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_TOKEN", "")
    assert pull_ratings.main(["--out", str(tmp_path / "r.csv")]) == 1
    assert "GITHUB_TOKEN" in capsys.readouterr().err
    assert not (tmp_path / "r.csv").exists()
