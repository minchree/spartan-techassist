"""Integration: the real ticket server over stdio, driven by the TechAssist MCP client."""

import re
from concurrent.futures import ThreadPoolExecutor

import pytest

from techassist.mcp_client import TicketClient, TicketError, server_parameters
from techassist.tickets import TicketFields

FIELDS = TicketFields(
    title="eduroam drops at San José State",
    category="WIFI_VPN",
    description="Wi-Fi keeps disconnecting in the Student Union.",
    device_location="Pixel 8 (Android 16); on campus, Student Union",
    troubleshooting="Forgot the network and rejoined",
    priority="Medium",
    next_step="Check the eduroam profile on the phone",
)
FAKE_TOKEN = "github_pat_FAKE_TOKEN_FOR_TESTS"


@pytest.fixture(scope="module")
def simulated(tmp_path_factory):
    folder = tmp_path_factory.mktemp("tickets")
    params = server_parameters({"TICKET_BACKEND": "simulated",
                                "SIMULATED_TICKETS_PATH": str(folder / "tickets.json")})
    client = TicketClient(params, errlog_path=folder / "server.log")
    yield client, folder / "tickets.json"
    client.close()


def test_both_tools_are_listed(simulated):
    client, _ = simulated
    assert {"create_ticket", "get_ticket_status"} <= set(client.tools)


def test_create_then_look_up_a_simulated_ticket(simulated):
    client, path = simulated
    created = client.call("create_ticket", FIELDS.model_dump())
    assert re.fullmatch(r"SIM-\d{4}", created.id)
    assert created.backend == "simulated" and created.status == "open"
    assert "SIMULATED" in created.note
    assert created.fields == FIELDS  # non-ASCII text survives the trip
    assert path.exists()
    found = client.call("get_ticket_status", {"ticket_id": created.id})
    assert (found.id, found.status) == (created.id, "open")


def test_the_server_redacts_secrets_from_any_client(simulated):
    client, path = simulated
    leaky = FIELDS.model_dump() | {"description": "My password is Sp4rtans! and code 482913"}
    created = client.call("create_ticket", leaky)
    assert "Sp4rtans" not in created.fields.description
    assert "482913" not in created.fields.description
    stored = path.read_text(encoding="utf-8")
    assert "Sp4rtans" not in stored and "482913" not in stored


def test_calls_work_from_another_thread(simulated):
    client, _ = simulated
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.call("create_ticket", FIELDS.model_dump()), range(2)))
    assert len({r.id for r in results}) == 2


def test_invalid_fields_are_an_error_without_an_id(simulated):
    client, _ = simulated
    with pytest.raises(TicketError):
        client.call("create_ticket", FIELDS.model_dump() | {"priority": "Urgent"})


def test_unknown_ticket(simulated):
    client, _ = simulated
    with pytest.raises(TicketError, match="no simulated ticket SIM-9999"):
        client.call("get_ticket_status", {"ticket_id": "SIM-9999"})


def test_unreachable_github_is_an_error_without_an_id(tmp_path):
    params = server_parameters({
        "TICKET_BACKEND": "github", "GITHUB_TOKEN": FAKE_TOKEN,
        "GITHUB_TICKETS_REPO": "student/tickets", "GITHUB_API_URL": "http://127.0.0.1:9",
    })
    client = TicketClient(params, errlog_path=tmp_path / "server.log")
    try:
        with pytest.raises(TicketError, match="Couldn't reach GitHub") as caught:
            client.call("create_ticket", FIELDS.model_dump())
        assert FAKE_TOKEN not in str(caught.value)
    finally:
        client.close()


def test_a_server_that_cannot_start_is_a_ticket_error(tmp_path):
    params = server_parameters().model_copy(update={"args": ["-m", "no_such_module"]})
    with pytest.raises(TicketError, match="didn't start"):
        TicketClient(params, errlog_path=tmp_path / "server.log")


def test_the_vscode_config_starts_the_ticket_server(tmp_path):
    """.vscode/mcp.json launches spartan-tickets the way VS Code will, and lists both tools."""
    import json
    import os

    from mcp import StdioServerParameters
    from mcp.client.stdio import get_default_environment

    from techassist.config import PROJECT_ROOT

    config = json.loads((PROJECT_ROOT / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
    assert config["servers"]["github"] == {"type": "http",
                                           "url": "https://api.githubcopilot.com/mcp/"}
    entry = config["servers"]["spartan-tickets"]
    assert entry["envFile"] == "${workspaceFolder}/.env"  # the token comes from .env, not the file
    folder = str(PROJECT_ROOT).replace(os.sep, "/")
    expand = lambda value: value.replace("${workspaceFolder}", folder)  # noqa: E731
    # The test passes its own settings instead of reading the real .env.
    env = get_default_environment() | {"TICKET_BACKEND": "simulated",
                                       "SIMULATED_TICKETS_PATH": str(tmp_path / "t.json")}
    params = StdioServerParameters(command=expand(entry["command"]),
                                   args=[expand(a) for a in entry["args"]],
                                   cwd=expand(entry["cwd"]), env=env)
    client = TicketClient(params, errlog_path=tmp_path / "server.log")
    try:
        assert {"create_ticket", "get_ticket_status"} <= set(client.tools)
    finally:
        client.close()
