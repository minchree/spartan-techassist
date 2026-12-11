"""Screenshots of real runs for the report and slides (UX 10, Dev 10).

Starts its own copy of the app, drives it with Playwright at 1440×900 through invented
students, and saves to docs/screenshots/:

    01-welcome.png          the first screen
    02-question-answer.png  a VPN question and the grounded answer
    03-sources.png          the sources card under that answer
    04-ticket-created.png   Create ticket, the completed card, then the created ticket
    05-escalation.png       an unrecognized Duo push handed to a person
    06-agent-trace.png      the sidebar after that escalation: trace, flags, IT handoff

    .venv\\Scripts\\python scripts\\capture_screens.py                      # backend from .env
    .venv\\Scripts\\python scripts\\capture_screens.py --backend simulated  # no GitHub issues
    .venv\\Scripts\\python scripts\\capture_screens.py --first 1            # retake 01 only

The app reads .env as usual, so with TICKET_BACKEND=github the ticket and the escalation each
file a real issue in the private tickets repo (two per run). A run makes four model calls,
about $0.05.
"""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import Browser, Page, Playwright, expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
VIEWPORT = {"width": 1440, "height": 900}
QUESTION = "I can't connect to the SJSU VPN off campus."
TICKET_FORM = {"Device": "Windows 11 laptop", "Location": "Off campus, home Wi-Fi",
               "Steps tried": "Restarted the laptop and reinstalled the VPN client"}
SECURITY = "I got a Duo push I didn't start and I approved it by mistake."
ANSWER_TIMEOUT = 90_000  # ms; a Knowledge answer takes 5 to 10 s, a cold start longer


def launch_browser(p: Playwright) -> Browser:
    # Bundled Chromium first; Edge is the fallback on PCs where Smart App Control
    # blocks the unsigned bundled browser (see docs/decisions.md).
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_app(port: int, backend: str | None, log_path: Path) -> subprocess.Popen:
    env = dict(os.environ)
    if backend == "simulated":
        # Set directly so .env can't override them; the token stays blank for this server.
        env.update(TICKET_BACKEND="simulated", GITHUB_TOKEN="",
                   SIMULATED_TICKETS_PATH=str(Path(tempfile.gettempdir()) / "techassist-shots.json"))
    command = [sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(port),
               "--server.headless", "true", "--browser.gatherUsageStats", "false"]
    log = log_path.open("w", encoding="utf-8")
    return subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)


def wait_until_healthy(url: str, server: subprocess.Popen, seconds: float = 60) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError("The app stopped while starting; see the log it printed.")
        try:
            if httpx.get(f"{url}/_stcore/health", timeout=2).text.strip() == "ok":
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"The app didn't answer at {url} within {seconds:.0f} s.")


def settle(page: Page, seconds: float = 1.5) -> None:
    """Let Streamlit finish its rerun and the fonts load before a screenshot."""
    expect(page.get_by_test_id("stStatusWidget")).to_be_hidden(timeout=ANSWER_TIMEOUT)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(seconds * 1000)


def scroll_to(page: Page, locator, block: str = "start") -> None:
    locator.evaluate(f"e => e.scrollIntoView({{block: '{block}'}})")
    page.wait_for_timeout(400)


# The notice and the chat input are pinned over the foot of the chat (st.bottom), so
# "bottom of the window" for a message is the top of that bar, not the viewport's edge.
LIFT_ABOVE_BAR = """([el, gap]) => {
  let box = el.parentElement;
  while (box && !(box.scrollHeight > box.clientHeight
                  && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
  const bar = document.querySelector('[data-testid="stBottom"]');
  const limit = bar ? bar.getBoundingClientRect().top : window.innerHeight;
  (box || document.scrollingElement).scrollBy(0, el.getBoundingClientRect().bottom - (limit - gap));
}"""


def lift_above_bar(page: Page, locator, gap: int = 24) -> None:
    """Scroll the chat so this element ends just above the pinned notice and input."""
    page.evaluate(LIFT_ABOVE_BAR, [locator.element_handle(), gap])
    page.wait_for_timeout(400)


def park_mouse(page: Page) -> None:
    # Hovering the sidebar shows its collapse arrow; keep the pointer in the empty margin.
    page.mouse.move(VIEWPORT["width"] - 40, 40)


class Enough(Exception):
    """Raised once --first N screenshots are saved, so a retake files no extra tickets."""


SAVED: list[str] = []
LIMIT = 6


def saved(name: str) -> None:
    SAVED.append(name)
    print(f"saved docs/screenshots/{name}", flush=True)
    if len(SAVED) >= LIMIT:
        raise Enough


def shoot_sidebar(page: Page, name: str) -> None:
    """The whole sidebar: after an escalation it runs past 900 px, so the window is made
    tall enough for one picture of it (MCP tools and backend included), then restored."""
    height = page.get_by_test_id("stSidebarContent").evaluate("e => e.scrollHeight")
    page.set_viewport_size({"width": VIEWPORT["width"], "height": max(VIEWPORT["height"], height)})
    settle(page, 0.8)
    park_mouse(page)
    page.get_by_test_id("stSidebar").screenshot(path=str(SHOTS / name))
    page.set_viewport_size(VIEWPORT)
    saved(name)


def send(page: Page, text: str) -> None:
    box = page.get_by_placeholder("Describe your problem…")
    box.fill(text)
    box.press("Enter")


def shoot(page: Page, name: str) -> None:
    park_mouse(page)
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / name))
    saved(name)


def capture(page: Page, url: str) -> None:
    messages = page.get_by_test_id("stChatMessage")

    page.goto(url)
    # The first run starts the MCP server to list its tools before the chat renders, and
    # the status widget isn't on the page yet, so wait for the last things drawn instead.
    sidebar = page.get_by_test_id("stSidebar")
    expect(sidebar.get_by_text("Model", exact=True)).to_be_visible(timeout=90_000)
    expect(page.get_by_role("button", name="Adobe says I don't have access.")).to_be_visible(
        timeout=90_000)
    settle(page)
    shoot(page, "01-welcome.png")

    send(page, QUESTION)
    expect(page.get_by_role("button", name="That fixed it")).to_be_visible(timeout=ANSWER_TIMEOUT)
    settle(page)
    scroll_to(page, messages.nth(-2))  # the student's question at the top
    shoot(page, "02-question-answer.png")
    # The sources card with the buttons under it (That fixed it, Try again, Create ticket).
    lift_above_bar(page, page.get_by_role("button", name="Create ticket"))
    shoot(page, "03-sources.png")

    page.get_by_role("button", name="Create ticket").click()
    expect(page.get_by_text("Check your ticket before it's sent")).to_be_visible(
        timeout=ANSWER_TIMEOUT)
    settle(page, 0.5)
    for label, value in TICKET_FORM.items():
        field = page.get_by_label(label, exact=True)
        if not field.input_value().strip():
            field.fill(value)
    submit = page.get_by_role("button", name="Submit ticket")
    expect(submit).to_be_enabled(timeout=10_000)  # the fields commit 250 ms after typing
    submit.click()
    card = page.locator(".ta-card", has_text="created").last
    expect(card).to_be_visible(timeout=ANSWER_TIMEOUT)
    settle(page)
    scroll_to(page, messages.last)
    shoot(page, "04-ticket-created.png")

    page.get_by_role("button", name="New conversation").click()
    settle(page, 0.5)
    send(page, SECURITY)
    expect(page.get_by_role("button", name="Check status")).to_be_visible(timeout=ANSWER_TIMEOUT)
    settle(page)
    scroll_to(page, messages.nth(-2))
    # End the picture on the sources card, so the window's edge doesn't cut the ticket
    # card's heading in half; the sidebar shows that ticket.
    lift_above_bar(page, messages.last.locator(".ta-card").first, gap=6)
    shoot(page, "05-escalation.png")
    shoot_sidebar(page, "06-agent-trace.png")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture the report screenshots.")
    parser.add_argument("--backend", choices=["simulated"],
                        help="use the simulated ticket backend whatever .env says")
    parser.add_argument("--first", type=int, default=6, metavar="N",
                        help="stop after the first N screenshots (1 retakes only the welcome)")
    args = parser.parse_args(argv)
    global LIMIT
    LIMIT = args.first

    SHOTS.mkdir(parents=True, exist_ok=True)
    port = free_port()
    url = f"http://localhost:{port}"
    log_path = Path(tempfile.gettempdir()) / "techassist-capture.log"
    server = start_app(port, args.backend, log_path)
    try:
        wait_until_healthy(url, server)
        with sync_playwright() as p:
            browser = launch_browser(p)
            page = browser.new_page(viewport=VIEWPORT, device_scale_factor=2)
            try:
                capture(page, url)
            except Enough:
                pass
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=20)
    print(f"Done. App log: {log_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
