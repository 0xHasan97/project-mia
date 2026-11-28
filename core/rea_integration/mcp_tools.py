"""REA MCP bridge — exposes the REA MCP server as LangChain tools.

The MCP server is a **long-lived child process**: the stdio transport,
the client session and the tool list must all outlive the call that
created them.  The previous implementation returned the tool list from
*inside* the ``async with`` blocks, so the session was already closed
by the time a tool was invoked and every call failed against a dead
pipe.  It also serialised pydantic content objects with ``json.dumps``
(``TypeError``) and pointed at a hard-coded absolute Node path that
only existed on the machine it was written on.

This module keeps the server alive on a dedicated thread with its own
event loop and proxies synchronous tool calls onto that loop.
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
import shutil
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.tools import StructuredTool

#: Project root (…/project-Mia).
BASE = Path(__file__).resolve().parent.parent.parent
#: Vendored REA checkout.
REA_DIR = BASE / "rea"
#: REA CLI entry point (also the MCP server entry point).
REA_ENTRY = REA_DIR / "scripts" / "rea.mjs"

_TOOL_TIMEOUT = 180.0


def _node_executable() -> Optional[str]:
    """Node binary: the bundled one when present, else the one on PATH."""
    for pattern in (".node/*/node.exe", ".node/*/node"):
        for candidate in sorted(REA_DIR.glob(pattern)):
            if candidate.exists():
                return str(candidate)
    return shutil.which("node")


def _server_command() -> Optional[tuple]:
    """``(command, args)`` for the REA MCP server, or ``None``."""
    node = _node_executable()
    if not node or not REA_ENTRY.exists():
        return None
    return node, [str(REA_ENTRY), "mcp"]


def _normalise_schema(schema: Any) -> Dict[str, Any]:
    """Normalise an MCP input schema into a JSON-schema object."""
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}, "additionalProperties": True}
    out = dict(schema)
    out.setdefault("type", "object")
    if not isinstance(out.get("properties"), dict):
        out["properties"] = {}
    if out.get("type") != "object":
        # LangChain can only build object-shaped tools.
        return {"type": "object", "properties": {}, "additionalProperties": True}
    return out


def _content_to_text(result: Any) -> str:
    """Render an MCP tool result as text.

    ``result.content`` holds pydantic ``TextContent`` objects, which are
    not JSON-serialisable — they must be flattened field by field.
    """
    parts: List[str] = []
    for item in getattr(result, "content", None) or []:
        text = getattr(item, "text", None)
        if text is None:
            text = getattr(item, "data", None)
            text = str(text) if text is not None else str(item)
        if text:
            parts.append(str(text))
    if parts:
        return "\n".join(parts)
    structured = getattr(result, "structuredContent", None)
    if structured:
        return json.dumps(structured, ensure_ascii=False, default=str)
    return ""


class ReaMcpBridge:
    """Owns the REA MCP child process and exposes its tools synchronously."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._session: Any = None
        self._tool_defs: List[Any] = []
        self._ready = threading.Event()
        self._closed = False
        self._error: Optional[str] = None

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #
    def start(self, timeout: float = 30.0) -> bool:
        """Start the MCP server (idempotent).  Returns True when ready."""
        with self._lock:
            if self._ready.is_set():
                return self._session is not None
            if self._thread is not None:
                return False

            cmd = _server_command()
            if not cmd:
                self._error = ("REA MCP server not found — expected "
                               f"{REA_ENTRY} and a Node.js runtime")
                self._ready.set()
                return False

            self._thread = threading.Thread(
                target=self._run, args=(cmd,), daemon=True, name="rea-mcp")
            self._thread.start()

        return self._ready.wait(timeout) and self._session is not None

    def _run(self, cmd: tuple) -> None:
        try:
            asyncio.run(self._serve(cmd))
        except Exception as e:  # noqa: BLE001
            self._error = f"{type(e).__name__}: {e}"
            self._ready.set()

    async def _serve(self, cmd: tuple) -> None:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        node, args = cmd
        params = StdioServerParameters(command=node, args=args,
                                       env={**os.environ})
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listing = await session.list_tools()
                    self._session = session
                    self._tool_defs = list(listing.tools)
                    self._loop = asyncio.get_running_loop()
                    self._ready.set()
                    # Keep the session open for the life of the process.
                    while not self._closed:
                        await asyncio.sleep(0.25)
        except Exception as e:  # noqa: BLE001
            self._error = f"{type(e).__name__}: {e}"
            self._ready.set()

    def stop(self) -> None:
        self._closed = True

    # ------------------------------------------------------------------ #
    # Tool access
    # ------------------------------------------------------------------ #
    def call(self, name: str, arguments: Dict[str, Any]) -> str:
        """Call one MCP tool and return its output as text."""
        if self._session is None or self._loop is None:
            raise RuntimeError(self._error or "REA MCP session is not running")
        future = asyncio.run_coroutine_threadsafe(
            self._session.call_tool(name, arguments=arguments or {}),
            self._loop)
        return _content_to_text(future.result(timeout=_TOOL_TIMEOUT))

    def tools(self) -> List[StructuredTool]:
        """LangChain tools backed by the live MCP session.

        ``StructuredTool`` (not ``Tool``) is required: MCP tools take
        an *object* of arguments, while a plain ``Tool`` only accepts a
        single string input.
        """
        out: List[StructuredTool] = []
        for spec in self._tool_defs:
            name = spec.name
            schema = _normalise_schema(spec.inputSchema)
            out.append(StructuredTool.from_function(
                func=self._make_func(name),
                name=name,
                description=(spec.description or f"REA MCP tool '{name}'"),
                args_schema=schema,
                infer_schema=False,
            ))
        return out

    def _make_func(self, name: str):
        def _call(**kwargs) -> str:
            return self.call(name, kwargs)
        _call.__name__ = f"rea_mcp_{name}"
        return _call

    @property
    def error(self) -> Optional[str]:
        return self._error


# ---------------------------------------------------------------------- #
# Module-level singleton
# ---------------------------------------------------------------------- #
_bridge: Optional[ReaMcpBridge] = None
_bridge_lock = threading.Lock()
_tools_cache: Optional[List[StructuredTool]] = None


def get_bridge() -> ReaMcpBridge:
    global _bridge
    with _bridge_lock:
        if _bridge is None:
            _bridge = ReaMcpBridge()
        return _bridge


def get_rea_tools() -> List[StructuredTool]:
    """Return the REA MCP tools.

    Never raises: when the MCP server cannot be started the function
    returns an empty list so the agent still starts (the plain REA CLI
    tools remain available).
    """
    global _tools_cache
    if _tools_cache is not None:
        return _tools_cache

    bridge = get_bridge()
    try:
        if not bridge.start():
            print(f"[rea-mcp] unavailable: {bridge.error}")
            _tools_cache = []
            return _tools_cache
        _tools_cache = bridge.tools()
    except Exception as e:  # noqa: BLE001
        print(f"[rea-mcp] unavailable: {type(e).__name__}: {e}")
        _tools_cache = []
    return _tools_cache


def shutdown() -> None:
    global _bridge, _tools_cache
    with _bridge_lock:
        if _bridge is not None:
            _bridge.stop()
        _bridge = None
        _tools_cache = None


atexit.register(shutdown)
