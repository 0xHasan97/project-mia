"""Telemetry - Performance tracking and agent harness insights (ECC-inspired)."""

import time
import json
import csv
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from pathlib import Path
from collections import defaultdict
import uuid

import streamlit as st


@dataclass
class OperationMetrics:
    """Metrics for a single operation."""
    op_name: str
    started_at: float
    completed_at: Optional[float] = None
    duration_ms: Optional[float] = None
    success: bool = False
    error_msg: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "op_name": self.op_name,
            "started_at": datetime.fromtimestamp(self.started_at).isoformat(),
            "completed_at": datetime.fromtimestamp(self.completed_at).isoformat() if self.completed_at else None,
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error_msg": self.error_msg,
            "metadata": self.metadata,
        }


@dataclass
class AgentInsight:
    """Insight about agent behavior and performance."""
    insight_id: str
    timestamp: str
    type: str  # performance, cost, latency, throughput, error
    severity: str  # info, warning, error, critical
    details: Dict[str, Any]
    impact: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "insight_id": self.insight_id,
            "timestamp": self.timestamp,
            "type": self.type,
            "severity": self.severity,
            "details": self.details,
            "impact": self.impact,
        }


class Telemetry:
    """Performance tracking and agent harness insights."""

    # Global state
    _instance = None
    _lock = threading.Lock()

    # Configuration
    ENABLED: bool = True
    LOG_DIR: Path = Path.home() / ".mia" / "telemetry"
    MAX_LOG_SIZE_MB: int = 10  # Rotate after this size
    MAX_LOGS_TO_KEEP: int = 50  # Keep this many log files

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True

        # The log directory is only created when something is written to
        # it - importing this module must not leave a folder behind.
        self._log_dir_ready = False

        # Thread-local key for tracking current operation
        self._current_op_key = f"mia_op_{uuid.uuid4().hex}"
        self._last_op_key: Optional[str] = None
        self._fallback_ops: Dict[str, "OperationMetrics"] = {}

        # Metrics storage (accumulated)
        self._metrics: Dict[str, List[OperationMetrics]] = defaultdict(list)
        self._insights: List[AgentInsight] = []
        self._insight_lock = threading.Lock()

        # Statistics
        self._total_operations: int = 0
        self._total_successes: int = 0
        self._total_failures: int = 0
        self._total_latency_ms: float = 0.0
        self._cost_estimates: Dict[str, float] = defaultdict(float)

        # Last stats snapshot
        self._snapshot: Dict = {"total_operations": 0, "total_successes": 0}
        self._snapshot_time: float = time.perf_counter()

    @classmethod
    def get_instance(cls) -> 'Telemetry':
        """Get or create singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def _ops_store(self) -> Dict[str, "OperationMetrics"]:
        """Registry of in-flight operations.

        Uses ``st.session_state`` when running inside Streamlit and
        falls back to an in-memory dict otherwise, so the module also
        works from scripts and the CLI.
        """
        try:
            if "mia_telemetry_ops" not in st.session_state:
                st.session_state.mia_telemetry_ops = {}
            return st.session_state.mia_telemetry_ops
        except Exception:
            return self._fallback_ops

    def register_operation(self, op_name: str, metadata: Optional[Dict] = None):
        """Start tracking an operation.  Returns a unique key."""
        if not self.ENABLED:
            return None

        metrics = OperationMetrics(
            op_name=op_name,
            started_at=time.perf_counter(),
            metadata=metadata or {}
        )
        self._metrics[op_name].append(metrics)
        self._total_operations += 1

        # One key per operation: a single shared key made concurrent
        # operations overwrite each other.
        key = f"mia_op_{uuid.uuid4().hex}"
        self._ops_store()[key] = metrics
        self._last_op_key = key

        return key

    def complete_operation(self, key: Optional[str] = None, success: bool = True, error_msg: Optional[str] = None):
        """Complete tracking of an operation."""
        if not self.ENABLED:
            return

        store = self._ops_store()
        metrics: Optional[OperationMetrics] = None
        if key:
            metrics = store.pop(key, None)
        else:
            # Try to find the oldest operation that is still open.
            for m in list(store.values()):
                if m.completed_at is None:
                    metrics = m
                    break

        if metrics:
            metrics.completed_at = time.perf_counter()
            metrics.duration_ms = metrics.completed_at - metrics.started_at
            metrics.success = success
            metrics.error_msg = error_msg
            duration = metrics.duration_ms or 0.0

            # Update counters — latency counts for successes too, not
            # only for failures.
            self._total_latency_ms += duration
            if success:
                self._total_successes += 1
            else:
                self._total_failures += 1
                self._generate_insight("operation_failed", error_msg or "Unknown error", duration)

            # Cost estimation (per operation)
            self._estimate_cost(op_name=metrics.op_name, duration=duration)

    def _estimate_cost(self, op_name: str, duration: float):
        """Estimate cost based on operation type and duration."""
        cost_factors: Dict[str, float] = {
            "llm": 0.000001,  # $0.001 per 1ms
            "vision": 0.00001,
            "image_generation": 0.0001,
            "tts": 0.00005,
            "transcription": 0.00005,
            "web_search": 0.00001,
        }

        factor = cost_factors.get(op_name.lower(), 0.000001)
        self._cost_estimates[op_name] += duration * factor

    def _generate_insight(self, insight_type: str, message: str, related_latency_ms: float):
        """Generate an insight for analysis."""
        if not self.ENABLED:
            return

        insight = AgentInsight(
            insight_id=f"insight_{uuid.uuid4().hex}",
            timestamp=datetime.now().isoformat(),
            type=insight_type,
            severity="info",
            details={
                "message": message,
                "latency_ms": related_latency_ms,
            }
        )

        # Determine severity
        if insight_type == "operation_failed":
            insight.severity = "error"
        elif related_latency_ms > 5000:  # More than 5 seconds
            insight.severity = "warning"
        elif related_latency_ms > 2000:  # More than 2 seconds
            insight.severity = "info"

        self._insights.append(insight)

        # Prune old insights
        if len(self._insights) > 1000:
            self._insights = self._insights[-1000:]

    def record_cache_hit(self, cache_name: str):
        """Record a cache hit."""
        if not self.ENABLED:
            return

        duration = 0.1  # Assume negligible
        self._total_successes += 1
        self._total_latency_ms += duration
        self._cost_estimates[f"cache_{cache_name}"] += duration

    def record_cache_miss(self, cache_name: str):
        """Record a cache miss (expensive operation)."""
        if not self.ENABLED:
            return

        duration = 50.0  # Assume 50ms
        self._total_successes += 1
        self._total_latency_ms += duration
        self._cost_estimates[f"cache_{cache_name}"] += duration

    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics."""
        throughput = 0.0
        if self._total_operations > 0:
            # Last minute throughput
            past_time = (time.perf_counter() - self._snapshot_time) / 60
            throughput = (self._total_successes - (self._snapshot.get("total_successes", 0))) / past_time if past_time > 0 else 0

        # Slowest operation *per type* — the old key sorted by the first
        # entry of each list and crashed on in-flight operations whose
        # duration was still None.
        slowups: List[tuple] = []
        for name, ops in self._metrics.items():
            durations = [o.duration_ms for o in ops if o.duration_ms is not None]
            if durations:
                slowups.append((name, max(durations)))
        slowups.sort(key=lambda x: x[1], reverse=True)

        completed = self._total_successes + self._total_failures
        return {
            "total_operations": self._total_operations,
            "total_successes": self._total_successes,
            "total_failures": self._total_failures,
            "success_rate": self._total_successes / max(1, self._total_operations) * 100,
            "total_latency_ms": self._total_latency_ms,
            "avg_latency_ms": self._total_latency_ms / max(1, completed),
            "throughput_ops_per_min": throughput,
            "total_cost_estimate_usd": sum(self._cost_estimates.values()),
            "top_ops": sorted(self._cost_estimates.items(), key=lambda x: x[1], reverse=True)[:10],
            "top_slowups": slowups[:10],
        }

    def take_snapshot(self):
        """Take a snapshot for periodic reporting."""
        self._snapshot = {
            "total_operations": self._total_operations,
            "total_successes": self._total_successes,
        }
        self._snapshot_time = time.perf_counter()

    def get_insights(self, limit: int = 20) -> List[AgentInsight]:
        """Get recent insights."""
        return self._insights[-limit:]

    def clear(self):
        """Clear all metrics and insights."""
        self._metrics = defaultdict(list)
        self._insights = []
        self._total_operations = 0
        self._total_successes = 0
        self._total_failures = 0
        self._total_latency_ms = 0.0
        self._cost_estimates = defaultdict(float)
        self._snapshot = {"total_operations": 0, "total_successes": 0}
        self._snapshot_time = time.perf_counter()

    def _ensure_log_dir(self):
        if not getattr(self, "_log_dir_ready", False):
            self.LOG_DIR.mkdir(parents=True, exist_ok=True)
            self._log_dir_ready = True
        return self.LOG_DIR

    def log_to_file(self):
        """Append metrics to log file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = self._ensure_log_dir() / f"mia_metrics_{timestamp}.jsonl"

        with open(log_path, "a", encoding="utf-8") as f:
            for metrics_list in self._metrics.values():
                for m in metrics_list:
                    f.write(json.dumps(m.to_dict()) + "\n")

    def save_insights_to_file(self):
        """Save insights to file for long-term analysis."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        insights_path = self._ensure_log_dir() / f"mia_insights_{timestamp}.jsonl"

        with open(insights_path, "w", encoding="utf-8") as f:
            for insight in self._insights:
                f.write(json.dumps(insight.to_dict()) + "\n")

    def export_csv(self):
        """Export metrics to CSV."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self._ensure_log_dir() / f"mia_metrics_{timestamp}.csv"

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["op_name", "started_at", "completed_at", "duration_ms", "success", "error_msg"])
            writer.writeheader()
            for ops in self._metrics.values():
                for m in ops:
                    writer.writerow({
                        "op_name": m.op_name,
                        "started_at": datetime.fromtimestamp(m.started_at).isoformat(),
                        "completed_at": datetime.fromtimestamp(m.completed_at).isoformat() if m.completed_at else "",
                        "duration_ms": m.duration_ms,
                        "success": m.success,
                        "error_msg": m.error_msg or "",
                    })

    @classmethod
    def get_instance(cls) -> 'Telemetry':
        """Get global telemetry instance."""
        return cls()


def with_operations(op_name: str, metadata: Optional[Dict] = None, telemetry: Optional[Telemetry] = None):
    """Convenience decorator for operation tracking."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            telem = telemetry or Telemetry.get_instance()
            key = telem.register_operation(op_name, metadata)
            try:
                result = func(*args, **kwargs)
                telem.complete_operation(key, success=True)
                return result
            except Exception as e:
                telem.complete_operation(key, success=False, error_msg=str(e))
                raise
        return wrapper
    return decorator


def start_operation(op_name: str, metadata: Optional[Dict] = None, telemetry: Optional[Telemetry] = None) -> str:
    """Start an operation and return a key to track it."""
    telem = telemetry or Telemetry.get_instance()
    return telem.register_operation(op_name, metadata)


def close_operation(key: Optional[str] = None, telemetry: Optional[Telemetry] = None) -> bool:
    """Complete an operation and return success status."""
    telem = telemetry or Telemetry.get_instance()
    key = key or telem._last_op_key
    if not key:
        return False

    store = telem._ops_store()
    if key not in store:
        return False

    metrics = store[key]
    telem.complete_operation(key, success=metrics.success)
    return metrics.success


def get_telemetry() -> Telemetry:
    """Get global telemetry instance."""
    return Telemetry.get_instance()


# The instance is created on first use - importing this module has no
# side effects any more.