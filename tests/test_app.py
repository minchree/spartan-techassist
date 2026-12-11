"""UI tests for app.py with Streamlit's AppTest: the real graph, a fake model, fake retrieval.

No browser, no network, no model calls. AppTest runs the script in this process, so patching
`techassist.llm` and `techassist.rag.retrieve` reaches the agents inside the cached graph.
"""

import csv
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from techassist import llm
from techassist.agents.intake import IntakeDetails, IntakeResult
from techassist.rag import retrieve as rag
from techassist.rag.retrieve import Passage

APP = str(Path(__file__).resolve().parent.parent / "app.py")
CALL = {"agent": "fake", "model": "fake", "input_tokens": 1, "output_tokens": 1,
        "seconds": 0.0, "request_id": None}
NO_DETAILS = IntakeDetails(device=None, location=None, error_message=None, steps_tried=None,
                           app_or_course=None)
VPN = Passage(text="## Download the VPN Client\n\nGo to the VPN website and select your group.",
              title="Virtual Private Network (VPN)",
              url="https://www.sjsu.edu/it/services/network/vpn.php",
              category="WIFI_VPN", chunk_id="vpn-000", score=0.71)
DESK = Passage(text="Phone: (408) 924-1530. Chat and video appointments are available.",
               title="IT Service Desk Help",
               url="https://www.sjsu.edu/it/services/support/it-service-desk/index.php",
               category="GENERAL", chunk_id="desk-000", score=0.48)
ANSWER = "1. Open the VPN website and pick your group [1]."


def classify(message: str) -> IntakeResult:
    """A stand-in for Intake, keyed on words in the student's message."""
    text = message.lower()
    category, flags = "WIFI_VPN", []
    if "lost my phone" in text:
        category, flags = "LOGIN_MFA", ["lost_or_new_phone"]
    elif "duo" in text:
        category = "LOGIN_MFA"
    elif "adobe" in text:
        category = "CANVAS_SOFTWARE"
    elif "grade" in text:
        category = "UNKNOWN"
    elif "crash" in text:
        raise RuntimeError("unexpected failure inside a node")
    return IntakeResult(category=category, confidence=0.9, urgency="normal", risk_flags=flags,
                        details=NO_DETAILS, follow_up_question=None, wants_ticket=False,
                        search_query=message)


@pytest.fixture
def no_credentials(monkeypatch, tmp_path):
    """Pretend nobody has signed in, whatever this machine's real setup is."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "")
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path / "anthropic"))


@pytest.fixture
def logs(monkeypatch, tmp_path):
    paths = {"latency": tmp_path / "latency.csv", "feedback": tmp_path / "feedback.csv"}
    monkeypatch.setenv("LATENCY_LOG_PATH", str(paths["latency"]))
    monkeypatch.setenv("FEEDBACK_PATH", str(paths["feedback"]))
    return paths


@pytest.fixture
def fake_agents(monkeypatch):
    prompts: list[str] = []

    def parse_structured(agent, **kwargs):
        prompt = kwargs["messages"][0]["content"]
        prompts.append(prompt)
        latest = prompt.split("<latest_student_message>\n")[1].split("\n</latest")[0]
        return llm.LLMResult(output=classify(latest), text="", call=CALL)

    def generate_text(agent, **kwargs):
        prompts.append(kwargs["messages"][0]["content"])
        return llm.LLMResult(output=None, text=ANSWER, call=CALL)

    monkeypatch.setattr(llm, "parse_structured", parse_structured)
    monkeypatch.setattr(llm, "generate_text", generate_text)
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: [VPN, DESK])
    return prompts


@pytest.fixture
def app(no_credentials, logs, fake_agents) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    return at


def all_text(at: AppTest) -> str:
    """Every markdown, caption and alert string on the page, sidebar and bottom included."""
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [w.value for w in at.warning] + [i.value for i in at.info]
    return "\n".join(parts)


def message_text(message) -> str:
    return "\n".join([m.value for m in message.markdown] + [c.value for c in message.caption])


def ask(at: AppTest, text: str) -> AppTest:
    at.chat_input[0].set_value(text).run()
    assert not at.exception
    return at


def user_texts(at: AppTest) -> list[str]:
    return [m.markdown[0].value for m in at.chat_message if m.name == "user"]


# --- The shell -------------------------------------------------------------------------


def test_app_loads_without_exceptions(app):
    assert not app.exception


def test_title_and_description(app):
    assert app.title[0].value == "Spartan TechAssist"
    assert "official SJSU IT pages" in all_text(app)


def test_privacy_notice_is_shown(app):
    assert "Don't type passwords, Duo codes, or your SJSU ID" in all_text(app)


def test_chat_input_is_present(app):
    assert len(app.chat_input) == 1


def test_welcome_offers_one_example_per_category(app):
    keys = {b.key for b in app.button}
    assert {"example-LOGIN_MFA", "example-WIFI_VPN", "example-CANVAS_SOFTWARE"} <= keys


def test_missing_key_shows_a_readable_message_not_a_trace(app):
    assert not app.exception
    assert "ant auth login" in all_text(app)


# --- A grounded answer -----------------------------------------------------------------


def test_question_gets_a_cited_answer_with_its_sources(app):
    ask(app, "I can't connect to the VPN from home")
    reply = message_text(app.chat_message[-1])
    assert ANSWER in reply
    assert "Wi-Fi and VPN" in reply  # the category badge
    assert 'href="https://www.sjsu.edu/it/services/network/vpn.php"' in reply
    assert "Go to the VPN website and select your group." in reply  # the snippet
    assert "Match 0.71" in reply and "Cutoff 0.40" in reply
    assert "Also found, not cited: [2]" in reply


def test_passages_from_one_page_are_shown_once_with_all_their_numbers(app, monkeypatch):
    second_vpn = Passage(**{**VPN.__dict__, "chunk_id": "vpn-003", "score": 0.6,
                            "text": "Select the Student group."})
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: [VPN, DESK, second_vpn])
    monkeypatch.setattr(llm, "generate_text", lambda agent, **kw: llm.LLMResult(
        output=None, text="Open the site [1] and pick Student [3].", call=CALL))
    ask(app, "VPN group question")
    reply = message_text(app.chat_message[-1])
    assert reply.count('href="https://www.sjsu.edu/it/services/network/vpn.php"') == 1
    assert "[1] [3]" in reply
    assert "1 official SJSU page<" in reply
    assert "Also found, not cited: [2]" in reply


def test_sidebar_shows_the_route_with_the_current_node_marked(app):
    ask(app, "I can't connect to the VPN from home")
    sidebar = "\n".join(m.value for m in app.sidebar.markdown)
    assert '<span class="ta-node">Intake</span>' in sidebar
    assert '<span class="ta-node now">Knowledge</span>' in sidebar
    assert "Wi-Fi and VPN (WIFI_VPN), confidence 0.90" in sidebar
    assert "0.71, cutoff 0.40" in sidebar


def test_example_button_sends_its_question(app):
    app.button(key="example-WIFI_VPN").click().run()
    assert not app.exception
    assert user_texts(app) == ["I can't connect to the SJSU VPN off campus."]
    assert ANSWER in message_text(app.chat_message[-1])


def test_history_survives_reruns(app):
    ask(app, "first VPN question")
    ask(app, "second VPN question")
    assert user_texts(app) == ["first VPN question", "second VPN question"]


def test_the_graph_sees_earlier_turns(app, fake_agents):
    ask(app, "eduroam won't connect")
    ask(app, "Windows 11 laptop")
    intake_prompts = [p for p in fake_agents if "<latest_student_message>" in p]
    assert "Student: eduroam won't connect" in intake_prompts[-1]


# --- Action row and rating ---------------------------------------------------------------


def test_action_row_sits_under_the_latest_answer_only(app):
    ask(app, "VPN one")
    assert {"fixed-1", "try_again-1", "create_ticket-1"} <= {b.key for b in app.button}
    ask(app, "VPN two")
    keys = {b.key for b in app.button}
    assert "fixed-1" not in keys and "fixed-3" in keys


def test_that_fixed_it_resolves_and_saves_a_rating_without_message_text(app, logs):
    ask(app, "my VPN is broken")
    app.button(key="fixed-1").click().run()
    assert not app.exception
    assert user_texts(app)[-1] == "That fixed it"
    assert "Glad that fixed it" in message_text(app.chat_message[-1])
    app.feedback[0].set_value(3).run()  # the fourth star
    assert "You rated this conversation 4 out of 5" in all_text(app)
    assert "★★★★☆" in all_text(app)  # the stars stay visible after the rerun
    assert len(app.feedback) == 0  # one rating per resolved conversation
    rows = list(csv.DictReader(logs["feedback"].open(encoding="utf-8")))
    assert rows[0]["rating"] == "4" and rows[0]["category"] == "WIFI_VPN"
    assert "VPN is broken" not in logs["feedback"].read_text(encoding="utf-8")


def test_try_again_asks_for_one_more_detail(app):
    ask(app, "VPN broken")
    app.button(key="try_again-1").click().run()
    assert "exact error text" in message_text(app.chat_message[-1])


# --- Other routes ------------------------------------------------------------------------


def test_off_topic_question_gets_the_out_of_scope_reply(app):
    ask(app, "How do I appeal a grade?")
    reply = message_text(app.chat_message[-1])
    assert "outside what I can help with" in reply
    assert not [b for b in app.button if b.key and b.key.startswith("fixed-")]


def test_lost_phone_is_handed_to_a_person(app):
    ask(app, "I lost my phone and can't get Duo codes")
    reply = message_text(app.chat_message[-1])
    assert "(408) 924-1530" in reply and "photo ID" in reply
    sidebar = "\n".join(m.value for m in app.sidebar.markdown)
    assert '<span class="ta-node now">Escalation</span>' in sidebar
    assert "lost or new phone" in sidebar


def test_a_crash_shows_the_service_desk_not_a_stack_trace(app):
    ask(app, "crash please")
    reply = message_text(app.chat_message[-1])
    assert "Something went wrong" in reply and "(408) 924-1530" in reply


# --- Privacy and logs --------------------------------------------------------------------


def test_secrets_are_removed_before_display_and_the_student_is_told(app, fake_agents):
    ask(app, "Duo rejects code 482913 and my password is Sp4rtan!")
    shown = all_text(app)
    assert "482913" not in shown and "Sp4rtan!" not in shown
    assert "[Duo code removed]" in shown
    assert "I removed a password and a Duo code from your message before using it." in shown
    assert all("482913" not in p and "Sp4rtan!" not in p for p in fake_agents)
    assert "482913" not in repr(app.session_state["messages"])


def test_every_turn_is_timed_without_message_text(app, logs):
    ask(app, "VPN keeps dropping")
    rows = list(csv.DictReader(logs["latency"].open(encoding="utf-8")))
    assert len(rows) == 1
    assert rows[0]["route"] == "Intake > Knowledge" and float(rows[0]["seconds"]) >= 0
    assert "dropping" not in logs["latency"].read_text(encoding="utf-8")


def test_new_conversation_clears_history_and_starts_a_new_thread(app):
    ask(app, "hello VPN")
    thread = app.session_state["thread_id"]
    app.button(key="new-conversation").click().run()
    assert user_texts(app) == []
    assert app.session_state["thread_id"] != thread
