"""Shared guards: no test reaches the real ticket server or writes tickets into data/."""

import pytest

from techassist import mcp_client


@pytest.fixture(autouse=True)
def no_real_ticket_server(monkeypatch, tmp_path):
    # tests/test_mcp.py starts its own servers with TicketClient; everything else fakes
    # mcp_client.create_ticket / ticket_status / tool_names.
    def refuse():
        raise RuntimeError("This test reached the real ticket server; fake mcp_client instead.")

    monkeypatch.setattr(mcp_client, "client", refuse)
    monkeypatch.setenv("SIMULATED_TICKETS_PATH", str(tmp_path / "simulated_tickets.json"))
