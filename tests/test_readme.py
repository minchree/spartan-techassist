"""README checks: the diagram is the compiled graph, and everything it names exists.

A fresh clone is set up by following only the README, so a renamed module, setting or
screenshot must fail here rather than in a grader's terminal.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from techassist.graph import build_graph

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"


@pytest.fixture(scope="module")
def readme() -> str:
    return README.read_text(encoding="utf-8")


def test_the_diagram_is_the_compiled_graph(readme):
    blocks = re.findall(r"```mermaid\n(.*?)```", readme, flags=re.S)
    assert len(blocks) == 1, "one Mermaid diagram, generated from the graph"
    expected = build_graph().get_graph().draw_mermaid()
    assert blocks[0].strip() == expected.strip()


def test_every_module_it_runs_exists(readme):
    modules = set(re.findall(r"python -m ([\w.]+)", readme)) - {"pip", "venv", "pytest",
                                                                 "streamlit", "playwright"}
    assert modules, "the README names the commands to run"
    for module in sorted(modules):
        assert importlib.util.find_spec(module) is not None, module


def test_every_file_it_points_to_exists(readme):
    paths = set(re.findall(r"\]\(((?!https?:|#)[^)\s]+)\)", readme))
    paths |= set(re.findall(r"`((?:scripts|eval|docs|data|mcp_server|techassist)/[\w./-]+)`",
                            readme))
    # Runtime files the settings table names (the index, ticket store, logs) are gitignored
    # and only appear once the app has run, so a fresh clone can't have them.
    ignored = {line.strip().rstrip("/") for line in
               (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.startswith("#")}
    assert paths
    for path in sorted(paths):
        if path.rstrip("/") in ignored:
            continue
        assert (ROOT / path).exists(), path


def test_every_setting_in_env_example_is_documented(readme):
    settings = re.findall(r"^([A-Z][A-Z0-9_]+)=", (ROOT / ".env.example").read_text(
        encoding="utf-8"), flags=re.M)
    assert settings
    for name in settings:
        assert f"`{name}`" in readme, name


def test_the_gallery_shows_the_six_screens(readme):
    for name in ["01-welcome", "02-question-answer", "03-sources", "04-ticket-created",
                 "05-escalation", "06-agent-trace"]:
        assert f"docs/screenshots/{name}.png" in readme, name
