"""Settings shared by every agent: the one place that reads environment variables.

No single agent owns this module. Intake and Knowledge read the model and effort
settings, Knowledge reads the retrieval settings, and Workflow and the MCP ticket
server read the ticket backend. The UI calls `Settings.problems()` so that a
missing key shows up as a readable message instead of a stack trace.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, MutableMapping

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_MODEL = "claude-opus-5-5"
# Calibrated in Phase 2 on 12 in-scope and 12 off-topic questions; see eval/results/threshold.md.
DEFAULT_MIN_SCORE = 0.40
DEFAULT_TOP_K = 4
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
TICKET_BACKENDS = ("simulated", "github")
# Where star ratings go: a local CSV only, or also one GitHub issue (a hosted app's disk
# is wiped on restart). See techassist/ratings.py.
FEEDBACK_BACKENDS = ("file", "github")

_REPO_PATTERN = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class Settings:
    anthropic_model: str
    intake_effort: str
    knowledge_effort: str
    workflow_effort: str
    # Where Anthropic credentials come from: "api_key", "auth_token", "profile", or None.
    # The key itself is never stored here; the SDK reads it from the environment.
    anthropic_credentials: str | None
    ticket_backend: str
    github_token: str = field(repr=False)
    github_tickets_repo: str
    github_api_url: str
    retrieval_min_score: float
    retrieval_top_k: int
    chroma_path: Path
    chroma_collection: str
    simulated_tickets_path: Path
    feedback_path: Path
    latency_log_path: Path
    feedback_backend: str = "file"
    parse_problems: tuple[str, ...] = field(default=(), repr=False)

    def problems(self) -> list[str]:
        """Setup problems a person can fix, worded for the UI. Empty means ready."""
        found: list[str] = []
        if self.anthropic_credentials is None:
            found.append(
                "No Anthropic credentials found. Run `ant auth login`, or set "
                "ANTHROPIC_API_KEY in .env (in the app's Secrets on Streamlit Community "
                "Cloud). Steps: docs/SETUP_KEYS.md."
            )
        found.extend(self.parse_problems)
        if self.ticket_backend not in TICKET_BACKENDS:
            found.append(
                f"TICKET_BACKEND must be 'simulated' or 'github' (got '{self.ticket_backend}')."
            )
        if self.feedback_backend not in FEEDBACK_BACKENDS:
            found.append(
                f"FEEDBACK_BACKEND must be 'file' or 'github' (got '{self.feedback_backend}')."
            )
        uses_github = " and ".join(
            f"{name}=github" for name, value in (("TICKET_BACKEND", self.ticket_backend),
                                                 ("FEEDBACK_BACKEND", self.feedback_backend))
            if value == "github"
        )
        if uses_github:
            if not self.github_token:
                found.append(
                    f"{uses_github} needs GITHUB_TOKEN in .env. Steps: docs/SETUP_KEYS.md."
                )
            if not self.github_tickets_repo:
                found.append(
                    f"{uses_github} needs GITHUB_TICKETS_REPO in .env, as owner/name."
                )
            elif not _REPO_PATTERN.match(self.github_tickets_repo):
                found.append(
                    "GITHUB_TICKETS_REPO must look like owner/name "
                    f"(got '{self.github_tickets_repo}')."
                )
        return found


def anthropic_credentials_source(env: Mapping[str, str]) -> str | None:
    """Say where the Anthropic SDK will find credentials, without reading any secret file.

    Mirrors the SDK's lookup order: API key, auth token, then an `ant auth login` profile.
    """
    if env.get("ANTHROPIC_API_KEY", "").strip():
        return "api_key"
    if env.get("ANTHROPIC_AUTH_TOKEN", "").strip():
        return "auth_token"
    credentials_dir = _anthropic_config_dir(env) / "credentials"
    if credentials_dir.is_dir() and any(credentials_dir.glob("*.json")):
        return "profile"
    return None


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read settings from `env`, or from `.env` plus the process environment when omitted."""
    if env is None:
        load_dotenv(PROJECT_ROOT / ".env", override=False)
        _drop_blank_credentials(os.environ)
        env = os.environ

    problems: list[str] = []

    def text(name: str, default: str = "") -> str:
        return env.get(name, "").strip() or default

    def effort(name: str, default: str) -> str:
        value = text(name, default).lower()
        if value not in EFFORT_LEVELS:
            problems.append(f"{name} must be one of {', '.join(EFFORT_LEVELS)} (got '{value}').")
            return default
        return value

    def number(name: str, default: float, low: float, high: float) -> float:
        raw = text(name)
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError:
            problems.append(f"{name} must be a number between {low} and {high} (got '{raw}').")
            return default
        if not low <= value <= high:
            problems.append(f"{name} must be between {low} and {high} (got {value}).")
            return default
        return value

    def path(name: str, default: str) -> Path:
        p = Path(text(name, default))
        return p if p.is_absolute() else PROJECT_ROOT / p

    return Settings(
        anthropic_model=text("ANTHROPIC_MODEL", DEFAULT_MODEL),
        intake_effort=effort("INTAKE_EFFORT", "low"),
        knowledge_effort=effort("KNOWLEDGE_EFFORT", "medium"),
        workflow_effort=effort("WORKFLOW_EFFORT", "low"),
        anthropic_credentials=anthropic_credentials_source(env),
        ticket_backend=text("TICKET_BACKEND", "simulated").lower(),
        github_token=text("GITHUB_TOKEN"),
        github_tickets_repo=text("GITHUB_TICKETS_REPO"),
        github_api_url=text("GITHUB_API_URL", "https://api.github.com").rstrip("/"),
        retrieval_min_score=number("RETRIEVAL_MIN_SCORE", DEFAULT_MIN_SCORE, 0.0, 1.0),
        retrieval_top_k=int(number("RETRIEVAL_TOP_K", DEFAULT_TOP_K, 1, 20)),
        chroma_path=path("CHROMA_PATH", "data/chroma"),
        chroma_collection=text("CHROMA_COLLECTION", "sjsu_it"),
        simulated_tickets_path=path("SIMULATED_TICKETS_PATH", "data/simulated_tickets.json"),
        feedback_path=path("FEEDBACK_PATH", "data/feedback.csv"),
        latency_log_path=path("LATENCY_LOG_PATH", "data/latency.csv"),
        feedback_backend=text("FEEDBACK_BACKEND", "file").lower(),
        parse_problems=tuple(problems),
    )


def _anthropic_config_dir(env: Mapping[str, str]) -> Path:
    """Where `ant auth login` keeps its profile (%APPDATA%\\Anthropic on Windows)."""
    if env.get("ANTHROPIC_CONFIG_DIR"):
        return Path(env["ANTHROPIC_CONFIG_DIR"])
    if env.get("APPDATA"):
        return Path(env["APPDATA"]) / "Anthropic"
    return Path.home() / ".config" / "anthropic"


def _drop_blank_credentials(environ: MutableMapping[str, str]) -> None:
    # A copied .env.example leaves ANTHROPIC_API_KEY= empty. Some SDK releases let an
    # empty key shadow the `ant auth login` profile, so remove it before the SDK looks.
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        if name in environ and not environ[name].strip():
            del environ[name]
