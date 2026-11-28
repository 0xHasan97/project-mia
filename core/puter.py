"""Puter — 500+ AI models, cloud files and a key-value store.

Puter works in two ways, and Mia uses both of them.

**1. As a provider (server side).**
Puter speaks the OpenAI protocol at
``https://api.puter.com/puterai/openai/v1``.  With a Puter auth token
Mia can therefore use Claude, GPT, Gemini, DeepSeek, Grok and 590 other
models as *her brain* — the same way the other providers work.  The
account of the user pays for the usage (the "user-pays model"), so Mia
the developer never needs a key.

**2. As tools (browser side).**
``https://js.puter.com/v2/`` is a browser SDK with everything the
documentation lists: chat, txt2img, img2txt, txt2speech, speech2txt,
txt2vid, speech2speech, realtime, listModels, the key-value store, the
cloud storage, the permissions and the account.  It only exists in the
browser, so the page that uses it (see :mod:`ui.puter_mode`) runs it
there.

The two halves talk to each other through a tiny bridge: the browser
polls ``/_puter/poll`` for work and posts the answer to
``/_puter/result``.  That way Python can ask the browser to draw a
picture or to read a text aloud, and the result comes back into Mia.

Nothing here is invented - every URL and every name comes from
https://docs.puter.com/
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from typing import Any

from dotenv import load_dotenv

load_dotenv()

#: The browser SDK.
SDK_URL = "https://js.puter.com/v2/"

#: The Puter API (OpenAI compatible).
API_BASE = "https://api.puter.com/puterai/openai/v1"

#: Chat completions - the same protocol as OpenAI.
CHAT_URL = f"{API_BASE}/chat/completions"

#: The realtime voice endpoint (OpenAI realtime events over a socket).
REALTIME_URL = "wss://api.puter.com/puterai/openai/v1/realtime"

#: What the models of the account cost.
COSTS_URL = "https://api.puter.com/metering/allCosts"

#: The usage of the account.
USAGE_URL = "https://api.puter.com/puterai/usage"

#: The realtime models the endpoint accepts.
REALTIME_MODELS = [
    "gpt-realtime-2.1-mini",
    "gpt-realtime-2.1",
    "gpt-realtime-2",
    "gpt-realtime-1.5",
    "gpt-realtime",
    "gpt-realtime-mini",
]

DOCS = "https://docs.puter.com/"

#: Where a person gets the token that the server side needs.
TOKEN_HELP = "https://developer.puter.com/tutorials/puter-auth-token/"

#: A few models to start with.  Puter lists 590; the bare names are the
#: ones the documentation uses in its examples.
DEFAULT_MODELS = [
    "gpt-5.4-nano",
    "gpt-5.5",
    "gpt-6-luna",
    "claude-opus-4-8",
    "claude-sonnet-4-6",
    "claude-haiku-4-5",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "deepseek-chat",
    "grok-4",
]


# ----------------------------------------------------------------------
# the token
# ----------------------------------------------------------------------
def token() -> str:
    """The Puter auth token, if there is one.

    It comes from the Settings page (stored in ``data/providers.json``
    like every other provider) or from ``PUTER_TOKEN`` in the
    environment / ``.env``.
    """
    stored = ""
    try:
        from core import config
        info = (config.load().get("providers") or {}).get("puter") or {}
        stored = (info.get("key") or "").strip()
    except Exception:
        stored = ""
    if stored:
        return stored
    return (os.getenv("PUTER_TOKEN") or "").strip()


def is_configured() -> bool:
    """True when Mia can call Puter on her own."""
    return bool(token())


def headers() -> dict:
    """The headers of a server side call."""
    tok = token()
    return {"Authorization": f"Bearer {tok}",
            "Content-Type": "application/json"}


# ----------------------------------------------------------------------
# the server side calls
# ----------------------------------------------------------------------
def chat(messages, model: str = "", timeout: int = 120) -> str:
    """Ask a model a question (server side, needs a token).

    ``messages`` is the OpenAI format - a list of
    ``{"role": ..., "content": ...}``.
    """
    import requests

    if not token():
        raise RuntimeError(
            "Puter has no token. Get one at " + TOKEN_HELP +
            " and paste it into Settings, or put PUTER_TOKEN in the "
            ".env file.")
    payload = {
        "model": model or DEFAULT_MODELS[0],
        "messages": list(messages),
    }
    resp = requests.post(CHAT_URL, headers=headers(),
                         data=json.dumps(payload), timeout=timeout)
    if resp.status_code >= 400:
        raise RuntimeError(f"Puter said {resp.status_code}: "
                           f"{resp.text[:300]}")
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"] or ""
    except Exception:
        return json.dumps(data)[:2000]


def costs() -> dict:
    """What every model of the account costs (needs a token)."""
    import requests

    if not token():
        return {}
    try:
        resp = requests.get(COSTS_URL, headers=headers(), timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return {}


def usage() -> dict:
    """The monthly usage of the account (empty when it cannot be read)."""
    import requests

    if not token():
        return {}
    try:
        resp = requests.get(USAGE_URL, headers=headers(), timeout=15)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return {}


# ----------------------------------------------------------------------
# the bridge between Python and the browser
# ----------------------------------------------------------------------
class _Bridge:
    """The work that travels between the page and Python.

    The browser polls :func:`jobs`, runs the job and posts the answer
    with :func:`finish`.  Python waits for the answer with
    :func:`browser_call`.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs: dict[str, dict] = {}      # id -> job
        self.results: dict[str, dict] = {}    # id -> answer

    def add(self, op: str, args: dict) -> str:
        jid = uuid.uuid4().hex[:12]
        with self.lock:
            self.jobs[jid] = {"id": jid, "op": op, "args": args,
                              "taken": False, "made": time.time()}
        return jid

    def take(self) -> dict:
        """The oldest job that nobody has taken yet."""
        with self.lock:
            for jid, job in self.jobs.items():
                if not job.get("taken"):
                    job["taken"] = True
                    return {"id": jid, "op": job["op"],
                            "args": job.get("args") or {}}
        return {}

    def finish(self, jid: str, ok: bool, data: Any) -> None:
        with self.lock:
            self.results[jid] = {"ok": ok, "data": data,
                                 "at": time.time()}

    def take_result(self, jid: str) -> dict | None:
        with self.lock:
            return self.results.pop(jid, None)

    def drop(self, jid: str) -> None:
        with self.lock:
            self.jobs.pop(jid, None)
            self.results.pop(jid, None)


BRIDGE = _Bridge()


def browser_call(op: str, args: dict | None = None, timeout: int = 120) -> Any:
    """Ask the browser to run something and wait for the answer.

    Raises when no browser answered in time - the Puter tools need the
    page that is open, not a key on the server.
    """
    jid = BRIDGE.add(op, args or {})
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            answer = BRIDGE.take_result(jid)
            if answer is not None:
                if not answer.get("ok"):
                    raise RuntimeError(str(answer.get("data")
                                           or "the browser failed"))
                return answer.get("data")
            time.sleep(0.15)
        raise TimeoutError(
            "the browser did not answer - open the Puter page and try again")
    finally:
        BRIDGE.drop(jid)


# ----------------------------------------------------------------------
# the models
# ----------------------------------------------------------------------
#: The directory of the models - the same list the SDK returns.
MODEL_DIRECTORY = "https://developer.puter.com/ai/models/"

_MODELS_CACHE: dict = {}


def known_models() -> list[str]:
    """The model names Mia offers for Puter."""
    return list(DEFAULT_MODELS)


def fetch_models(timeout: int = 20) -> list[str]:
    """The model list of Puter, read from the directory.

    The directory names the models ``provider/model``; the API knows
    them without the provider (``claude-opus-5``), which is what
    ``listModels()`` returns.
    """
    import re

    now = time.time()
    cached = _MODELS_CACHE.get("models")
    if cached and now - _MODELS_CACHE.get("at", 0) < 3600:
        return cached

    import requests

    resp = requests.get(MODEL_DIRECTORY, timeout=timeout)
    resp.raise_for_status()
    ids = re.findall(r'data-model-id="([^"]+)"', resp.text)
    names = set()
    for full in ids:
        names.add(full)
        if "/" in full:
            names.add(full.split("/", 1)[1])
    out = sorted(names)
    _MODELS_CACHE["models"] = out
    _MODELS_CACHE["at"] = now
    return out


def provider_help() -> str:
    """The help text of the provider in the Settings page."""
    return ("puter.com — 590 models, the user's account pays. "
            "A token is needed for the server side.")


def install_hint() -> str:
    """Where the token comes from."""
    return (f"Get the token at {TOKEN_HELP} and paste it here, "
            "or put PUTER_TOKEN in the .env file.")
