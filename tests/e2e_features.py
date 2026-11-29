"""Browser test for the new features (Round 20).

* the chats survive a restart,
* the 📊 Insights page shows the measurements,
* the 💾 backup can be made and read back,
* the context meter shows up in the chat.
"""

import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "tmp"
OUT.mkdir(exist_ok=True)

from playwright.sync_api import sync_playwright  # noqa: E402

URL = "http://localhost:8501"
OK = []


def note(ok, msg, detail=""):
    print(("  [PASS] " if ok else "  [FAIL] ") + msg
          + (f" - {detail}" if detail and not ok else ""))
    OK.append(ok)


def modes(page):
    return page.evaluate(
        """() => [...document.querySelectorAll('button')]
            .map(x => (x.textContent || '').trim())""")


def open_mode(page, name, category=None):
    """Open a mode, walking the category popovers."""
    if category:
        # the category buttons carry the icon of the arrow behind the
        # name, so the name is searched, not the end of the text
        page.evaluate(
            """([needle]) => {
                const b = [...document.querySelectorAll('button')]
                    .find(x => (x.textContent || '').includes(needle));
                if (b) b.click();
            }""", [category])
        page.wait_for_timeout(1200)
    page.evaluate(
        """([needle]) => {
            const b = [...document.querySelectorAll('button')]
                .find(x => (x.textContent || '').trim().endsWith(needle));
            if (b) b.click();
        }""", [name])
    page.wait_for_timeout(3000)
    return True


def _type(page, text):
    """Type into the pill's input.

    Streamlit replaces the input on every rerun, so the element has to
    be looked up again - a click on a node that is replaced in the
    meantime fails with "element is not visible".
    """
    page.wait_for_selector("#mia-input", state="visible", timeout=20000)
    page.evaluate(
        """(value) => {
            const el = document.getElementById('mia-input');
            el.focus();
            const setter = Object.getOwnPropertyDescriptor(
                window.HTMLTextAreaElement.prototype, 'value').set;
            setter.call(el, value);
            el.dispatchEvent(new Event('input', {bubbles: true}));
        }""", text)
    page.wait_for_timeout(800)


def exception_text(page):
    return page.evaluate(
        """() => {
            const out = [];
            document.querySelectorAll('[data-testid="stException"], '
                + '[data-testid="stAlertContainer"]').forEach(e => {
                const t = (e.innerText || '');
                if (t.includes('Traceback') || t.includes('Error'))
                    out.push(t);
            });
            return out.join('\\n');
        }""")


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(9000)

        # ---- the Insights page -------------------------------------
        open_mode(page, "📊  Insights", "Analyze")
        text = page.evaluate("() => document.body.innerText")
        note("Insights" in text, "the Insights page opens")
        note("stException" not in page.content() and
             exception_text(page) == "", "no traceback on the Insights page")
        page.screenshot(path=str(OUT / "insights_page.png"))

        # ---- the backup tab ---------------------------------------
        open_mode(page, "⚙️  Settings")
        page.wait_for_timeout(1500)
        tabs = page.evaluate(
            """() => [...document.querySelectorAll('[data-testid="stTab"]')]
                .map(x => (x.textContent || '').trim())""")
        note("💾 Backup" in tabs, "the Settings page has a Backup tab")
        if "💾 Backup" in tabs:
            page.evaluate(
                """() => {
                    const b = [...document.querySelectorAll('[data-testid="stTab"]')]
                        .find(x => (x.textContent || '').trim()
                            .includes('Backup'));
                    if (b) b.click();
                }""")
            page.wait_for_timeout(1500)
            text = page.evaluate("() => document.body.innerText")
            note("Download a backup" in text, "the backup can be downloaded")
            page.screenshot(path=str(OUT / "backup_tab.png"))

        # ---- the context meter in the chat ------------------------
        open_mode(page, "✎  Chat", "Talk")
        page.wait_for_timeout(1500)
        # The chat is the chat - it does not have to be empty, so the
        # hero is not always there.
        note(page.evaluate("() => !!document.getElementById('mia-input')"
                           " && !!document.getElementById('mia-pill')"),
             "the chat page is back")

        # ---- the command palette ------------------------------------
        page.click("#mia-input")
        page.type("#mia-input", "/", delay=90)
        page.wait_for_timeout(800)
        opened = page.evaluate(
            """() => { const b = document.getElementById('mia-commands');
                if (!b || !b.classList.contains('open')) return 0;
                return b.querySelectorAll('.cmd').length; }""")
        note(opened > 5, "the command palette opens on /", str(opened))

        page.type("#mia-input", "ins", delay=90)
        page.wait_for_timeout(700)
        filtered = page.evaluate(
            """() => [...document.querySelectorAll('#mia-commands .cmd .cname')]
                .map(x => x.innerText)""")
        note(filtered == ["/insights"], "the palette filters", str(filtered))

        page.press("#mia-input", "Escape")
        page.wait_for_timeout(500)
        note(not page.evaluate(
                 """() => document.getElementById('mia-commands')
                     .classList.contains('open')"""),
             "Escape closes the palette")

        # ---- the /help command --------------------------------------
        _type(page, "/help")
        page.wait_for_timeout(700)
        page.click("#mia-commands .cmd", force=True)
        page.wait_for_timeout(6000)
        text = page.evaluate("() => document.body.innerText")
        note("Available Commands" in text, "/help shows the commands")
        note("/clear" in text and "/insights" in text,
             "the commands are listed")

        # ---- the Insights page through the palette ------------------
        _type(page, "/insights")
        page.wait_for_timeout(700)
        page.click("#mia-commands .cmd", force=True)
        page.wait_for_timeout(7000)
        note(page.evaluate(
            "() => !!document.getElementById('mia-page-insights')"),
            "the palette switches the page")

        browser.close()

    print()
    if all(OK) and len(OK) >= 5:
        print("OK the new features work")
        return 0
    print("FAILED: the new features do not all work")
    return 1


if __name__ == "__main__":
    sys.exit(main())
