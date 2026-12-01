"""MCP - the tools of other programs.

Mia speaks the **Model Context Protocol**: a server is a program that
offers tools, and Mia can call them while she answers.  The REA
(reverse engineering) server is one of them; the user can add more in
the settings.

The server is a **long-lived child process**: the stdio transport, the
client session and the tool list must all outlive the call that
created them.  So every server lives on its own thread with its own
event loop, and the synchronous calls are proxied onto it.

The servers of the user live in ``data/mcp_servers.json``::

    [{"name": "files", "command": "npx", "args": ["-y", "mcp-files"],
      "enabled": true}]

The REA server is added on its own - it comes with Mia.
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

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(parents=True, exist_ok=True)
FILE = DATA / "mcp_servers.json"

_TOOL_TIMEOUT = 180.0


# --------------------------------------------------------------------- the
#  helpers that the REA bridge needs as well

def normalise_schema(schema: Any) -> Dict[str, Any]:
    """Normalise an MCP input schema into a JSON-schema object."""
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}, "additionalProperties": True}
    out = dict(schema)
    out.setdefault("type", "object")
    if not isinstance(out.get("properties"), dict):
        out["properties"] = {}
    if out.get("type") != "object":
        return {"type": "object", "properties": {}, "additionalProperties": True}
    return out


def content_to_text(result: Any) -> str:
    """The text of an MCP tool result."""
    try:
        if getattr(result, "isError", False):
            parts = []
            for c in getattr(result, "content", []) or []:
                t = getattr(c, "text", None)
                if t:
                    parts.append(t)
            return "Error: " + ("\n".join(parts) or "the tool failed")
    except Exception:
        pass
    try:
        if getattr(result, "structuredContent", None):
            return json.dumps(result.structuredContent, ensure_ascii=False,
                              default=str)
    except Exception:
        pass
    parts = []
    for c in getattr(result, "content", []) or []:
        t = getattr(c, "text", None)
        if t:
            parts.append(t)
        elif getattr(c, "type", "") == "resource":
            res = getattr(c, "resource", None)
            if res is not None and getattr(res, "text", None):
                parts.append(res.text)
    if parts:
        return "\n".join(parts)
    try:
        structured = getattr(result, "structuredContent", None)
        if structured:
            return json.dumps(structured, ensure_ascii=False, default=str)
    except Exception:
        pass
    return ""


# ---------------------------------------------------------- the bridge

class McpBridge:
    """Owns one MCP child process and exposes its tools synchronously."""

    def __init__(self, name: str, command: str, args: Optional[list] = None,
                 env: Optional[dict] = None) -> None:
        self.name = name
        self.command = command
        self.args = list(args or [])
        self.env = dict(env or {})
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._session: Any = None
        self._tool_defs: List[Any] = []
        self._ready = threading.Event()
        self._closed = False
        self._error: Optional[str] = None

    # -- the life ------------------------------------------------------
    def start(self, timeout: float = 30.0) -> bool:
        """Start the server (idempotent).  True when it is ready."""
        with self._lock:
            if self._ready.is_set():
                return self._session is not None
            if self._thread is not None:
                return False
            if not self.command:
                self._error = "no command"
                self._ready.set()
                return False
            cmd = self.command
            if not Path(cmd).exists() and not shutil.which(cmd):
                self._error = f"'{cmd}' was not found"
                self._ready.set()
                return False
            self._thread = threading.Thread(
                target=self._run, args=((cmd, self.args),), daemon=True,
                name=f"mcp-{self.name}")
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

        binary, args = cmd
        params = StdioServerParameters(command=binary, args=args,
                                       env={**os.environ, **self.env})
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listing = await session.list_tools()
                    self._session = session
                    self._tool_defs = list(listing.tools)
                    self._loop = asyncio.get_running_loop()
                    self._ready.set()
                    while not self._closed:
                        await asyncio.sleep(0.25)
        except Exception as e:  # noqa: BLE001
            self._error = f"{type(e).__name__}: {e}"
            self._ready.set()

    def stop(self) -> None:
        self._closed = True

    # -- the tools -----------------------------------------------------
    def call(self, name: str, arguments: Dict[str, Any]) -> str:
        """Call one MCP tool and return its output as text."""
        if self._session is None or self._loop is None:
            raise RuntimeError(self._error or
                               f"the MCP server '{self.name}' is not running")
        future = asyncio.run_coroutine_threadsafe(
            self._session.call_tool(name, arguments=arguments or {}),
            self._loop)
        return content_to_text(future.result(timeout=_TOOL_TIMEOUT))

    def tools(self, prefix: str = "") -> List[StructuredTool]:
        """LangChain tools backed by the live MCP session.

        The *prefix* is put in front of the name that the model sees.
        Two servers (or a server and Mia herself) can offer the same
        name - and two functions with one name break the agent.
        """
        out: List[StructuredTool] = []
        for spec in self._tool_defs:
            name = spec.name
            schema = normalise_schema(spec.inputSchema)
            shown = prefix + out_name_safe_name(name)
            out.append(StructuredTool.from_function(
                func=self._make_func(name),
                name=shown,
                description=(spec.description
                             or f"the MCP tool '{name}' of {self.name}"),
                args_schema=schema,
                infer_schema=False,
            ))
        return out

    def _make_func(self, name: str):
        def _call(**kwargs) -> str:
            return self.call(name, kwargs)
        _call.__name__ = f"mcp_{self.name}_{name}"
        return out_name_safe(_call, name)

    @property
    def error(self) -> Optional[str]:
        return self._error

    @property
    def tool_names(self) -> List[str]:
        return [t.name for t in self._tool_defs]


def out_name_safe(func, name: str):
    """The tool name must be a valid python name for LangChain."""
    safe = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in name)
    if not safe or safe[0].isdigit():
        safe = "mcp_" + safe
    func.__name__ = safe
    return func


def out_name_safe_name(name: str) -> str:
    """A name for the model that cannot break the agent.

    The name of the tool has to be a plain word (no dots, no dashes)
    and it may not be one of Mia's own tools.
    """
    safe = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in (name or ""))
    if not safe:
        safe = "tool"
    if safe[0].isdigit():
        safe = "t_" + safe
    return safe


# --------------------------------------------------------- the servers

def load_servers() -> List[dict]:
    """The MCP servers of the user."""
    if not FILE.exists():
        return []
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return []
    return data if isinstance(data, list) else []


def save_servers(servers: List[dict]) -> None:
    try:
        FILE.write_text(json.dumps(servers, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    except Exception:
        pass


def add_server(name: str, command: str, args: Optional[list] = None,
               enabled: bool = True) -> dict:
    servers = [s for s in load_servers() if s.get("name") != name]
    item = {"name": name, "command": command,
            "args": list(args or []), "enabled": bool(enabled)}
    servers.append(item)
    save_servers(servers)
    return item


def remove_server(name: str) -> None:
    save_servers([s for s in load_servers() if s.get("name") != name])


_bridges: Dict[str, McpBridge] = {}
_bridge_lock = threading.Lock()


def bridge_for(name: str, command: str, args: Optional[list] = None,
               env: Optional[dict] = None) -> McpBridge:
    """The bridge of a server (one per name)."""
    with _bridge_lock:
        b = _bridges.get(name)
        if b is None:
            b = McpBridge(name, command, args, env)
            _bridges[name] = b
        return b


def get_bridge(name: str) -> Optional[McpBridge]:
    with _bridge_lock:
        return _bridges.get(name)


def all_tools(start_timeout: float = 25.0) -> List[StructuredTool]:
    """The tools of every server of the user.

    A server that does not start is skipped - it must never break the
    chat.
    """
    out: List[StructuredTool] = []
    for item in load_servers():
        if not item.get("enabled", True):
            continue
        name = item.get("name") or "mcp"
        b = bridge_for(name, item.get("command", ""), item.get("args") or [])
        try:
            b.start(timeout=start_timeout)
        except Exception:
            continue
        try:
            # The prefix keeps the tools of the user apart from the
            # tools of Mia and from the tools of another server.
            out.extend(b.tools(prefix=f"mcp_{name}_"))
        except Exception:
            continue
    return out


def status() -> List[dict]:
    """What the servers are doing - for the settings page."""
    out = []
    for item in load_servers():
        name = item.get("name") or "mcp"
        b = get_bridge(name)
        out.append({
            "name": name,
            "command": item.get("command", ""),
            "args": item.get("args") or [],
            "enabled": item.get("enabled", True),
            "running": bool(b and b._session is not None),
            "tools": b.tool_names if b else [],
            "error": b.error if b else "",
        })
    return out


def shutdown() -> None:
    with _bridge_lock:
        for b in _bridges.values():
            try:
                b.stop()
            except Exception:
                pass
        _bridges.clear()


atexit.register(shutdown)
