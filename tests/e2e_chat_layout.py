"""The layout of the chat - the alignment and the small icons.

This is measured in a real browser: where the messages stand, how wide
the chat bar is, and whether the chat slides under the bar.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.e2e_util import new_chat  # noqa: E402

BASE = "http://localhost:8501"
SHOTS = ROOT / "tmp"

fails: list[str] = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def _say(page, text, wait=11000):
    page.evaluate(
        """(t) => {
            const ta = document.getElementById('mia-input');
            ta.focus();
            ta.value = t;
            ta.dispatchEvent(new Event('input', {bubbles: true}));
        }""", text)
    page.evaluate("() => document.getElementById('mia-submit').click()")
    page.wait_for_timeout(wait)


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    print("=== the layout of the chat ===")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required",
        ])
        page = browser.new_page(viewport={"width": 1440, "height": 950})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="load", timeout=60000)
        page.wait_for_timeout(6000)

        new_chat(page)
        _say(page, "Hello Mia, tell me one short thing.")

        # ---- where do the messages stand? ----
        boxes = page.evaluate(
            """() => {
                const out = {};
                const user = document.querySelector(
                    '[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])');
                const bot = document.querySelector(
                    '[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"])');
                const r = (el) => {
                    if (!el) return null;
                    const b = el.getBoundingClientRect();
                    return {x: Math.round(b.x), right: Math.round(b.right),
                            w: Math.round(b.width)};
                };
                out.user = r(user);
                out.userText = r(user && user.querySelector(
                    '[data-testid="stChatMessageContent"]'));
                out.bot = r(bot);
                out.botText = r(bot && bot.querySelector(
                    '[data-testid="stChatMessageContent"]'));
                out.pill = r(document.getElementById('mia-pill'));
                out.column = r(document.querySelector('.block-container'));
                return out;
            }""")

        check("the message of the user is on the right",
              bool(boxes["userText"]) and boxes["userText"]["x"] > 700,
              str(boxes["userText"]))
        check("the answer of Mia is on the left",
              bool(boxes["botText"]) and boxes["botText"]["x"] < 500,
              str(boxes["botText"]))
        check("the bubble hugs the text",
              bool(boxes["userText"]) and boxes["userText"]["w"] < 600,
              str(boxes["userText"]))

        # ---- the small icons under the answer ----
        icons = page.evaluate(
            """() => {
                const rows = [...document.querySelectorAll(
                    '[class*="st-key-mia_actions_assistant"]')];
                if (!rows.length) return {n: 0};
                const row = rows[rows.length - 1];
                // One button per element - Streamlit wraps every
                // button in a tooltip that holds a second one.
                const items = [...row.children]
                    .filter(c => c.getAttribute('data-testid')
                                 === 'stElementContainer')
                    .map(c => c.querySelector('button'))
                    .filter(b => b && b.getBoundingClientRect().width > 0);
                return {
                    n: items.length,
                    icons: items.map(b => {
                        const r = b.getBoundingClientRect();
                        const t = (b.innerText || b.textContent || '').trim();
                        return {name: t.slice(0, 40), x: Math.round(r.x),
                                y: Math.round(r.y), w: Math.round(r.width)};
                    }),
                };
            }""")
        check("the answer has six small icons", icons.get("n") == 6,
              str(icons.get("n")))
        names = " ".join(i["name"] for i in icons.get("icons", []))
        for what, name in (("read aloud", "volume_up"), ("copy", "content_copy"),
                           ("like", "thumb_up"), ("dislike", "thumb_down"),
                           ("share", "share"), ("regenerate", "refresh")):
            check(f"there is a {what} icon", name in names, names[:120])
        ys = [i["y"] for i in icons.get("icons", [])]
        check("the icons stand in one row",
              bool(ys) and (max(ys) - min(ys)) <= 2, str(ys))
        check("the icons are small",
              all(i["w"] <= 34 for i in icons.get("icons", [])),
              str([i["w"] for i in icons.get("icons", [])]))

        # ---- the chat bar is not smaller than the chat ----
        check("the chat bar is as wide as the column",
              bool(boxes["pill"]) and bool(boxes["column"])
              and abs(boxes["pill"]["w"] - boxes["column"]["w"]) < 60,
              f"the bar {boxes['pill']} the column {boxes['column']}")

        # ---- the chat does not slide under the bar ----
        page.evaluate(
            """() => {
                for (const el of document.querySelectorAll('*')) {
                    if (el.scrollHeight > el.clientHeight + 20 &&
                        el.clientHeight > 300) {
                        el.scrollTop = el.scrollHeight;
                    }
                }
            }""")
        page.wait_for_timeout(1200)
        bottom = page.evaluate(
            """() => {
                const pill = document.getElementById('mia-pill');
                const pr = pill.getBoundingClientRect();
                const rows = [...document.querySelectorAll(
                    '[class*="st-key-mia_actions_"]')];
                const last = rows[rows.length - 1];
                const lr = last.getBoundingClientRect();
                return {pillTop: Math.round(pr.top),
                        lastBottom: Math.round(lr.bottom),
                        clear: lr.bottom < pr.top};
            }""")
        check("the chat does not go under the chat box", bottom["clear"],
              f"the icons end at {bottom['lastBottom']}, "
              f"the bar starts at {bottom['pillTop']}")

        page.screenshot(path=str(SHOTS / "chat_layout.png"))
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
    print("the chat looks the way it should")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
