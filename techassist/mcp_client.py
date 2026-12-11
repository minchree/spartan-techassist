"""MCP client for the ticket server: one long-lived stdio session on its own thread.

The MCP SDK is async (anyio), and Streamlit runs every rerun in a worker thread. So the client
keeps one event loop on a daemon thread. A single task opens the stdio connection and the
`ClientSession`, lists the tools, and waits until `close()`; tool calls from any thread are
sent to that loop with `run_coroutine_threadsafe`. The server runs with this venv's Python from
the project root, and receives the ticket settings from this process's environment.

A failed call raises `TicketError` and never yields an ID: the UI shows "Ticket not created".
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import re
import sys
import threading
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from pydantic import ValidationError

from techassist.config import PROJECT_ROOT
from techassist.tickets import TicketFields, TicketResult

PASSED_SETTINGS = (
    "TICKET_BACKEND",
    "GITHUB_TOKEN",
    "GITHUB_TICKETS_REPO",
    "GITHUB_API_URL",
    "SIMULATED_TICKETS_PATH",
)
SERVER_LOG = PROJECT_ROOT / "data" / "mcp_server.log"
START_TIMEOUT = 60.0
CALL_TIMEOUT = 45.0
_ERROR_PREFIX = re.compile(r"^Error executing tool \S+: ")


class TicketError(Exception):
    """No ticket was confirmed: the tool failed or couldn't be reached. Safe to show."""


def server_parameters(extra_env: dict[str, str] | None = None) -> StdioServerParameters:
    """How to start the ticket server. The SDK passes only a minimal environment by default."""
    env = get_default_environment()
    env.update({name: os.environ[name] for name in PASSED_SETTINGS if os.environ.get(name)})
    env.update(extra_env or {})
    env["PYTHONIOENCODING"] = "utf-8"
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.ticket_server"],
        env=env,
        cwd=str(PROJECT_ROOT),
    )


def _describe(error: BaseException) -> str:
    while isinstance(error, BaseExceptionGroup) and error.exceptions:
        error = error.exceptions[0]
    text = str(error).strip()
    return f"{type(error).__name__}: {text}" if text else type(error).__name__


def _error_text(result) -> str:
    text = " ".join(getattr(block, "text", "") for block in result.content).strip()
    return _ERROR_PREFIX.sub("", text) or "The ticket tool reported an error."


class TicketClient:
    """A running ticket server and the session connected to it."""

    def __init__(self, params: StdioServerParameters, errlog_path: Path | None = SERVER_LOG):
        self.params = params
        self.tools: list[str] = []
        self._errlog_path = errlog_path
        self._session: ClientSession | None = None
        self._stop: asyncio.Event | None = None
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name="mcp-ticket-client", daemon=True
        )
        self._thread.start()
        ready: Future = Future()
        self._task = asyncio.run_coroutine_threadsafe(self._serve(ready), self._loop)
        try:
            self.tools = ready.result(START_TIMEOUT)
        except FutureTimeout:
            self.close()
            raise TicketError("The ticket server didn't start within a minute.") from None
        except BaseException as error:  # noqa: BLE001 - any start failure means no tickets
            self.close()
            raise TicketError(f"The ticket server didn't start ({_describe(error)}).") from None

    async def _serve(self, ready: Future) -> None:
        self._stop = asyncio.Event()
        errlog = sys.stderr
        if self._errlog_path is not None:
            self._errlog_path.parent.mkdir(parents=True, exist_ok=True)
            errlog = open(self._errlog_path, "a", encoding="utf-8")  # noqa: SIM115
        try:
            async with stdio_client(self.params, errlog=errlog) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    self._session = session
                    ready.set_result([tool.name for tool in listed.tools])
                    await self._stop.wait()
        except BaseException as error:
            if not ready.done():
                ready.set_exception(error)
            raise
        finally:
            self._session = None
            if errlog is not sys.stderr:
                errlog.close()

    @property
    def alive(self) -> bool:
        return self._session is not None and self._thread.is_alive() and not self._task.done()

    def call(self, name: str, arguments: dict) -> TicketResult:
        session = self._session
        if session is None or not self.alive:
            raise TicketError("The ticket server isn't running.")
        future = asyncio.run_coroutine_threadsafe(session.call_tool(name, arguments), self._loop)
        try:
            result = future.result(CALL_TIMEOUT)
        except FutureTimeout:
            future.cancel()
            raise TicketError(
                f"The ticket server didn't answer within {CALL_TIMEOUT:.0f} seconds, "
                "so TechAssist can't confirm a ticket."
            ) from None
        except Exception as error:  # noqa: BLE001 - a broken session means no ticket
            raise TicketError(f"The ticket server failed ({_describe(error)}).") from None
        if result.is_error:
            raise TicketError(_error_text(result))
        data = result.structured_content
        if data is None:
            try:
                data = json.loads(" ".join(getattr(b, "text", "") for b in result.content))
            except ValueError:
                data = None
        try:
            return TicketResult.model_validate(data)
        except ValidationError:
            raise TicketError("The ticket server returned an unexpected answer.") from None

    def close(self) -> None:
        if self._stop is not None and not self._task.done():
            self._loop.call_soon_threadsafe(self._stop.set)
            try:
                self._task.result(10)
            except BaseException:  # noqa: BLE001 - closing anyway
                pass
        if not self._task.done():
            self._task.cancel()
        if self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(5)
        if not self._thread.is_alive() and not self._loop.is_closed():
            self._loop.close()


# One client per process, started on first use and restarted if the server stopped.
_client: TicketClient | None = None
_lock = threading.Lock()


def client() -> TicketClient:
    global _client
    with _lock:
        if _client is None or not _client.alive:
            if _client is not None:
                _client.close()
                _client = None
            _client = TicketClient(server_parameters())
        return _client


def tool_names() -> list[str]:
    return list(client().tools)


def create_ticket(fields: TicketFields) -> TicketResult:
    return client().call("create_ticket", fields.model_dump())


def ticket_status(ticket_id: str) -> TicketResult:
    return client().call("get_ticket_status", {"ticket_id": ticket_id})


def close() -> None:
    global _client
    with _lock:
        if _client is not None:
            _client.close()
            _client = None


atexit.register(close)
