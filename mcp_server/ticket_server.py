"""Spartan TechAssist ticket server: an MCP server over stdio with two tools.

    create_ticket       file an IT support ticket (GitHub issue, or simulated)
    get_ticket_status   read a ticket's status by its ID

Run from the project root:  .venv\\Scripts\\python -m mcp_server.ticket_server
The Workflow agent starts it as a subprocess, and VS Code starts it from .vscode/mcp.json.

stdout carries the MCP protocol, so nothing here prints; logs go to stderr. Settings come
from the process environment, then .env (TICKET_BACKEND, GITHUB_TOKEN, GITHUB_TICKETS_REPO,
SIMULATED_TICKETS_PATH). Every text field is redacted again here, so a ticket filed from any
client (VS Code included) never carries a password, Duo code or SJSU ID.
"""

from __future__ import annotations

from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field, ValidationError

from mcp_server.backends import TicketBackendError, backend_from_settings
from techassist.config import load_settings
from techassist.privacy import redact
from techassist.tickets import Category, Priority, TicketFields, TicketResult

INSTRUCTIONS = """\
Files and looks up IT support tickets for Spartan TechAssist, a class prototype for San José
State University students (Login and Duo, Wi-Fi and VPN, Canvas and software).
Priority is High for security problems, lost or replaced phones, and deadlines within 24 hours;
Low for how-to questions; Medium otherwise. Never put passwords, Duo codes or SJSU IDs in a
ticket; the server removes anything that looks like one. A ticket exists only if create_ticket
returns an ID."""

server = MCPServer("spartan-tickets", instructions=INSTRUCTIONS, version="0.4.0")


def _clean(text: str) -> str:
    return redact(text).text


@server.tool(
    name="create_ticket",
    title="Create an IT support ticket",
    description=(
        "Create a ticket for SJSU IT staff from the seven ticket fields. Returns the ticket ID "
        "(the GitHub issue number, or SIM-0001 for a simulated ticket), its link and status. "
        "If the ticket can't be created, the call fails with the reason and no ID."
    ),
    annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                idempotent_hint=False, open_world_hint=True),
)
def create_ticket(
    title: Annotated[str, Field(description="Short summary of the problem, at most 120 characters")],
    category: Annotated[Category, Field(description="LOGIN_MFA, WIFI_VPN, CANVAS_SOFTWARE, "
                                        "SECURITY_ESCALATION or UNKNOWN")],
    description: Annotated[str, Field(description="The problem as the student describes it")],
    device_location: Annotated[str, Field(description="Device, operating system, and where "
                                          "the student is (on or off campus)")],
    troubleshooting: Annotated[str, Field(description="What the student already tried")],
    priority: Annotated[Priority, Field(description="High, Medium or Low")],
    next_step: Annotated[str, Field(description="Recommended next step for IT staff")],
) -> TicketResult:
    try:
        fields = TicketFields(
            title=_clean(title), category=category, description=_clean(description),
            device_location=_clean(device_location), troubleshooting=_clean(troubleshooting),
            priority=priority, next_step=_clean(next_step),
        )
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
        raise ToolError(f"The ticket fields are not valid ({problems}); no ticket was created.")
    try:
        return backend_from_settings(load_settings()).create(fields)
    except TicketBackendError as error:
        raise ToolError(str(error)) from None


@server.tool(
    name="get_ticket_status",
    title="Get a ticket's status",
    description="Look up a ticket by its ID (#14 or 14 for GitHub, SIM-0001 when simulated) "
                "and return its status (open or closed) and fields.",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True),
)
def get_ticket_status(
    ticket_id: Annotated[str, Field(description="The ticket ID that create_ticket returned")],
) -> TicketResult:
    try:
        return backend_from_settings(load_settings()).status(ticket_id)
    except TicketBackendError as error:
        raise ToolError(str(error)) from None


def main() -> None:
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
