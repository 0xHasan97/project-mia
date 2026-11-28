"""
REA CLI client — invokes the REA Node.js CLI via subprocess.
"""

import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ReaResult:
    """Structured result from a REA CLI invocation."""
    ok: bool
    command: str
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    data: Any = None
    duration_ms: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        out = {
            "ok": self.ok,
            "command": self.command,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
        }
        if self.data is not None:
            out["data"] = self.data
        if self.stderr and not self.ok:
            out["stderr"] = self.stderr
        if self.stdout and not self.data:
            out["stdout"] = self.stdout
        return out

    def summary(self) -> str:
        """Human-readable summary for display in the UI."""
        if not self.ok:
            return f"REA command failed (exit {self.exit_code})\n{self.stderr or self.stdout}"
        if isinstance(self.data, dict):
            return json.dumps(self.data, indent=2, ensure_ascii=False)
        if isinstance(self.data, str):
            return self.data
        return self.stdout or json.dumps(self.data, indent=2, ensure_ascii=False)


class ReaClient:
    """
    Python client for the REA (Reverse Engineer Anything) CLI.
    Each call spawns `rea <command> ...` (global install) or 
    `node <rea_scripts>/rea.mjs <command> ...` (local install) and captures
    stdout/stderr.
    """

    # Paths
    BASE: Path = Path(__file__).resolve().parent.parent.parent
    REA_DIR: Path = BASE / "rea"
    REA_CLI: Path = REA_DIR / "scripts" / "rea.mjs"

    # Default timeout for long-running analysis commands
    DEFAULT_TIMEOUT = 300  # seconds

    # Cached REA command resolution (avoids a probe process per call).
    _cmd_cache: Optional[List[str]] = None
    _cmd_lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Path helpers
    # ------------------------------------------------------------------ #

    @classmethod
    def _get_rea_cmd(cls) -> Optional[List[str]]:
        """Get the REA command to run — prefers the global 'rea' CLI, falls
        back to the local checkout.

        The result is cached: the probe spawns a process, and every REA
        invocation used to pay for it.
        """
        with cls._cmd_lock:
            if cls._cmd_cache is not None:
                return cls._cmd_cache
            cmd = cls._resolve_rea_cmd()
            cls._cmd_cache = cmd
            return cmd

    @classmethod
    def _resolve_rea_cmd(cls) -> Optional[List[str]]:
        # On Windows the global install is 'rea.cmd', which needs
        # shell=True to be launchable.
        rea_cmd = "rea.cmd" if sys.platform == "win32" else "rea"
        try:
            result = subprocess.run(
                [rea_cmd, "--version"],
                capture_output=True,
                timeout=10,
                shell=(sys.platform == "win32"),
            )
            if result.returncode == 0:
                return [rea_cmd]
        except Exception:
            pass

        # Fall back to local REA
        if cls.REA_CLI.exists():
            return ["node", str(cls.REA_CLI)]
        return None

    @classmethod
    def rea_dir(cls) -> Optional[Path]:
        if cls.REA_DIR.exists():
            return cls.REA_DIR
        return None

    @classmethod
    def cli_path(cls) -> Optional[Path]:
        if cls.REA_CLI.exists():
            return cls.REA_CLI
        return None

    @classmethod
    def is_available(cls) -> bool:
        """Check whether the REA CLI can actually be executed.

        Uses the same resolution as :meth:`_get_rea_cmd`, so a global
        Windows install (``rea.cmd``) is detected like every other
        platform — the old probe looked for a bare ``rea`` executable
        and therefore always reported "not available" on Windows.
        """
        cmd = cls._get_rea_cmd()
        if not cmd:
            return False
        if cmd[0].endswith(".cmd") or cmd[0].endswith(".exe") or cmd[0] == "rea":
            return True
        # Local checkout: Node.js must be runnable.
        try:
            subprocess.run(
                [cmd[0], "--version"],
                capture_output=True,
                timeout=10,
            )
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------ #
    # Core runner
    # ------------------------------------------------------------------ #

    def run(
        self,
        command: str,
        args: Optional[List[str]] = None,
        timeout: Optional[int] = None,
        extra_flags: Optional[List[str]] = None,
        cwd: Optional[Path] = None,
        env_extra: Optional[Dict[str, str]] = None,
    ) -> ReaResult:
        """
        Run a single REA CLI command.

        Args:
            command:   REA sub-command (e.g. "analyze", "inspect-artifact")
            args:      Positional arguments for the command
            timeout:   Seconds to wait; None uses DEFAULT_TIMEOUT
            extra_flags: Additional CLI flags to pass (e.g. ["--format", "json"])
            cwd:       Working directory (defaults to REA_DIR)
            env_extra: Extra environment variables for the child process
        """
        # Get the REA command to run (global 'rea' or local node)
        rea_cmd = self._get_rea_cmd()
        if not rea_cmd:
            return ReaResult(
                ok=False,
                command=command,
                stderr="REA CLI not available. Install with 'npm install -g rea-agents' or clone REA repo locally.",
                exit_code=127,
            )

        # Resolve relative path args to absolute so REA finds the target
        resolved_args = []
        for a in (args or []):
            try:
                p = Path(a)
                if p.exists():
                    resolved_args.append(str(p.resolve()))
                else:
                    resolved_args.append(a)
            except OSError:
                resolved_args.append(a)

        cmd = rea_cmd + [command, *resolved_args, *(extra_flags or [])]
        run_cwd = str(cwd or self.REA_DIR)
        run_env = {**os.environ}
        if env_extra:
            run_env.update(env_extra)

        # On Windows, the global 'rea.cmd' requires shell=True
        use_shell = (sys.platform == "win32" and rea_cmd[0].endswith(".cmd"))

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout or self.DEFAULT_TIMEOUT,
                cwd=run_cwd,
                env=run_env,
                shell=use_shell,
            )
        except subprocess.TimeoutExpired:
            return ReaResult(
                ok=False,
                command=command,
                stderr=f"REA command timed out after {timeout or self.DEFAULT_TIMEOUT}s",
                exit_code=-1,
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )
        except FileNotFoundError as e:
            return ReaResult(
                ok=False,
                command=command,
                stderr=f"Failed to launch REA: {e}",
                exit_code=-1,
                duration_ms=int((time.perf_counter() - t0) * 1000),
            )

        duration_ms = int((time.perf_counter() - t0) * 1000)
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""

        # Try to parse JSON from stdout (REA supports --format json)
        data: Any = None
        if stdout:
            try:
                data = json.loads(stdout)
            except json.JSONDecodeError:
                pass

        ok = proc.returncode == 0
        return ReaResult(
            ok=ok,
            command=command,
            stdout=stdout,
            stderr=stderr,
            exit_code=proc.returncode,
            data=data,
            duration_ms=duration_ms,
            raw={"cmd": cmd, "cwd": run_cwd},
        )

    # ------------------------------------------------------------------ #
    # Convenience wrappers
    # ------------------------------------------------------------------ #

    def doctor(self) -> ReaResult:
        """Run `rea doctor` to check readiness."""
        return self.run("doctor", extra_flags=["--format", "json"], timeout=30)

    def analyze(self, path: str, provider: Optional[str] = None) -> ReaResult:
        """Analyze an application or binary."""
        extra = ["--format", "json"]
        if provider:
            extra.extend(["--provider", provider])
        return self.run("analyze", args=[path], extra_flags=extra)

    def inspect_artifact(self, path: str) -> ReaResult:
        """Inspect a single artifact file."""
        return self.run(
            "inspect-artifact",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_binary_layout(self, path: str) -> ReaResult:
        """Inspect binary file layout."""
        return self.run(
            "inspect-binary-layout",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_managed_artifact(self, path: str) -> ReaResult:
        """Inspect a PE/CLI managed artifact."""
        return self.run(
            "inspect-managed-artifact",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_electron_page(self, url: str) -> ReaResult:
        """Passively inspect an Electron file page."""
        return self.run(
            "inspect-electron-page",
            args=[url],
            extra_flags=["--format", "json"],
        )

    def analyze_javascript_application(self, path: str) -> ReaResult:
        """Statically analyze a local JavaScript/Electron application."""
        return self.run(
            "analyze-javascript-application",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def search(self, path: str, query: str) -> ReaResult:
        """Search analyzed strings or procedure names in a target."""
        return self.run(
            "search",
            args=[path, query],
            extra_flags=["--format", "json"],
        )

    def decompile(self, path: str, address: str) -> ReaResult:
        """Decompile one part of an app as code."""
        return self.run(
            "decompile",
            args=[path, address],
            extra_flags=["--format", "json"],
        )

    def trace(self, path: str, feature: str) -> ReaResult:
        """Trace a literal feature through analyzed references."""
        return self.run(
            "trace",
            args=[path, feature],
            extra_flags=["--format", "json"],
        )

    def capabilities(self) -> ReaResult:
        """List provider capabilities and side effects."""
        return self.run("capabilities", extra_flags=["--format", "json"])

    def providers(self) -> ReaResult:
        """List configured analysis providers."""
        return self.run("providers", extra_flags=["--format", "json"])

    def inspect_go_binary(self, path: str) -> ReaResult:
        """Inspect embedded Go binary metadata."""
        return self.run(
            "inspect-go-binary",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_rust_binary(self, path: str) -> ReaResult:
        """Inspect Rust binary dependency list."""
        return self.run(
            "inspect-rust-binary",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_sqlite_database(self, path: str) -> ReaResult:
        """Inspect a SQLite database schema."""
        return self.run(
            "inspect-sqlite-database",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_wasm_artifact(self, path: str) -> ReaResult:
        """Inspect a WASM artifact with WABT."""
        return self.run(
            "inspect-wasm-artifact",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def inspect_pe_resources(self, path: str) -> ReaResult:
        """Inspect PE resource identities and icon groups."""
        return self.run(
            "inspect-pe-resources",
            args=[path],
            extra_flags=["--format", "json"],
        )

    def version(self) -> ReaResult:
        """Get REA CLI version."""
        return self.run("--version", timeout=15)
