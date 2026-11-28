"""Walk through every page of Mia and look for trouble.

For every page: an exception of Streamlit, a red box, a broken
layout (the app must fill the window) and a mistake in the browser
console.  It also saves a picture of every page, so the glass can be
looked at.

Run:  .venv\\Scripts\\python.exe tests\\e2e_sweep.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.e2e_util import open_mode  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tmp" / "sweep"

#: The pages of Mia - the four popovers and the pinned ones.
PAGES = [
    "Chat", "Live Call", "DeepSearch",
    "Imagine", "Image Compare", "Canvas", "Prompts", "Puter",
    "Library", "Screen", "Camera", "Reverse Engineer", "Insights",
    "Projects", "Automations", "Look",
    "Integrations", "Memory", "Settings", "Plugins", "Skills",
]


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    checked = 0

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text)
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        page.goto("http://localhost:8501", wait_until="domcontentloaded")
        page.wait_for_timeout(14000)

        for name in PAGES:
            errors.clear()
            opened = open_mode(page, name, wait=4000)
            if not opened:
                problems.append(f"{name}: the page could not be opened")
                continue
            checked += 1

            state = page.evaluate(
                """() => {
                    const app = document.querySelector('.stApp');
                    const r = app ? app.getBoundingClientRect() : null;
                    const text = document.body.innerText;
                    return {
                        height: r ? Math.round(r.height) : 0,
                        exceptions: document.querySelectorAll(
                            '[data-testid="stException"]').length,
                        alerts: document.querySelectorAll(
                            '[data-testid="stAlertContainer"]').length,
                        failed: [...document.querySelectorAll(
                            '[data-testid="stAlertContainer"]')]
                            .filter(a => /error|failed|exception/i.test(
                                a.innerText)).length,
                        glass: (() => {
                            let n = 0;
                            for (const ss of document.styleSheets) {
                                try { for (const r of ss.cssRules)
                                    if (r.cssText &&
                                        r.cssText.includes('mia-drift-a')) n++;
                                } catch (e) {}
                            }
                            return n;
                        })(),
                        empty: text.trim().length < 40,
                    };
                }""")

            if state["height"] < 400:
                problems.append(f"{name}: the app is only {state['height']} px high")
            if state["exceptions"]:
                problems.append(f"{name}: {state['exceptions']} Streamlit exception(s)")
            if state["failed"]:
                problems.append(f"{name}: a red error box is on the page")
            if state["empty"]:
                problems.append(f"{name}: the page is empty")
            if not state["glass"]:
                problems.append(f"{name}: the glass is missing")
            if errors:
                problems.append(f"{name}: the console says {errors[:2]}")

            shot = SHOTS / (name.replace(" ", "_").replace("/", "-") + ".png")
            try:
                page.screenshot(path=str(shot))
            except Exception as e:  # noqa: BLE001
                problems.append(f"{name}: no picture ({e})")

            print(f"  [ OK ] {name:<20} height={state['height']:<5} "
                  f"glass={state['glass']} exceptions={state['exceptions']} "
                  f"errors={len(errors)}")

        browser.close()

    print()
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print(f"   [FAIL] {p}")
        return 1
    print(f"OK all {checked} pages are clean - no exception, no error, "
          f"the glass is everywhere")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
