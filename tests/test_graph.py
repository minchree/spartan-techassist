"""The whole graph with a fake model and fake retrieval: the route each kind of turn takes."""

import uuid
from pathlib import Path

import pytest

from techassist import llm, mcp_client
from techassist.agents.intake import IntakeDetails, IntakeResult
from techassist.agents.workflow import TicketDraft
from techassist.agents.replies import SERVICE_DESK
from techassist.graph import build_graph, run_turn
from techassist.rag import retrieve as rag
from techassist.rag.retrieve import Passage
from techassist.tickets import TicketResult

CALL = {"agent": "fake", "model": "fake", "input_tokens": 1, "output_tokens": 1,
        "seconds": 0.0, "request_id": None}
NO_DETAILS = IntakeDetails(device=None, location=None, error_message=None, steps_tried=None,
                           app_or_course=None)
PASSAGE = Passage(text="Go to the VPN website and select your group.",
                  title="Virtual Private Network (VPN)",
                  url="https://www.sjsu.edu/it/services/network/vpn.php",
                  category="WIFI_VPN", chunk_id="vpn-000", score=0.7)


DRAFT = TicketDraft(title="SJSU VPN won't connect off campus", description="The student "
                    "can't connect to the SJSU VPN from home.", device=None, location=None,
                    error_message=None, steps_tried=None, next_step="Check the VPN group.")


class FakeTickets:
    """Stands in for the MCP ticket tool: records what it was sent, can be made to fail."""

    def __init__(self):
        self.sent = []
        self.fail_with = None

    def create(self, fields):
        self.sent.append(fields)
        if self.fail_with:
            raise mcp_client.TicketError(self.fail_with)
        return TicketResult(id=f"SIM-{len(self.sent):04d}", status="open", backend="simulated",
                            labels=[], note="SIMULATED ticket", fields=fields)


def classify(category="WIFI_VPN", **overrides):
    fields = dict(category=category, confidence=0.9, urgency="normal", risk_flags=[],
                  details=NO_DETAILS, follow_up_question=None, wants_ticket=False,
                  search_query="vpn")
    fields.update(overrides)
    return IntakeResult(**fields)


@pytest.fixture
def world(monkeypatch):
    """Fake Intake answers keyed by message text; records every prompt the model sees."""
    plan: dict[str, IntakeResult] = {}
    prompts: list[str] = []

    def parse_structured(agent, **kwargs):
        prompt = kwargs["messages"][0]["content"]
        prompts.append(prompt)
        if agent == "workflow":
            return llm.LLMResult(output=DRAFT, text="", call=CALL)
        latest = prompt.split("<latest_student_message>\n")[1].split("\n</latest")[0]
        if latest == "BOOM":
            raise llm.LLMError("TechAssist couldn't reach the Claude API.")
        return llm.LLMResult(output=plan[latest], text="", call=CALL)

    def generate_text(agent, **kwargs):
        prompts.append(kwargs["messages"][0]["content"])
        return llm.LLMResult(output=None, text="Open the VPN site and pick your group [1].",
                             call=CALL)

    monkeypatch.setattr(llm, "parse_structured", parse_structured)
    monkeypatch.setattr(llm, "generate_text", generate_text)
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: [PASSAGE])
    tickets = FakeTickets()
    monkeypatch.setattr(mcp_client, "create_ticket", tickets.create)
    graph = build_graph()
    thread = uuid.uuid4().hex

    def turn(message=None, action=None, edits=None):
        return run_turn(graph, thread, message=message, action=action, ticket_edits=edits).state

    turn.tickets = tickets
    return plan, prompts, turn, graph, thread


def test_in_scope_question_goes_intake_then_knowledge(world):
    plan, _, turn, *_ = world
    plan["VPN fails"] = classify("WIFI_VPN")
    state = turn("VPN fails")
    assert state["route_trace"] == ["Intake", "Knowledge"]
    assert state["reply"]["kind"] == "answer"
    assert state["grounded"] is True
    assert state["sources"][0]["url"] == PASSAGE.url


def test_off_topic_gets_the_out_of_scope_reply(world):
    plan, _, turn, *_ = world
    plan["How do I appeal a grade?"] = classify("UNKNOWN")
    state = turn("How do I appeal a grade?")
    assert state["route_trace"] == ["Intake", "Out of scope"]
    text = state["reply"]["text"]
    assert "Duo" in text and "VPN" in text and "Canvas" in text
    assert SERVICE_DESK["url"] in text


def test_lost_phone_goes_to_escalation(world):
    plan, _, turn, *_ = world
    plan["I lost my phone and can't get Duo codes"] = classify(
        "LOGIN_MFA", risk_flags=["lost_or_new_phone"], urgency="high")
    state = turn("I lost my phone and can't get Duo codes")
    assert state["route_trace"] == ["Intake", "Escalation"]
    assert state["reply"]["kind"] == "escalation"
    assert SERVICE_DESK["phone"] in state["reply"]["text"]
    assert "photo ID" in state["reply"]["text"]
    assert "Lost or new phone" in state["reason"]
    assert "Category: LOGIN_MFA" in state["handoff_summary"]


@pytest.mark.parametrize(
    ("flags", "category", "phrase"),
    [
        (["lost_or_new_phone"], "LOGIN_MFA", "you can't approve Duo"),
        (["unrecognized_duo_push"], "SECURITY_ESCALATION", "a Duo request you didn't start"),
        ([], "SECURITY_ESCALATION", "your account may be at risk"),
    ],
)
def test_escalation_speaks_to_the_student_not_about_them(world, flags, category, phrase):
    plan, _, turn, *_ = world
    plan["help"] = classify(category, risk_flags=flags, urgency="high")
    text = turn("help")["reply"]["text"]
    assert phrase in text
    assert "the student" not in text.lower()


def test_escalation_facts_are_in_the_indexed_service_desk_page():
    raw = (Path(__file__).resolve().parent.parent / "data" / "raw"
           / "it-services-support-it-service-desk.txt").read_text(encoding="utf-8")
    for fact in (SERVICE_DESK["phone"], "in-person", "video visit", "photo ID",
                 "Tower Card", "PHOTOCOPIES OR SCANS WILL NOT BE ACCEPTED"):
        assert fact in raw, fact


def test_vague_message_gets_one_follow_up_then_an_answer(world):
    plan, _, turn, *_ = world
    plan["it's not working"] = classify("UNKNOWN", follow_up_question="What are you trying to use?")
    plan["the VPN"] = classify("WIFI_VPN", follow_up_question="Which device?")  # asks again
    first = turn("it's not working")
    assert first["route_trace"] == ["Intake", "Follow-up"]
    assert first["reply"]["text"] == "What are you trying to use?"
    second = turn("the VPN")
    assert second["route_trace"] == ["Intake", "Knowledge"]


def test_buttons_skip_intake(world):
    *_, turn, _, _ = world
    assert turn(action="fixed")["route_trace"] == ["Resolved"]
    assert turn(action="try_again")["route_trace"] == ["Try again"]
    assert turn(action="create_ticket")["route_trace"] == ["Workflow"]


def test_still_broken_goes_to_workflow(world):
    plan, _, turn, *_ = world
    plan["still broken, can someone look?"] = classify("WIFI_VPN", wants_ticket=True)
    assert turn("still broken, can someone look?")["route_trace"] == ["Intake", "Workflow"]


def test_model_failure_says_so_with_service_desk_contact(world):
    *_, turn, _, _ = world
    state = turn("BOOM")
    assert state["route_trace"] == ["Intake", "Unavailable"]
    assert "couldn't reach" in state["reply"]["text"]
    assert SERVICE_DESK["phone"] in state["reply"]["text"]


def test_history_carries_into_the_next_turn(world):
    plan, prompts, turn, *_ = world
    plan["eduroam won't connect"] = classify("WIFI_VPN")
    plan["Windows 11 laptop"] = classify("WIFI_VPN")
    turn("eduroam won't connect")
    turn("Windows 11 laptop")
    assert "Student: eduroam won't connect" in prompts[-2]  # the second Intake prompt


def test_trace_and_sources_reset_every_turn(world):
    plan, _, turn, *_ = world
    plan["VPN fails"] = classify("WIFI_VPN")
    plan["How do I appeal a grade?"] = classify("UNKNOWN")
    turn("VPN fails")
    state = turn("How do I appeal a grade?")
    assert state["route_trace"] == ["Intake", "Out of scope"]
    assert state["sources"] == []


def test_secrets_never_reach_the_model_or_the_checkpointer(world):
    plan, prompts, turn, graph, thread = world
    cleaned = "Duo code [Duo code removed] fails, my password is [password removed]"
    plan[cleaned] = classify("LOGIN_MFA")
    state = turn("Duo code 482913 fails, my password is Sp4rtan!")
    assert state["redactions"] == ["password", "Duo code"]
    everything = repr(list(graph.get_state_history({"configurable": {"thread_id": thread}})))
    for secret in ("482913", "Sp4rtan!"):
        assert secret not in everything
        assert all(secret not in p for p in prompts)


def test_diagram_has_every_agent(world):
    *_, graph, _ = world
    mermaid = graph.get_graph().draw_mermaid()
    for node in ("intake", "knowledge", "workflow", "escalation"):
        assert node in mermaid


# --- Tickets (Phase 4) ---------------------------------------------------------------------

EDITS = {"device": "Windows 11 laptop", "location": "off campus, home", "error_message": "",
         "steps_tried": "Reinstalled the VPN client"}


def _answered(world):
    plan, _, turn, *_ = world
    plan["VPN fails"] = classify("WIFI_VPN")
    turn("VPN fails")
    return turn


def test_create_ticket_drafts_and_sends_nothing(world):
    turn = _answered(world)
    state = turn(action="create_ticket")
    assert state["route_trace"] == ["Workflow"]
    assert state["reply"]["kind"] == "ticket_draft"
    draft = state["ticket_draft"]
    assert (draft["title"], draft["category"], draft["priority"]) == (DRAFT.title, "WIFI_VPN", "Medium")
    assert state["llm_calls"]
    assert turn.tickets.sent == []


def test_submit_creates_the_ticket_then_hands_off(world):
    turn = _answered(world)
    turn(action="create_ticket")
    state = turn(action="submit_ticket", edits=EDITS)
    assert state["route_trace"] == ["Workflow", "Escalation"]
    assert state["reply"]["kind"] == "ticket_created"
    assert "SIM-0001" in state["reply"]["text"] and "simulated" in state["reply"]["text"]
    sent = turn.tickets.sent[0]
    assert sent.device_location == "Windows 11 laptop; off campus, home"
    assert sent.troubleshooting == "Reinstalled the VPN client"
    assert state["ticket"]["display_id"] == "SIM-0001"
    assert "Ticket: SIM-0001" in state["handoff_summary"]
    assert state["ticket_draft"] is None


def test_handoff_after_a_button_uses_the_last_question_and_the_confirmed_ticket(world):
    plan, _, turn, *_ = world
    plan["VPN fails"] = classify("WIFI_VPN", details=NO_DETAILS.model_copy(
        update={"location": "off campus"}))
    turn("VPN fails")
    turn(action="create_ticket")
    summary = turn(action="submit_ticket", edits=EDITS)["handoff_summary"]
    assert "Student said (redacted): VPN fails" in summary
    assert "Device and location: Windows 11 laptop; off campus, home" in summary
    assert "Troubleshooting attempted: Reinstalled the VPN client" in summary
    assert "Location: off campus\n" not in summary + "\n"  # Intake's older guess is replaced


def test_failed_submit_shows_no_ticket_number(world):
    turn = _answered(world)
    turn.tickets.fail_with = "GitHub rejected the token (401). Check GITHUB_TOKEN in .env."
    turn(action="create_ticket")
    state = turn(action="submit_ticket", edits=EDITS)
    assert state["route_trace"] == ["Workflow"]
    assert state["reply"]["kind"] == "ticket_failed"
    text = state["reply"]["text"]
    assert text.startswith("Ticket not created") and SERVICE_DESK["phone"] in text
    assert "SIM-" not in text and state["ticket"] is None
    assert state["ticket_error"].startswith("GitHub rejected the token")
    assert state["ticket_draft"]["device"] == "Windows 11 laptop"  # kept, so Submit can retry


def test_submit_with_a_required_field_empty_asks_for_it(world):
    turn = _answered(world)
    turn(action="create_ticket")
    state = turn(action="submit_ticket", edits=EDITS | {"location": "  "})
    assert state["reply"]["kind"] == "ticket_draft"
    assert "Location" in state["reply"]["text"]
    assert turn.tickets.sent == []


def test_submit_without_a_draft_sends_nothing(world):
    *_, turn, _, _ = world
    state = turn(action="submit_ticket", edits=EDITS)
    assert state["reply"]["kind"] == "unavailable"
    assert turn.tickets.sent == []


def test_secrets_in_the_ticket_form_never_reach_the_tool_or_checkpointer(world):
    turn = _answered(world)
    _, _, _, graph, thread = world
    turn(action="create_ticket")
    leaky = EDITS | {"steps_tried": "Signed in, my password is Sp4rtan! then code 482913"}
    state = turn(action="submit_ticket", edits=leaky)
    assert state["redactions"] == ["password", "Duo code"]
    sent = turn.tickets.sent[0].model_dump_json()
    everything = repr(list(graph.get_state_history({"configurable": {"thread_id": thread}})))
    for secret in ("Sp4rtan!", "482913"):
        assert secret not in sent and secret not in everything


def test_typed_ticket_request_gets_a_draft(world):
    plan, _, turn, *_ = world
    plan["still broken, can someone look?"] = classify("WIFI_VPN", wants_ticket=True)
    state = turn("still broken, can someone look?")
    assert state["reply"]["kind"] == "ticket_draft"


def test_security_case_files_a_high_priority_ticket(world):
    plan, _, turn, *_ = world
    plan["I approved a Duo push I didn't start"] = classify(
        "SECURITY_ESCALATION", risk_flags=["unrecognized_duo_push"], urgency="high")
    state = turn("I approved a Duo push I didn't start")
    assert state["route_trace"] == ["Intake", "Escalation"]
    sent = turn.tickets.sent[0]
    assert (sent.priority, sent.category) == ("High", "SECURITY_ESCALATION")
    assert "secure the account" in sent.next_step
    assert state["ticket"]["display_id"] == "SIM-0001"
    assert "SIM-0001" in state["reply"]["text"]


def test_a_second_escalation_points_back_to_the_first_ticket(world):
    plan, _, turn, *_ = world
    plan["I lost my phone"] = classify("LOGIN_MFA", risk_flags=["lost_or_new_phone"], urgency="high")
    turn("I lost my phone")
    state = turn("I lost my phone")
    assert len(turn.tickets.sent) == 1
    assert "already have a High-priority ticket from this conversation: SIM-0001" in state["reply"]["text"]


def test_escalation_ticket_failure_says_ticket_not_created(world):
    plan, _, turn, *_ = world
    turn.tickets.fail_with = "Couldn't reach GitHub (ConnectError); no ticket was created."
    plan["I lost my phone"] = classify("LOGIN_MFA", risk_flags=["lost_or_new_phone"], urgency="high")
    state = turn("I lost my phone")
    text = state["reply"]["text"]
    assert "Ticket not created" in text and SERVICE_DESK["phone"] in text
    assert state["ticket"] is None and "SIM-" not in text
    assert state["ticket_error"].startswith("Couldn't reach GitHub")
