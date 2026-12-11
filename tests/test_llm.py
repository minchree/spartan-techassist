"""Tests for techassist.llm: refused credentials give advice that fits where the app runs."""

import logging

import anthropic
import httpx
import pytest

from techassist import llm

KEY = "sk-ant-test-value-not-real"
REQUEST = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


class Refusing:
    """A client whose every call fails with the given API error."""

    def __init__(self, error):
        self.error = error
        self.beta = self
        self.messages = self

    def create(self, **kwargs):
        raise self.error


def api_error(cls, status):
    response = httpx.Response(status, request=REQUEST, headers={"request-id": "req_test123"})
    return cls("refused", response=response, body=None)


def call(monkeypatch, error):
    monkeypatch.setattr(llm, "_client", lambda: Refusing(error))
    with pytest.raises(llm.LLMError) as raised:
        llm.generate_text("knowledge", system="s", messages=[{"role": "user", "content": "q"}],
                          effort="low", max_tokens=10)
    return str(raised.value)


@pytest.fixture
def api_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)


@pytest.fixture
def signed_in(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "")
    (tmp_path / "credentials").mkdir()
    (tmp_path / "credentials" / "default.json").write_text("{}")
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))


def test_a_rejected_api_key_points_at_the_key_not_the_sign_in(monkeypatch, api_key, caplog):
    with caplog.at_level(logging.WARNING, logger="techassist"):
        text = call(monkeypatch, api_error(anthropic.AuthenticationError, 401))
    assert "(401)" in text
    assert "ANTHROPIC_API_KEY" in text and "Secrets" in text
    assert "ant auth login" not in text
    assert "401" in caplog.text and "req_test123" in caplog.text
    assert KEY not in text + caplog.text


def test_a_refused_permission_says_403(monkeypatch, api_key, caplog):
    with caplog.at_level(logging.WARNING, logger="techassist"):
        text = call(monkeypatch, api_error(anthropic.PermissionDeniedError, 403))
    assert "(403)" in text and "ANTHROPIC_API_KEY" in text
    assert "403" in caplog.text


def test_an_expired_sign_in_still_says_ant_auth_login(monkeypatch, signed_in):
    text = call(monkeypatch, api_error(anthropic.AuthenticationError, 401))
    assert "ant auth login" in text


def test_other_api_errors_are_logged_with_their_status(monkeypatch, api_key, caplog):
    with caplog.at_level(logging.WARNING, logger="techassist"):
        text = call(monkeypatch, api_error(anthropic.BadRequestError, 400))
    assert "(400)" in text
    assert "400" in caplog.text and "req_test123" in caplog.text
