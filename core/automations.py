"""Automations - templates that Mia can run, on a schedule if you want.

An automation is a prompt with variables.  It can be run by hand (the
old behaviour) or by a **trigger**:

* ``manual``  - only when you press the button,
* ``every``   - every *n* minutes (``every 30 min``),
* ``daily``   - every day at a time (``daily at 09:00``),
* ``weekly``  - a day of the week at a time (``weekly on monday at 09:00``).

The scheduler (:mod:`core.scheduler`) looks every 20 seconds which
automation is due, runs it with the model of the moment and writes the
result into ``data/automation_runs.json`` - the page *Automations*
shows it.
"""

import json
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(parents=True, exist_ok=True)
FILE = DATA / "automations.json"
RUNS = DATA / "automation_runs.json"

DEFAULTS = [
    {"id": "default-summarize-url", "name": "Summarize URL", "icon": "📰",
     "template": "Fetch and summarize the main points from: {url}",
     "variables": ["url"], "trigger": "manual", "schedule": "",
     "enabled": False, "last_run": "", "next_run": ""},
    {"id": "default-explain-code", "name": "Explain code", "icon": "💻",
     "template": "Explain what this code does, line by line:\n\n{code}",
     "variables": ["code"], "trigger": "manual", "schedule": "",
     "enabled": False, "last_run": "", "next_run": ""},
    {"id": "default-draft-reply", "name": "Draft reply", "icon": "✉️",
     "template": "Draft a professional reply:\n\n{message}",
     "variables": ["message"], "trigger": "manual", "schedule": "",
     "enabled": False, "last_run": "", "next_run": ""},
]

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday",
            "saturday", "sunday"]


# ------------------------------------------------------------- the storage

def _stable_id(name: str) -> str:
    """Deterministic id for automations that predate the id field."""
    return "automation-" + uuid.uuid5(uuid.NAMESPACE_DNS, name).hex[:12]


def _ensure_ids(items):
    """Give every automation an id and the new fields."""
    changed = False
    for i in items:
        if not i.get("id"):
            i["id"] = _stable_id(i.get("name", "automation"))
            changed = True
        for key, default in (("trigger", "manual"), ("schedule", ""),
                             ("enabled", False), ("last_run", ""),
                             ("next_run", ""), ("created", "")):
            if key not in i:
                i[key] = default
                changed = True
    return changed


def load():
    if not FILE.exists():
        save(DEFAULTS)
        return [dict(i) for i in DEFAULTS]
    try:
        items = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return [dict(i) for i in DEFAULTS]
    if not isinstance(items, list):
        return [dict(i) for i in DEFAULTS]
    # Older files had no ids, which made the delete button a no-op.
    if _ensure_ids(items):
        save(items)
    return items


def save(items):
    _ensure_ids(items)
    FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def add(name, template, icon="⚙️", trigger="manual", schedule=""):
    items = load()
    vars_ = [v.split("}")[0].strip() for v in template.split("{")[1:]]
    item = {"id": uuid.uuid4().hex, "name": name,
            "icon": icon, "template": template,
            "variables": vars_, "trigger": trigger, "schedule": schedule,
            "enabled": trigger not in ("manual", ""),
            "last_run": "", "next_run": "",
            "created": datetime.now().isoformat(timespec="seconds")}
    items.append(item)
    save(items)
    return item


def remove(name):
    save([i for i in load() if i.get("name") != name])


def remove_by_id(iid):
    save([i for i in load() if i.get("id") != iid])


def get(iid):
    for i in load():
        if i.get("id") == iid:
            return i
    return None


def set_trigger(iid, trigger, schedule=""):
    """Change the trigger of an automation."""
    items = load()
    for i in items:
        if i.get("id") == iid:
            i["trigger"] = trigger
            i["schedule"] = schedule
            i["enabled"] = trigger not in ("manual", "")
            i["next_run"] = ""
            save(items)
            return i
    return None


def set_enabled(iid, enabled):
    items = load()
    for i in items:
        if i.get("id") == iid:
            i["enabled"] = bool(enabled)
            save(items)
            return i
    return None


def mark_run(iid, at=None):
    """Write that an automation has just run."""
    items = load()
    stamp = (at or datetime.now()).isoformat(timespec="seconds")
    for i in items:
        if i.get("id") == iid:
            i["last_run"] = stamp
            save(items)
            return i
    return None


def set_values(iid, values):
    """Remember what the user filled in - the scheduled run uses it.

    An automation like "Summarize: {url}" needs the url.  Without it
    the scheduled run would ask the model about nothing - and cost
    money for it.
    """
    items = load()
    for i in items:
        if i.get("id") == iid:
            i["last_values"] = dict(values or {})
            save(items)
            return i
    return None


def values_of(item):
    """The values of an automation (the last ones the user gave)."""
    vals = item.get("last_values")
    return dict(vals) if isinstance(vals, dict) else {}


def render_template(item, values):
    t = item["template"]
    for k, v in (values or {}).items():
        t = t.replace("{" + k + "}", v or "")
    return t


# ------------------------------------------------------------- the schedule

_MINUTES = re.compile(r"every\s+(\d+)\s*(min|minute|minutes|hour|hours|h|m)\b",
                      re.I)
_AT = re.compile(r"at\s+(\d{1,2})(:(\d{2}))?\s*(am|pm)?", re.I)


def parse_schedule(schedule: str):
    """What does the schedule mean?

    Returns ``("every", minutes)``, ``("daily", (hour, minute))``,
    ``("weekly", (weekday, hour, minute))`` or ``None``.
    """
    s = (schedule or "").strip().lower()
    if not s:
        return None
    if s.startswith("every"):
        m = _MINUTES.search(s)
        if not m:
            return None
        n = int(m.group(1))
        unit = m.group(2)
        if unit.startswith("h"):
            n *= 60
        return ("every", max(n, 1))
    day = None
    for wd in WEEKDAYS:
        if wd in s:
            day = wd
            break
    m = _AT.search(s)
    if not m and not day:
        # Nothing that can be understood - better no run than a wrong
        # one every morning.
        return None
    hour, minute = 9, 0
    if m:
        hour = int(m.group(1))
        minute = int(m.group(3) or 0)
        ampm = (m.group(4) or "").lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
    if day:
        return ("weekly", (day, hour, minute))
    return ("daily", (hour, minute))


def next_run(item, now=None):
    """When does this automation run the next time?

    ``None`` when it has no trigger or when it is switched off.
    """
    now = now or datetime.now()
    trigger = (item.get("trigger") or "manual").lower()
    if trigger == "manual" or not item.get("enabled"):
        return None
    plan = parse_schedule(item.get("schedule") or "")
    if not plan:
        return None
    kind, arg = plan
    if kind == "every":
        # The first run is measured from the last run - or from the
        # moment the automation was made.  Without that, a fresh
        # automation would wait for its own first run before it could
        # ever run.
        stamp = item.get("last_run") or item.get("created") or ""
        base = now
        if stamp:
            try:
                base = datetime.fromisoformat(stamp)
            except Exception:
                base = now
        return base + timedelta(minutes=arg)
    if kind == "daily":
        hour, minute = arg
        nxt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if nxt <= now:
            nxt += timedelta(days=1)
        return nxt
    if kind == "weekly":
        day, hour, minute = arg
        nxt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        delta = (WEEKDAYS.index(day) - nxt.weekday()) % 7
        nxt += timedelta(days=delta)
        if nxt <= now:
            nxt += timedelta(days=7)
        return nxt
    return None


def due(items=None, now=None):
    """The automations that should run now."""
    now = now or datetime.now()
    out = []
    for item in (items if items is not None else load()):
        if not item.get("enabled"):
            continue
        if (item.get("trigger") or "manual").lower() == "manual":
            continue
        nxt = next_run(item, now)
        if nxt and nxt <= now:
            out.append(item)
    return out


# ---------------------------------------------------------------- the runs

def load_runs(limit=30):
    """What Mia did on her own - the newest first."""
    if not RUNS.exists():
        return []
    try:
        runs = json.loads(RUNS.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(runs, list):
        return []
    return runs[:limit]


def add_run(name, prompt, answer, seconds=0.0, icon="⚙️", error=""):
    """Write down what an automation did."""
    runs = load_runs(limit=200)
    runs.insert(0, {
        "t": datetime.now().isoformat(timespec="seconds"),
        "name": name, "icon": icon, "prompt": prompt[:2000],
        "answer": (answer or "")[:8000], "seconds": round(float(seconds), 2),
        "error": error,
    })
    try:
        RUNS.write_text(json.dumps(runs[:100], indent=2, ensure_ascii=False),
                        encoding="utf-8")
    except Exception:
        pass
    return runs[0]


def clear_runs():
    try:
        if RUNS.exists():
            RUNS.unlink()
    except Exception:
        pass
