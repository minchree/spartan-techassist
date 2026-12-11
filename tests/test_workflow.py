"""Workflow pieces: the drafting prompt, and the draft built with or without the model."""

from techassist import llm
from techassist.agents.workflow import TicketDraft, build_prompt, make_draft, workflow_node

STATE = {
    "category": "WIFI_VPN",
    "urgency": "normal",
    "risk_flags": [],
    "search_query": "SJSU VPN fails off campus",
    "details": {"device": "iPhone 15", "location": None, "error_message": None,
                "steps_tried": None, "app_or_course": "SJSU VPN"},
    "messages": [
        {"role": "user", "content": "VPN fails"},
        {"role": "assistant", "content": "Open the VPN site and pick your group [1]. " * 40},
    ],
}


def test_prompt_has_the_conversation_and_intake_details_trimmed():
    prompt = build_prompt(STATE)
    assert "Student: VPN fails" in prompt
    assert "Category: WIFI_VPN (Wi-Fi and VPN)" in prompt
    assert "Device: iPhone 15" in prompt and "App or course: SJSU VPN" in prompt
    assert "Location" not in prompt  # unknown details are left out
    assert " …" in prompt  # the long answer was trimmed


def test_draft_without_the_model_uses_intake_details():
    draft = make_draft(STATE | {"risk_flags": ["deadline_24h"]}, None)
    assert draft["title"] == "Wi-Fi and VPN: SJSU VPN fails off campus"
    assert draft["description"] == "VPN fails"
    assert draft["device"] == "iPhone 15" and draft["location"] == ""
    assert draft["priority"] == "High"  # deadline within 24 hours


def test_draft_prefers_the_model_and_fills_gaps_from_intake():
    drafted = TicketDraft(title="VPN won't connect", description="Student can't connect.",
                          device=None, location="home", error_message="Login failed",
                          steps_tried=None, next_step="Check the group.")
    draft = make_draft(STATE, drafted)
    assert draft["title"] == "VPN won't connect"
    assert draft["device"] == "iPhone 15"  # the model said null; Intake had it
    assert (draft["location"], draft["error_message"]) == ("home", "Login failed")
    assert draft["priority"] == "Medium"


def test_draft_redacts_anything_secret_looking_the_model_wrote():
    drafted = TicketDraft(title="Duo", description="Code 482913 was rejected", device=None,
                          location=None, error_message=None, steps_tried=None, next_step="x")
    assert "482913" not in make_draft(STATE, drafted)["description"]


def test_draft_still_works_when_the_model_is_down(monkeypatch):
    def down(*args, **kwargs):
        raise llm.LLMError("TechAssist couldn't reach the Claude API.")

    monkeypatch.setattr(llm, "parse_structured", down)
    out = workflow_node(STATE | {"action": "create_ticket", "route_trace": [], "llm_calls": []})
    assert out["reply"]["kind"] == "ticket_draft"
    assert out["ticket_draft"]["title"] == "Wi-Fi and VPN: SJSU VPN fails off campus"
    assert out["llm_calls"] == []
