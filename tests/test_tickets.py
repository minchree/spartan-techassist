"""Ticket format: priority rules, the GitHub issue body and labels, and the draft merge."""

import pytest
from pydantic import ValidationError

from techassist.tickets import (
    FOOTER,
    TicketFields,
    TicketResult,
    display_id,
    fields_from_draft,
    issue_body,
    issue_labels,
    missing_edits,
    priority_for,
)

FIELDS = TicketFields(
    title="VPN won't connect off campus",
    category="WIFI_VPN",
    description="Student can't connect to the SJSU VPN from home.",
    device_location="Windows 11 laptop; off campus (home)",
    troubleshooting="Reinstalled the VPN client; picked the Student group",
    priority="Medium",
    next_step="Check the student's VPN group assignment",
)


@pytest.mark.parametrize(
    ("category", "flags", "urgency", "priority"),
    [
        ("SECURITY_ESCALATION", [], "high", "High"),
        ("LOGIN_MFA", ["unrecognized_duo_push"], "high", "High"),
        ("LOGIN_MFA", ["account_compromise"], "normal", "High"),
        ("LOGIN_MFA", ["credentials_shared"], "normal", "High"),
        ("LOGIN_MFA", ["lost_or_new_phone"], "high", "High"),
        ("WIFI_VPN", ["lost_or_new_phone"], "normal", "High"),  # a lost device, whatever the area
        ("CANVAS_SOFTWARE", ["deadline_24h"], "high", "High"),
        ("CANVAS_SOFTWARE", [], "low", "Low"),  # a how-to question
        ("WIFI_VPN", [], "normal", "Medium"),
        ("WIFI_VPN", None, None, "Medium"),
    ],
)
def test_priority(category, flags, urgency, priority):
    assert priority_for(category, flags, urgency) == priority


def test_issue_body_is_a_table_of_the_seven_fields_then_the_footer():
    assert issue_body(FIELDS) == (
        "| Field | Value |\n"
        "|---|---|\n"
        "| Title | VPN won't connect off campus |\n"
        "| Issue category | WIFI_VPN (Wi-Fi and VPN) |\n"
        "| Student description | Student can't connect to the SJSU VPN from home. |\n"
        "| Device and location | Windows 11 laptop; off campus (home) |\n"
        "| Troubleshooting attempted | Reinstalled the VPN client; picked the Student group |\n"
        "| Priority | Medium |\n"
        "| Recommended next step | Check the student's VPN group assignment |\n"
        "\n"
        "Created by Spartan TechAssist (class prototype)"
    )
    assert FOOTER == "Created by Spartan TechAssist (class prototype)"


def test_cells_cannot_break_the_table_or_mention_anyone():
    tricky = FIELDS.model_copy(update={
        "description": "Error A | B\nsecond line @octocat",
    })
    row = [line for line in issue_body(tricky).splitlines() if line.startswith("| Student description")][0]
    assert row == r"| Student description | Error A \| B<br>second line &#64;octocat |"


def test_labels():
    assert issue_labels(FIELDS) == ["WIFI_VPN", "priority-medium", "techassist"]
    high = FIELDS.model_copy(update={"priority": "High", "category": "SECURITY_ESCALATION"})
    assert issue_labels(high) == ["SECURITY_ESCALATION", "priority-high", "techassist"]


@pytest.mark.parametrize(
    "bad",
    [{"priority": "Urgent"}, {"category": "GRADES"}, {"title": "   "}, {"troubleshooting": ""}],
)
def test_fields_are_validated(bad):
    with pytest.raises(ValidationError):
        TicketFields(**{**FIELDS.model_dump(), **bad})


DRAFT = {
    "title": "Adobe says no access",
    "category": "CANVAS_SOFTWARE",
    "description": "Student gets an access message when opening Adobe apps.",
    "device": "MacBook Air",
    "location": "on campus, MLK Library",
    "error_message": "You don't have access to this app",
    "steps_tried": "Signed out and back in",
    "priority": "Medium",
    "next_step": "Check the student's Adobe CC entitlement",
}


def test_draft_becomes_the_seven_fields():
    fields = fields_from_draft(DRAFT)
    assert fields.device_location == "MacBook Air; on campus, MLK Library"
    assert fields.description == (
        'Student gets an access message when opening Adobe apps. '
        'Error shown: "You don\'t have access to this app"'
    )
    assert fields.troubleshooting == "Signed out and back in"
    assert fields.priority == "Medium"


def test_draft_without_an_error_message_keeps_the_description():
    fields = fields_from_draft({**DRAFT, "error_message": "  "})
    assert fields.description == "Student gets an access message when opening Adobe apps."


@pytest.mark.parametrize(
    ("edits", "missing"),
    [
        ({}, []),
        ({"device": ""}, ["device"]),
        ({"location": "  ", "steps_tried": None}, ["location", "steps_tried"]),
        ({"error_message": ""}, []),  # the error message is optional
    ],
)
def test_missing_required_edits(edits, missing):
    assert missing_edits({**DRAFT, **edits}) == missing


def test_a_draft_with_missing_edits_cannot_become_a_ticket():
    with pytest.raises(ValueError):
        fields_from_draft({**DRAFT, "device": ""})


def test_display_id():
    github = TicketResult(id="14", url="https://github.com/o/r/issues/14", status="open",
                          backend="github", fields=FIELDS)
    simulated = TicketResult(id="SIM-0003", status="open", backend="simulated", fields=FIELDS)
    assert display_id(github) == "#14"
    assert display_id(simulated) == "SIM-0003"
