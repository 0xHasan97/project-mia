"""How Mia is doing - the numbers of the real work.

Every reply is recorded: how long it took, which model answered, how
many characters came back and whether something went wrong.  The
records live in ``data/insights.jsonl`` (one JSON object per line),
so they survive a restart and can be analysed later.

The :mod:`core.telemetry` module counts the same kind of thing, but
only while the process is alive - these records are on disk.
"""

import json
import os
import threading
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
FILE = DATA / "insights.jsonl"

#: Only the last records are kept, so the file cannot grow forever.
MAX_RECORDS = 2000

_lock = threading.Lock()


def record(kind: str = "reply", seconds: float = 0.0, model: str = "",
           chars: int = 0, error: str = "", **extra) -> bool:
    """Write one record.  Never raises."""
    entry = {
        "t": _now(),
        "kind": kind,
        "seconds": round(float(seconds or 0.0), 3),
        "model": model or "",
        "chars": int(chars or 0),
        "error": error or "",
    }
    entry.update(extra)
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with _lock:
            with open(FILE, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            _trim()
        return True
    except Exception:
        return False


def _now() -> str:
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


def _trim():
    """Keep the file at a reasonable size."""
    try:
        if FILE.stat().st_size < 512 * 1024:
            return
        lines = FILE.read_text(encoding="utf-8").splitlines()
        lines = lines[-MAX_RECORDS:]
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(tmp, FILE)
    except Exception:
        pass


def load(limit: int = 500) -> list[dict]:
    """The records of the last runs (newest last)."""
    if not FILE.exists():
        return []
    out = []
    try:
        with open(FILE, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if isinstance(rec, dict):
                    out.append(rec)
    except Exception:
        return []
    return out[-limit:]


def clear() -> bool:
    """Delete the history."""
    try:
        if FILE.exists():
            FILE.unlink()
        return True
    except Exception:
        return False


def _median(values):
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def summary(limit: int = 500) -> dict:
    """The numbers for the Insights page."""
    records = load(limit)
    replies = [r for r in records if r.get("kind", "reply") == "reply"]
    times = [float(r.get("seconds") or 0.0) for r in replies
             if not r.get("error")]
    errors = [r for r in replies if r.get("error")]
    models = {}
    for r in replies:
        name = r.get("model") or "?"
        entry = models.setdefault(name, {"count": 0, "seconds": 0.0})
        entry["count"] += 1
        entry["seconds"] += float(r.get("seconds") or 0.0)
    for entry in models.values():
        entry["avg"] = entry["seconds"] / max(1, entry["count"])
    chars = sum(int(r.get("chars") or 0) for r in replies)
    return {
        "total": len(replies),
        "errors": len(errors),
        "avg": (sum(times) / len(times)) if times else 0.0,
        "median": _median(times),
        "fastest": min(times) if times else 0.0,
        "slowest": max(times) if times else 0.0,
        "chars": chars,
        "models": models,
        "recent": records[-25:][::-1],
    }


def estimate_tokens(text: str) -> int:
    """A rough token count (about four characters per token)."""
    if not text:
        return 0
    return max(1, len(text) // 4)
