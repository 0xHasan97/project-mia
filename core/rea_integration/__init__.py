"""
REA Integration for Mia
Wraps the REA (Reverse Engineer Anything) CLI for use in Mia's agent and UI.
"""

from .client import ReaClient, ReaResult
from .manager import ReaManager, get_rea_manager, shutdown_rea
from .mia_integration import render_rea_tab, render_rea_sidebar

__all__ = [
    "ReaClient",
    "ReaResult",
    "ReaManager",
    "get_rea_manager",
    "shutdown_rea",
    "render_rea_tab",
    "render_rea_sidebar",
]
