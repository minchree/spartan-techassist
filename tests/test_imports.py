"""Phase 0 check: every package in the stack imports inside the venv."""

import importlib
import sys

import pytest

STACK = [
    "streamlit",
    "langgraph.graph",
    "anthropic",
    "chromadb",
    "mcp",
    "httpx",
    "dotenv",
    "yaml",
    "trafilatura",
    "bs4",
    "pypdf",
    "playwright.sync_api",
    "techassist.config",
]


def test_python_version():
    assert sys.version_info[:2] in {(3, 11), (3, 12)}


@pytest.mark.parametrize("module", STACK)
def test_stack_imports(module):
    importlib.import_module(module)
