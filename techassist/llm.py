"""The one place that calls Claude. Intake, Knowledge and the eval judge go through here.

Credentials come from `ant auth login` or ANTHROPIC_API_KEY (the SDK's zero-argument client
finds either). Every call:
- uses the model from ANTHROPIC_MODEL and the effort the agent asks for (no `thinking`
  parameter: Opus 5.5 always thinks adaptively, and effort sets how much);
- opts in to server-side refusal fallbacks (`fallbacks="default"`), so a policy decline is
  retried on a fallback model inside the same request instead of returning nothing;
- returns token counts and wall time, so the UI can log latency and the eval can cost runs;
- turns every failure into `LLMError` with a sentence a student or tester can act on.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import anthropic

from techassist.config import load_settings

FALLBACK_BETA = "server-side-fallback-2026-07-01"
log = logging.getLogger("techassist")


class LLMError(Exception):
    """A model call failed; the message is safe to show in the UI."""


@dataclass(frozen=True)
class LLMResult:
    output: Any  # the parsed Pydantic object for structured calls, else None
    text: str
    call: dict  # {agent, model, input_tokens, output_tokens, seconds, request_id}


@lru_cache(maxsize=1)
def _client() -> anthropic.Anthropic:
    try:
        return anthropic.Anthropic(timeout=60.0, max_retries=2)
    except Exception as error:  # no credentials of any kind
        raise LLMError(
            "No Anthropic credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY "
            "in .env (docs/SETUP_KEYS.md)."
        ) from error


def _credentials_advice() -> str:
    """Where to fix refused credentials: the API key (laptop or hosted app), or the sign-in."""
    if load_settings().anthropic_credentials == "api_key":
        return ("Check ANTHROPIC_API_KEY: in .env on your computer, or in the app's Secrets on "
                "Streamlit Community Cloud (docs/DEPLOY.md).")
    return "Run `ant auth login` again (docs/SETUP_KEYS.md)."


def _log_status(error: anthropic.APIStatusError) -> None:
    # The status and request ID go to the server log (the Streamlit Cloud logs when hosted);
    # neither the error nor the SDK's message carries the key.
    log.warning("Claude API returned %s %s (request %s)", error.status_code,
                type(error).__name__, getattr(error, "request_id", None))


def _call(kind: str, agent: str, *, system: str, messages: list[dict], effort: str,
          max_tokens: int, output_format=None) -> LLMResult:
    settings = load_settings()
    params: dict[str, Any] = dict(
        model=settings.anthropic_model,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        output_config={"effort": effort},
        betas=[FALLBACK_BETA],
        fallbacks="default",
    )
    started = time.perf_counter()
    try:
        client = _client()
        if kind == "parse":
            response = client.beta.messages.parse(output_format=output_format, **params)
        else:
            response = client.beta.messages.create(**params)
    except LLMError:
        raise
    except anthropic.AuthenticationError as error:
        _log_status(error)
        raise LLMError(
            f"The Claude API didn't accept TechAssist's credentials (401). {_credentials_advice()}"
        ) from error
    except anthropic.PermissionDeniedError as error:
        _log_status(error)
        raise LLMError(
            "The Claude API says these credentials can't make this request (403). "
            f"{_credentials_advice()}"
        ) from error
    except anthropic.RateLimitError as error:
        raise LLMError("The Claude API is busy right now. Please try again in a minute.") from error
    except anthropic.APIConnectionError as error:
        raise LLMError("TechAssist couldn't reach the Claude API. Check the connection.") from error
    except anthropic.APIStatusError as error:
        _log_status(error)
        raise LLMError(f"The Claude API returned an error ({error.status_code}).") from error
    except TypeError as error:  # the SDK found no credentials when building the request
        raise LLMError(
            "No Anthropic credentials found. Run `ant auth login` or set ANTHROPIC_API_KEY "
            "in .env (docs/SETUP_KEYS.md)."
        ) from error
    seconds = time.perf_counter() - started

    if response.stop_reason == "refusal":
        raise LLMError("The model declined this request.")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    output = getattr(response, "parsed_output", None) if kind == "parse" else None
    if kind == "parse" and output is None:
        raise LLMError("The model's reply could not be read. Please try again.")
    call = {
        "agent": agent,
        "model": response.model,
        "input_tokens": response.usage.input_tokens,
        "output_tokens": response.usage.output_tokens,
        "seconds": round(seconds, 2),
        "request_id": getattr(response, "_request_id", None),
    }
    return LLMResult(output=output, text=text, call=call)


def parse_structured(agent: str, *, system: str, messages: list[dict], output_format,
                     effort: str, max_tokens: int = 4000) -> LLMResult:
    """A reply validated against a Pydantic model (structured outputs)."""
    return _call("parse", agent, system=system, messages=messages, effort=effort,
                 max_tokens=max_tokens, output_format=output_format)


def generate_text(agent: str, *, system: str, messages: list[dict], effort: str,
                  max_tokens: int = 8000) -> LLMResult:
    """A plain text (markdown) reply."""
    return _call("text", agent, system=system, messages=messages, effort=effort,
                 max_tokens=max_tokens)
