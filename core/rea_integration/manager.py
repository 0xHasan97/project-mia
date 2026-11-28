"""
REA manager — singleton wrapper for the ReaClient used by Mia's UI and agent.
"""

import threading
from typing import Optional

from .client import ReaClient, ReaResult


class ReaManager:
    """
    High-level manager for REA integration with Mia.
    Holds a ReaClient and exposes a simple synchronous API.
    """

    def __init__(self):
        self._client = ReaClient()
        self._available: Optional[bool] = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Availability
    # ------------------------------------------------------------------ #

    def is_available(self) -> bool:
        if self._available is None:
            with self._lock:
                if self._available is None:
                    self._available = ReaClient.is_available()
        return self._available

    def status(self) -> dict:
        """Return status info for the UI."""
        client = self._client
        available = self.is_available()
        info = {
            "available": available,
            "rea_dir": str(client.REA_DIR) if client.REA_DIR.exists() else None,
            "cli_path": str(client.REA_CLI) if client.REA_CLI.exists() else None,
        }
        if available:
            try:
                ver = client.version()
                info["version"] = ver.stdout.strip() or str(ver.data)
            except Exception:
                info["version"] = None
        return info

    # ------------------------------------------------------------------ #
    # Pass-through to client
    # ------------------------------------------------------------------ #

    def doctor(self) -> ReaResult:
        return self._client.doctor()

    def analyze(self, path: str, provider: Optional[str] = None) -> ReaResult:
        return self._client.analyze(path, provider)

    def inspect_artifact(self, path: str) -> ReaResult:
        return self._client.inspect_artifact(path)

    def inspect_binary_layout(self, path: str) -> ReaResult:
        return self._client.inspect_binary_layout(path)

    def inspect_managed_artifact(self, path: str) -> ReaResult:
        return self._client.inspect_managed_artifact(path)

    def analyze_javascript_application(self, path: str) -> ReaResult:
        return self._client.analyze_javascript_application(path)

    def search(self, path: str, query: str) -> ReaResult:
        return self._client.search(path, query)

    def decompile(self, path: str, address: str) -> ReaResult:
        return self._client.decompile(path, address)

    def trace(self, path: str, feature: str) -> ReaResult:
        return self._client.trace(path, feature)

    def capabilities(self) -> ReaResult:
        return self._client.capabilities()

    def providers(self) -> ReaResult:
        return self._client.providers()

    def inspect_go_binary(self, path: str) -> ReaResult:
        return self._client.inspect_go_binary(path)

    def inspect_rust_binary(self, path: str) -> ReaResult:
        return self._client.inspect_rust_binary(path)

    def inspect_sqlite_database(self, path: str) -> ReaResult:
        return self._client.inspect_sqlite_database(path)

    def inspect_wasm_artifact(self, path: str) -> ReaResult:
        return self._client.inspect_wasm_artifact(path)

    def inspect_pe_resources(self, path: str) -> ReaResult:
        return self._client.inspect_pe_resources(path)

    def run_command(self, command: str, args=None, extra_flags=None,
                    timeout: Optional[int] = None) -> ReaResult:
        """Run an arbitrary REA CLI command."""
        return self._client.run(
            command, args=args, extra_flags=extra_flags, timeout=timeout
        )


# ---------------------------------------------------------------------- #
# Global singleton
# ---------------------------------------------------------------------- #

_manager: Optional[ReaManager] = None
_manager_lock = threading.Lock()


def get_rea_manager() -> ReaManager:
    global _manager
    if _manager is None:
        with _manager_lock:
            if _manager is None:
                _manager = ReaManager()
    return _manager


def shutdown_rea():
    global _manager
    with _manager_lock:
        _manager = None
