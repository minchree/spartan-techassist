"""Export docs/wireframes/wireframes.html to PNGs for the report and slides (UX evidence).

Writes the whole sheet to docs/wireframes/wireframes.png and each frame to
docs/wireframes/<screen>.png. Run: .venv\\Scripts\\python scripts/export_wireframes.py
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WIREFRAMES = ROOT / "docs" / "wireframes"
SCREENS = ["welcome", "answer", "sources", "ticket-confirm", "ticket", "escalation"]


def launch_browser(p: Playwright) -> Browser:
    # Bundled Chromium first; Edge is the fallback on PCs where Smart App Control
    # blocks the unsigned bundled browser (see docs/decisions.md).
    try:
        return p.chromium.launch()
    except Exception:
        return p.chromium.launch(channel="msedge")


def main() -> None:
    with sync_playwright() as p:
        browser = launch_browser(p)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page.goto((WIREFRAMES / "wireframes.html").as_uri())
        page.wait_for_load_state("networkidle")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(WIREFRAMES / "wireframes.png"), full_page=True)
        for screen in SCREENS:
            page.locator(f"#{screen} .frame").screenshot(path=str(WIREFRAMES / f"{screen}.png"))
        browser.close()
    print(f"Wrote wireframes.png and {len(SCREENS)} frame PNGs to {WIREFRAMES}")


if __name__ == "__main__":
    main()
