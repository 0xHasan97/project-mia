"""Saved prompt templates with variables."""

import json, uuid
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
DATA.mkdir(exist_ok=True)
FILE = DATA / "automations.json"

DEFAULTS = [
    {"id": "default-summarize-url", "name": "Summarize URL", "icon": "📰",
     "template": "Fetch and summarize the main points from: {url}",
     "variables": ["url"]},
    {"id": "default-explain-code", "name": "Explain code", "icon": "💻",
     "template": "Explain what this code does, line by line:\n\n{code}",
     "variables": ["code"]},
    {"id": "default-draft-reply", "name": "Draft reply", "icon": "✉️",
     "template": "Draft a professional reply:\n\n{message}",
     "variables": ["message"]},
]


def _stable_id(name: str) -> str:
    """Deterministic id for automations that predate the id field."""
    return "automation-" + uuid.uuid5(uuid.NAMESPACE_DNS, name).hex[:12]


def _ensure_ids(items):
    """Give every automation an id; returns True when something changed."""
    changed = False
    for i in items:
        if not i.get("id"):
            i["id"] = _stable_id(i.get("name", "automation"))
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


def add(name, template, icon="⚙️"):
    items = load()
    vars_ = [v.split("}")[0].strip() for v in template.split("{")[1:]]
    items.append({"id": uuid.uuid4().hex, "name": name,
                  "icon": icon, "template": template,
                  "variables": vars_})
    save(items)


def remove(name):
    save([i for i in load() if i.get("name") != name])


def remove_by_id(iid):
    save([i for i in load() if i.get("id") != iid])


def render_template(item, values):
    t = item["template"]
    for k, v in values.items():
        t = t.replace("{" + k + "}", v)
    return t
