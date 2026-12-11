"""Workflow agent: draft a ticket, get the student to confirm it, create it over MCP.

Phase 3 placeholder: the route exists and is tested, but tickets are not connected yet.
Phase 4 replaces this with the draft, the confirmation form and the MCP `create_ticket` call.
"""

from __future__ import annotations

from techassist.agents.replies import unavailable

PENDING = unavailable("Ticket creation isn't connected in this build yet.")


def workflow_node(state: dict) -> dict:
    return {
        "reply": {"kind": "workflow_pending", "text": PENDING},
        "messages": [{"role": "assistant", "content": PENDING}],
        "route_trace": list(state.get("route_trace") or []) + ["Workflow"],
    }
