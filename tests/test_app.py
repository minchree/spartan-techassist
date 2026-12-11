"""UI tests for app.py with Streamlit's AppTest (no browser, no network, no model calls)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def no_credentials(monkeypatch, tmp_path):
    """Pretend nobody has signed in, whatever this machine's real setup is."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "")
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path / "anthropic"))


@pytest.fixture
def app(no_credentials) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    return at


def all_text(at: AppTest) -> str:
    """Every markdown, caption and alert string on the page, sidebar and bottom included."""
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [w.value for w in at.warning] + [i.value for i in at.info]
    return "\n".join(parts)


def test_app_loads_without_exceptions(app):
    assert not app.exception


def test_title_and_description(app):
    assert app.title[0].value == "Spartan TechAssist"
    assert "official SJSU IT pages" in all_text(app)


def test_privacy_notice_is_shown(app):
    text = all_text(app)
    assert "Don't type passwords, Duo codes, or your SJSU ID" in text


def test_chat_input_is_present(app):
    assert len(app.chat_input) == 1


def test_welcome_offers_one_example_per_category(app):
    keys = {b.key for b in app.button}
    assert {"example-LOGIN_MFA", "example-WIFI_VPN", "example-CANVAS_SOFTWARE"} <= keys


def test_typed_message_gets_an_echo_reply(app):
    app.chat_input[0].set_value("Duo is not sending me a code.").run()
    assert not app.exception
    messages = app.chat_message
    assert messages[-2].markdown[0].value == "Duo is not sending me a code."
    assert "Duo is not sending me a code." in messages[-1].markdown[0].value


def test_example_button_sends_its_question(app):
    app.button(key="example-WIFI_VPN").click().run()
    assert not app.exception
    user_texts = [m.markdown[0].value for m in app.chat_message if m.name == "user"]
    assert user_texts == ["I can't connect to the SJSU VPN off campus."]


def test_history_survives_reruns(app):
    app.chat_input[0].set_value("first").run()
    app.chat_input[0].set_value("second").run()
    user_texts = [m.markdown[0].value for m in app.chat_message if m.name == "user"]
    assert user_texts == ["first", "second"]


def test_missing_key_shows_a_readable_message_not_a_trace(app):
    assert not app.exception
    assert "ant auth login" in all_text(app)


def test_new_conversation_clears_history(app):
    app.chat_input[0].set_value("hello").run()
    app.button(key="new-conversation").click().run()
    assert [m for m in app.chat_message if m.name == "user"] == []
