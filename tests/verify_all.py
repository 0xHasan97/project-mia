"""Full end-to-end verification suite for Project Mia.

Runs every layer in order and prints one consolidated verdict:

1. Compile            - all Python sources byte-compile
2. Imports            - every app module imports cleanly
3. Pill regression    - chat-box controls exist, are guarded, and the script
                        actually executes and builds them
4. App test suite     - core functional tests (offline-safe)
5. UI modes           - every mode renders with no exception or error
6. Live call config   - token/proxy route is wired and configured
7. HTTP server        - the running app answers on its real endpoints
8. Browser end-to-end - a real browser chats with the model, opens every
                        mode, exercises the skills / settings / prompts /
                        copy flows and starts a live voice call

Usage:
    .venv\\Scripts\\python.exe tests\\verify_all.py
    .venv\\Scripts\\python.exe tests\\verify_all.py --no-server
"""
from __future__ import annotations

import argparse
import importlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

# The console default (cp1252) cannot encode the emoji used by the mode
# names; without this the UI-mode section dies with UnicodeEncodeError.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

RESULTS: list[tuple[str, bool, str]] = []


def section(title: str) -> None:
    print()
    print("=" * 74)
    print(title)
    print("=" * 74)


def record(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    # The output is UTF-8 (the models have Chinese names); the console
    # of Windows is not, so the decoding is done here.
    kw.setdefault("encoding", "utf-8")
    kw.setdefault("errors", "replace")
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=str(ROOT), **kw)


# ----------------------------------------------------------------------
section("1. COMPILE")
# ----------------------------------------------------------------------
targets = ["core", "ui", "handlers", "voice", "integrations", "tests"]
files = ["mia.py", "mia_app.py", "test_suite.py", "test_suite_v2.py"]
r = run([PY, "-m", "compileall", "-q", *targets, *files])
record("all sources compile", r.returncode == 0,
       "" if r.returncode == 0 else (r.stdout or r.stderr)[:200])

# ----------------------------------------------------------------------
section("2. IMPORTS")
# ----------------------------------------------------------------------
MODULES = [
    "core.agent", "core.automations", "core.brain", "core.config",
    "core.grok", "core.handlers", "core.imagegen", "core.live_call",
    "core.memory", "core.prompts", "core.skills", "core.state",
    "core.tts", "core.telemetry", "core.security_insights",
    "core.capability_selector",
    "core.rea_integration", "core.rea_integration.manager",
    "core.rea_integration.mia_integration",
    "handlers.pdf_export",
    "integrations.email_send", "integrations.web_scrape",
    "integrations.youtube",
    "ui.app", "ui.chat", "ui.chat_settings", "ui.grok_modes",
    "ui.live_call_mode", "ui.modes", "ui.pill", "ui.sidebar", "ui.theme",
    "ui.message", "ui.plugins", "ui.export_ui", "ui.skills_mode",
    "voice.wake_word", "mia_app",
]
sys.path.insert(0, str(ROOT))
failed: list[str] = []
for name in MODULES:
    try:
        importlib.import_module(name)
    except Exception as e:  # noqa: BLE001
        failed.append(f"{name}: {type(e).__name__}: {e}")
record(f"{len(MODULES) - len(failed)}/{len(MODULES)} modules import",
       not failed, "; ".join(failed[:3]))

# ----------------------------------------------------------------------
section("3. PILL REGRESSION (chat box controls)")
# ----------------------------------------------------------------------
r = run([PY, str(ROOT / "tests" / "test_pill.py")])
ok = r.returncode == 0 and "PILL OK" in r.stdout
record("pill: controls present, guarded, executable", ok,
       "" if ok else (r.stdout + r.stderr)[-250:])

# ----------------------------------------------------------------------
section("4. APP TEST SUITE")
# ----------------------------------------------------------------------
import os
env = dict(os.environ, MIA_TEST_OFFLINE="1", PYTHONIOENCODING="utf-8")
r = run([PY, str(ROOT / "test_suite.py")], env=env)
summary = ""
for line in r.stdout.splitlines():
    if line.startswith("RESULTS:"):
        summary = line.strip()
ok = "RESULTS: 34/34" in r.stdout or (
    summary and summary.split()[1].split("/")[0] == summary.split()[1].split("/")[1])
record("test_suite.py", ok, summary)

# ----------------------------------------------------------------------
section("5. UI MODES RENDER")
# ----------------------------------------------------------------------
MODES = [
    "\u270E  Chat",
    "\U0001F3A7  Live Call",
    "\U0001F52C  DeepSearch",
    "\U0001F3A8  Imagine",
    "\U0001F5BC\uFE0F  Image Compare",
    "\U0001F4D0  Canvas",
    "\u26A1  Prompts",
    "\u2601\uFE0F  Puter",
    "\U0001F4C4  Library",
    "\U0001F5A5\uFE0F  Screen",
    "\U0001F4F7  Camera",
    "\U0001F575\uFE0F  Reverse Engineer",
    "\U0001F4C1  Projects",
    "\U0001F552  Automations",
    "\U0001F50C  Integrations",   # NB: the sidebar uses the plug emoji
    "\U0001F9E0  Memory",
    "\u2699\uFE0F  Settings",
    "\U0001F9E9  Plugins",
    "\U0001F9F0  Skills",
    "\U0001F4CA  Insights",
    "\U0001F464  Look",
]
try:
    from streamlit.testing.v1 import AppTest

    # Every mode name must exist in the sidebar, otherwise the check
    # silently exercises a mode the app does not have.
    from ui.sidebar import CATEGORIES, PINNED
    known = {m for c in CATEGORIES.values() for m in c["modes"]} | set(PINNED)
    unknown = [m for m in MODES if m not in known]
    record("all mode names exist in the sidebar", not unknown,
           "; ".join(unknown[:3]))

    bad = []
    for mode in MODES:
        at = AppTest.from_file(str(ROOT / "ui" / "app.py"), default_timeout=300)
        at.run()
        at.session_state["mode_radio"] = mode
        at.run()
        exc, err = len(at.exception), len(at.error)
        if exc or err:
            detail = ""
            if exc:
                detail = str(at.exception[0].value)[:100]
            elif err:
                detail = str(at.error[0].value)[:100]
            bad.append(f"{mode}: exc={exc} err={err} {detail}")
        print(f"  {'OK  ' if not (exc or err) else 'FAIL'} {mode!r}")
    record(f"{len(MODES) - len(bad)}/{len(MODES)} modes clean", not bad,
           "; ".join(bad[:2]))
except Exception as e:  # noqa: BLE001
    record("UI modes render", False, f"{type(e).__name__}: {e}")

# ----------------------------------------------------------------------
section("6. LIVE CALL WIRING")
# ----------------------------------------------------------------------
try:
    from core import live_call

    record("live_call.is_available()", live_call.is_available(),
           f"model={live_call.LIVE_MODEL}")
    from ui import live_call_mode

    record("live_call_mode.render exists", callable(live_call_mode.render))
    app_src = (ROOT / "mia_app.py").read_text(encoding="utf-8")
    record("WebSocket proxy route registered", "/_mia/live_ws" in app_src)
    record("no stale token route", "/_mia/live_token" not in app_src)
except Exception as e:  # noqa: BLE001
    record("live call wiring", False, f"{type(e).__name__}: {e}")

# ----------------------------------------------------------------------
section("7. HTTP SERVER")
# ----------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--no-server", action="store_true")
args, _ = parser.parse_known_args()

if args.no_server:
    print("  (skipped)")
else:
    try:
        import requests

        base = "http://127.0.0.1:8501"
        for path, label in [("/", "app root"),
                            ("/_stcore/health", "health"),
                            ("/_mia/live_config", "live_config")]:
            try:
                resp = requests.get(base + path, timeout=25)
                record(label, resp.status_code == 200, f"HTTP {resp.status_code}")
            except Exception as e:  # noqa: BLE001
                record(label, False, f"{type(e).__name__}")
    except ImportError:
        record("requests available", False, "requests not installed")

# ----------------------------------------------------------------------
section("8. BROWSER END-TO-END")
# ----------------------------------------------------------------------
if args.no_server:
    print("  (skipped)")
else:
    for script, label in [("tests/e2e_live.py", "live browser walk"),
                          ("tests/e2e_flows.py", "browser flows"),
                          ("tests/e2e_modes.py", "every page opens"),
                          ("tests/e2e_avatar.py", "3D avatar"),
                          ("tests/e2e_look.py", "Mia's look (the model library)"),
                          ("tests/e2e_livecall.py", "live call (Gemini live model)"),
                          ("tests/e2e_features.py", "insights and backup"),
                          ("tests/e2e_perf.py", "the pages are fast")]:
        proc = run([sys.executable, str(ROOT / script)])
        ok = proc.returncode == 0
        detail = ""
        if not ok:
            tail = [l for l in (proc.stdout or "").splitlines()
                    if "FAIL" in l or "Traceback" in l]
            detail = tail[-1][:120] if tail else f"exit {proc.returncode}"
        record(label, ok, detail)

# ----------------------------------------------------------------------
section("SUMMARY")
# ----------------------------------------------------------------------
passed = sum(1 for _, ok, _ in RESULTS if ok)
total = len(RESULTS)
for name, ok, detail in RESULTS:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
print()
print(f"TOTAL: {passed}/{total} checks passed")
print("=" * 74)
sys.exit(0 if passed == total else 1)
