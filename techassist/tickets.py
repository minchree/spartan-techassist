"""Ticket format, shared by the Workflow agent, Escalation, the MCP server and the UI.

A ticket has seven fields (CLAUDE.md, "Ticket format"). In GitHub it becomes an issue whose
body is a markdown table of those fields followed by a footer line, labelled with the
category code, `priority-<level>` and `techassist`. Everything here is pure, so it is
table-tested in tests/test_tickets.py.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from techassist.state import (
    CATEGORY_LABELS,
    COMPROMISE_FLAGS,
    DEADLINE_FLAG,
    LOST_PHONE_FLAG,
)

Category = Literal["LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE", "SECURITY_ESCALATION", "UNKNOWN"]
Priority = Literal["High", "Medium", "Low"]

FIELD_LABELS = {
    "title": "Title",
    "category": "Issue category",
    "description": "Student description",
    "device_location": "Device and location",
    "troubleshooting": "Troubleshooting attempted",
    "priority": "Priority",
    "next_step": "Recommended next step",
}
FOOTER = "Created by Spartan TechAssist (class prototype)"

# The parts of a draft the student can edit before submitting, and the ones they must fill.
EDIT_LABELS = {
    "device": "Device",
    "location": "Location",
    "error_message": "Exact error (optional)",
    "steps_tried": "Steps tried",
}
REQUIRED_EDITS = ("device", "location", "steps_tried")

_HIGH_FLAGS = COMPROMISE_FLAGS | {LOST_PHONE_FLAG, DEADLINE_FLAG}


class TicketFields(BaseModel):
    """The seven ticket fields. Also the input schema of the MCP `create_ticket` tool."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120, description="Short summary of the problem")
    category: Category = Field(description="TechAssist category code")
    description: str = Field(min_length=1, description="The problem in the student's terms")
    device_location: str = Field(min_length=1, description="Device, operating system and where")
    troubleshooting: str = Field(min_length=1, description="What the student already tried")
    priority: Priority = Field(description="High, Medium or Low")
    next_step: str = Field(min_length=1, description="Recommended next step for IT staff")


class TicketResult(BaseModel):
    """What the ticket tool returns once a ticket exists. There is no failure variant."""

    id: str = Field(description="GitHub issue number, or SIM-0001 for a simulated ticket")
    url: str | None = Field(default=None, description="Link to the issue (GitHub only)")
    status: str = Field(description="open or closed")
    backend: Literal["github", "simulated"]
    labels: list[str] = Field(default_factory=list)
    note: str = Field(default="", description="SIMULATED tickets say so here")
    fields: TicketFields


def priority_for(category: str | None, risk_flags, urgency: str | None) -> str:
    """High for security, lost devices and 24-hour deadlines; Low for how-to; else Medium."""
    if category == "SECURITY_ESCALATION" or set(risk_flags or []) & _HIGH_FLAGS:
        return "High"
    if urgency == "low":
        return "Low"
    return "Medium"


def _cell(text: str) -> str:
    """Keep a value inside its table cell, and stop @names in student text pinging people."""
    return (
        text.replace("|", r"\|")
        .replace("\r\n", "\n")
        .replace("\n", "<br>")
        .replace("@", "&#64;")
        .strip()
    )


def issue_body(fields: TicketFields) -> str:
    values = fields.model_dump()
    values["category"] = f"{fields.category} ({CATEGORY_LABELS[fields.category]})"
    rows = [f"| {label} | {_cell(values[key])} |" for key, label in FIELD_LABELS.items()]
    return "\n".join(["| Field | Value |", "|---|---|", *rows, "", FOOTER])


def issue_labels(fields: TicketFields) -> list[str]:
    return [fields.category, f"priority-{fields.priority.lower()}", "techassist"]


def missing_edits(draft: dict) -> list[str]:
    return [key for key in REQUIRED_EDITS if not (draft.get(key) or "").strip()]


def fields_from_draft(draft: dict) -> TicketFields:
    """The seven fields from a confirmed draft. Raises ValueError if a required edit is empty."""
    missing = missing_edits(draft)
    if missing:
        raise ValueError(f"Missing: {', '.join(EDIT_LABELS[k] for k in missing)}")
    description = draft["description"].strip()
    error = (draft.get("error_message") or "").strip()
    if error:
        description += f' Error shown: "{error}"'
    return TicketFields(
        title=draft["title"],
        category=draft["category"],
        description=description,
        device_location=f"{draft['device'].strip()}; {draft['location'].strip()}",
        troubleshooting=draft["steps_tried"],
        priority=draft["priority"],
        next_step=draft["next_step"],
    )


def display_id(result: TicketResult | dict) -> str:
    """How a ticket ID is shown: #14 for a GitHub issue, SIM-0003 for a simulated ticket."""
    data = result if isinstance(result, dict) else result.model_dump()
    return f"#{data['id']}" if data["backend"] == "github" else data["id"]
