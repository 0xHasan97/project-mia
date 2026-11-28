"""Mia — ASGI entry point.

Serves the Streamlit app plus the two endpoints the real-time live-call
feature needs:

``GET /_mia/live_config``
    Reports whether live calls are configured (never exposes the key).

``WS /_mia/live_ws``
    A transparent proxy between the browser and Gemini's
    BidiGenerateContent WebSocket. The browser talks to this endpoint on
    Mia's own origin; the server attaches the API key upstream. This is
    what keeps the key out of the page — an ephemeral token issued against
    a plain Gemini API key is rejected by the Live endpoint, so proxying is
    the only workable option without a Vertex AI service account.

Run with ``python mia_app.py`` or ``uvicorn mia_app:app``.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
from starlette.requests import Request

# Streamlit reconfigures the root logger for its own web framework, so the
# access log of every browser poll ended up in the console window that
# "Run Mia.bat" keeps open. Only real problems should be printed there.
import logging as _logging

for _logger in ("streamlit", "tornado.access", "tornado.general",
                "uvicorn", "uvicorn.error", "uvicorn.access",
                "watchfiles", "httpx", "httpcore"):
    _logging.getLogger(_logger).setLevel(_logging.WARNING)

# Streamlit re-applies its own log levels when the server starts, so the
# access log cannot be silenced with setLevel alone. "disabled" survives
# that reconfiguration and keeps the console window free of the browser's
# constant health polls.
for _logger in ("tornado.access", "uvicorn.access"):
    _logging.getLogger(_logger).disabled = True


class _DropBelowWarning(_logging.Filter):
    """Silences INFO chatter of a logger that is reconfigured later."""

    def filter(self, record):  # noqa: A003
        return record.levelno >= _logging.WARNING


for _logger in ("uvicorn", "uvicorn.error"):
    _logging.getLogger(_logger).addFilter(_DropBelowWarning())
    _logging.getLogger(_logger).setLevel(_logging.WARNING)
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

SCRIPT = str(ROOT / "ui" / "app.py")

#: The folder with the 3D models the avatar can wear.
MODELS_DIR = ROOT / "models" / "avatars"
ASSETS_DIR = ROOT / "assets"

UPSTREAM_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService."
    "BidiGenerateContent"
)

#: Bearer/query prefix for API-key auth on the upstream socket.
API_KEY_PARAM = "key"


async def puter_poll(request: Request) -> JSONResponse:
    """Hand the browser the next Puter job (if there is one).

    The Puter SDK only exists in the browser, so Python asks the page
    to do the work and waits for the answer.  The page polls this
    route; it gets ``{}`` when there is nothing to do.
    """
    from core import puter
    return JSONResponse(puter.BRIDGE.take())


async def puter_result(request: Request) -> JSONResponse:
    """Take the answer of the browser back to Python."""
    from core import puter
    try:
        body = await request.json()
    except Exception:
        body = {}
    jid = str(body.get("id") or "")
    if not jid:
        return JSONResponse({"ok": False, "error": "no id"}, status_code=400)
    puter.BRIDGE.finish(jid, bool(body.get("ok", True)),
                         body.get("data"))
    return JSONResponse({"ok": True})


async def puter_call(request: Request) -> JSONResponse:
    """Ask the page to do something and wait for the answer.

    This is the way Python reaches Puter: the SDK only exists in the
    browser, so the work goes there and the answer comes back.  The
    Puter page has to be open - it is the one that polls for work.
    """
    from core import puter
    try:
        body = await request.json()
    except Exception:
        body = {}
    op = str(body.get("op") or "").strip()
    if not op:
        return JSONResponse({"ok": False, "error": "no op"},
                            status_code=400)
    args = body.get("args") or {}
    timeout = float(body.get("timeout") or 90)
    jid = puter.BRIDGE.add(op, args)
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            answer = puter.BRIDGE.take_result(jid)
            if answer is not None:
                return JSONResponse({"ok": bool(answer.get("ok")),
                                     "data": answer.get("data")})
            await asyncio.sleep(0.1)
        return JSONResponse(
            {"ok": False,
             "error": "the page did not answer - open the Puter page"},
            status_code=504)
    finally:
        puter.BRIDGE.drop(jid)


async def puter_state(request: Request) -> JSONResponse:
    """What Mia knows about Puter — never the token itself."""
    from core import puter
    return JSONResponse({
        "sdk": puter.SDK_URL,
        "configured": puter.is_configured(),
        "docs": puter.DOCS,
        "realtime": puter.REALTIME_URL,
        "models": puter.known_models(),
    })


async def live_config(request: Request) -> JSONResponse:
    """Report whether live calls are configured."""
    from core import live_call
    return JSONResponse({
        "available": live_call.is_available(),
        "model": live_call.LIVE_MODEL,
    })


async def avatar_state(request: Request) -> JSONResponse:
    """Report what Mia's 3D avatar is doing.

    The avatar is drawn in the browser, but the app knows when Mia is
    thinking or answering.  The page polls this route, so Python can
    drive the avatar without a callback.

    The ``client`` parameter identifies the browser: a new one starts
    from a clean state instead of inheriting the previous session.
    """
    from core import avatar_state as avatar_mod
    client = request.query_params.get("client", "")
    return JSONResponse(avatar_mod.touch_client(client))


async def live_ws(websocket: WebSocket) -> None:
    """Proxy a browser Live session to Gemini and back.

    Message flow is one-to-one: whatever the page sends goes upstream and
    whatever the model returns goes back verbatim, so the client speaks the
    same JSON protocol the Gemini API documents.

    The client sends its ``setup`` frame immediately on open, so the
    upstream socket is established before either pump starts; Starlette
    buffers anything already received.
    """
    from core import live_call

    key = live_call.api_key()
    if not key:
        await websocket.close(code=1011, reason="No Gemini API key configured")
        return

    try:
        import websockets
    except ImportError:
        await websocket.close(code=1011, reason="websockets not installed")
        return

    # Open the upstream socket first so no client frame is ever dropped.
    url = f"{UPSTREAM_URL}?{API_KEY_PARAM}={key}"
    try:
        upstream = await websockets.connect(
            url, max_size=None, open_timeout=20)
    except Exception as e:  # noqa: BLE001
        print(f"[live_ws] upstream connect failed: {type(e).__name__}: {e}",
              flush=True)
        await websocket.close(code=1011,
                              reason=f"upstream connect failed: {e}")
        return

    await websocket.accept()
    print("[live_ws] proxy established", flush=True)

    async def page_to_upstream() -> None:
        try:
            while True:
                msg = await websocket.receive_text()
                await upstream.send(msg)
        except WebSocketDisconnect:
            return
        except Exception as e:  # noqa: BLE001
            print(f"[live_ws] page->up closed: {type(e).__name__}: {e}",
                  flush=True)
            return

    async def upstream_to_page() -> None:
        try:
            async for raw in upstream:
                # Gemini frames arrive as bytes; decode so the page can
                # JSON.parse them directly.
                if isinstance(raw, (bytes, bytearray)):
                    text = raw.decode("utf-8", errors="ignore")
                else:
                    text = raw
                if text:
                    await websocket.send_text(text)
        except Exception as e:  # noqa: BLE001
            print(f"[live_ws] up->page closed: {type(e).__name__}: {e}",
                  flush=True)
            return

    t1 = asyncio.create_task(page_to_upstream())
    t2 = asyncio.create_task(upstream_to_page())
    try:
        await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        # Cancel and actually await both pumps so their cleanup runs before
        # the sockets are torn down; otherwise tasks linger un-awaited.
        for t in (t1, t2):
            t.cancel()
        await asyncio.gather(t1, t2, return_exceptions=True)
        try:
            await upstream.close()
        except Exception:
            pass
        try:
            await websocket.close()
        except Exception:
            pass
        print("[live_ws] proxy closed", flush=True)


def _quiet_reset(loop, context):
    """Ignore socket resets that the browser causes on purpose.

    When a tab is closed while a live call is running, Windows reports
    ``ConnectionResetError`` from asyncio's transport callback.  It is
    not an application error - the proxy handles the disconnect - but it
    is printed as a traceback and would look like a crash.
    """
    exc = context.get("exception")
    if isinstance(exc, ConnectionResetError):
        return
    loop.default_exception_handler(context)


@asynccontextmanager
async def _lifespan(app):
    """Install the quiet exception handler when the server starts."""
    try:
        asyncio.get_running_loop().set_exception_handler(_quiet_reset)
    except Exception:
        pass
    yield


class _ModelFiles(StaticFiles):
    """Serve the 3D models, with CORS so a test page can load them."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Cache-Control"] = "public, max-age=3600"
        return response


app = st.App(
    SCRIPT,
    lifespan=_lifespan,
    routes=[
        Route("/_mia/live_config", live_config, methods=["GET"]),
        # The Puter bridge: the page asks for work, and hands the
        # answer back.  See core/puter.py.
        Route("/_puter/poll", puter_poll, methods=["GET"]),
        Route("/_puter/result", puter_result, methods=["POST"]),
        Route("/_puter/call", puter_call, methods=["POST"]),
        Route("/_puter/state", puter_state, methods=["GET"]),
        Route("/_mia/avatar_state", avatar_state, methods=["GET"]),
        # The 3D models (MMD .pmx + textures) that Mia can wear.
        Mount("/_mia/models",
              app=_ModelFiles(directory=str(MODELS_DIR), check_dir=False)),
        # Mia's own copy of the icon font.  Streamlit loads Material
        # Symbols from its static folder; when that request fails the
        # ligature names ("expand_more") are drawn as *text* and cover
        # the labels - which made the sidebar unreadable.  Serving the
        # font ourselves makes the icons work everywhere.
        Mount("/_mia/assets",
              app=_ModelFiles(directory=str(ASSETS_DIR), check_dir=False)),
        WebSocketRoute("/_mia/live_ws", live_ws),
    ],
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app,
                host=os.getenv("MIA_HOST", "127.0.0.1"),
                port=int(os.getenv("MIA_PORT", "8501")))
