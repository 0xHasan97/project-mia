"""How fast is Mia? — the real times in a real browser.

The time is measured the way a person notices it: from the click to
the moment the page is really there.

    .venv\\Scripts\\python.exe tests\\e2e_perf.py
"""

import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

URL = "http://localhost:8501"

#: The pages that are measured: the name, the category it hides behind
#: and a text that only the page itself shows.
PAGES = [
    ("✎  Chat", "Talk", "chat"),
    ("📊  Insights", "Analyze", "insights"),
    ("👤  Look", None, "look"),
    ("⚙️  Settings", None, "settings"),
    ("🧰  Skills", None, "skills"),
    ("📄  Library", "Analyze", "library"),
]


def _click(page, needle, exact=True):
    return page.evaluate(
        """([needle, exact]) => {
            const b = [...document.querySelectorAll('button')].find(x => {
                const t = (x.textContent || '').trim();
                return exact ? t.endsWith(needle) : t.includes(needle);
            });
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""", [needle, exact])


def _has(page, text):
    """Is the page with this id there?"""
    return page.evaluate(
        """([needle]) => !!document.querySelector('#mia-page-' + needle)""",
        [text])


def measure(page, name, category, marker):
    """Open a page; return the seconds until the page is really there."""
    if category:
        _click(page, category, exact=False)
        page.wait_for_timeout(700)
    if not _click(page, name):
        return None
    start = time.perf_counter()
    deadline = time.perf_counter() + 30
    while time.perf_counter() < deadline:
        if _has(page, marker):
            return time.perf_counter() - start
        page.wait_for_timeout(25)
    return None


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        # ---- the cold start ------------------------------------------
        start = time.perf_counter()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        deadline = time.perf_counter() + 60
        while time.perf_counter() < deadline:
            if _has(page, "chat"):
                break
            page.wait_for_timeout(50)
        cold = time.perf_counter() - start
        print(f"cold start (browser -> Mia is there): {cold * 1000:.0f} ms")
        page.wait_for_timeout(2000)

        # ---- every page ----------------------------------------------
        # The first round is the cold one - the browser is still busy
        # with the fonts and three.js.  The second round shows the
        # time of a page that is really warm.
        for round_no in (1, 2):
            print(f"  round {round_no}:")
            results = []
            for name, category, marker in PAGES:
                # One measurement per page: the second click on the
                # page that is already open does not start a new run.
                t = measure(page, name, category, marker)
                if t is None:
                    print(f"    {name:<20} could not be measured")
                    continue
                results.append(t)
                print(f"    {name:<20} {t * 1000:6.0f} ms")
            if results:
                print(f"    average: {statistics.mean(results) * 1000:.0f} ms")

        browser.close()

    if results:
        print()
        print(f"Average over all pages: "
              f"{statistics.mean(results) * 1000:.0f} ms")
        return 0
    print("no page could be measured")
    return 1


if __name__ == "__main__":
    sys.exit(main())
