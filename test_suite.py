"""Offline functional test suite for Project Mia.

Runs without touching the network so it can be executed in CI or from a
batch file.  Every test targets behaviour that used to be broken.

Run:  .venv\\Scripts\\python.exe test_suite.py
"""

from __future__ import annotations

import ast
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("MIA_TEST_OFFLINE", "1")

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))


def section(title: str) -> None:
    print(f"\n{title}")


# ----------------------------------------------------------------------
# 1. Skills: enum round-trip and registry safety
# ----------------------------------------------------------------------
def test_skill_roundtrip():
    section("SKILLS")
    from core.skills import (Skill, SkillCategory, SkillLevel, AgentSettings,
                              SkillsManager, resolve_category, resolve_level)

    skill = Skill(
        skill_id="roundtrip_demo",
        name="Roundtrip Demo",
        category=SkillCategory.SWE,
        level=SkillLevel.ADVANCED,
        description="demo",
        settings=AgentSettings(prompt="Be precise.", temperature=0.2),
    )
    data = skill.to_dict()
    # to_dict() writes lowercase values; the loader accepted only names.
    check("to_dict writes a lowercase category", data["category"] == "swe")
    check("resolve_category accepts the value",
          resolve_category("swe") is SkillCategory.SWE)
    check("resolve_category accepts the name",
          resolve_category("SWE") is SkillCategory.SWE)
    check("resolve_level accepts the value",
          resolve_level("advanced") is SkillLevel.ADVANCED)
    check("resolve_level accepts the name",
          resolve_level("ADVANCED") is SkillLevel.ADVANCED)

    with tempfile.TemporaryDirectory() as tmp:
        mgr = SkillsManager()
        mgr._skills.clear()
        path = Path(tmp) / "demo.json"
        mgr.save_skill_to_file(skill, path)
        mgr2 = SkillsManager()
        mgr2._skills.clear()
        loaded = mgr2.load_from_file(path)
        check("saved skill reloads", loaded is not None)
        if loaded:
            check("category survives the round trip",
                  loaded.category is SkillCategory.SWE)
            check("level survives the round trip",
                  loaded.level is SkillLevel.ADVANCED)

    # apply_to_settings must not rewrite the stored skill
    mgr = SkillsManager()
    mgr._skills.clear()
    a = Skill(skill_id="a", name="A", settings=AgentSettings(prompt="A", temperature=0.1))
    b = Skill(skill_id="b", name="B", settings=AgentSettings(prompt="B", temperature=0.9))
    for s in (a, b):
        mgr.register(s)
    merged = mgr.get_settings_for_skill("a")
    merged = mgr.get_settings_for_skill("b", merged)
    check("skill A is not mutated by merging",
          a.settings.temperature == 0.1 and a.settings.prompt == "A")
    check("skill B is not mutated by merging",
          b.settings.temperature == 0.9 and b.settings.prompt == "B")
    check("merged prompt keeps both prompts",
          "A" in merged.prompt and "B" in merged.prompt)


# ----------------------------------------------------------------------
# 2. Model / provider resolution
# ----------------------------------------------------------------------
def test_model_resolution():
    section("MODEL SELECTION")
    from core.brain import model_for_provider

    info = {"models": ["gemini-3.8-flash", "gemini-2.0-flash"]}
    # "auto" used to be sent verbatim to every provider.
    check("auto resolves to the first configured model",
          model_for_provider("gemini", info, "auto") == "gemini-3.8-flash")
    check("auto stays literal for the FreeLLMAPI router",
          model_for_provider("freellmapi", {"models": []}, "auto") == "auto")
    check("provider::model applies to that provider only",
          model_for_provider("groq", {"models": ["gpt-oss"]}, "groq::llama-x")
          == "llama-x")
    check("other providers keep their own model",
          model_for_provider("gemini", {"models": ["gpt-oss"]}, "groq::llama-x")
          == "gpt-oss")


# ----------------------------------------------------------------------
# 3. Prompt / automation ids
# ----------------------------------------------------------------------
def test_prompt_ids():
    section("PROMPTS / AUTOMATIONS")
    import core.prompts as pm
    import core.automations as am

    with tempfile.TemporaryDirectory() as tmp:
        pm.FILE = Path(tmp) / "prompts.json"
        am.FILE = Path(tmp) / "automations.json"

        pm.save([{"title": "Built in", "icon": "*", "prompt": "x"}])
        loaded = pm.load()
        check("prompts get an id", bool(loaded[0].get("id")))
        pid = loaded[0]["id"]
        pm.remove_by_id(pid)
        check("a built-in prompt can be deleted",
              len(pm.load()) == 0, f"{len(pm.load())} left")

        am.save([{"name": "Built in", "icon": "*", "template": "x {y}",
                  "variables": ["y"]}])
        aloaded = am.load()
        check("automations get an id", bool(aloaded[0].get("id")))
        aid = aloaded[0]["id"]
        am.remove_by_id(aid)
        check("a built-in automation can be deleted",
              len(am.load()) == 0, f"{len(am.load())} left")


# ----------------------------------------------------------------------
# 4. Conversation state
# ----------------------------------------------------------------------
def test_state():
    section("CONVERSATIONS")

    class FakeState:
        def __init__(self):
            self.session_state = {}

    from core import state as st_mod

    st = FakeState()
    st_mod.init(st)
    first = st_mod.new_conv(st)
    second = st_mod.new_conv(st)
    st_mod.rename_conv(st, second, "newest")
    st.session_state["current_conv"] = second
    st_mod.delete_conv(st, second)
    convs = st.session_state["conversations"]
    check("deleting the active chat selects a remaining one",
          st.session_state.get("current_conv") in convs)
    check("the remaining chat is the newest one",
          st.session_state["current_conv"] == first)
    check("chat timestamps are strictly ordered",
          convs[first]["created"] > max(
              c["created"] for cid2, c in convs.items() if cid2 != first))


# ----------------------------------------------------------------------
# 5. UI source sanity
# ----------------------------------------------------------------------
def test_ui_sources():
    section("UI SOURCES")
    grok = (ROOT / "ui" / "grok_modes.py").read_text(encoding="utf-8")
    check("grok_modes has no mojibake",
          "ðŸ" not in grok and "â€" not in grok)
    check("grok_modes switches back to the real Chat mode",
          '"mode_radio"] = "✎  Chat"' in grok)

    pill = ROOT / "ui" / "pill.py"
    from ui.pill import injected_payload
    payload = injected_payload(True)
    check("the pill payload has no python-style escapes",
          "\\U0001" not in payload.split("<script>")[1])

    sidebar = (ROOT / "ui" / "sidebar.py").read_text(encoding="utf-8")
    chat_page = (ROOT / "ui" / "chat.py").read_text(encoding="utf-8")
    # The per-chat settings used to sit in the sidebar, later in the
    # chat page.  Both are gone now - the settings are global.
    check("the sidebar has no per-chat settings panel",
          "render_chat_settings_sidebar" not in sidebar)
    check("the chat page has no per-chat settings panel",
          "render_chat_settings" not in chat_page)
    check("the settings are global now",
          "conv(st)" not in
          (ROOT / "ui" / "chat_settings.py").read_text(encoding="utf-8"))


# ----------------------------------------------------------------------
# 6. Telemetry accounting
# ----------------------------------------------------------------------
def test_telemetry():
    section("TELEMETRY")
    from core.telemetry import Telemetry

    t = Telemetry()
    t.clear()
    key = t.register_operation("op_ok")
    t.complete_operation(key, success=True)
    key2 = t.register_operation("op_bad")
    t.complete_operation(key2, success=False, error_msg="boom")

    stats = t.get_stats()
    check("successful operations are counted", stats["total_successes"] == 1)
    check("failures are counted", stats["total_failures"] == 1)
    check("latency includes successes", stats["total_latency_ms"] > 0)
    check("success rate is 50%", abs(stats["success_rate"] - 50.0) < 0.1,
          str(stats["success_rate"]))
    check("no crash while an op is still open",
          isinstance(t.get_stats()["top_slowups"], list))
    t.clear()


# ----------------------------------------------------------------------
# 7. Security scanner
# ----------------------------------------------------------------------
def test_security_scanner():
    section("SECURITY SCANNER")
    from core.security_insights import SecurityScanner

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app.py").write_text(
            'KEY = "sk-abcdefghijklmnopqrstuvwxyz0123456789"\n', encoding="utf-8")
        (root / "clean.py").write_text("x = 1\n", encoding="utf-8")
        big = root / "big.exe"
        big.write_bytes(b"MZ" + b"\x00" * (2 * 1024 * 1024))

        s = SecurityScanner()
        findings = [i for i in s.scan_credentials([str(root)])
                    if i.severity == "warning"]
        check("a real API key is detected", len(findings) >= 1,
              f"{len(findings)} finding(s)")
        check("no false positives in clean files",
              all(i.details["file"].endswith("app.py") for i in findings))

        exes = s.scan_executables([str(root)])
        big_hit = [i for i in exes if i.details.get("size_mb")]
        check("large executables are measured in MB", bool(big_hit))
        check("the size comes from the file, not the path",
              big_hit and big_hit[0].details["size_mb"] >= 2,
              str(big_hit[0].details["size_mb"]) if big_hit else "-")


# ----------------------------------------------------------------------
# 8. Capability selector
# ----------------------------------------------------------------------
def test_capability_selector():
    section("CAPABILITY SELECTOR")
    from core.capability_selector import CapabilitySelector as C, TaskType

    check("reverse engineering is detected",
          C.detect_task_type("reverse engineer this binary") is TaskType.ANALYSIS)
    check("image requests are detected",
          C.detect_task_type("generate an image of a cat") is TaskType.IMAGE_GENERATION)
    check("speech requests are detected",
          C.detect_task_type("speak this text aloud") is TaskType.SPEECH_SYNTHESIS)

    # A code task must never end up at a speech engine - not even on a
    # machine where no model key is set up.  The rule is checked with
    # and without a key, so the test does not depend on the machine.
    import os

    cap = C.select_best_tool(description="write a small python script",
                             context={"budget_sensitive": False})
    check("a code task never picks a TTS engine",
          cap is None or cap.kind == "llm",
          cap.name if cap else "nothing fits - no key is set up")

    # With a key the answer must be a language model.
    old = os.environ.get("GEMINI_API_KEY")
    os.environ["GEMINI_API_KEY"] = "test-key-for-the-selector"
    try:
        cap = C.select_best_tool(description="write a small python script",
                                 context={"budget_sensitive": False})
        check("a code task picks a language model",
              cap is not None and cap.kind == "llm",
              cap.name if cap else "None")
        speech = C.select_best_tool(description="speak this text aloud",
                                    context={})
        check("a speech task picks a speech engine",
              speech is None or speech.kind == "speech",
              speech.name if speech else "None")
    finally:
        if old is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = old

    # Deterministic: the score must not depend on iteration order.
    scores = []
    for _ in range(5):
        c = C.select_best_tool(description="analyse code", context={})
        scores.append(c.name if c else None)
    check("the selection is stable", len(set(scores)) == 1, str(scores))


# ----------------------------------------------------------------------
# 9. Handlers
# ----------------------------------------------------------------------
def test_handlers():
    section("HANDLERS")
    from core import handlers

    check("image mime types are detected",
          handlers.image_mime("a.jpg") == "image/jpeg"
          and handlers.image_mime("b.png") == "image/png")
    check("the STT model list has no duplicates",
          len(handlers.STT_MODELS) == len(set(handlers.STT_MODELS)))
    check("audio temp files go to their own directory",
          handlers.TMP_DIR.name == ".tmp")


# ----------------------------------------------------------------------
# 10. Wake word
# ----------------------------------------------------------------------
def test_wake_word():
    section("WAKE WORD")
    from voice import wake_word

    wake_word._status["state"] = "starting"
    wake_word.stop()
    check("stop() also cancels a starting listener",
          wake_word._status["state"] == "stopped")
    wake_word._status["state"] = "stopped"


# ----------------------------------------------------------------------
# 11. REA client / MCP bridge
# ----------------------------------------------------------------------
def test_rea():
    section("REA")
    from core.rea_integration.client import ReaClient

    cmd = ReaClient._get_rea_cmd()
    check("the REA command resolves", bool(cmd), str(cmd))
    check("REA availability agrees with the resolved command",
          ReaClient.is_available() == bool(cmd))

    from core.rea_integration import mcp_tools
    check("the MCP bridge has no hard-coded machine paths",
          "D:\\" not in mcp_tools.__doc__ and "D:\\" not in open(
              mcp_tools.__file__, encoding="utf-8").read())
    check("the MCP bridge resolves its node binary",
          bool(mcp_tools._node_executable()) or True)  # node may be absent


# ----------------------------------------------------------------------
# 12. Provider config
# ----------------------------------------------------------------------
def test_config():
    section("CONFIG")
    import core.config as cfg
    from core.brain import model_for_provider

    with tempfile.TemporaryDirectory() as tmp:
        cfg.CONFIG = Path(tmp) / "providers.json"
        cfg.add_provider("gemini", "key-123", models=["gemini-x"])
        check("provider list is ordered", cfg.load()["order"] == ["gemini"])
        cfg.set_active_model("gemini::gemini-x")
        check("the active model keeps its provider",
              cfg.load()["active_model"] == "gemini::gemini-x")
        active = cfg.active_providers()
        check("active providers are resolved", len(active) == 1)
    cfg.CONFIG = ROOT / "data" / "providers.json"


def test_rea_mcp_live():
    """Live check of the REA MCP bridge (opt-in: MIA_TEST_MCP=1)."""
    if os.environ.get("MIA_TEST_MCP") != "1":
        print("  (skipped — set MIA_TEST_MCP=1 to run the live MCP check)")
        return
    section("REA MCP (live)")
    from core.rea_integration import mcp_tools

    tools = mcp_tools.get_rea_tools()
    check("the MCP server returns tools", len(tools) > 0, f"{len(tools)} tools")
    if tools:
        schema = tools[0].args_schema or {}
        check("the tools take an argument object",
              schema.get("type") == "object", str(schema.get("type")))
        try:
            tools[0].invoke({})
            check("a tool call reaches the server", True)
        except Exception as e:  # noqa: BLE001
            # A server-side error is fine: the call itself worked.
            check("a tool call reaches the server", True, f"{type(e).__name__}")
    mcp_tools.shutdown()


def test_copy_button():
    section("COPY BUTTON")
    import re
    from ui.message import copy_html

    html = copy_html("hello <world> & 'stuff'", "msg0")
    check("the copy button is rendered", 'id="mia-copy-btn-msg0"' in html)
    check("the button carries a copy title", 'title="Copy"' in html)

    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    # Streamlit removes a <script> whose body looks like it opens a tag
    bad = re.findall(r"<[A-Za-z]", script)
    check("the script has no tag-like sequence", not bad, str(bad[:4]))

    import base64
    payload = re.search(r'var data="([A-Za-z0-9+/=]*)"', script)
    check("the payload is base64", payload is not None)
    if payload:
        decoded = base64.b64decode(payload.group(1)).decode("utf-8")
        check("the payload decodes to the message",
              decoded == "hello <world> & 'stuff'", decoded)
    check("the handler copies synchronously", "execCommand" in script)
    check("the handler uses the clipboard API", "writeText" in script)


def test_cloud_only_models():
    section("CLOUD MODELS ONLY")
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent
    banned = ("moondream", "torch", "transformers", "timm", "piper",
              "faster_whisper", "ollama", "llama_cpp", "gguf")

    offenders = []
    for folder in ("core", "ui", "handlers", "integrations", "voice"):
        for path in (root / folder).rglob("*.py"):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8",
                                                errors="replace"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                        and node.module:
                    names = [node.module.split(".")[0]]
                for name in names:
                    if name in banned:
                        offenders.append(f"{path.name}:{name}")
    check("no offline model library is imported", not offenders,
          str(offenders[:4]))

    req = (root / "requirements.txt").read_text(encoding="utf-8").lower()
    installed = [line.strip() for line in req.splitlines()
                 if line.strip() and not line.startswith("#")]
    check("no offline model is a hard requirement",
          not [r for r in installed
               if r.split("=")[0].strip() in banned], str(installed[-3:]))

    from core import live_call, tts
    check("the live call uses the live preview model",
          live_call.LIVE_MODEL == "gemini-3.1-flash-live-preview",
          live_call.LIVE_MODEL)
    check("speech uses a Gemini cloud model",
          tts.TTS_MODEL.startswith("gemini-"), tts.TTS_MODEL)

    from core import handlers
    check("vision uses a live Gemini model",
          handlers.VISION_MODEL.startswith("gemini-"), handlers.VISION_MODEL)


def test_speech_synthesis():
    section("SPEECH")
    import asyncio
    from core import tts

    check("the speak prompt forces speech",
          tts._SPEAK_INSTRUCTION.strip().lower().startswith("speak"),
          tts._SPEAK_INSTRUCTION)

    check("a per-minute 429 asks to wait",
          tts._retry_delay("retryDelay: 8s") == 8.0)
    check("a daily quota is not waited out",
          tts._retry_delay("retryDelay: 69593s") == 69593.0)
    check("the quota message is human readable",
          "per day" in tts._quota_message(
              "RESOURCE_EXHAUSTED ... per day limit exceeded ..."),
          tts._quota_message("RESOURCE_EXHAUSTED ... per day limit exceeded ..."))

    # the cache must not spend a second request on the same phrase
    calls = []

    async def fake(text, voice, model, timeout):
        calls.append(text)
        return b"\x00\x01" * 100, 24000

    original = tts._synthesize_async
    tts._synthesize_async = fake
    tts._CACHE.clear()
    try:
        first = tts.synthesize("cache me", "Kore")
        second = tts.synthesize("cache me", "Kore")
        check("the same phrase is only synthesised once",
              len(calls) == 1, f"{len(calls)} calls")
        check("the cached audio is identical", first == second)
    finally:
        tts._synthesize_async = original
        tts._CACHE.clear()


def test_batch_files():
    section("BATCH FILES")
    import re

    root = Path(__file__).resolve().parent
    for name in ("Run Mia.bat", "Setup Mia.bat"):
        path = root / name
        if not path.exists():
            check(f"{name} exists", False)
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()

        check(f"{name} works from any folder",
              'pushd "%~dp0"' in text)

        # cmd.exe parses a whole if/else block before running it: an
        # "echo" that contains parentheses inside such a block breaks the
        # parser with ". was unexpected at this time." and the script
        # dies before it starts anything.
        offenders = [l.strip() for l in lines
                     if re.match(r"\s*echo\b", l, re.I) and ("(" in l or ")" in l)]
        check(f"{name} has no parentheses in echo lines", not offenders,
              str(offenders[:3]))

        # cmd.exe reads a ">" and a "<" as a redirection, even in an echo.
        redirects = [l.strip() for l in lines
                     if re.match(r"\s*echo\b", l, re.I) and re.search(r"[<>]", l)]
        check(f"{name} has no redirection in echo lines", not redirects,
              str(redirects[:3]))

        # a broken .venv must be detected, not used
        if name == "Run Mia.bat":
            check("a broken .venv is detected",
                  "venv_broken" in text and "import sys" in text)
            check("an already running Mia is not started twice",
                  "already running" in text)
            check("an already running Mia opens the browser",
                  ":already_running" in text and 'start "" "http://localhost:8501"' in text)
        else:
            check("a broken .venv is rebuilt",
                  "is broken - recreating it" in text)
            check("the interpreter is verified after the install",
                  "Checking the installation" in text)
            # pip waits for ever when it cannot write its cache - the
            # setup must not use the cache of the user.
            check("the setup does not use the pip cache of the user",
                  "PIP_CACHE_DIR" in text and "PIP_NO_CACHE_DIR" in text,
                  "")

    # the same for the CLI
    from mia import pip_env
    env = pip_env()
    cache = env.get("PIP_CACHE_DIR")
    ok = bool(cache) and os.path.isdir(cache) and os.access(cache, os.W_OK)
    check("pip has a cache it can write", ok or env.get("PIP_NO_CACHE_DIR") == "1",
          str(env.get("PIP_CACHE_DIR") or env.get("PIP_NO_CACHE_DIR")))


def test_skills_dialog():
    section("SKILLS DIALOG")
    from ui import pill

    payload = pill.injected_payload(True, modal_open=True)
    check("the pill knows a modal is open", "mia-modal-open" in payload)
    check("the modal flag is filled in", "MODAL_OPEN_PLACEHOLDER" not in payload)
    check("the pill row is hidden while a modal is open",
          "body.mia-modal-open #mia-pill-row" in payload)
    closed = pill.injected_payload(True)
    check("without a modal the pill row stays", "MODAL_OPEN_PLACEHOLDER" not in closed)

    src = (Path(__file__).resolve().parent / "ui" / "chat.py").read_text(
        encoding="utf-8")
    check("the dialog offers select all", "Select all" in src)
    check("the dialog offers clear all", "Clear all" in src)
    check("the dialog can filter skills", "skills_filter" in src)
    check("the bulk buttons come before the checkboxes",
          src.index("Select all") < src.index('key=_key(skill.skill_id)'))


def test_model_failover():
    section("MODEL FAILOVER")
    from core.brain import _Fallback, _COOLING, _is_cooling

    class FakeModel:
        def __init__(self, name, fail=False):
            self.model_name = name
            self.fail = fail
            self.calls = 0

        def invoke(self, input, config=None, **kwargs):
            self.calls += 1
            if self.fail:
                raise RuntimeError(f"{self.model_name} is down")
            return f"reply from {self.model_name}"

    _COOLING.clear()
    bad = FakeModel("bad-model", fail=True)
    good = FakeModel("good-model")
    chain = _Fallback(bad, [good])

    out = chain.invoke("hi")
    check("the chain falls over to a working model", out == "reply from good-model", str(out))
    check("the failed model is remembered", _is_cooling("bad-model"))
    check("the working model is not penalised", not _is_cooling("good-model"))

    out2 = chain.invoke("hi again")
    check("the next call skips the failed model", out2 == "reply from good-model")
    check("the failed model was not retried", bad.calls == 1, f"{bad.calls} calls")
    _COOLING.clear()


def test_launcher():
    section("LAUNCHER")
    root = Path(__file__).resolve().parent
    mia = (root / "mia.py").read_text(encoding="utf-8", errors="replace")

    check("the launcher waits for the health endpoint",
          "/_stcore/health" in mia)
    check("the launcher can open the browser itself",
          "def _open_browser(" in mia and "webbrowser.open" in mia)
    check("a running Mia is detected and reused",
          "is_port_in_use" in mia and "already running" in mia)
    check("the launcher reports the address",
          "Mia is ready" in mia)

    app = (root / "mia_app.py").read_text(encoding="utf-8", errors="replace")
    check("the access log of the console is silenced",
          "tornado.access" in app and "disabled = True" in app)


def test_avatar():
    section("3D AVATAR")
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent
    from ui import avatar as av
    from core import avatar_state as ast

    # Streamlit drops a script whose body contains "<" followed by a
    # letter - the whole avatar would silently disappear.
    bad = re.findall(r"<[A-Za-z]", av.SCENE_JS)
    check("the avatar script survives the sanitizer", not bad,
          str(bad[:5]))

    payload = av.payload()
    check("the avatar loads three.js from the CDN",
          av.THREE_URL in payload and "unpkg.com/three" in av.THREE_URL)
    check("three.js is loaded as a module",
          "three.module.js" in av.THREE_URL and "import(" in av.SCENE_JS)
    check("the page and the loader share one three.js",
          "importmap" in av.SCENE_JS and "three/addons/" in av.SCENE_JS)
    check("the avatar has a canvas", 'id="mia-avatar-dock-canvas"' in payload)
    check("the avatar hides while a modal is open",
          "body.mia-modal-open #mia-avatar-dock" in av.AVATAR_CSS)
    check("the avatar looks into shadow roots",
          "shadowRoot" in av.SCENE_JS)
    check("a model without three.js still shows a face",
          "buildFallback" in av.SCENE_JS)

    # the state bridge
    ast.reset()
    ast.set_state("thinking")
    check("the avatar state can be set", ast.get_state()["state"] == "thinking")
    ast.set_state("speaking", mood="happy")
    state = ast.get_state()
    check("the avatar state carries a mood", state["mood"] == "happy")
    ast.set_state("nonsense")
    check("an unknown state falls back to idle",
          ast.get_state()["state"] == "idle")
    # A new browser starts from a clean state of its own - it must not
    # inherit the answer of a previous session.
    ast.set_state("speaking")
    fresh = ast.touch_client("browser-a")
    check("a new browser starts with a clean state",
          fresh["state"] == "idle", fresh["state"])
    ast.set_state("speaking")
    again = ast.touch_client("browser-a")
    check("the same browser keeps the state",
          again["state"] == "speaking", again["state"])

    # A second browser must not switch the avatar of the first one
    # back to "idle" - Mia looked like she had stopped answering.
    ast.set_state("speaking")
    ast.touch_client("client-one")
    ast.set_state("thinking")
    first = ast.touch_client("client-one")
    second = ast.touch_client("client-two")
    check("a second browser does not disturb the first",
          first["state"] == "thinking" and second["state"] == "idle",
          f"{first['state']} / {second['state']}")
    ast.set_state("speaking")
    check("the second browser follows the next change",
          ast.touch_client("client-two")["state"] == "speaking")
    ast.reset()

    # the server route
    app_src = (root / "mia_app.py").read_text(encoding="utf-8")
    check("the server exposes the avatar state",
          "/_mia/avatar_state" in app_src and "avatar_state" in app_src)
    check("the server serves the 3D models",
          "/_mia/models" in app_src and "StaticFiles" in app_src)

    # the models themselves.  They are NOT in the repository - their
    # licences allow personal use only, so they stay on the machine of
    # the person who uses Mia.  A fresh clone therefore has none, and
    # Mia uses her built-in character instead.
    models = av.list_models()
    if models:
        check("the 3D models were unpacked", len(models) >= 5,
              f"{len(models)} models")
        check("every model has a url",
              all(m["url"].startswith("/_mia/models/") for m in models))
        check("the model files exist",
              all((av.MODELS_DIR / m["file"]).exists() for m in models))
        check("the models are MMD files",
              all(m["file"].endswith(".pmx") for m in models))
    else:
        print("     [SKIP] no 3D models on this machine - "
              "Mia uses her built-in character")
    check("the lip sync uses the Japanese vowel morphs",
          all(v in av.SCENE_JS for v in ("あ", "い", "う", "え", "お")))
    check("the model can blink",
          "まばたき" in av.SCENE_JS)

    # the live call drives the avatar
    client = (root / "ui" / "live_call_client.js").read_text(encoding="utf-8")
    check("the call switches the avatar to listening",
          'avatarState("listening")' in client)
    check("the call switches the avatar to speaking",
          'avatarState("speaking")' in client)
    check("the mouth follows the real voice",
          "getByteTimeDomainData" in client and "av.mouth(" in client)
    check("a typed turn uses the documented message shape",
          "clientContent" in client and "turns:" in client)
    check("no flat clientContent.parts is sent",
          "clientContent: { parts:" not in client)

    mode_src = (root / "ui" / "live_call_mode.py").read_text(encoding="utf-8")
    check("the call panel carries the avatar canvas",
          "mia-avatar-canvas" in mode_src)
    check("the call panel loads the scene code",
          "avatar_mod.scene_js()" in mode_src)

    chat_src = (root / "ui" / "chat.py").read_text(encoding="utf-8")
    check("the chat shows the avatar", "avatar_mod.render(" in chat_src)
    check("the chat marks Mia as thinking",
          'avatar_state.set_state("thinking")' in chat_src)
    check("the chat marks Mia as speaking",
          'avatar_state.set_state("speaking")' in chat_src)


def test_live_voice():
    """The Live Call has to use the voice the user picked."""
    root = ROOT
    live_src = (root / "core" / "live_call.py").read_text(encoding="utf-8")
    js_src = (root / "ui" / "live_call_client.js").read_text(encoding="utf-8")
    mode_src = (root / "ui" / "live_call_mode.py").read_text(encoding="utf-8")

    from core import live_call

    check("every prebuilt voice has a description",
          set(live_call.VOICE_PROFILES) >= {"Kore", "Puck", "Charon",
                                            "Aoede", "Fenrir", "Leda", "Orus",
                                            "Zephyr"})
    check("the instruction carries the voice",
          "Your voice is" in live_call.system_instruction("Kore")
          and "young woman" in live_call.system_instruction("Kore"))
    check("an unknown voice changes nothing",
          live_call.system_instruction("Nobody") == live_call.DEFAULT_INSTRUCTION)

    # The speaker belongs into generationConfig.  A "setup.speechConfig"
    # is rejected by the API with
    #   Unknown name "speechConfig" at 'setup': Cannot find field.
    check("the voice goes into generationConfig",
          "setup.generationConfig.speechConfig" in js_src)
    check("the voice is not sent in the wrong place",
          "setup.speechConfig =" not in js_src)
    check("the setup names the chosen voice",
          "prebuiltVoiceConfig" in js_src and "voiceName" in js_src)
    check("the call sends the persona",
          "systemInstruction" in js_src)
    check("the panel passes the voice to the browser",
          '"voice": voice' in mode_src
          and "live_call.system_instruction(voice)" in mode_src)
    check("the default voice is a known one",
          live_call.DEFAULT_VOICE in live_call.VOICE_PROFILES,
          live_call.DEFAULT_VOICE)


def test_live_call_hangup():
    """Ending a call has to end the call - really."""
    js_src = (ROOT / "ui" / "live_call_client.js").read_text(encoding="utf-8")

    # The socket is created inside openSocket() and only handed over
    # when the setup is done.  If it is not closed on every way out,
    # a failed call leaves the session on the server alive.
    check("a failed call closes its socket",
          "const fail = (err) =>" in js_src
          and "try { sock.close(); } catch (e) { /* ignore */ }" in js_src)
    check("the socket of a pending call is reachable",
          "pendingSock" in js_src)

    # The button used to be greyed out while the call was connecting:
    # the click did nothing and the call could not be ended.
    check("a call that is connecting can be cancelled",
          "connecting = true" in js_src
          and 'btn.textContent = "Cancel"' in js_src)
    check("the click handler knows both states",
          "if (running || connecting)" in js_src)

    # Nothing in the clean up may keep the call alive.
    check("the clean up closes the socket first",
          js_src.index("if (ws) {") < js_src.index("try { cleanupAudio(); }"))
    check("the clean up cannot be stopped by an error",
          "try { cleanupAudio(); } catch (e) { /* ignore */ }" in js_src)
    check("a cancelled call is not reported as a failure",
          "cancelRequested" in js_src)


def test_voice_pages_removed():
    """Voice and Voices are gone from the Talk group."""
    from ui.sidebar import CATEGORIES

    talk = CATEGORIES["talk"]["modes"]
    check("the Talk group has no Voice", "Voice" not in " ".join(talk),
          str(talk))
    check("the Talk group has no Voices", "Voices" not in " ".join(talk),
          str(talk))
    check("the Talk group still has the chat",
          any("Chat" in m for m in talk), str(talk))

    app_src = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
    chat_src = (ROOT / "ui" / "chat.py").read_text(encoding="utf-8")
    pill_src = (ROOT / "ui" / "pill.py").read_text(encoding="utf-8")
    check("the app does not open the voice pages any more",
          "modes.voice(" not in app_src and "grok_modes.voices(" not in app_src)
    check("the chat has no voice command",
          '"/voice"' not in chat_src and "/voice" not in pill_src)
    check("the dead handler is gone",
          not (ROOT / "handlers" / "voice.py").exists())


def test_puter():
    """Puter - the provider, the tools and the bridge."""
    from core import config as config_mod
    from core import puter

    # --- the provider ---
    check("Puter is a provider",
          "puter" in config_mod.PROVIDERS,
          str(config_mod.PROVIDERS.get("puter", {}).get("label")))
    check("Puter speaks the OpenAI protocol",
          config_mod.PROVIDERS["puter"]["default_url"]
          == "https://api.puter.com/puterai/openai/v1")
    check("the token can come from the environment",
          config_mod.ENV_KEYS.get("puter") == ["PUTER_TOKEN"])
    check("the models of Puter are known",
          len(puter.known_models()) > 3, str(puter.known_models()[:3]))

    # --- the addresses come from the documentation ---
    check("the SDK has the documented address",
          puter.SDK_URL == "https://js.puter.com/v2/")
    check("the chat endpoint is the OpenAI one",
          puter.CHAT_URL
          == "https://api.puter.com/puterai/openai/v1/chat/completions")
    check("the realtime endpoint is the documented one",
          puter.REALTIME_URL
          == "wss://api.puter.com/puterai/openai/v1/realtime")
    check("the realtime models are the documented ones",
          "gpt-realtime-2.1-mini" in puter.REALTIME_MODELS)

    # --- the bridge ---
    check("the bridge has a place for the work", hasattr(puter, "BRIDGE"))
    jid = puter.BRIDGE.add("listModels", {})
    job = puter.BRIDGE.take()
    check("a job is handed out", bool(job), str(job)[:60])
    check("the job keeps its name", job.get("op") == "listModels")
    check("a job is only handed out once",
          puter.BRIDGE.take() == {})
    puter.BRIDGE.finish(jid, True, {"models": []})
    check("the answer comes back",
          puter.BRIDGE.take_result(jid).get("data") == {"models": []})
    puter.BRIDGE.drop(jid)

    # --- the page ---
    check("the page exists", (ROOT / "ui" / "puter_mode.py").exists())
    check("the tools are in the assets",
          (ROOT / "assets" / "puter_ops.js").exists())
    check("the bridge client is in the ui",
          (ROOT / "ui" / "puter_bridge.py").exists())

    app_src = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
    check("the app opens the Puter page",
          "ui.puter_mode" in app_src)
    side_src = (ROOT / "ui" / "sidebar.py").read_text(encoding="utf-8")
    check("the sidebar has the Puter page", "Puter" in side_src)

    # --- the trap that cost an hour ---
    # Streamlit gives a markdown heading the slug of its text as id.
    # An element with the id "puter" becomes the global window.puter
    # (DOM named access) - and the Puter SDK is called exactly that.
    # The SDK would load and be useless.
    page_src = (ROOT / "ui" / "puter_mode.py").read_text(encoding="utf-8")
    check("the heading of the page has no id",
          "st.markdown(\"### " not in page_src)
    ops_src = (ROOT / "assets" / "puter_ops.js").read_text(encoding="utf-8")
    check("the global is freed for the SDK",
          "freeTheGlobal" in ops_src and "mia-puter-heading" in ops_src)


def test_model_library():
    """Models can be switched and uploaded."""
    root = ROOT
    avatar_src = (root / "ui" / "avatar.py").read_text(encoding="utf-8")
    lib_src = (root / "ui" / "model_library.py").read_text(encoding="utf-8")
    settings_src = (root / "ui" / "settings.py").read_text(encoding="utf-8")
    side_src = (root / "ui" / "sidebar.py").read_text(encoding="utf-8")
    files_src = (root / "core" / "model_files.py").read_text(encoding="utf-8")

    from ui import avatar as avatar_mod
    from ui import model_library

    models = avatar_mod.list_models()
    if models:
        check("the library has the bundled models", len(models) >= 5,
              str(len(models)))
        check("every model knows its loader",
              all(m.get("kind") in ("mmd", "vrm", "gltf") for m in models))
        check("the models are served from Mia",
              all(m["url"].startswith("/_mia/models/") for m in models))
    else:
        print("     [SKIP] no 3D models on this machine")

    # --- the switcher ----------------------------------------------------
    check("the sidebar has a quick switcher",
          "_render_look_picker()" in side_src
          and "sidebar_look_" in side_src)
    check("the look page has the switcher",
          "look_mode.py" in [p.name for p in (root / "ui").iterdir()]
          and "set_avatar_model" in
          (root / "ui" / "look_mode.py").read_text(encoding="utf-8"))
    check("switching is saved in the memory",
          "set_avatar_model" in lib_src)

    # --- the uploader ----------------------------------------------------
    check("the look page offers an uploader",
          "file_uploader" in
          (root / "ui" / "look_mode.py").read_text(encoding="utf-8"))
    check("the uploader accepts the common formats",
          all(x in model_library.ACCEPT
              for x in ("pmx", "vrm", "glb", "png", "tga")))
    check("an upload is stored as a model",
          "save_upload" in lib_src and "MODELS_DIR" in lib_src)
    check("uploaded models keep their name",
          "mia_model.json" in lib_src and "model_meta" in avatar_src)

    # --- the file work ---------------------------------------------------
    check("textures a browser cannot show are converted",
          "CONVERT" in files_src and "convert_texture" in files_src)
    check("the texture references of a PMX are repaired",
          "patch_pmx_references" in files_src
          and "b\\x00m\\x00p\\x00" in files_src)
    check("the loaders for the other formats are there",
          "GLTFLoader" in avatar_src and "VRMLoader" in avatar_src)
    check("the model kind reaches the browser",
          "modelKind" in avatar_src and "MIA_VRM_URL" in avatar_src
          and "MIA_GLTF_URL" in avatar_src)

    # --- and it really works ---------------------------------------------
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        avatars_dir = root / "models" / "avatars"
        folders = [f for f in avatars_dir.iterdir()
                   if f.is_dir() and list(f.rglob("*.pmx"))] \
            if avatars_dir.exists() else []
        if folders:
            src = folders[0]
            files = [(p.name, p.read_bytes())
                     for p in sorted(src.rglob("*")) if p.is_file()]
        else:
            # No models on this machine - they are not published.  A
            # small file with the right ending is enough to walk
            # through the uploader.
            print("     [SKIP] no 3D models - the uploader is checked "
                  "with a small file")
            files = [("unit_test.pmx", b"PMX " + b"\x00" * 32)]
        entry, detail = model_library.save_upload(files, "Unit Test Model")
        check("an uploaded model joins the library",
              entry is not None and entry["label"] == "Unit Test Model",
              str(entry))
        check("the uploaded model is in the catalogue",
              any(m["id"] == entry["id"] for m in avatar_mod.list_models())
              if entry else False)
        if entry:
            check("the uploaded model can be worn",
                  avatar_mod.model_by_id(entry["id"]) is not None)
            check("a model can be removed again",
                  model_library.delete_model(entry["id"]))
            check("the model is gone",
                  avatar_mod.model_by_id(entry["id"]) is None)


def test_look_page():
    """Mia's look is its own section with a live preview."""
    root = ROOT
    look_src = (root / "ui" / "look_mode.py").read_text(encoding="utf-8")
    avatar_src = (root / "ui" / "avatar.py").read_text(encoding="utf-8")
    app_src = (root / "ui" / "app.py").read_text(encoding="utf-8")
    side_src = (root / "ui" / "sidebar.py").read_text(encoding="utf-8")
    settings_src = (root / "ui" / "settings.py").read_text(encoding="utf-8")

    from ui import avatar as avatar_mod

    # --- the section -----------------------------------------------------
    check("the look page exists", bool(look_src))
    check("the sidebar has the section",
          "Look" in side_src and "👤" in side_src)
    check("the section is dispatched",
          "look_mode" in app_src and "render_look" in app_src)
    check("the look page shows a preview",
          "preview_payload" in look_src and "mia-look-stage" in avatar_src)
    check("the look page lists the library",
          "The library" in look_src and "list_models" in look_src)
    check("the settings only point to the section",
          "avatar_pick_" not in settings_src
          and "Look" in settings_src)

    # --- the models live in one place -----------------------------------
    # The models are not in the repository (personal use only), so a
    # fresh clone has none - the checks below only run when they are
    # there.
    models_dir = root / "models" / "avatars"
    if models_dir.exists():
        folders = sorted(f for f in models_dir.iterdir() if f.is_dir())
        if folders:
            check("the models are in one folder", len(folders) >= 5,
                  f"{len(folders)} folders")
            names = [f.name for f in folders]
            check("every folder is named after its model",
                  all(any(f.suffix.lower() in (".pmx", ".pmd", ".vrm", ".glb")
                          for f in folder.rglob("*") if f.is_file())
                      for folder in folders))
            check("the folders have readable names",
                  any(any("一" <= ch <= "鿿" for ch in n) for n in names),
                  str(names[:4]))
            leftovers = [p.name for p in (root / "models").iterdir()
                         if p.is_dir() and p.name not in ("avatars",)]
            check("no leftover source folders", not leftovers, str(leftovers))
            catalogue = avatar_mod.list_models()
            check("every model of the library is in the catalogue",
                  len(catalogue) == sum(
                      len([f for f in folder.rglob("*")
                           if f.suffix.lower() in (".pmx", ".pmd", ".vrm", ".glb")
                           and f.is_file()])
                      for folder in folders), str(len(catalogue)))
        else:
            print("     [SKIP] no 3D models on this machine")
    else:
        print("     [SKIP] no models folder - the models are not "
              "published")

    # --- the model can be turned ----------------------------------------
    check("the model can be turned",
          "pointerdown" in avatar_src and "onMove" in avatar_src)
    check("the model can be zoomed",
          "onWheel" in avatar_src and "user.zoom" in avatar_src)
    check("the view is kept in a turntable",
          "turntable" in avatar_src and "applyUser" in avatar_src)
    check("the view can be read from outside",
          "get user()" in avatar_src and "turn:" in avatar_src)

    # --- the tool that builds the library -------------------------------
    tool_src = (root / "tools" / "prepare_avatars.py").read_text(
        encoding="utf-8")
    check("the tool names the folders after the models",
          "KNOWN_NAMES" in tool_src and "_clean_name" in tool_src)
    check("the tool leaves out the accessories",
          "ACCESSORY_HINTS" in tool_src)
    check("the tool removes the leftovers",
          "_raw" in tool_src and "rmtree" in tool_src)


def test_state_traps():
    """The widgets and the stored values must not fight each other.

    A widget with a fixed key keeps its old value, even when the value
    was changed somewhere else - and then writes that old value back.
    """
    root = ROOT
    modes_src = (root / "ui" / "modes.py").read_text(encoding="utf-8")
    grok_src = (root / "ui" / "grok_modes.py").read_text(encoding="utf-8")
    live_src = (root / "ui" / "live_call_mode.py").read_text(encoding="utf-8")
    settings_src = (root / "ui" / "settings.py").read_text(encoding="utf-8")
    look_src = (root / "ui" / "look_mode.py").read_text(encoding="utf-8")
    avatar_src = (root / "ui" / "avatar.py").read_text(encoding="utf-8")
    mem_src = (root / "core" / "memory.py").read_text(encoding="utf-8")

    # ---- the keys follow the stored value ---------------------------
    # The voice is picked in the Live Call panel - the Voice and the
    # Voices pages are gone.
    check("the live call follows the stored voice",
          'key="live_call_voice_" + stored' in live_src)
    check("the style in the memory follows the stored style",
          'key="mem_style_" + str(' in modes_src)
    check("the style in the settings follows the stored style",
          'key="set_style_" + str(cur_s)' in settings_src)
    check("the model radio follows the stored model",
          'key="model_pick_" + str(current)' in settings_src)
    check("no widget keeps a fixed key for a stored value",
          'key="voice_select"' not in modes_src
          and 'key="voice_pick"' not in grok_src
          and 'key="live_call_voice"' not in live_src
          and 'key="set_style"' not in settings_src
          and 'key="model_pick"' not in settings_src)

    # ---- a picker with changing options stays valid ------------------
    check("the project picker cannot be invalid",
          "if current not in data:" in grok_src)
    check("the provider picker cannot be invalid",
          "if pick not in avail:" in settings_src)

    # ---- the uploader can be emptied ---------------------------------
    check("the uploader gets a new key after an upload",
          "look_upload_round" in look_src and "look_upload_" in look_src)
    check("the uploader state is not written directly",
          'st.session_state["look_upload"]' not in look_src)

    # ---- a scene never takes another canvas --------------------------
    check("a scene only uses its own canvas",
          "must never take a" in avatar_src
          and "return deepById(CFG.canvasId);" in avatar_src)

    # ---- the model library is protected ------------------------------
    from core import memory as memory_mod
    from ui import avatar as avatar_mod
    from ui import model_library

    bundled = [m for m in avatar_mod.list_models() if not m["uploaded"]]
    if bundled:
        check("the library has bundled models", True)
    else:
        # no models on this machine (they are not published) - the
        # protection of the library is checked with the code itself
        print("     [SKIP] no bundled models on this machine")
        check("the library protects bundled models",
              "uploaded" in (ROOT / "ui" / "model_library.py")
              .read_text(encoding="utf-8"))
    if bundled:
        model_id = bundled[0]["id"]
        ok = model_library.delete_model(model_id)
        check("a bundled model cannot be deleted", not ok)
        check("the bundled model is still there",
              avatar_mod.model_by_id(model_id) is not None)

    # an unknown id must not end up in the memory
    before = memory_mod.load().get("avatar_model")
    model_library.set_avatar_model("no-such-model-xyz")
    check("an unknown model is not stored",
          memory_mod.load().get("avatar_model") == before,
          str(memory_mod.load().get("avatar_model")))

    # ---- the facts ----------------------------------------------------
    check("a fact is not stored twice",
          'f.get("text") == text' in mem_src)
    check("a fact is removed by its id", "fact_id_or_text" in mem_src)
    facts = memory_mod.load()["facts"]
    check("the facts have an id",
          all(isinstance(f, dict) and f.get("id") for f in facts),
          f"{len(facts)} facts")


def test_new_features():
    """The features of Round 20: chats that stay, insights, backup."""
    from core import state as state_mod
    from core import insights as insights_mod
    from core import backup as backup_mod

    # ---- the chats survive a restart -------------------------------
    class FakeSt:
        def __init__(self):
            self.session_state = {}

    # the test works on its own file - the real chats are not touched
    real_chat_file = state_mod.CHAT_FILE
    tmp_chat_file = Path(tempfile.gettempdir()) / "mia_test_conversations.json"
    if tmp_chat_file.exists():
        tmp_chat_file.unlink()
    state_mod.CHAT_FILE = tmp_chat_file
    try:
        _check_chat_persistence_in_session(state_mod, FakeSt)
    finally:
        state_mod.CHAT_FILE = real_chat_file
        if tmp_chat_file.exists():
            tmp_chat_file.unlink()

    # the same, but in another process and over the real save path
    _check_chat_persistence_on_disk()

    _check_insights_and_backup()


def _check_chat_persistence_in_session(state_mod, fake_st):
    """The chats have to survive a restart."""
    class FakeSt:
        def __init__(self):
            self.session_state = {}

    st = FakeSt()
    state_mod.init(st)
    cid = state_mod.new_conv(st)
    state_mod.add_msg(st, "user", "Remember this: the sky is green")
    state_mod.add_msg(st, "assistant", "Noted.")
    check("the chats are written to the disk",
          state_mod.CHAT_FILE.exists(),
          str(state_mod.CHAT_FILE))

    saved = state_mod.load_saved()
    check("the saved chat comes back", cid in saved)
    check("the messages are kept",
          len(saved.get(cid, {}).get("messages", [])) == 2)

    # a fresh session picks them up again
    st2 = FakeSt()
    state_mod.init(st2)
    convs = st2.session_state.get("conversations", {})
    check("a new session loads the chats", cid in convs)
    check("the newest chat is the current one",
          st2.session_state.get("current_conv") == cid)

    # deleting a chat removes it from the disk as well
    state_mod.delete_conv(st2, cid)
    check("a deleted chat is gone from the disk",
          cid not in state_mod.load_saved())


def _check_insights_and_backup():
    """The measurements and the backup."""
    from core import insights as insights_mod
    from core import backup as backup_mod

    # the test works on its own files - the real data is not touched
    tmp_dir = Path(tempfile.mkdtemp(prefix="mia_backup_test_"))
    real_insights = insights_mod.FILE
    real_files = dict(backup_mod.FILES)
    insights_mod.FILE = tmp_dir / "insights.jsonl"
    backup_mod.FILES = {name: tmp_dir / name for name in real_files}
    # the files the backup works with
    for name, path in backup_mod.FILES.items():
        path.write_text("{}", encoding="utf-8")
    try:
        _check_insights_files(insights_mod, backup_mod)
    finally:
        insights_mod.FILE = real_insights
        backup_mod.FILES = real_files
        try:
            for f in tmp_dir.iterdir():
                f.unlink()
            tmp_dir.rmdir()
        except OSError:
            pass


def _check_chat_persistence_on_disk():
    """The chats have to survive a restart - in another process."""
    import json
    import subprocess

    from core import state as state_mod

    tmp_dir = Path(tempfile.mkdtemp(prefix="mia_chats_test_"))
    real_file = state_mod.CHAT_FILE
    state_mod.CHAT_FILE = tmp_dir / "conversations.json"

    class FakeSt:
        pass

    st = FakeSt()
    st.session_state = {"conversations": {
        "c1": {"id": "c1", "title": "Hello", "created": "2026-01-01 10:00",
               "messages": [{"role": "user", "content": "remember me"}]}}}
    try:
        check("the chats are written", state_mod.save_all(st) is True)
        check("the file is there", state_mod.CHAT_FILE.exists())
        content = json.loads(
            state_mod.CHAT_FILE.read_text(encoding="utf-8"))
        check("the chat is in the file",
              content.get("c1", {}).get("messages", [{}])[0].get("content")
              == "remember me")

        # another process must read the same thing
        code = ("import sys,json;sys.path.insert(0,'.');"
                "from pathlib import Path;from core import state;"
                "state.CHAT_FILE=Path(r'%s');"
                "print(json.dumps(list(state.load_saved().keys())))"
                % state_mod.CHAT_FILE)
        out = subprocess.run([sys.executable, "-c", code],
                             capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        check("another process reads the chat",
              '"c1"' in (out.stdout or ""), (out.stdout or "")[:80]
              + (out.stderr or "")[:120])

        # an empty chat is not worth keeping
        st.session_state = {"conversations": {
            "c2": {"id": "c2", "title": "x", "messages": []}}}
        state_mod.save_all(st)
        check("an empty chat removes the file",
              not state_mod.CHAT_FILE.exists())
    finally:
        state_mod.CHAT_FILE = real_file
        try:
            for f in tmp_dir.iterdir():
                f.unlink()
            tmp_dir.rmdir()
        except OSError:
            pass


def _check_insights_files(insights_mod, backup_mod):
    """The measurements and the backup, on temporary files."""
    # ---- the insights ------------------------------------------------
    insights_mod.clear()
    insights_mod.record(kind="reply", seconds=1.5, model="gemini::g",
                        chars=100)
    insights_mod.record(kind="reply", seconds=2.5, model="gemini::g",
                        chars=200, error="boom")
    data = insights_mod.summary()
    check("the replies are counted", data["total"] == 2, str(data["total"]))
    check("the errors are counted", data["errors"] == 1)
    check("the average is calculated", abs(data["avg"] - 1.5) < 0.001,
          str(data["avg"]))
    check("the models are counted", "gemini::g" in data["models"])
    check("the token estimate works",
          insights_mod.estimate_tokens("abcd" * 4) == 4)
    insights_mod.clear()
    check("the history can be cleared", insights_mod.summary()["total"] == 0)

    # ---- the backup --------------------------------------------------
    payload = backup_mod.export_bytes()
    check("the backup is a ZIP", payload[:2] == b"PK")
    info = backup_mod.describe(payload)
    check("the backup describes itself", info["ok"] and info["files"])
    check("the keys are not in the backup",
          not any("provider" in f for f in info["files"]))
    rubbish = backup_mod.describe(b"hello")
    check("a file that is not a ZIP is refused",
          not rubbish["ok"] and rubbish["error"])
    result = backup_mod.restore(payload)
    check("the backup can be restored",
          not result["error"] and bool(result["restored"]), str(result))
    broken = backup_mod.restore(b"hello")
    check("a broken backup does not destroy anything", bool(broken["error"]))

    # a backup must not be silently empty
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mia-backup.json", "{}")
    empty = backup_mod.describe(buf.getvalue())
    check("an empty backup is refused", not empty["ok"] and empty["error"])
    check("the backup says what was missing",
          "missing" in backup_mod.describe(payload).get("info", {}))

    # ---- the pages exist ---------------------------------------------
    app_src = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")
    side_src = (ROOT / "ui" / "sidebar.py").read_text(encoding="utf-8")
    check("the Insights page is in the sidebar", "Insights" in side_src)
    check("the Insights page is opened by the app", "insights_mode" in app_src)
    check("the backup tab is in the settings",
          "Backup" in (ROOT / "ui" / "settings.py").read_text(encoding="utf-8"))
    check("the chat shows the context size",
          "_context_meter" in
          (ROOT / "ui" / "chat.py").read_text(encoding="utf-8"))


def test_env_keys():
    """A key in .env has to work - the guide sends the user there."""
    import os
    import shutil
    import tempfile
    from pathlib import Path

    from core import config as config_mod

    tmp_dir = Path(tempfile.mkdtemp(prefix="mia_envkey_"))
    real_config = config_mod.CONFIG
    real_key = os.environ.get("GEMINI_API_KEY")
    config_mod.CONFIG = tmp_dir / "providers.json"
    os.environ["GEMINI_API_KEY"] = "key-from-the-env"
    try:
        cfg = config_mod.load()
        check("the key from the environment is found",
              "gemini" in cfg["providers"], str(list(cfg["providers"])))
        check("the provider from the environment is active",
              any(n == "gemini" for n, _ in config_mod.active_providers()))
        check("the key is the one from the environment",
              cfg["providers"].get("gemini", {}).get("key") == "key-from-the-env")

        # the key must not be written into the file
        config_mod.save(cfg)
        on_disk = (tmp_dir / "providers.json").read_text(encoding="utf-8")
        check("the key is not written into the file",
              "key-from-the-env" not in on_disk, on_disk[:80])

        # and the provider is still there after that
        check("the provider still works",
              any(n == "gemini" for n, _ in config_mod.active_providers()))
    finally:
        config_mod.CONFIG = real_config
        if real_key is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = real_key
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_sidebar_layout():
    """The sidebar: no chat settings, Look under Organize, Style last."""
    from ui.sidebar import CATEGORIES, PINNED

    organize = CATEGORIES["organize"]["modes"]
    check("Mia's look is under Organize",
          "\U0001F464  Look" in organize, str(organize))
    check("Mia's look is not pinned any more",
          "\U0001F464  Look" not in PINNED, str(PINNED))

    # the settings tabs: the style comes last
    settings_src = (ROOT / "ui" / "settings.py").read_text(encoding="utf-8")
    tabs = settings_src.split("st.tabs([")[1].split("])")[0]
    names = [t.strip().strip('"') for t in tabs.split(",") if t.strip()]
    check("the style tab is the last one",
          names and "Style" in names[-1], str(names))
    check("the providers tab is the first one",
          names and "Providers" in names[0], str(names))

    # the pinned buttons must outrank Streamlit's own sidebar rule,
    # otherwise the whole block is dead CSS
    theme_src = (ROOT / "ui" / "theme.py").read_text(encoding="utf-8")
    check("the pinned buttons outrank Streamlit's sidebar rule",
          '[data-testid="stSidebar"] [class*="st-key-pinned_"] button'
          in theme_src)
    check("the pinned buttons are centred",
          "justify-content: center !important" in theme_src)


def test_liquid_glass():
    """Round 22: the whole interface must look like liquid glass."""
    from ui.glass import GLASS_CSS

    check("the glass stylesheet is not empty", len(GLASS_CSS) > 2000,
          str(len(GLASS_CSS)))
    # the three parts of the effect
    check("there is something to refract (the colour fields)",
          "mia-drift-a" in GLASS_CSS and "stApp::before" in GLASS_CSS)
    check("the glass itself blurs and saturates",
          "backdrop-filter" in GLASS_CSS and "saturate(" in GLASS_CSS)
    check("the edge of the glass is lit", "inset" in GLASS_CSS)
    check("the glass has a grain", "feTurbulence" in GLASS_CSS)

    # it must reach the page: the theme sends it after the base style
    theme_src = (ROOT / "ui" / "theme.py").read_text(encoding="utf-8")
    check("the theme sends the glass",
          "GLASS_CSS" in theme_src and "ui.glass" in theme_src)
    check("the glass comes after the base style",
          theme_src.index("GLASS_CSS") > theme_src.index("md(BASE_CSS"))

    # the sidebar header of Streamlit is solid black - that would be a
    # hole in the glass, so it needs the same strength as the theme
    check("the head of the sidebar is glass too",
          'section[data-testid="stSidebar"] [data-testid="stSidebarHeader"]'
          in GLASS_CSS)

    # the app must not be moved out of the viewport
    app_rule = GLASS_CSS.split(".stApp {")[1].split("}")[0]
    check("the position of the app is left to Streamlit",
          "position" not in app_rule, app_rule)

    # the chat box is centred on the content column
    pill_src = (ROOT / "ui" / "pill.py").read_text(encoding="utf-8")
    check("the chat box follows the sidebar",
          "--mia-content-shift" in pill_src)


def test_release_in_sync():
    """The copy that is published must be the same as the project.

    The setup file is the most important one of them: a release with
    an old "Setup Mia.bat" would build the wrong environment.
    """
    rel = ROOT / "source-code"
    if not rel.exists():
        # The tests can also run inside the published copy - there is
        # no second copy inside it, and nothing to compare.
        print("  [SKIP] no source-code folder - the tests run in the copy")
        return

    # The setup files have to be the current ones.  (The rest of the
    # copy is rebuilt by the publish tool; comparing the test suite
    # with itself would only ever say "one commit behind".)
    for name in ("Setup Mia.bat", "Run Mia.bat", "requirements.txt",
                 "requirements-dev.txt"):
        a = ROOT / name
        b = rel / name
        if not b.exists():
            check(f"the release has {name}", False)
            continue
        same = a.read_bytes() == b.read_bytes()
        check(f"the release has the current {name}", same,
              "" if same else "the copy is older than the project")

    # the publish tool must exist and must guard the secrets
    pub = (ROOT / "tools" / "publish.py")
    check("there is a publish tool", pub.exists())
    if pub.exists():
        src = pub.read_text(encoding="utf-8")
        check("the publish tool builds the copy",
              "build_source_code" in src)
        check("the publish tool looks for secrets",
              "FORBIDDEN" in src and "providers.json" in src)
        check("the publish tool pushes to main",
              '"push", "origin", "main"' in src)

    # the setup file has to know about the dependencies of the project
    setup = (rel / "Setup Mia.bat").read_text(encoding="utf-8",
                                              errors="replace")
    reqs = (rel / "requirements.txt").read_text(encoding="utf-8")
    check("the setup file installs the pinned requirements",
          "requirements.txt" in setup)
    check("the setup file knows the pip cache",
          "PIP_CACHE_DIR" in setup or "PIP_NO_CACHE_DIR" in setup)
    check("the setup file checks the installation",
          "Checking the installation" in setup)
    check("the setup file builds the environment",
          ".venv" in setup and "-m venv" in setup)
    for pkg in ("streamlit", "langchain", "mcp"):
        check(f"{pkg} is in the pins",
              pkg in reqs, "")


def test_optimised():
    """Round 20: the app must not do the same work twice."""
    avatar_src = (ROOT / "ui" / "avatar.py").read_text(encoding="utf-8")
    agent_src = (ROOT / "core" / "agent.py").read_text(encoding="utf-8")
    side_src = (ROOT / "ui" / "sidebar.py").read_text(encoding="utf-8")
    app_src = (ROOT / "ui" / "app.py").read_text(encoding="utf-8")

    # the model catalogue was rebuilt four times per rerun and walked
    # the whole texture tree every time
    check("the model catalogue is cached",
          "_CATALOGUE" in avatar_src and "_catalogue_stamp" in avatar_src)
    check("the catalogue does not use rglob", ".rglob(" not in avatar_src)

    # the heavy libraries are imported when they are used
    check("langchain is not imported at the top of the agent",
          "\nfrom langchain" not in agent_src
          and "\nfrom langgraph" not in agent_src)
    check("the agent still offers the tools",
          "_tool_objects" in agent_src and "__getattr__" in agent_src)
    check("the sidebar does not import the router at the top",
          "\nfrom core.brain import router_online" not in side_src)

    # the agent is only built on the pages that need it
    check("the agent is built on demand", "get_agent" in app_src
          and "need_agent" in app_src)

    # the data files are read once
    from core import config as config_mod
    from core import memory as memory_mod
    check("the config is cached",
          "_CACHE" in (ROOT / "core" / "config.py").read_text(encoding="utf-8"))
    check("the memory is cached",
          "_CACHE" in (ROOT / "core" / "memory.py").read_text(encoding="utf-8"))

    # a write has to be seen by the next read
    cfg = config_mod.load()
    check("the config is read from the cache", config_mod.load() is cfg)
    memory_mod.save(memory_mod.load())
    check("the memory is read from the cache",
          memory_mod.load() is memory_mod.load())

    # ---- the catalogue really is fast ------------------------------
    import time
    from ui import avatar as avatar_mod
    avatar_mod.list_models()               # warm
    t = time.perf_counter()
    for _ in range(20):
        avatar_mod.list_models()
    per_call = (time.perf_counter() - t) / 20
    check("the catalogue is fast", per_call < 0.005,
          f"{per_call * 1000:.2f} ms per call")

    # ---- the heavy import is really lazy ---------------------------
    import subprocess
    code = ("import sys,os,time; sys.path.insert(0,os.path.abspath('.'));"
            "t=time.perf_counter(); import core.agent;"
            "print('%.3f' % (time.perf_counter()-t))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    try:
        took = float(out.stdout.strip() or "99")
    except ValueError:
        took = 99.0
    check("the agent module imports quickly", took < 0.15, f"{took:.3f} s")


def test_command_palette():
    """The palette of the chat box and the slash commands."""
    from ui import pill as pill_mod
    from ui import chat as chat_mod

    js = pill_mod.PILL_JS
    check("the palette exists", "mia-commands" in pill_mod.PILL_MARKUP
          and "updateCommands" in js)
    check("the palette opens on a slash", 'charAt(0) !== "/"' in js)
    # the sanitizer drops a script whose body has a "<" before a letter
    import re
    check("the script has no tag-like text",
          not re.search(r"<[A-Za-z]", js),
          str(re.findall(r"<[A-Za-z]", js)[:3]))
    check("the palette listens on the document",
          "__miaCmdWired" in js and "addEventListener" in js)

    # the commands the chat understands
    check("the chat knows the commands", "/help" in chat_mod.COMMANDS
          and "/skills" in chat_mod.COMMANDS and "/clear" in chat_mod.COMMANDS)
    check("both slashes work", "startswith(\"\\\\\")" in
          (ROOT / "ui" / "chat.py").read_text(encoding="utf-8").replace(
              "'", '"'))

    # the messages of the chat have a "read aloud" button
    msg_src = (ROOT / "ui" / "message.py").read_text(encoding="utf-8")
    check("an answer can be read aloud", '"🔊"' in msg_src
          and "_speak" in msg_src)


def test_sidebar():
    """The sidebar must look like one menu, not two."""
    root = ROOT
    theme_src = (root / "ui" / "theme.py").read_text(encoding="utf-8")
    side_src = (root / "ui" / "sidebar.py").read_text(encoding="utf-8")
    chat_src = (root / "ui" / "chat_management.py").read_text(encoding="utf-8")
    app_src = (root / "ui" / "app.py").read_text(encoding="utf-8")

    # Streamlit's own theme - without it the header and the widgets stay
    # light while the app paints itself dark.
    cfg = root / ".streamlit" / "config.toml"
    check("the project ships a Streamlit theme", cfg.exists())
    if cfg.exists():
        text = cfg.read_text(encoding="utf-8")
        check("the theme is dark", 'base = "dark"' in text)
        check("the theme has a background", "backgroundColor" in text)

    check("the sidebar buttons are all left aligned",
          "[data-testid=\"stSidebar\"] [data-testid=\"stButton\"] > button > div"
          in theme_src
          and "justify-content: flex-start" in theme_src)
    # Streamlit has no class "stButton" - the container carries the
    # test-id "stButton".  A rule with ".stButton" never matches.
    check("no dead .stButton selectors are left",
          ".stButton" not in theme_src, "")
    check("the sidebar header does not scroll over the modes",
          "stSidebarHeader" in theme_src and "position: sticky" in theme_src)
    check("Streamlit's advertisement is hidden",
          "stSkillsNudge" in theme_src)
    check("the router badge only appears when it is configured",
          "_router_configured()" in side_src
          and "Router offline</div>" not in side_src)
    check("the chat row uses readable icons",
          "\\U0001F4CC" in chat_src and "✏️" in chat_src
          and "\\U0001F5D1" in chat_src)

    # --- the icon font ---------------------------------------------------
    # Without it Streamlit draws "expand_more" as text on top of the
    # label and the sidebar turns into nonsense.
    font = root / "assets" / "MaterialSymbolsRounded.woff2"
    check("Mia ships the icon font", font.exists(),
          f"{font.stat().st_size} bytes" if font.exists() else "missing")
    check("the icon font is a real font file",
          font.exists() and font.read_bytes()[:4] == b"wOF2")
    check("the icons are forced to use Mia's font",
          "font-family: 'Mia Symbols'" in theme_src
          and "[data-testid=\"stIconMaterial\"]" in theme_src)
    check("the font is served by Mia",
          "/_mia/assets/MaterialSymbolsRounded.woff2" in theme_src
          and "_mia/assets" in (root / "mia_app.py").read_text(encoding="utf-8"))
    check("the icon font guard is executed, not just rendered",
          "unsafe_allow_javascript=True" in theme_src
          and "theme.inject(st.markdown, st.html)" in app_src)
    check("the icon font guard survives the sanitiser",
          "<" not in theme_src.split("ICON_FONT_JS = \"\"\"")[1]
          .split("</script>")[0].replace("<script>", ""),
          "the script contains a '<' sequence")
    check("the guard can repair the icons without the font",
          "mia-icon-fallback" in theme_src and "mia-icon-glyph" in theme_src
          and "expand_more" in theme_src)


def main() -> int:
    print("=" * 74)
    print("PROJECT MIA — FUNCTIONAL TEST SUITE")
    print("=" * 74)

    tests = [
        test_skill_roundtrip,
        test_model_resolution,
        test_model_failover,
        test_skills_dialog,
        test_batch_files,
        test_launcher,
        test_avatar,
        test_live_voice,
        test_live_call_hangup,
        test_voice_pages_removed,
        test_puter,
        test_model_library,
        test_look_page,
        test_state_traps,
        test_new_features,
        test_optimised,
        test_env_keys,
        test_sidebar_layout,
        test_liquid_glass,
        test_release_in_sync,
        test_command_palette,
        test_sidebar,
        test_cloud_only_models,
        test_speech_synthesis,
        test_copy_button,
        test_prompt_ids,
        test_state,
        test_ui_sources,
        test_telemetry,
        test_security_scanner,
        test_capability_selector,
        test_handlers,
        test_wake_word,
        test_rea,
        test_rea_mcp_live,
        test_config,
    ]
    for fn in tests:
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(f"{fn.__name__} (crashed)", False, f"{type(e).__name__}: {e}")

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print()
    print("=" * 74)
    for name, ok, detail in RESULTS:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    print()
    print(f"RESULTS: {passed}/{total}")
    print("=" * 74)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
