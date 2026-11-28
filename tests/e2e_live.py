"""End-to-end browser test against the running app.

Goes further than the smoke test in ``verify_app.py``:

* sends a real message through the chat box and waits for the answer
  (this hits the live model),
* switches to *every* mode in the sidebar and checks that the page
  really changed, renders no Streamlit exception and is not blank,
* opens the settings page,
* fails if the server log contains a traceback.

Run (the server must be up):

    .venv\\Scripts\\python.exe mia_app.py
    .venv\\Scripts\\python.exe tests\\e2e_live.py
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8501"
LOG = "logs/verify_server.log"

FAILS: list = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""),
          flush=True)
    if not ok:
        FAILS.append(name)


def body_text(page):
    return page.evaluate("() => document.body.innerText")


def exception_text(page):
    """Streamlit renders uncaught errors as an expander with a traceback."""
    return page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll('[data-testid="stException"]')
                .forEach(e => out.push(e.innerText));
            document.querySelectorAll('details').forEach(d => {
                const t = (d.innerText || '');
                if (t.includes('Traceback (most recent call last)')) out.push(t);
            });
            return out.join('\\n---\\n');
        }""")


def _click_button(page, needle, exact_end=False):
    """Click a button whose text contains (or ends with) ``needle``."""
    return page.evaluate(
        """([needle, exact_end]) => {
            const btns = [...document.querySelectorAll('button')];
            const b = btns.find(x => {
                const t = (x.textContent || '').trim();
                return exact_end ? t.endsWith(needle) : t.includes(needle);
            });
            if (b) { b.scrollIntoView(); b.click(); return true; }
            return false;
        }""", [needle, exact_end])


def _has_button(page, needle, exact_end=False):
    return page.evaluate(
        """([needle, exact_end]) => [...document.querySelectorAll('button')].some(x => {
            const t = (x.textContent || '').trim();
            return exact_end ? t.endsWith(needle) : t.includes(needle);
        })""", [needle, exact_end])


def switch_mode(page, mode, category=None):
    """Switch to ``mode`` and return the new page text (None on failure)."""
    if category:
        # The popover toggles: make sure it ends up open.
        for _ in range(3):
            if not _has_button(page, mode, exact_end=True):
                _click_button(page, category)
                page.wait_for_timeout(900)
            else:
                break
    if not _has_button(page, mode, exact_end=True):
        _click_button(page, mode, exact_end=True)
        page.wait_for_timeout(1200)
    if not _click_button(page, mode, exact_end=True):
        return None
    page.wait_for_timeout(3500)
    return body_text(page)


def main():
    from ui.sidebar import CATEGORIES, PINNED

    entries = []           # (mode label, category label or None)
    for cat in CATEGORIES.values():
        for m in cat["modes"]:
            entries.append((m, cat["label"]))
    for m in PINNED:
        entries.append((m, None))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1500, "height": 1000})
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)

        # ----------------------------------------------------------
        # 1. live chat round trip
        # ----------------------------------------------------------
        print("\n-- live chat --")
        page.wait_for_selector("#mia-input", timeout=20000)
        marker = f"ping-{int(time.time())}"
        page.fill("#mia-input", f"Reply with exactly: {marker}")
        page.click("#mia-submit")
        page.wait_for_timeout(2000)

        answered = False
        for _ in range(45):              # up to ~90 s
            if marker in body_text(page):
                answered = True
                break
            if exception_text(page).strip():
                break
            page.wait_for_timeout(2000)
        check("the model answered in the chat box", answered,
              "" if answered else body_text(page)[-200:].replace("\n", " "))
        check("no exception while chatting", not exception_text(page).strip(),
              exception_text(page)[:200])

        # ----------------------------------------------------------
        # 2. every mode really renders
        # ----------------------------------------------------------
        print(f"\n-- {len(entries)} modes --")
        broken, unchanged = [], []
        chat_text = body_text(page)
        for mode, category in entries:
            before = body_text(page)
            text = switch_mode(page, mode, category)
            if text is None:
                broken.append((mode, "the mode button was not found"))
                continue
            err = exception_text(page)
            if err.strip():
                broken.append((mode, err.strip()[:140]))
            elif len(text.strip()) < 40:
                broken.append((mode, "blank page"))
            elif text.strip() == before.strip():
                unchanged.append(mode)
        check(f"all {len(entries)} modes open without an exception",
              not broken, str(broken[:4]))
        check("every mode actually changes the page", not unchanged,
              str(unchanged[:4]))

        # ----------------------------------------------------------
        # 3. back to chat, then settings
        # ----------------------------------------------------------
        print("\n-- settings --")
        switch_mode(page, entries[0][0], entries[0][1])
        text = switch_mode(page, "⚙️  Settings", None)
        check("the settings page opens", text is not None and "Settings" in text)
        check("settings renders without an exception",
              not exception_text(page).strip(), exception_text(page)[:200])

        browser.close()

    # ------------------------------------------------------------------
    # 4. the server log must be clean - when there is one. A server
    #    started by hand (Run Mia.bat) writes to the console instead.
    # ------------------------------------------------------------------
    print("\n-- server log --")
    log_path = Path(LOG)
    if log_path.exists():
        log = log_path.read_text(encoding="utf-8", errors="replace")
        offenders = [m for m in ("Traceback (most recent call last)",
                                 "Unhandled exception", "AttributeError",
                                 "KeyError", "ImportError", "StreamlitAPIException")
                     if m in log]
        check("the server log has no tracebacks", not offenders, str(offenders))
    else:
        print("  [SKIP] no server log (the server was started by hand)")

    print()
    if FAILS:
        print(f"FAILED: {', '.join(FAILS)}")
        sys.exit(1)
    print("OK end-to-end: live chat answered, every mode renders, log clean")


if __name__ == "__main__":
    main()
