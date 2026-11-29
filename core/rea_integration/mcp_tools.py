"""REA MCP bridge - the REA MCP server as tools for Mia.

The MCP server is a **long-lived child process**: the stdio transport,
the client session and the tool list must all outlive the call that
created them.  The bridge itself lives in :mod:`core.mcp` - the same
one that every other MCP server of the user uses.  This module only
knows *where* the REA server is and how to start it.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.tools import StructuredTool

from core import mcp as mcp_mod

#: Project root (…/project-Mia).
BASE = Path(__file__).resolve().parent.parent.parent
#: Vendored REA checkout.
REA_DIR = BASE / "rea"
#: REA CLI entry point (also the MCP server entry point).
REA_ENTRY = REA_DIR / "scripts" / "rea.mjs"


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


#: The old helpers - they are used by the tests and by REA itself.
def _normalise_schema(schema: Any) -> Dict[str, Any]:
    return mcp_mod.normalise_schema(schema)


def _content_to_text(result: Any) -> str:
    return mcp_mod.content_to_text(result)


def get_bridge() -> mcp_mod.McpBridge:
    """The bridge of the REA server."""
    cmd = _server_command()
    if not cmd:
        # An empty command - the bridge then reports the reason.
        return mcp_mod.bridge_for("rea", "")
    node, args = cmd
    return mcp_mod.bridge_for("rea", node, args)


def get_rea_tools() -> List[StructuredTool]:
    """The tools of the REA MCP server (empty when REA is not there)."""
    bridge = get_bridge()
    try:
        if not bridge.start(timeout=30):
            return []
    except Exception:
        return []
    try:
        return bridge.tools()
    except Exception:
        return []


def shutdown() -> None:
    """Stop the REA server."""
    bridge = mcp_mod.get_bridge("rea")
    if bridge:
        bridge.stop()
