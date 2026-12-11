"""Tests for techassist.config: one place that reads every environment variable."""

from pathlib import Path

import pytest

from techassist.config import anthropic_credentials_source, load_settings


@pytest.fixture
def no_profile(tmp_path: Path) -> dict[str, str]:
    """An environment whose Anthropic config dir is empty, so no `ant` sign-in is found."""
    return {"ANTHROPIC_CONFIG_DIR": str(tmp_path / "anthropic")}


def test_defaults(no_profile):
    s = load_settings(no_profile)
    assert s.anthropic_model == "claude-opus-5-5"
    assert s.intake_effort == "low"
    assert s.knowledge_effort == "medium"
    assert s.ticket_backend == "simulated"
    assert s.retrieval_top_k == 4
    assert 0.0 < s.retrieval_min_score < 1.0
    assert s.chroma_path.name == "chroma"


def test_missing_anthropic_credentials_is_a_problem_not_an_exception(no_profile):
    s = load_settings(no_profile)
    problems = s.problems()
    assert any("ant auth login" in p for p in problems)


def test_api_key_counts_as_credentials(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "sk-test"}
    assert anthropic_credentials_source(env) == "api_key"
    assert load_settings(env).problems() == []


def test_empty_api_key_is_treated_as_unset(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "   "}
    assert anthropic_credentials_source(env) is None


def test_ant_profile_counts_as_credentials(tmp_path):
    config_dir = tmp_path / "anthropic"
    (config_dir / "credentials").mkdir(parents=True)
    (config_dir / "credentials" / "default.json").write_text("{}")
    env = {"ANTHROPIC_CONFIG_DIR": str(config_dir)}
    assert anthropic_credentials_source(env) == "profile"


def test_unknown_ticket_backend_is_reported(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "TICKET_BACKEND": "jira"}
    problems = load_settings(env).problems()
    assert any("TICKET_BACKEND" in p for p in problems)


def test_github_backend_needs_token_and_repo(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "TICKET_BACKEND": "github"}
    problems = load_settings(env).problems()
    assert any("GITHUB_TOKEN" in p for p in problems)
    assert any("GITHUB_TICKETS_REPO" in p for p in problems)


def test_github_repo_must_be_owner_slash_name(no_profile):
    env = {
        **no_profile,
        "ANTHROPIC_API_KEY": "k",
        "TICKET_BACKEND": "github",
        "GITHUB_TOKEN": "t",
        "GITHUB_TICKETS_REPO": "just-a-name",
    }
    problems = load_settings(env).problems()
    assert any("owner/name" in p for p in problems)


def test_ratings_stay_in_a_local_file_by_default(no_profile):
    assert load_settings(no_profile).feedback_backend == "file"


def test_unknown_feedback_backend_is_reported(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "FEEDBACK_BACKEND": "sheets"}
    assert any("FEEDBACK_BACKEND" in p for p in load_settings(env).problems())


def test_github_ratings_need_token_and_repo(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "FEEDBACK_BACKEND": "github"}
    problems = load_settings(env).problems()
    assert any("GITHUB_TOKEN" in p and "FEEDBACK_BACKEND" in p for p in problems)
    assert any("GITHUB_TICKETS_REPO" in p for p in problems)


def test_github_ratings_with_simulated_tickets_is_ready(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "FEEDBACK_BACKEND": "github",
           "GITHUB_TOKEN": "t", "GITHUB_TICKETS_REPO": "student/tickets"}
    s = load_settings(env)
    assert s.ticket_backend == "simulated"
    assert s.problems() == []


def test_bad_min_score_falls_back_and_is_reported(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "k", "RETRIEVAL_MIN_SCORE": "high"}
    s = load_settings(env)
    assert 0.0 < s.retrieval_min_score < 1.0
    assert any("RETRIEVAL_MIN_SCORE" in p for p in s.problems())


def test_numeric_values_are_parsed(no_profile):
    env = {**no_profile, "RETRIEVAL_MIN_SCORE": "0.42", "RETRIEVAL_TOP_K": "6"}
    s = load_settings(env)
    assert s.retrieval_min_score == pytest.approx(0.42)
    assert s.retrieval_top_k == 6


def test_settings_repr_hides_secrets(no_profile):
    env = {**no_profile, "ANTHROPIC_API_KEY": "sk-secret", "GITHUB_TOKEN": "ghp_secret"}
    text = repr(load_settings(env))
    assert "sk-secret" not in text
    assert "ghp_secret" not in text
