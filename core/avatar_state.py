"""The state of Mia's 3D avatar.

The avatar is rendered in the browser, but the *app* knows what Mia is
doing (thinking, answering, listening).  This module is the small bridge
between the two: Python writes the state, the browser polls it through
``GET /_mia/avatar_state`` and reacts.

The state is intentionally global (process wide) instead of session
scoped: the HTTP route runs in the ASGI server thread, while
``st.session_state`` lives in the Streamlit script thread.  A per-session
dictionary would therefore not be visible to the route.
"""

from __future__ import annotations

import threading
import time
from typing import Optional

#: The states the avatar understands.
STATES = ("idle", "listening", "thinking", "speaking", "happy", "offline")

_lock = threading.RLock()
_state: dict = {
    "state": "idle",
    "mood": "neutral",
    "detail": "",
    "updated": time.time(),
    #: The number of state changes.  A browser remembers the number it
    #: saw when it arrived; everything above that happened while it
    #: was watching.
    "seq": 0,
}

#: The browsers that already talked to this server.  Every browser has
#: its own view of the state: a browser that opens later must not
#: inherit the "speaking" of an answer that is long over - and it must
#: not switch the avatar of the browser that is talking.
_clients: dict = {}


def set_state(state: str, mood: Optional[str] = None,
              detail: str = "") -> None:
    """Tell the avatar what Mia is doing."""
    if state not in STATES:
        state = "idle"
    with _lock:
        _state["state"] = state
        if mood is not None:
            _state["mood"] = mood
        _state["detail"] = detail
        _state["updated"] = time.time()
        _state["seq"] += 1


def reset() -> None:
    """Return the avatar to its resting state."""
    set_state("idle")


def get_state() -> dict:
    """The current avatar state (a copy)."""
    with _lock:
        return dict(_state)


def touch_client(client_id: str) -> dict:
    """Register a browser and return the state it should use.

    Every browser gets its own view:

    * a browser that arrives now sees **idle** - the answer that is on
      the screen belongs to another session,
    * from then on it sees everything that happens, and nothing that
      happened before it arrived.

    The state of the whole app is never changed here.  Before, a
    second tab switched the avatar of the browser that was talking back
    to "idle", and Mia looked like she had stopped answering.
    """
    with _lock:
        key = (client_id or "").strip()
        if not key:
            return get_state()
        joined = _clients.get(key)
        if joined is None:
            joined = _state["seq"]
            _clients[key] = joined
            if len(_clients) > 64:
                _clients.clear()
                _clients[key] = joined
        if _state["seq"] > joined:
            # the state changed after this browser arrived
            return get_state()
        return {"state": "idle", "mood": "neutral", "detail": "",
                "updated": _state["updated"]}
