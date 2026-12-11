"""Escalation agent: hand the case to human IT with a summary and a reason.

Two ways in:

- After Workflow created a ticket (the student said it's still broken or asked for one): write
  the handoff summary and tell the student the ticket number.
- Straight from Intake, for security cases, compromise flags, and a lost or new phone that
  blocks Duo: file a High-priority ticket through the same MCP tool (built from Intake's
  fields, no model call, so the urgent path stays fast), write the handoff, and tell the
  student how to verify their identity with the IT Service Desk, citing its page. A
  conversation gets one such ticket; a later escalation in it points back to the first.

A ticket number appears only when the tool returned one; otherwise "Ticket not created".
"""

from __future__ import annotations

from techassist import mcp_client
from techassist.agents.replies import SERVICE_DESK
from techassist.state import CATEGORIES, CATEGORY_LABELS, COMPROMISE_FLAGS
from techassist.tickets import TicketFields, display_id, priority_for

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

VERIFY = "Verify the student's identity (in person or by video, with photo ID), then "
NEXT_STEPS = {
    "compromise": VERIFY + "secure the account: reset the password and review recent "
                           "sign-ins and Duo activity.",
    "lost_phone": VERIFY + "move Duo to the student's new phone.",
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


def escalation_fields(state: dict, reason: str) -> TicketFields:
    """The High-priority ticket Escalation files on its own, from Intake's fields."""
    category = state.get("category") if state.get("category") in CATEGORIES else "SECURITY_ESCALATION"
    flags = set(state.get("risk_flags") or [])
    details = state.get("details") or {}
    compromise = category == "SECURITY_ESCALATION" or bool(flags & COMPROMISE_FLAGS)
    where = "; ".join(v for v in (details.get("device"), details.get("location")) if v)
    return TicketFields(
        title=reason[:120],
        category=category,
        description=(state.get("user_message") or "")[:2000] or "(No description.)",
        device_location=where or "Not stated",
        troubleshooting=details.get("steps_tried")
        or "None yet: escalated straight away because of the risk.",
        priority=priority_for(category, flags, state.get("urgency")),
        next_step=NEXT_STEPS["compromise" if compromise else "lost_phone"],
    )


def _last_student_message(state: dict) -> str:
    """This turn's message, or for a button press the student's last typed message."""
    if state.get("user_message"):
        return state["user_message"]
    said = [m["content"] for m in state.get("messages") or [] if m["role"] == "user"]
    return said[-1] if said else "(nothing typed)"


def handoff_summary(state: dict, reason: str, ticket: dict | None = None) -> str:
    lines = [
        f"Category: {state.get('category', 'UNKNOWN')} "
        f"({CATEGORY_LABELS.get(state.get('category', 'UNKNOWN'), '')})",
        f"Reason for handoff: {reason}",
        f"Urgency: {state.get('urgency', 'normal')}",
        f"Student said (redacted): {_last_student_message(state)}",
    ]
    if ticket and ticket.get("id"):
        # What the student confirmed in the ticket beats Intake's earlier guesses.
        fields = ticket["fields"]
        lines += [f"Device and location: {fields['device_location']}",
                  f"Troubleshooting attempted: {fields['troubleshooting']}",
                  f"Ticket: {ticket['display_id']} ({ticket['backend']})"]
    else:
        details = {k: v for k, v in (state.get("details") or {}).items() if v}
        lines += [f"{k.replace('_', ' ').capitalize()}: {v}" for k, v in details.items()]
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


def ticket_line(ticket: dict | None, reused: bool) -> str:
    """The escalation reply's last paragraph: the ticket it filed, or that there is none."""
    if not ticket:
        return ("Ticket not created, so there is no ticket number. Contact the IT Service Desk "
                "directly, as above.")
    shown = ticket["display_id"]
    if reused:
        return (f"You already have a High-priority ticket from this conversation: {shown}. "
                "Mention it when you contact them.")
    if ticket["backend"] == "simulated":
        return (f"I've also filed a High-priority ticket: {shown}. It's simulated: saved on "
                "this computer for the class prototype, not sent to IT staff.")
    return f"I've also filed a High-priority ticket for IT staff: {shown}. Mention it when you contact them."


def ticket_created_reply(ticket: dict) -> str:
    shown, priority = ticket["display_id"], ticket["fields"]["priority"]
    if ticket["backend"] == "simulated":
        where = ("It's a simulated ticket: saved on this computer for the class prototype, "
                 "not sent to IT staff.")
    else:
        where = "It includes what you've already tried, so you won't need to repeat it."
    return (
        f"Ticket {shown} is created ({priority} priority). {where}\n\n"
        f"Keep the ticket number. If you need help sooner, call the IT Service Desk at "
        f"{SERVICE_DESK['phone']} and mention it."
    )


def _file_ticket(state: dict, reason: str) -> tuple[dict | None, str | None]:
    earlier = state.get("escalation_ticket")
    if earlier:
        return earlier, None
    try:
        result = mcp_client.create_ticket(escalation_fields(state, reason))
    except mcp_client.TicketError as error:
        return None, str(error)
    return result.model_dump() | {"display_id": display_id(result)}, None


def escalation_node(state: dict) -> dict:
    trace = list(state.get("route_trace") or []) + ["Escalation"]
    reason = escalation_reason(state)
    created = state.get("ticket") or {}
    if created.get("id"):  # Workflow just created it: hand off and give the number
        text = ticket_created_reply(created)
        return {
            "reason": reason,
            "handoff_summary": handoff_summary(state, reason, created),
            "reply": {"kind": "ticket_created", "text": text},
            "follow_up_asked": False,
            "messages": [{"role": "assistant", "content": text}],
            "route_trace": trace,
        }

    ticket, error = _file_ticket(state, reason)
    reused = ticket is not None and ticket is state.get("escalation_ticket")
    text = student_reply(student_reason(state)) + "\n\n" + ticket_line(ticket, reused)
    source = {"n": 1, "title": SERVICE_DESK["title"], "url": SERVICE_DESK["url"],
              "score": None, "snippet": "Phone, chat and video help; account changes need an "
              "in-person or video visit with photo ID.", "cited": True}
    out = {
        "reason": reason,
        "handoff_summary": handoff_summary(state, reason, ticket),
        "reply": {"kind": "escalation", "text": text},
        "sources": [source],
        "ticket": ticket,
        "ticket_error": error,
        "follow_up_asked": False,
        "messages": [{"role": "assistant", "content": text}],
        "route_trace": trace,
    }
    if ticket and not reused:
        out["escalation_ticket"] = ticket
    return out
