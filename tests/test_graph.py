"""The whole graph with a fake model and fake retrieval: the route each kind of turn takes."""

import uuid
from pathlib import Path

import pytest

from techassist import llm
from techassist.agents.intake import IntakeDetails, IntakeResult
from techassist.agents.replies import SERVICE_DESK
from techassist.graph import build_graph, run_turn
from techassist.rag import retrieve as rag
from techassist.rag.retrieve import Passage

CALL = {"agent": "fake", "model": "fake", "input_tokens": 1, "output_tokens": 1,
        "seconds": 0.0, "request_id": None}
NO_DETAILS = IntakeDetails(device=None, location=None, error_message=None, steps_tried=None,
                           app_or_course=None)
PASSAGE = Passage(text="Go to the VPN website and select your group.",
                  title="Virtual Private Network (VPN)",
                  url="https://www.sjsu.edu/it/services/network/vpn.php",
                  category="WIFI_VPN", chunk_id="vpn-000", score=0.7)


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
    graph = build_graph()
    thread = uuid.uuid4().hex

    def turn(message=None, action=None):
        return run_turn(graph, thread, message=message, action=action).state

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
