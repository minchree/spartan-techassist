"""The shared state every agent reads and writes, and the vocabulary they agree on.

One `TechAssistState` lives per conversation in the LangGraph checkpointer (keyed by the
Streamlit session). Intake writes the classification fields, Knowledge the answer and
sources, Workflow the ticket, Escalation the handoff. Every node appends its own name to
`route_trace`, which `run_turn` resets at the start of each turn so the UI and the eval
can show the path one request took.
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

CATEGORIES = ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE", "SECURITY_ESCALATION", "UNKNOWN")
IN_SCOPE = ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE")
CATEGORY_LABELS = {
    "LOGIN_MFA": "Login and Duo",
    "WIFI_VPN": "Wi-Fi and VPN",
    "CANVAS_SOFTWARE": "Canvas and software",
    "SECURITY_ESCALATION": "Account security",
    "UNKNOWN": "Outside TechAssist's areas",
}
URGENCY_LEVELS = ("low", "normal", "high")

# Risk flags Intake may raise. The first three mean the account may be compromised.
COMPROMISE_FLAGS = frozenset({"account_compromise", "unrecognized_duo_push", "credentials_shared"})
LOST_PHONE_FLAG = "lost_or_new_phone"  # lost, replaced or new phone AND can't approve Duo
DEADLINE_FLAG = "deadline_24h"  # a deadline within 24 hours
RISK_FLAGS = tuple(sorted(COMPROMISE_FLAGS | {LOST_PHONE_FLAG, DEADLINE_FLAG}))

# Button actions in the UI, each routed straight to its node (Routing rule 1).
ACTIONS = ("create_ticket", "submit_ticket", "fixed", "try_again")

# Node names in the graph and the labels the trace shows for them.
NODE_LABELS = {
    "intake": "Intake",
    "follow_up": "Follow-up",
    "out_of_scope": "Out of scope",
    "knowledge": "Knowledge",
    "workflow": "Workflow",
    "escalation": "Escalation",
    "resolved": "Resolved",
    "try_again": "Try again",
    "unavailable": "Unavailable",
}


class Details(TypedDict, total=False):
    device: str | None
    location: str | None
    error_message: str | None
    steps_tried: str | None
    app_or_course: str | None


class TechAssistState(TypedDict, total=False):
    # Conversation so far, already redacted: [{"role": "user"|"assistant", "content": str}]
    messages: Annotated[list[dict], operator.add]
    # This turn's input
    action: str | None
    user_message: str | None  # redacted before it enters the graph
    redactions: list[str]  # kinds removed from this turn's message, e.g. ["Duo code"]
    # Intake
    category: str
    confidence: float
    urgency: str
    risk_flags: list[str]
    details: Details
    follow_up_question: str | None
    follow_up_asked: bool
    wants_ticket: bool
    search_query: str
    # Knowledge
    sources: list[dict]  # [{n, title, url, score, snippet, cited}]
    top_score: float | None
    grounded: bool
    # Workflow and Escalation
    ticket_edits: dict | None  # this turn's edits from the ticket form, already redacted
    ticket_draft: dict | None  # the draft waiting for the student to confirm (kept across turns)
    ticket: dict | None  # a ticket the tool created this turn: TicketResult + display_id
    ticket_error: str | None  # why the tool did not create one this turn
    escalation_ticket: dict | None  # the High-priority ticket Escalation filed (kept)
    handoff_summary: str | None
    reason: str | None
    resolved: bool
    # What this turn shows the student: {"kind": ..., "text": ...}
    reply: dict | None
    error: str | None
    # Per-turn bookkeeping
    route_trace: list[str]
    llm_calls: list[dict]  # [{agent, input_tokens, output_tokens, seconds, model}]
