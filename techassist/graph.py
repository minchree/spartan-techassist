"""The LangGraph graph that connects the agents, and the routing rules between them.

The routing functions are pure and table-tested (tests/test_routing.py); they implement
the Routing rules in CLAUDE.md. `build_graph()` wires the agent nodes with conditional
edges and a checkpointer; `run_turn()` is the one entry point the UI and the eval use.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from techassist.agents import replies
from techassist.agents.escalation import escalation_node
from techassist.agents.intake import intake_node
from techassist.agents.knowledge import knowledge_node
from techassist.agents.workflow import workflow_node
from techassist.privacy import redact
from techassist.state import COMPROMISE_FLAGS, IN_SCOPE, LOST_PHONE_FLAG, TechAssistState

_ACTION_NODES = {
    "create_ticket": "workflow",
    "submit_ticket": "workflow",
    "fixed": "resolved",
    "try_again": "try_again",
}


# --- Routing (pure) ---------------------------------------------------------------------


def route_entry(state: dict) -> str:
    """Rule 1: a typed message goes to Intake; a button goes straight to its node."""
    return _ACTION_NODES.get(state.get("action") or "", "intake")


def needs_escalation(state: dict) -> bool:
    """Rule 2: security cases, any compromise flag, or a lost/new phone that blocks Duo."""
    flags = set(state.get("risk_flags") or [])
    category = state.get("category")
    return (
        category == "SECURITY_ESCALATION"
        or bool(flags & COMPROMISE_FLAGS)
        or (category == "LOGIN_MFA" and LOST_PHONE_FLAG in flags)
    )


def route_after_intake(state: dict) -> str:
    """Rules 2-5, in priority order, once Intake has classified the message."""
    if state.get("error"):
        return "unavailable"
    if needs_escalation(state):
        return "escalation"
    in_scope = state.get("category") in IN_SCOPE
    if state.get("wants_ticket") and in_scope:
        return "workflow"
    if state.get("follow_up_question") and not state.get("follow_up_asked"):
        return "follow_up"
    if not in_scope:
        return "out_of_scope"
    return "knowledge"


def route_after_workflow(state: dict) -> str:
    """Rule 5: hand off to Escalation only once the ticket tool returned an ID."""
    ticket = state.get("ticket") or {}
    return "escalation" if ticket.get("id") else END


# --- Small nodes: fixed replies --------------------------------------------------------


def _say(state: dict, label: str, kind: str, text: str, **extra) -> dict:
    return {
        **extra,
        "reply": {"kind": kind, "text": text},
        "messages": [{"role": "assistant", "content": text}],
        "route_trace": list(state.get("route_trace") or []) + [label],
    }


def follow_up_node(state: dict) -> dict:
    """Intake found the message too vague to look up: ask its one question."""
    return _say(state, "Follow-up", "follow_up", state["follow_up_question"],
                follow_up_asked=True)


def out_of_scope_node(state: dict) -> dict:
    return _say(state, "Out of scope", "out_of_scope", replies.OUT_OF_SCOPE,
                follow_up_asked=False)


def resolved_node(state: dict) -> dict:
    return _say(state, "Resolved", "resolved", replies.RESOLVED, resolved=True)


def try_again_node(state: dict) -> dict:
    return _say(state, "Try again", "try_again", replies.TRY_AGAIN)


def unavailable_node(state: dict) -> dict:
    return _say(state, "Unavailable", "unavailable",
                replies.unavailable(state.get("error") or "Something went wrong."))


# --- The graph ---------------------------------------------------------------------------


def build_graph(checkpointer=None):
    """Compile the graph. The checkpointer keeps each conversation's state by thread ID."""
    builder = StateGraph(TechAssistState)
    builder.add_node("intake", intake_node)
    builder.add_node("follow_up", follow_up_node)
    builder.add_node("out_of_scope", out_of_scope_node)
    builder.add_node("knowledge", knowledge_node)
    builder.add_node("workflow", workflow_node)
    builder.add_node("escalation", escalation_node)
    builder.add_node("resolved", resolved_node)
    builder.add_node("try_again", try_again_node)
    builder.add_node("unavailable", unavailable_node)

    builder.add_conditional_edges(
        START, route_entry, ["intake", "workflow", "resolved", "try_again"]
    )
    builder.add_conditional_edges(
        "intake", route_after_intake,
        ["escalation", "workflow", "follow_up", "out_of_scope", "knowledge", "unavailable"],
    )
    builder.add_conditional_edges("workflow", route_after_workflow, ["escalation", END])
    for node in ("follow_up", "out_of_scope", "knowledge", "escalation", "resolved",
                 "try_again", "unavailable"):
        builder.add_edge(node, END)
    return builder.compile(checkpointer=checkpointer if checkpointer is not None else InMemorySaver())


@dataclass(frozen=True)
class Turn:
    state: dict
    seconds: float


def run_turn(
    graph,
    thread_id: str,
    message: str | None = None,
    action: str | None = None,
    ticket_edits: dict | None = None,
) -> Turn:
    """Run one student turn: a typed message, or a button action (with ticket form edits).

    The message and the edits are redacted here, before they enter the graph, so the raw text
    never reaches the checkpointer, the model, a ticket, or a log.
    """
    cleaned = redact(message) if message is not None else None
    kinds = list(cleaned.kinds) if cleaned else []
    edits = None
    if ticket_edits is not None:
        edits = {}
        for key, value in ticket_edits.items():
            scrubbed = redact(value or "")
            edits[key] = scrubbed.text.strip()
            kinds += [k for k in scrubbed.kinds if k not in kinds]
    inputs: dict = {
        "action": action,
        "user_message": cleaned.text if cleaned else None,
        "redactions": kinds,
        "ticket_edits": edits,
        "route_trace": [],
        "llm_calls": [],
        "reply": None,
        "error": None,
        # Per-turn outputs, so an earlier answer's sources never show under a later reply
        "sources": [],
        "top_score": None,
        "grounded": False,
        "reason": None,
        "handoff_summary": None,
        "ticket": None,
        "ticket_error": None,
    }
    if cleaned is not None:
        inputs["messages"] = [{"role": "user", "content": cleaned.text}]
    started = time.perf_counter()
    state = graph.invoke(inputs, config={"configurable": {"thread_id": thread_id}})
    return Turn(state=state, seconds=time.perf_counter() - started)
