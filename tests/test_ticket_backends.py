"""Ticket backends: the simulated JSON store, and GitHub issues over httpx (mocked)."""

import json

import httpx
import pytest

from mcp_server.backends import (
    GitHubBackend,
    SimulatedBackend,
    TicketBackendError,
    backend_from_settings,
)
from techassist.config import load_settings
from techassist.tickets import TicketFields, issue_body

FIELDS = TicketFields(
    title="VPN won't connect off campus", category="WIFI_VPN",
    description="Student can't connect to the SJSU VPN from home.",
    device_location="Windows 11 laptop; home", troubleshooting="Reinstalled the client",
    priority="Medium", next_step="Check the VPN group",
)
TOKEN = "github_pat_FAKE_TOKEN_FOR_TESTS"


# --- Simulated ---------------------------------------------------------------------------


def test_simulated_ids_count_up_and_survive_a_restart(tmp_path):
    path = tmp_path / "tickets.json"
    first = SimulatedBackend(path).create(FIELDS)
    second = SimulatedBackend(path).create(FIELDS)  # a new instance reads the same file
    assert (first.id, second.id) == ("SIM-0001", "SIM-0002")
    assert first.backend == "simulated" and first.status == "open" and first.url is None
    assert "SIMULATED" in first.note
    assert first.labels == ["WIFI_VPN", "priority-medium", "techassist"]
    stored = json.loads(path.read_text(encoding="utf-8"))["tickets"]
    assert [t["id"] for t in stored] == ["SIM-0001", "SIM-0002"]
    assert stored[0]["fields"]["title"] == "VPN won't connect off campus"


def test_simulated_status(tmp_path):
    backend = SimulatedBackend(tmp_path / "tickets.json")
    created = backend.create(FIELDS)
    found = backend.status("SIM-0001")
    assert found.id == created.id and found.status == "open"
    with pytest.raises(TicketBackendError, match="SIM-0009"):
        backend.status("SIM-0009")


def test_simulated_damaged_file_is_an_error_not_a_new_id(tmp_path):
    path = tmp_path / "tickets.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(TicketBackendError, match="damaged"):
        SimulatedBackend(path).create(FIELDS)


# --- GitHub ------------------------------------------------------------------------------


def github(handler) -> GitHubBackend:
    return GitHubBackend(TOKEN, "student/tickets", "https://api.github.test",
                         transport=httpx.MockTransport(handler))


def test_github_creates_an_issue(tmp_path):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["request"] = request
        return httpx.Response(201, json={
            "number": 14, "html_url": "https://github.com/student/tickets/issues/14",
            "state": "open", "labels": [{"name": "WIFI_VPN"}, {"name": "priority-medium"},
                                        {"name": "techassist"}],
        })

    result = github(handler).create(FIELDS)
    request = seen["request"]
    assert request.method == "POST"
    assert str(request.url) == "https://api.github.test/repos/student/tickets/issues"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"
    body = json.loads(request.content)
    assert body == {"title": FIELDS.title, "body": issue_body(FIELDS),
                    "labels": ["WIFI_VPN", "priority-medium", "techassist"]}
    assert (result.id, result.status, result.backend) == ("14", "open", "github")
    assert result.url == "https://github.com/student/tickets/issues/14"
    assert result.labels == ["WIFI_VPN", "priority-medium", "techassist"]
    assert result.note == ""


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (401, "rejected the token"),
        (403, "can't create issues"),
        (404, "can't find student/tickets"),
        (410, "Issues are turned off"),
        (422, "rejected the ticket"),
        (500, "error (500)"),
    ],
)
def test_github_errors_are_readable_and_never_show_the_token(status, words):
    backend = github(lambda request: httpx.Response(status, json={"message": "nope"}))
    with pytest.raises(TicketBackendError) as caught:
        backend.create(FIELDS)
    assert words in str(caught.value)
    assert TOKEN not in str(caught.value)


def test_github_unreachable_is_an_error():
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(TicketBackendError, match="Couldn't reach GitHub"):
        github(handler).create(FIELDS)


def test_github_status_reads_the_issue_state():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={
            "number": 14, "html_url": "https://github.com/student/tickets/issues/14",
            "state": "closed", "title": FIELDS.title, "labels": [], "body": issue_body(FIELDS),
        })

    result = github(handler).status("#14")
    assert seen["url"] == "https://api.github.test/repos/student/tickets/issues/14"
    assert (result.id, result.status) == ("14", "closed")


def test_github_status_needs_a_number():
    with pytest.raises(TicketBackendError, match="issue number"):
        github(lambda request: httpx.Response(200)).status("SIM-0001")


# --- Choosing a backend --------------------------------------------------------------------


def test_backend_from_settings(tmp_path):
    simulated = load_settings({"SIMULATED_TICKETS_PATH": str(tmp_path / "t.json")})
    assert isinstance(backend_from_settings(simulated), SimulatedBackend)
    live = load_settings({"TICKET_BACKEND": "github", "GITHUB_TOKEN": TOKEN,
                          "GITHUB_TICKETS_REPO": "student/tickets"})
    assert isinstance(backend_from_settings(live), GitHubBackend)
    with pytest.raises(TicketBackendError, match="GITHUB_TOKEN"):
        backend_from_settings(load_settings({"TICKET_BACKEND": "github"}))


def test_simulated_ids_stay_unique_when_tickets_arrive_together(tmp_path):
    # The MCP server runs tool calls in parallel threads, and the app's server and VS Code's
    # server can share one file, so each create must read and write under a lock.
    from concurrent.futures import ThreadPoolExecutor

    path = tmp_path / "tickets.json"
    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(pool.map(lambda _: SimulatedBackend(path).create(FIELDS).id, range(16)))
    assert sorted(ids) == [f"SIM-{n:04d}" for n in range(1, 17)]
    assert not (tmp_path / "tickets.json.lock").exists()
