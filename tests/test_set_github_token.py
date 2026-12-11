"""scripts/set_github_token.py: writing the ticket settings into .env text."""

import importlib.util

from techassist.config import PROJECT_ROOT

_spec = importlib.util.spec_from_file_location(
    "set_github_token", PROJECT_ROOT / "scripts" / "set_github_token.py")
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)

EXAMPLE = """# Tickets
# simulated or github
TICKET_BACKEND=simulated
# Fine-grained token
GITHUB_TOKEN=
GITHUB_TICKETS_REPO=
RETRIEVAL_TOP_K=4
"""


def test_fills_the_lines_in_place_and_keeps_everything_else():
    text = script.set_values(EXAMPLE, {"TICKET_BACKEND": "github", "GITHUB_TOKEN": "tok",
                                       "GITHUB_TICKETS_REPO": "owner/tickets"})
    assert text == """# Tickets
# simulated or github
TICKET_BACKEND=github
# Fine-grained token
GITHUB_TOKEN=tok
GITHUB_TICKETS_REPO=owner/tickets
RETRIEVAL_TOP_K=4
"""


def test_adds_missing_lines_at_the_end():
    text = script.set_values("ANTHROPIC_MODEL=claude-opus-5-5", {"GITHUB_TOKEN": "tok"})
    assert text == "ANTHROPIC_MODEL=claude-opus-5-5\nGITHUB_TOKEN=tok\n"


def test_comments_that_mention_a_key_are_left_alone():
    text = script.set_values("# GITHUB_TOKEN=put it here\nGITHUB_TOKEN=\n", {"GITHUB_TOKEN": "tok"})
    assert text == "# GITHUB_TOKEN=put it here\nGITHUB_TOKEN=tok\n"


def test_a_value_is_written_exactly_as_given():
    odd = r"gh\1_$&\g<0>"  # nothing in a value is read as a regex replacement
    assert f"GITHUB_TOKEN={odd}\n" in script.set_values("GITHUB_TOKEN=\n", {"GITHUB_TOKEN": odd})


TOKEN = "github_pat_11ABCDEFG0" + "x" * 72  # 93 characters, the fine-grained token shape


def test_finds_the_token_in_what_the_terminal_delivered():
    assert script.find_token(TOKEN) == TOKEN
    assert script.find_token(f"  {TOKEN}\r\n") == TOKEN
    assert script.find_token(f"\x1b[200~{TOKEN}\x1b[201~") == TOKEN  # bracketed paste markers
    assert script.find_token(f'"{TOKEN}"') == TOKEN
    assert script.find_token("ghp_" + "a" * 36) == "ghp_" + "a" * 36


def test_finds_nothing_when_there_is_no_token():
    assert script.find_token("") == ""
    assert script.find_token("my password is hunter2") == ""
