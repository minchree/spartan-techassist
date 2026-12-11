"""Escalation agent: hand the case to human IT with a summary and a reason.

Security cases, compromise flags, and a lost or new phone that blocks Duo come here
straight from Intake; other cases come after Workflow has filed a ticket. The node writes a
handoff summary for IT staff and tells the student how to verify their identity with the
IT Service Desk, citing the Service Desk page. (Phase 4 adds the High-priority ticket it
files through the MCP tool.)
"""

from __future__ import annotations

from techassist.agents.replies import SERVICE_DESK
from techassist.state import CATEGORY_LABELS

FLAG_REASONS = {
    "unrecognized_duo_push": "A Duo push the student did not start",
    "account_compromise": "Someone else may be using the account",
    "credentials_shared": "The password may have been shared or phished",
    "lost_or_new_phone": "Lost or new phone: the student can't approve Duo",
    "deadline_24h": "A deadline within 24 hours",
}


# The same reasons, worded for the student.
STUDENT_REASONS = {
    "unrecognized_duo_push": "a Duo request you didn't start can mean someone else has your password",
    "account_compromise": "someone else may be using your account",
    "credentials_shared": "your password may have been shared or phished",
    "lost_or_new_phone": "you can't approve Duo without your phone",
}


def _serious_flags(state: dict) -> list[str]:
    return [f for f in state.get("risk_flags") or [] if f in STUDENT_REASONS]


def student_reason(state: dict) -> str:
    flags = _serious_flags(state)
    if flags:
        return "; ".join(STUDENT_REASONS[f] for f in flags)
    if state.get("category") == "SECURITY_ESCALATION":
        return "your account may be at risk"
    return "the suggested steps didn't fix it"


def escalation_reason(state: dict) -> str:
    flags = _serious_flags(state)
    if flags:
        return "; ".join(FLAG_REASONS[f] for f in flags)
    if state.get("category") == "SECURITY_ESCALATION":
        return "Possible account compromise"
    return "Still not working after the suggested steps; the student asked for a person"


def handoff_summary(state: dict, reason: str) -> str:
    details = {k: v for k, v in (state.get("details") or {}).items() if v}
    lines = [
        f"Category: {state.get('category', 'UNKNOWN')} "
        f"({CATEGORY_LABELS.get(state.get('category', 'UNKNOWN'), '')})",
        f"Reason for handoff: {reason}",
        f"Urgency: {state.get('urgency', 'normal')}",
        f"Student said (redacted): {state.get('user_message') or '(button action)'}",
    ]
    lines += [f"{k.replace('_', ' ').capitalize()}: {v}" for k, v in details.items()]
    ticket = state.get("ticket") or {}
    if ticket.get("id"):
        lines.append(f"Ticket: {ticket['id']}")
    return "\n".join(lines)


def student_reply(reason: str) -> str:
    return (
        "This needs a person at SJSU IT, so I'm handing it off instead of troubleshooting "
        f"it here: {reason}.\n\n"
        "**What to do now**\n\n"
        f"1. Contact the IT Service Desk: call {SERVICE_DESK['phone']}, chat with them, or "
        "schedule a video appointment [1].\n"
        "2. Account changes, such as moving Duo to a new device or unlocking an account, need "
        "an in-person or video visit. They will check your photo ID (SJSU Tower Card, a "
        "driver's license or passport, or another school ID); photocopies or scans are not "
        "accepted [1].\n"
        "3. Don't share your password or Duo codes with anyone, including this chat."
    )


def escalation_node(state: dict) -> dict:
    reason = escalation_reason(state)
    text = student_reply(student_reason(state))
    source = {"n": 1, "title": SERVICE_DESK["title"], "url": SERVICE_DESK["url"],
              "score": None, "snippet": "Phone, chat and video help; account changes need an "
              "in-person or video visit with photo ID.", "cited": True}
    return {
        "reason": reason,
        "handoff_summary": handoff_summary(state, reason),
        "reply": {"kind": "escalation", "text": text},
        "sources": [source],
        "follow_up_asked": False,
        "messages": [{"role": "assistant", "content": text}],
        "route_trace": list(state.get("route_trace") or []) + ["Escalation"],
    }
