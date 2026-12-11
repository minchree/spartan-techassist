"""Table tests for every routing rule (CLAUDE.md, Routing 1-6). Pure functions, no model."""

import pytest
from langgraph.graph import END

from techassist.graph import (
    needs_escalation,
    route_after_intake,
    route_after_workflow,
    route_entry,
)

# --- Rule 1: messages go to Intake; buttons go straight to their node --------------------


@pytest.mark.parametrize(
    ("action", "node"),
    [
        (None, "intake"),
        ("create_ticket", "workflow"),
        ("submit_ticket", "workflow"),
        ("fixed", "resolved"),
        ("try_again", "try_again"),
        ("something_else", "intake"),  # unknown button: treat as a message
    ],
)
def test_entry(action, node):
    assert route_entry({"action": action}) == node


# --- Rule 2: escalation -------------------------------------------------------------------

ESCALATE = [
    ({"category": "SECURITY_ESCALATION", "risk_flags": []}, "security category"),
    ({"category": "LOGIN_MFA", "risk_flags": ["unrecognized_duo_push"]}, "push they didn't start"),
    ({"category": "WIFI_VPN", "risk_flags": ["account_compromise"]}, "compromise in any area"),
    ({"category": "UNKNOWN", "risk_flags": ["credentials_shared"]}, "shared password"),
    ({"category": "LOGIN_MFA", "risk_flags": ["lost_or_new_phone"]}, "lost phone, can't approve Duo"),
]
NO_ESCALATION = [
    ({"category": "LOGIN_MFA", "risk_flags": []}, "plain Duo question"),
    ({"category": "WIFI_VPN", "risk_flags": ["lost_or_new_phone"]}, "new phone, Wi-Fi question"),
    ({"category": "CANVAS_SOFTWARE", "risk_flags": ["deadline_24h"]}, "deadline alone"),
    ({"category": "LOGIN_MFA"}, "no flags field"),
]


@pytest.mark.parametrize(("state", "why"), ESCALATE)
def test_escalates(state, why):
    assert needs_escalation(state), why
    assert route_after_intake(state) == "escalation", why


@pytest.mark.parametrize(("state", "why"), NO_ESCALATION)
def test_does_not_escalate(state, why):
    assert not needs_escalation(state), why


def test_escalation_beats_every_other_route():
    state = {
        "category": "LOGIN_MFA",
        "risk_flags": ["unrecognized_duo_push"],
        "wants_ticket": True,
        "follow_up_question": "Which device?",
    }
    assert route_after_intake(state) == "escalation"


# --- Rules 3-5 after Intake ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "node"),
    [
        # Rule 4: in-scope goes to Knowledge
        ({"category": "LOGIN_MFA", "risk_flags": []}, "knowledge"),
        ({"category": "WIFI_VPN", "risk_flags": []}, "knowledge"),
        ({"category": "CANVAS_SOFTWARE", "risk_flags": []}, "knowledge"),
        # Rule 3: out of scope gets the polite reply
        ({"category": "UNKNOWN", "risk_flags": []}, "out_of_scope"),
        # Rule 3: unclear rather than out of scope -> one follow-up question
        ({"category": "UNKNOWN", "follow_up_question": "What are you trying to sign in to?"},
         "follow_up"),
        # Intake: too vague to retrieve on -> one follow-up question
        ({"category": "WIFI_VPN", "follow_up_question": "Which network?"}, "follow_up"),
        # ...but only once: after a follow-up was asked, go on
        ({"category": "WIFI_VPN", "follow_up_question": "Which network?", "follow_up_asked": True},
         "knowledge"),
        ({"category": "UNKNOWN", "follow_up_question": "Which app?", "follow_up_asked": True},
         "out_of_scope"),
        # Rule 5: still broken / asks for a ticket -> Workflow
        ({"category": "WIFI_VPN", "wants_ticket": True}, "workflow"),
        ({"category": "CANVAS_SOFTWARE", "wants_ticket": True, "follow_up_question": "Which app?"},
         "workflow"),
        # A ticket request about something out of scope still gets the out-of-scope reply
        ({"category": "UNKNOWN", "wants_ticket": True}, "out_of_scope"),
        # The model could not be reached: say so and give the Service Desk contact
        ({"error": "Sign-in expired", "category": "UNKNOWN"}, "unavailable"),
    ],
)
def test_after_intake(state, node):
    assert route_after_intake(state) == node


# --- Rule 5: Workflow -> Escalation (handoff) -> end, only once a ticket exists ------------


@pytest.mark.parametrize(
    ("state", "node"),
    [
        ({"ticket": {"id": "14", "status": "open"}}, "escalation"),
        ({"ticket": {"id": "SIM-0001", "status": "open"}}, "escalation"),
        ({"ticket": None}, END),  # draft waiting for the student to confirm
        ({}, END),
        ({"ticket": {"error": "GitHub returned 401"}}, END),  # failure: no ID, no handoff
    ],
)
def test_after_workflow(state, node):
    assert route_after_workflow(state) == node
