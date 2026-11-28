"""The Puter check — the SDK, the models and the bridge.

Everything here is real: the SDK is loaded from js.puter.com, the
model list is asked from Puter and the bridge is the one Mia uses.

The calls that *make* something (a picture, a voice, a text) need a
Puter account: Puter shows its own sign-in and the account of the user
pays for the use.  That part is checked by the user, not here — this
test proves that everything around it works.
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.e2e_util import body_text, open_mode  # noqa: E402

BASE = "http://localhost:8501"
SHOTS = ROOT / "tmp" / "puter"

fails: list[str] = []


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" +
          (f" - {detail}" if detail else ""))
    if not ok:
        fails.append(name)


def _shadow_eval(page, js, arg=None):
    """Run JavaScript inside the page, but reach into the shadow root."""
    return page.evaluate(
        """([js, arg]) => {
            const walk = (root) => {
                const hit = root.querySelector('.mia-puter');
                if (hit) return hit;
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) {
                        const deep = walk(el.shadowRoot);
                        if (deep) return deep;
                    }
                }
                return null;
            };
            const node = walk(document);
            if (!node) return null;
            // The component keeps its own data on the node.
            return node.__miaEval ? node.__miaEval(js, arg) : null;
        }""", [js, arg])


def _shadow_text(page, selector):
    return page.evaluate(
        """(sel) => {
            const walk = (root) => {
                const hit = root.querySelector(sel);
                if (hit) return hit;
                for (const el of root.querySelectorAll('*')) {
                    if (el.shadowRoot) {
                        const deep = walk(el.shadowRoot);
                        if (deep) return deep;
                    }
                }
                return null;
            };
            const node = walk(document);
            return node ? (node.innerText || node.textContent || '') : '';
        }""", selector)


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    print("=== the Puter page ===")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required",
        ])
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(BASE, wait_until="load", timeout=60000)
        page.wait_for_timeout(6000)

        # ---- the page opens ----
        opened = open_mode(page, "Puter", wait=8000)
        check("the Puter page opens", opened)
        text = body_text(page)
        check("the page shows the heading", "Puter" in text)
        check("the page explains the brain", "brain" in text.lower())
        check("the page offers the token", "Puter token" in text)

        # ---- the SDK is really there ----
        for _ in range(40):
            has_sdk = page.evaluate(
                """() => !!(window.puter && window.puter.ai &&
                             typeof window.puter.ai.chat === 'function')""")
            if has_sdk:
                break
            page.wait_for_timeout(500)
        check("the Puter SDK is loaded in the browser", has_sdk)

        # ---- the model list: a real call to Puter ----
        models = []
        for _ in range(20):
            models = page.evaluate(
                """async () => {
                    if (!window.puter || !window.puter.ai) return [];
                    try {
                        const m = await window.puter.ai.listModels();
                        return (m || []).map(x => (x && x.id) || x);
                    } catch (e) { return []; }
                }""") or []
            if models:
                break
            page.wait_for_timeout(700)
        check("Puter answers with its model list", len(models) > 0,
              f"{len(models)} models")
        if models:
            print("     a few:", ", ".join(str(m) for m in models[:6]))

        # ---- the panel knows the models too ----
        pill = _shadow_text(page, "#sdkState")
        check("the page shows the SDK state", bool(pill), pill)
        user_pill = _shadow_text(page, "#userState")
        check("the page shows the account state", bool(user_pill), user_pill)

        # ---- the bridge: the page asks Mia for work ----
        bridge = page.evaluate(
            """async () => {
                const r = await fetch('/_puter/poll', {cache:'no-store'});
                return await r.json();
            }""")
        check("the bridge answers the page", isinstance(bridge, dict),
              json.dumps(bridge)[:80])

        # ---- the bridge the other way: Python asks the page ----
        # Mia sends a job, the page does it with the Puter SDK and
        # sends the answer back.  This is the whole round trip.
        import urllib.request
        import urllib.error

        call = None
        try:
            req = urllib.request.Request(
                f"{BASE}/_puter/call",
                data=json.dumps({"op": "listModels", "args": {},
                                 "timeout": 40}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                call = json.loads(resp.read().decode())
        except Exception as e:  # noqa: BLE001
            call = {"ok": False, "error": str(e)}

        got = (call or {}).get("data") or {}
        if isinstance(got, str):
            got = {}
        count = got.get("models")
        check("Mia can ask the page to work for her",
              bool((call or {}).get("ok")),
              f"{len(count) if isinstance(count, list) else 0} models" +
              (f" - {str((call or {}).get('data'))[:120]}"
               if not (call or {}).get("ok") else ""))

        page.screenshot(path=str(SHOTS / "puter_page.png"), full_page=False)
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
    print("the Puter page works")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
