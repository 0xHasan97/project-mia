"""The new capabilities - in a real browser.

Everything that came with the tiers is measured here: the knowledge of
the files, the memory of the chats, the team, the dictation, the drop
of a file and the light theme.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.e2e_util import new_chat, open_mode, body_text  # noqa: E402

BASE = "http://localhost:8501"
SHOTS = ROOT / "tmp"

fails: list[str] = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def _say(page, text, wait=26000):
    page.evaluate(
        """(t) => {
            const ta = document.getElementById('mia-input');
            ta.focus();
            ta.value = t;
            ta.dispatchEvent(new Event('input', {bubbles: true}));
        }""", text)
    page.evaluate("() => document.getElementById('mia-submit').click()")
    page.wait_for_timeout(wait)


def _last_answer(page):
    return page.evaluate(
        """() => {
            const m = [...document.querySelectorAll(
                '[data-testid="stChatMessage"]')];
            const last = m[m.length - 1];
            return (last ? (last.innerText || '') : '').replace(/\\s+/g, ' ');
        }""")


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    print("=== the new capabilities ===")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required",
        ])
        context = browser.new_context(viewport={"width": 1440, "height": 950},
                                      permissions=["microphone"])
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.goto(BASE, wait_until="load", timeout=60000)
        page.wait_for_timeout(7000)

        # ---- 1. a file that is dropped on the chat ----
        new_chat(page)
        page.evaluate(
            """() => {
                const pill = document.getElementById('mia-pill');
                const dt = new DataTransfer();
                dt.items.add(new File(
                    ['The gate code of the lab is 5150.'],
                    'lab.txt', {type: 'text/plain'}));
                pill.dispatchEvent(new DragEvent('drop',
                    {dataTransfer: dt, bubbles: true, cancelable: true}));
            }""")
        page.wait_for_timeout(5000)
        check("a dropped file is attached",
              page.evaluate(
                  """() => {
                      const t = document.getElementById('mia-toast');
                      return !!t && t.innerText.includes('attached');
                  }"""))

        # ---- 2. Mia answers from the file, and says where it came from ----
        _say(page, "What is the gate code of the lab?")
        answer = _last_answer(page)
        check("the answer uses the file", "5150" in answer, answer[:90])
        check("the answer points at the source",
              page.evaluate(
                  """() => document.querySelectorAll('.mia-sources').length > 0"""))
        check("the answer says which model answered",
              page.evaluate(
                  """() => document.querySelectorAll(
                      '.mia-answer-meta').length > 0"""))

        # ---- 3. she remembers the old chats ----
        _say(page, "My favourite colour is turquoise. Remember that.")
        new_chat(page)
        page.wait_for_timeout(2000)
        _say(page, "What is my favourite colour?")
        answer = _last_answer(page)
        check("Mia remembers an old chat", "turquoise" in answer.lower(),
              answer[:90])

        # ---- 4. the team works on the question ----
        _say(page, "/team what is the difference between a list and a tuple "
                   "in python?", wait=75000)
        answer = _last_answer(page)
        check("the team answers",
              "list" in answer.lower() and "tuple" in answer.lower(),
              answer[:90])

        # ---- 5. the microphone dictates ----
        page.evaluate("() => document.getElementById('mia-mic').click()")
        page.wait_for_timeout(2500)
        check("the microphone records",
              page.evaluate(
                  """() => document.getElementById('mia-mic')
                      .classList.contains('rec')"""))
        page.evaluate("() => document.getElementById('mia-mic').click()")
        page.wait_for_timeout(6000)
        check("what was said is written down (or the key is missing)",
              page.evaluate(
                  """() => {
                      const t = document.getElementById('mia-toast');
                      const v = document.getElementById('mia-input').value;
                      return (!!t && t.innerText.length > 0) || v.length > 0;
                  }"""))

        # ---- 6. the light theme ----
        open_mode(page, "⚙️  Settings", "Settings")
        page.wait_for_timeout(3000)
        page.evaluate(
            """() => {
                const t = [...document.querySelectorAll(
                    '[data-testid="stTab"]')].find(x => x.innerText
                        .includes('Style'));
                if (t) t.click();
            }""")
        page.wait_for_timeout(2500)
        before = page.evaluate(
            """() => getComputedStyle(document.querySelector(
                '[data-testid="stSidebar"]')).backgroundColor""")
        check("the light theme is a choice",
              "Light theme" in body_text(page), before)
        page.evaluate(
            """() => {
                const l = [...document.querySelectorAll('label')].find(x =>
                    x.innerText.includes('Light theme'));
                if (l) { const cb = l.querySelector('input');
                         if (cb) { cb.click(); } }
            }""")
        page.wait_for_timeout(5000)
        after = page.evaluate(
            """() => getComputedStyle(document.querySelector(
                '[data-testid="stSidebar"]')).backgroundColor""")
        check("the light theme works", after != before, f"{before} -> {after}")
        page.screenshot(path=str(SHOTS / "light_theme.png"))
        # back to dark
        page.evaluate(
            """() => {
                const l = [...document.querySelectorAll('label')].find(x =>
                    x.innerText.includes('Light theme'));
                if (l) { const cb = l.querySelector('input');
                         if (cb) { cb.click(); } }
            }""")
        page.wait_for_timeout(4000)

        browser.close()

    print()
    if errors:
        print("  the page had JavaScript errors:")
        for e in errors[:5]:
            print("   ", e[:200])
    if fails:
        print(f"FAILED: {len(fails)}")
        for f in fails:
            print("   -", f)
        return 1
    print("every new capability works")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
