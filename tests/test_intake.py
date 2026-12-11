"""Intake node with a fake model: what it writes to the state, and how it fails."""

import pytest

from techassist import llm
from techassist.agents.intake import IntakeDetails, IntakeResult, build_prompt, intake_node

CALL = {"agent": "intake", "model": "fake", "input_tokens": 10, "output_tokens": 5,
        "seconds": 0.1, "request_id": None}


def fake_result(**overrides):
    fields = dict(
        category="WIFI_VPN", confidence=0.9, urgency="normal", risk_flags=[],
        details=IntakeDetails(device="Windows laptop", location="off campus", error_message=None,
                              steps_tried=None, app_or_course="SJSU VPN"),
        follow_up_question=None, wants_ticket=False,
        search_query="SJSU VPN will not connect off campus",
    )
    fields.update(overrides)
    return IntakeResult(**fields)


@pytest.fixture
def fake_model(monkeypatch):
    seen = {}

    def install(result=None, error=None):
        def parse_structured(agent, **kwargs):
            seen.update(kwargs, agent=agent)
            if error:
                raise llm.LLMError(error)
            return llm.LLMResult(output=result, text="", call=CALL)

        monkeypatch.setattr(llm, "parse_structured", parse_structured)
        return seen

    return install


def state(message="I can't connect to the VPN from home", history=()):
    messages = list(history) + [{"role": "user", "content": message}]
    return {"user_message": message, "messages": messages, "route_trace": [], "llm_calls": []}


def test_writes_classification_and_trace(fake_model):
    fake_model(fake_result())
    out = intake_node(state())
    assert out["category"] == "WIFI_VPN"
    assert out["details"]["device"] == "Windows laptop"
    assert out["search_query"] == "SJSU VPN will not connect off campus"
    assert out["route_trace"] == ["Intake"]
    assert out["llm_calls"] == [CALL]
    assert "error" not in out


def test_uses_low_effort_and_structured_output(fake_model):
    seen = fake_model(fake_result())
    intake_node(state())
    assert seen["agent"] == "intake"
    assert seen["effort"] == "low"
    assert seen["output_format"] is IntakeResult


def test_cleans_up_model_output(fake_model):
    fake_model(fake_result(confidence=1.7, follow_up_question="   ",
                           risk_flags=["deadline_24h", "deadline_24h"], search_query=" "))
    out = intake_node(state("help with eduroam"))
    assert out["confidence"] == 1.0
    assert out["follow_up_question"] is None
    assert out["risk_flags"] == ["deadline_24h"]
    assert out["search_query"] == "help with eduroam"


def test_model_failure_is_recorded_not_raised(fake_model):
    fake_model(error="TechAssist couldn't reach the Claude API.")
    out = intake_node(state())
    assert out["error"] == "TechAssist couldn't reach the Claude API."
    assert out["route_trace"] == ["Intake"]


def test_prompt_sends_earlier_turns_and_the_latest_message_separately(fake_model):
    seen = fake_model(fake_result())
    history = [{"role": "user", "content": "eduroam won't connect"},
               {"role": "assistant", "content": "Which device are you using?"}]
    intake_node(state("Windows 11 laptop", history))
    prompt = seen["messages"][0]["content"]
    assert "Student: eduroam won't connect" in prompt
    assert "TechAssist: Which device are you using?" in prompt
    assert "<latest_student_message>\nWindows 11 laptop\n</latest_student_message>" in prompt
    assert prompt.count("Windows 11 laptop") == 1


def test_prompt_trims_long_and_old_turns():
    history = [{"role": "assistant", "content": "x" * 2000}] + [
        {"role": "user", "content": f"turn {i}"} for i in range(10)
    ]
    prompt = build_prompt(history, "latest")
    assert "x" * 700 not in prompt
    assert "turn 9" in prompt and "turn 3" not in prompt
