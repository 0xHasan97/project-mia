"""Security Insights - Security scanning and vulnerability assessment (ECC-inspired)."""

import os
import json
import subprocess
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import uuid
import hashlib


@dataclass
class SecurityVulnerability:
    """Represent a security vulnerability."""
    cve_id: Optional[str] = None
    level: str = "info"  # info, low, medium, high, critical
    title: str = ""
    description: str = ""
    category: str = "unknown"  # credentials, code, dependencies, sensitive_data, etc.
    score: float = 0.0
    fixed_versions: List[str] = None
    affected_paths: List[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cve_id": self.cve_id,
            "level": self.level,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "score": self.score,
            "fixed_versions": self.fixed_versions or [],
            "affected_paths": self.affected_paths or [],
        }


@dataclass
class SecurityInsight:
    """Security insight about the project."""
    insight_id: str
    timestamp: str
    severity: str  # info, warning, error
    type: str  # scan, certificate, executable, credential, etc.
    title: str
    details: Dict[str, Any]
    remediation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "insight_id": self.insight_id,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "type": self.type,
            "title": self.title,
            "details": self.details,
            "remediation": self.remediation,
        }


class SecurityScanner:
    """Security scanning capabilities with intelligent analysis."""

    # Supported scan types
    SCAN_TYPES = [
        "credentials",  # Detect hardcoded keys
        "executable",   # Check for suspicious executables
        "certificate",  # Check certificate expiry
        "code",         # Static code analysis (bandit)
        "dependencies", # Check dependencies for vulnerabilities
        "sensitive_data", # Detect sensitive data in files
    ]

    #: Directories that are never worth scanning (huge, generated or
    #: vendored). The old scan walked .venv and node_modules.
    SKIP_DIRS = {
        ".git", ".venv", "venv", "env", "node_modules", "__pycache__",
        ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
        ".streamlit", ".next", "target", ".idea", ".vscode", "site-packages",
    }

    #: Vendored third-party checkouts that live inside the project.
    SKIP_REPOS = {"rea", "ecc", "leanrea", "third_party"}

    #: Credential patterns, anchored on provider-specific prefixes. A
    #: generic ``[A-Za-z0-9_-]{24,}`` pattern flagged every base64 blob
    #: and hash in the tree.
    CREDENTIAL_PATTERNS = [
        (r"sk-[A-Za-z0-9_\-]{20,}", "OpenAI-style API key"),
        (r"AIza[0-9A-Za-z_\-]{35}", "Google API key"),
        (r"AQ\.[A-Za-z0-9_\-]{30,}", "Gemini-style API key"),
        (r"ghp_[A-Za-z0-9]{36}", "GitHub token"),
        (r"ghs_[A-Za-z0-9]{36}", "GitHub OAuth token"),
        (r"github_pat_[A-Za-z0-9_]{50,}", "GitHub fine-grained token"),
        (r"AKIA[0-9A-Z]{16}", "AWS access key id"),
        (r"xox[baprs]-[A-Za-z0-9\-]{10,}", "Slack token"),
        (r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}", "Bearer token"),
        (r"(?i)(?:api[_-]?key|api[_-]?secret|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password)\s*[=:]\s*[\"'][^\"'\s]{16,}[\"']",
         "Secret assignment"),
    ]

    def __init__(self, telemetry=None):
        self.telemetry = telemetry
        self._scan_results: List[SecurityInsight] = []
        self._lock = threading.Lock()
        self._vector_hash: Dict[str, str] = {}  # Store hashes for change detection

    @classmethod
    def get_available_scanners(cls) -> List[str]:
        """List all available scanner modules."""
        return [
            "credentials",
            "credentials_openai",
            "executable",
            "code_bandit",
            "dependencies_snyk",
            "dependencies_github",
            "sensitive_patterns",
        ]

    def _iter_files(self, root: Path):
        """Yield candidate files under ``root``, skipping heavy dirs."""
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            parts = set(path.parts)
            if parts & self.SKIP_DIRS or parts & self.SKIP_REPOS:
                continue
            yield path

    @staticmethod
    def _looks_binary(path: Path) -> bool:
        try:
            with open(path, "rb") as f:
                return b"\x00" in f.read(4096)
        except Exception:
            return True

    def scan_credentials(self, search_paths: Optional[List[str]] = None) -> List[SecurityInsight]:
        """Scan for hardcoded credentials (API keys, tokens)."""
        insights: List[SecurityInsight] = []
        search_paths = search_paths or ["."]
        path_obj = Path(search_paths[0])

        if not path_obj.exists():
            return insights

        import re
        compiled = [(re.compile(pattern), description)
                    for pattern, description in self.CREDENTIAL_PATTERNS]

        findings_count = 0
        for path in self._iter_files(path_obj):
            try:
                if path.stat().st_size > 2 * 1024 * 1024:
                    continue
                if self._looks_binary(path):
                    continue
                # Read the file once, then match every pattern against it.
                content = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            for pattern, description in compiled:
                for m in pattern.finditer(content):
                    line_num = content.count("\n", 0, m.start()) + 1
                    insights.append(SecurityInsight(
                        insight_id=f"found_credential_{uuid.uuid4().hex}",
                        timestamp=datetime.now().isoformat(),
                        severity="warning",
                        type="credentials",
                        title=f"Possible hardcoded {description}",
                        details={
                            "file": str(path),
                            "line_number": line_num,
                            "match": m.group()[:12] + "…",
                            "pattern": pattern.pattern,
                        },
                        remediation="Move credentials to environment variables or use .env file. Never commit to git."
                    ))
                    findings_count += 1

        if findings_count == 0:
            insights.append(SecurityInsight(
                insight_id=f"no_credential_finds_{uuid.uuid4().hex}",
                timestamp=datetime.now().isoformat(),
                severity="info",
                type="credentials",
                title="No hardcoded credentials found",
                details={"scanned_patterns": len(compiled)},
                remediation="Keep credentials secret and use environment variables."
            ))

        return insights

    def scan_executables(self, paths: Optional[List[str]] = None) -> List[SecurityInsight]:
        """Scan for suspicious executables."""
        insights: List[SecurityInsight] = []
        paths = paths or ["."]
        scan_path = Path(paths[0]) if paths else Path(".")

        suspicious_extensions = [".exe", ".bat", ".cmd"]

        for ext in suspicious_extensions:
            for exe in scan_path.rglob(f"*{ext}"):
                try:
                    size = exe.stat().st_size
                except OSError:
                    continue
                if size > 1024 * 1024:  # > 1MB
                    insights.append(SecurityInsight(
                        insight_id=f"suspicious_exe_{uuid.uuid4().hex}",
                        timestamp=datetime.now().isoformat(),
                        severity="info",
                        type="executable",
                        title=f"Large executable found: {exe.name}",
                        details={
                            "file": str(exe),
                            "size_mb": round(size / 1024 / 1024, 2),
                        },
                        remediation="Review if this file is expected. Consider scanning with virustotal.com."
                    ))
                else:
                    insights.append(SecurityInsight(
                        insight_id=f"executable_{uuid.uuid4().hex}",
                        timestamp=datetime.now().isoformat(),
                        severity="info",
                        type="executable",
                        title=f"Executable found: {exe.name}",
                        details={
                            "file": str(exe),
                            "size_kb": round(size / 1024, 1),
                        },
                        remediation="Verify authenticity and scan for malware."
                    ))

        return insights

    def scan_executable_content(self, path: str) -> Dict[str, Any]:
        """Scan binary file for suspicious content."""
        try:
            with open(path, 'rb') as f:
                content = f.read()
        except Exception:
            return {"error": "Cannot read file"}

        # Basic checks
        results = {
            "size_bytes": len(content),
            "md5": hashlib.md5(content).hexdigest(),
            "sha1": hashlib.sha1(content).hexdigest(),
            "sha256": hashlib.sha256(content).hexdigest(),
            "suspicious_strings": []
        }

        # Check for common suspicious patterns
        suspicious_keywords = [b"eval(", b"exec(", b"system(", b"shell(", b"__import__"]
        for kw in suspicious_keywords:
            if kw in content:
                results["suspicious_strings"].append(kw.decode('utf-8'))

        return results

    def run_bandit_scan(self, path: str) -> List[SecurityInsight]:
        """Run Bandit security linter."""
        insights: List[SecurityInsight] = []

        try:
            result = subprocess.run(
                ["bandit", "-r", path, "-f", "json"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode != 0:
                data = json.loads(result.stdout)
                for issue in data.get("results", []):
                    insights.append(SecurityInsight(
                        insight_id=f"bandit_{uuid.uuid4().hex}",
                        timestamp=datetime.now().isoformat(),
                        severity="warning",
                        type="code",
                        title=f"Bandit: {issue.get('test_id')} - {issue.get('issue_text')}",
                        details=issue.get('issue_severity') or "medium",
                        remediation=issue.get('issue_confidence') or "medium"
                    ))
        except FileNotFoundError:
            insights.append(SecurityInsight(
                insight_id=f"bandit_missing_{uuid.uuid4().hex}",
                timestamp=datetime.now().isoformat(),
                severity="info",
                type="code",
                title="Bandit not installed",
                details={"recommendation": "Install: pip install bandit"},
                remediation="Install bandit with: pip install bandit"
            ))
        except Exception as e:
            insights.append(SecurityInsight(
                insight_id=f"bandit_error_{uuid.uuid4().hex}",
                timestamp=datetime.now().isoformat(),
                severity="error",
                type="code",
                title="Bandit scan failed",
                details={"error": str(e)},
                remediation="Check Python installation"
            ))

        return insights

    def get_security_summary(self) -> Dict[str, Any]:
        """Get summary of all security findings."""
        critical = 0
        high = 0
        medium = 0
        low = 0
        info = 0

        for insight in self._scan_results:
            level = insight.severity.upper()
            if hasattr(level, 'upper'):
                level = level.upper()
            if level == "CRITICAL":
                critical += 1
            elif level == "HIGH":
                high += 1
            elif level == "MEDIUM":
                medium += 1
            elif level == "LOW":
                low += 1
            elif level == "INFO":
                info += 1

        return {
            "total_findings": len(self._scan_results),
            "critical": critical,
            "high": high,
            "medium": medium,
            "low": low,
            "info": info,
            "total_severity_score": critical * 4 + high * 3 + medium * 2 + low * 1,
        }

    def add_insight(self, insight: SecurityInsight):
        """Add or update Scan Insight."""
        with self._lock:
            self._scan_results.append(insight)
            # Prune old insights
            if len(self._scan_results) > 500:
                self._scan_results = self._scan_results[-500:]

    def get_insights(self, limit: int = 20) -> List[SecurityInsight]:
        """Get recent security insights."""
        return list(reversed(self._scan_results))[:limit]

    def clear(self):
        """Clear all scan results."""
        self._scan_results = []


# Global singleton
_security_scanner_instance: Optional[SecurityScanner] = None
_security_scanner_lock = threading.Lock()


def get_security_scanner(telemetry=None) -> SecurityScanner:
    """Get global security scanner instance."""
    global _security_scanner_instance
    with _security_scanner_lock:
        if _security_scanner_instance is None:
            _security_scanner_instance = SecurityScanner(telemetry=telemetry)
        return _security_scanner_instance


# Helper functions
def scan_project(path: str = ".") -> List[SecurityInsight]:
    """Run full security scan on project."""
    scanner = get_security_scanner()
    insights: List[SecurityInsight] = []

    # Scan types
    insights.extend(scanner.scan_credentials([path]))
    insights.extend(scanner.scan_executables([path]))
    insights.extend(scanner.run_bandit_scan(path))

    # Store in scanner for summary reporting
    for insight in insights:
        scanner.add_insight(insight)

    return insights


def scan_file_for_security(path: str) -> Dict[str, Any]:
    """Scan a single file for security issues."""
    scanner = get_security_scanner()

    # If it's an executable, scan content
    ext = Path(path).suffix.lower()
    if ext in [".exe", ".bin", ".dll", ".so"]:
        return scanner.scan_executable_content(path)

    # For files, scan for credentials and sensitive data
    insights = scanner.scan_credentials([path])

    if insights:
        return {
            "file": path,
            "status": "security_issue",
            "insight_count": len(insights),
            "insights": [i.to_dict() for i in insights][:5],  # Top 5
        }
    else:
        return {
            "file": path,
            "status": "clean",
            "suspicious_elements": [],
        }