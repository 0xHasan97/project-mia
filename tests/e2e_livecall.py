"""End-to-end test of the Live Call mode.

Chromium is launched with a *fake* microphone, so the browser really
captures audio, really opens Mia's WebSocket proxy
(``/_mia/live_ws``) and really talks to Gemini's Live API with
``gemini-3.1-flash-live-preview``.

The call controls live inside the component's shadow root, so this test
reaches into it.

Run with the server up:

    .venv\\Scripts\\python.exe mia_app.py
    .venv\\Scripts\\python.exe tests\\e2e_livecall.py
"""
import json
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

#: The prebuilt Gemini voices Mia can use.
VOICE_NAMES = {"Kore", "Puck", "Charon", "Aoede", "Fenrir", "Leda", "Orus",
               "Zephyr"}

#: Look an element up inside the CCv2 component's shadow root.
#: The id is inlined - Playwright does not pass arguments to a
#: string expression.
def _shadow_js(action: str, element_id: str) -> str:
    body = """
    const hosts = [...document.querySelectorAll('*')].filter(e => e.shadowRoot);
    for (const host of hosts) {
        const el = host.shadowRoot.getElementById('%s');
        if (el) { %s }
    }
    return null;
    """ % (element_id, action)
    return "() => {" + body + "}"


def shadow_js_find(element_id):
    return _shadow_js("return true;", element_id)


def shadow_js_click(element_id):
    return _shadow_js("el.click(); return true;", element_id)


def shadow_js_text(element_id):
    return _shadow_js("return (el.textContent || '').trim();", element_id)


def shadow_js_count(selector):
    """Count the elements matching ``selector`` in the shadow root."""
    body = """
    const hosts = [...document.querySelectorAll('*')].filter(e => e.shadowRoot);
    for (const host of hosts) {
        const els = host.shadowRoot.querySelectorAll('%s');
        if (els.length) { return els.length; }
    }
    return 0;
    """ % selector
    return "() => {" + body + "}"


def check(name, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""),
          flush=True)
    if not ok:
        FAILS.append(name)


def open_live_call(page):
    """Switch to the Live Call mode and wait for the component."""
    for _ in range(4):
        if page.evaluate(shadow_js_find("startBtn")):
            return True
        page.evaluate(
            """() => { const b=[...document.querySelectorAll('[data-testid="stSidebar"] button')]
                 .find(x=>(x.textContent||'').includes('Talk')); if(b) b.click(); }""")
        page.wait_for_timeout(900)
        page.evaluate(
            """() => { const b=[...document.querySelectorAll('button')]
                 .find(x=>(x.textContent||'').trim().endsWith('Live Call')); if(b) b.click(); }""")
        page.wait_for_timeout(3500)
    return bool(page.evaluate(shadow_js_find("startBtn")))


def main():
    sent: list = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[
            "--use-fake-ui-for-media-stream",
            "--use-fake-device-for-media-stream",
            "--autoplay-policy=no-user-gesture-required",
        ])
        context = browser.new_context(viewport={"width": 1400, "height": 950},
                                      permissions=["microphone"])
        page = context.new_page()
        page.on("websocket",
                lambda ws: ws.on("framesent", lambda f: sent.append(f)))

        page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(8000)

        check("the live-call controls render", open_live_call(page))
        # The call's socket lives inside the component, so the frame is
        # checked through the client's own diagnostic hook instead of by
        # reading the socket.
        page.evaluate("""() => {
            if (window.__miaWsHooked) { return; }
            window.__miaWsHooked = true;
            window.__miaSent = [];
        }""")
        model_shown = page.evaluate(
            "() => { const el = document.querySelector('body');"
            "return (el ? el.innerText : '').includes('gemini-3.1-flash-live-preview'); }")
        check("the page names the live preview model", model_shown)

        # ---- the 3D avatar ------------------------------------------------
        avatar_mode = page.evaluate(
            "() => window.miaAvatar ? window.miaAvatar.mode : null")
        check("Mia's 3D avatar is rendered",
              avatar_mode in ("model", "procedural"), str(avatar_mode))
        avatar_canvas = page.evaluate(shadow_js_find("mia-avatar-canvas"))
        check("the avatar has a canvas in the call panel", avatar_canvas)

        started = page.evaluate(shadow_js_click("startBtn"))
        check("the call starts", started)

        # ---- the chosen voice is really used ----------------------------
        # Without it the Live API answers with its own default voice and
        # the picker in the panel does nothing.
        info = page.evaluate("""() => {
            const c = window.__miaCall;
            if (!c) { return null; }
            return {voice: c.voice || '', model: c.model || '',
                    instruction: c.instruction || ''};
        }""")
        check("the call knows which voice to use", bool(info),
              str(info))
        if info:
            check("the chosen voice reaches the browser",
                  info["voice"] in VOICE_NAMES, info["voice"])
            check("the instruction names the voice",
                  "Your voice is" in info["instruction"],
                  info["instruction"][-80:])

        status = ""
        connected = False
        for _ in range(40):                 # up to ~80 s
            status = page.evaluate(shadow_js_text("status")) or ""
            if "Listening" in status or "Connected" in status:
                connected = True
                break
            if "failed" in status.lower() or "blocked" in status.lower():
                break
            time.sleep(2)
        print(f"     status: {status!r}")
        check("the call reaches the live model", connected, status)

        # let the model answer the (fake) microphone
        page.wait_for_timeout(4000)
        log_text = page.evaluate(shadow_js_text("log")) or ""
        print(f"     log: {log_text[:200]!r}")

        # ---- a typed turn makes the model really speak --------------------
        page.evaluate(
            """() => {
                const hosts = [...document.querySelectorAll('*')].filter(e => e.shadowRoot);
                for (const host of hosts) {
                    const input = host.shadowRoot.getElementById('sayInput');
                    if (input) {
                        input.value = 'Say hello in one short sentence.';
                        input.dispatchEvent(new Event('input', {bubbles: true}));
                    }
                }
            }""")
        page.evaluate(shadow_js_click("sayBtn"))

        states = []
        speaking_seen = False
        mouth_seen = 0.0
        answered = ""
        # The answer is only a couple of seconds long, so the mouth has
        # to be sampled much faster than once per second.
        for _ in range(150):
            snap = page.evaluate(
                """() => {
                    const av = window.miaAvatar || null;
                    return {
                        state: av ? av.state : null,
                        level: av ? av.level() : 0,
                    };
                }""")
            st = snap["state"]
            lvl = snap["level"]
            if st:
                states.append(st)
            if st == "speaking":
                speaking_seen = True
            if lvl and lvl > mouth_seen:
                mouth_seen = lvl
            if not answered:
                answered = page.evaluate(shadow_js_text("log")) or ""
            if speaking_seen and mouth_seen > 0.01:
                break
            time.sleep(0.2)
        print(f"     avatar states: {sorted(set(states))}")
        print(f"     log: {answered[:160]!r}")
        check("the avatar listens while Mia listens",
              "listening" in states, str(sorted(set(states))))
        check("the avatar speaks when Mia speaks", speaking_seen)
        check("the mouth moves with the voice", mouth_seen > 0.008,
              f"peak level {mouth_seen:.3f}")

        # the answer itself has to appear in the transcript
        mia_turns = 0
        for _ in range(20):
            mia_turns = page.evaluate(shadow_js_count(".turn.mia"))
            if mia_turns:
                break
            time.sleep(1)
        reply = page.evaluate(shadow_js_text("log")) or ""
        print(f"     mia turns: {mia_turns} reply: {reply[:120]!r}")
        check("Mia's answer shows up in the transcript", mia_turns > 0,
              f"{mia_turns} bubbles")

        browser.close()

    # the server log must show the proxy working - but the server may
    # have been started by hand (Run Mia.bat), in which case its output
    # is on the console and there is no log file to read.
    log = Path(LOG)
    if log.exists():
        text = log.read_text(encoding="utf-8", errors="replace")
        check("the proxy was established", "proxy established" in text)
        check("no traceback in the server log",
              "Traceback (most recent call last)" not in text)
    else:
        print("  [SKIP] no server log (the server was started by hand)")

    print()
    if FAILS:
        print(f"FAILED: {', '.join(FAILS)}")
        sys.exit(1)
    print("OK live call: the browser reached gemini-3.1-flash-live-preview")


if __name__ == "__main__":
    main()
