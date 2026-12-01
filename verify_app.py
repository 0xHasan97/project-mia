"""Verify Mia app renders correctly (domcontentloaded — ASGI ws keeps network busy).

Also drives the injected chat-box pill in a real browser:

* every control is present,
* the page contains no mojibake (double-encoded UTF-8),
* the skills menu switches to the Skills mode,
* the sidebar popover switches back to Chat,
* the microphone of the chat bar records.

Run:  .venv\\Scripts\\python.exe verify_app.py
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8501"

FAILS: list[str] = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def pill_visible(page):
    return page.evaluate(
        "() => { const el = document.getElementById('mia-pill');"
        "return !!el && getComputedStyle(el).display !== 'none'; }")


def body_text(page):
    return page.evaluate("() => document.body.innerText")


def switch_from_sidebar(page, label):
    """Open the sidebar category popover and click the ``label`` entry.

    The second lookup matches on the *end* of the button text, so the
    popover trigger itself ("💬 Talk") is not clicked again.
    """
    page.evaluate(
        """(needle) => {
            const b = [...document.querySelectorAll('[data-testid="stSidebar"] button')]
                .find(x => (x.textContent || '').includes(needle));
            if (b) b.click();
        }""", label)
    page.wait_for_timeout(900)
    page.evaluate(
        """(needle) => {
            const b = [...document.querySelectorAll('button')]
                .find(x => (x.textContent || '').trim().endsWith(needle));
            if (b) b.click();
        }""", label)
    page.wait_for_timeout(4500)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--use-fake-ui-for-media-stream",
                  "--use-fake-device-for-media-stream",
                  "--autoplay-policy=no-user-gesture-required"])
        context = browser.new_context(viewport={"width": 1400, "height": 900},
                                      permissions=["microphone"])
        page = context.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)

        title = page.title()
        mia_skills = page.evaluate("() => !!document.querySelector('#mia-skills')")
        root_children = page.evaluate(
            "() => { const r = document.getElementById('root'); return r ? r.children.length : -1; }"
        )

        print(f"title: {title}")
        print(f"mia-skills present: {mia_skills}")
        print(f"root has children: {root_children}")

        assert title == "Mia", f"Expected title 'Mia', got '{title}'"
        assert mia_skills, "#mia-skills not found"
        assert root_children > 0, "root has no children — JS did not render"

        print("\n── chat-box pill ──")
        for control in ["mia-pill", "mia-input", "mia-plus", "mia-think",
                        "mia-search", "mia-skills", "mia-speed", "mia-mic",
                        "mia-submit"]:
            check(f"control #{control}",
                  page.evaluate(f"!!document.getElementById('{control}')"))

        mojibake = [m for m in ("\u00f0\u0178", "\u00e2\u20ac", "\u00e2\u0153")
                    if m in body_text(page)]
        check("no mojibake in the page", not mojibake, str(mojibake))

        # Skills menu -> Manage Skills
        page.click("#mia-skills")
        page.wait_for_timeout(500)
        page.evaluate(
            """() => {
                const item = [...document.querySelectorAll('#mia-skills-menu .item')]
                    .find(e => e.dataset.skillsAction === 'manage');
                if (item) item.click();
            }""")
        page.wait_for_timeout(4500)
        check("skills menu switches to the Skills mode",
              "Skills" in body_text(page) and not pill_visible(page))

        # Back to Chat through the sidebar popover
        switch_from_sidebar(page, "Talk")
        switch_from_sidebar(page, "Chat")
        check("the sidebar switches back to Chat", pill_visible(page))

        # The microphone dictates - it does not open a page any more
        # (the wake word and the voice page are gone).
        if pill_visible(page):
            page.click("#mia-mic")
            page.wait_for_timeout(2500)
            recording = page.evaluate(
                """() => {
                    const b = document.getElementById('mia-mic');
                    return b ? b.classList.contains('rec') : false;
                }""")
            check("the microphone starts recording", recording)
            page.click("#mia-mic")
            page.wait_for_timeout(3000)
            stopped = page.evaluate(
                """() => {
                    const b = document.getElementById('mia-mic');
                    return b ? !b.classList.contains('rec') : true;
                }""")
            check("the microphone stops again", stopped)
            check("the chat box is still there", pill_visible(page))

        browser.close()

    print()
    if FAILS:
        print(f"FAILED: {', '.join(FAILS)}")
        sys.exit(1)
    print("✅ Mia app is serving and rendering correctly")


if __name__ == "__main__":
    main()
