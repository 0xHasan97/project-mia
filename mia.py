"""Mia — CLI entry point."""

import argparse, importlib.util, os, subprocess, sys
from pathlib import Path

BASE = Path(__file__).parent
os.chdir(BASE)
ENV = BASE / ".env"

ENV_TEMPLATE = """# Optional — you can also add keys in the app's Settings page
FREELMAPI_URL=http://127.0.0.1:31415
FREELMAPI_KEY=
GROQ_API_KEY=
GEMINI_API_KEY=
HF_TOKEN=
TOGETHER_API_KEY=
OPENAI_API_KEY=
STABILITY_API_KEY=
"""

REQUIRED = [
    ("streamlit", "streamlit"),
    ("langchain", "langchain"),
    ("langchain-openai", "langchain_openai"),
    ("langchain-groq", "langchain_groq"),
    ("langchain-google-genai", "langchain_google_genai"),
    ("langgraph", "langgraph"),
    ("langgraph-checkpoint-sqlite", "langgraph.checkpoint.sqlite"),
    ("ddgs", "ddgs"), ("pypdf", "pypdf"),
    ("python-docx", "docx"), ("pandas", "pandas"),
    ("mss", "mss"), ("pillow", "PIL"),
    ("python-dotenv", "dotenv"),
    ("groq", "groq"), ("google-genai", "google.genai"),
    ("requests", "requests"), ("psutil", "psutil"),
    ("uvicorn", "uvicorn"), ("starlette", "starlette"),
    ("websockets", "websockets"),
    ("mcp", "mcp"),
    ("fpdf2", "fpdf"),
    ("youtube-transcript-api", "youtube_transcript_api"),
    ("beautifulsoup4", "bs4"),
]


def _missing():
    out = []
    for pip_name, imp in REQUIRED:
        found = False
        try:
            if importlib.util.find_spec(imp) is not None:
                found = True
        except Exception:
            try:
                __import__(imp); found = True
            except Exception:
                pass
        if not found:
            out.append(pip_name)
    return out


def pip_env() -> dict:
    """An environment for pip that cannot get stuck.

    pip keeps its cache in the profile of the user.  When that folder
    cannot be written - a locked down profile, a roaming profile, a
    disk that is full - pip does not fail, it *waits for ever*.  The
    installation then looks like it hangs, with no output at all.

    A cache inside the project is better anyway (it belongs to Mia).
    If even that cannot be written, pip runs without a cache - slower,
    but it finishes.
    """
    env = dict(os.environ)
    cache = BASE / ".pip-cache"
    try:
        cache.mkdir(parents=True, exist_ok=True)
        probe = cache / ".probe"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
        env["PIP_CACHE_DIR"] = str(cache)
        env.pop("PIP_NO_CACHE_DIR", None)
    except Exception:
        env["PIP_NO_CACHE_DIR"] = "1"
        env.pop("PIP_CACHE_DIR", None)
    return env


def install_deps():
    m = _missing()
    if not m:
        print("Dependencies: OK"); return True
    print(f"Installing {len(m)} package(s)...")
    subprocess.run([sys.executable, "-m", "pip", "install", *m],
                   check=False, env=pip_env())
    return not _missing()


def ensure_env():
    if ENV.exists(): return False
    ENV.write_text(ENV_TEMPLATE, encoding="utf-8"); return True


def load_env():
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV)
    except ImportError:
        pass


def check():
    load_env()
    print("=" * 60); print("  Mia — check"); print("=" * 60)
    v = sys.version_info
    print(f"\nPython: {v.major}.{v.minor}.{v.micro}")
    m = _missing()
    print(f"Dependencies: {'OK' if not m else 'MISSING: ' + ', '.join(m)}")
    print(f".env: {'OK' if ENV.exists() else 'MISSING'}")
    if ENV.exists():
        for k in ["FREELMAPI_URL", "FREELMAPI_KEY", "GROQ_API_KEY",
                  "GEMINI_API_KEY", "HF_TOKEN"]:
            val = os.getenv(k, "")
            # Never print a usable prefix of a secret.
            print(f"   {k}: {(val[:4] + '…' + val[-2:] + f' ({len(val)} chars)') if val else '(empty)'}")
    url = os.getenv("FREELMAPI_URL", "http://127.0.0.1:31415")
    key = os.getenv("FREELMAPI_KEY", "")
    print(f"\nFreeLLMAPI at {url}")
    try:
        import requests
        r = requests.get(f"{url}/v1/models",
                         headers={"Authorization": f"Bearer {key}"}, timeout=5)
        if r.status_code == 200:
            print(f"   OK — {len(r.json().get('data', []))} models")
        else:
            print(f"   FAIL — HTTP {r.status_code}")
    except Exception as e:
        print(f"   FAIL — {e}")
    print("=" * 60)


def run():
    print("=" * 60); print("  Mia"); print("=" * 60)
    if not install_deps():
        input("Missing deps. Press Enter."); sys.exit(1)
    if ensure_env():
        print(f"\nCreated .env at {ENV}. You can add keys there or in the app.")
        input("Press Enter."); sys.exit(0)
    load_env()
    if getattr(sys, "frozen", False):
        from ui.app import main as app_main
        app_main(); return
    import socket
    def is_port_in_use(port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(('127.0.0.1', port)) == 0

    # Serve through the ASGI entry point so the app and the live-call
    # WebSocket proxy share one origin. Plain `streamlit run` cannot
    # register /_mia/live_ws, which would break real-time calls.
    import uvicorn
    os.environ.setdefault("MIA_PORT", "8501")
    port = int(os.environ["MIA_PORT"])
    host = os.getenv("MIA_HOST", "127.0.0.1")
    url = f"http://localhost:{port}"

    # The address has to be known before the check below: when Mia is
    # already running, this is the address that is printed and opened.
    if is_port_in_use(port):
        print("\nMia is already running on port " + str(port) + ".")
        print(f"Open {url} in your browser.")
        _open_browser(url)
        return

    print("\nStarting Mia ...")
    print("Press Ctrl+C to stop.\n")

    _open_browser_soon(url, port)
    # access_log=False keeps the window readable - the browser polls the
    # server constantly and every poll would otherwise be logged.
    uvicorn.run("mia_app:app", host=host, port=port, log_level="warning",
                access_log=False)


def _open_browser(url: str) -> bool:
    """Open ``url`` in the default browser. True when it worked."""
    try:
        import webbrowser
        if webbrowser.open(url, new=2):
            return True
    except Exception:
        pass
    if hasattr(os, "startfile"):
        try:
            os.startfile(url)  # noqa: S606
            return True
        except Exception:
            pass
    return False


def _open_browser_soon(url: str, port: int, timeout: float = 30.0) -> None:
    """Open the browser once the server really answers.

    Polls the health endpoint (not just the TCP port) in a daemon
    thread, so the tab is never opened on a half-started server.  If no
    browser can be launched the URL is printed, so the user can open it
    by hand.
    """
    import threading
    import time

    def wait_and_open() -> None:
        import urllib.error
        import urllib.request

        deadline = time.time() + timeout
        healthy = False
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as r:
                    if r.status == 200:
                        healthy = True
                        break
            except Exception:
                pass
            time.sleep(0.4)

        if not healthy:
            print(f"  Mia is not answering yet - open {url} in your browser.",
                  flush=True)
            return

        opened = _open_browser(url)
        print(f"  Mia is ready -> {url}", flush=True)
        if opened:
            print("  Browser opened.", flush=True)
        else:
            print("  Could not open a browser automatically.", flush=True)
            print(f"  Open this address yourself:  {url}", flush=True)

    threading.Thread(target=wait_and_open, daemon=True).start()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--setup", action="store_true")
    a = p.parse_args()
    if a.check: check(); return
    if a.setup:
        install_deps(); ensure_env()
        print("Done. Run: py mia.py"); return
    run()


if __name__ == "__main__":
    main()
