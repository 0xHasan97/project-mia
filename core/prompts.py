"""Prompt library."""

import json, uuid
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
DATA.mkdir(exist_ok=True)
FILE = DATA / "prompts.json"

DEFAULTS = [
    {"id": "default-summarize", "title": "Summarize", "icon": "📝",
     "prompt": "Summarize the following text in 3 sentences:\n\n"},
    {"id": "default-translate-es", "title": "Translate to Spanish", "icon": "🌍",
     "prompt": "Translate the following into fluent Spanish:\n\n"},
    {"id": "default-explain-5", "title": "Explain like I'm 5", "icon": "🧒",
     "prompt": "Explain the following like I'm 5 years old:\n\n"},
    {"id": "default-code-review", "title": "Code review", "icon": "🔍",
     "prompt": "Review this code and suggest improvements:\n\n"},
    {"id": "default-rewrite-formal", "title": "Rewrite formally", "icon": "✍️",
     "prompt": "Rewrite the following in formal professional language:\n\n"},
    {"id": "default-action-items", "title": "Extract action items", "icon": "✅",
     "prompt": "Extract all action items from the following:\n\n"},
]


def _stable_id(title: str) -> str:
    """Deterministic id for prompts that predate the id field."""
    return "prompt-" + uuid.uuid5(uuid.NAMESPACE_DNS, title).hex[:12]


def _ensure_ids(prompts):
    """Give every prompt an id; returns True when something changed."""
    changed = False
    for p in prompts:
        if not p.get("id"):
            p["id"] = _stable_id(p.get("title", "prompt"))
            changed = True
    return changed


def load():
    if not FILE.exists():
        save(DEFAULTS)
        return [dict(p) for p in DEFAULTS]
    try:
        prompts = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return [dict(p) for p in DEFAULTS]
    if not isinstance(prompts, list):
        return [dict(p) for p in DEFAULTS]
    # Older files had no ids, which made the delete button a no-op.
    if _ensure_ids(prompts):
        save(prompts)
    return prompts


def save(prompts):
    _ensure_ids(prompts)
    FILE.write_text(json.dumps(prompts, indent=2), encoding="utf-8")


def add(title, prompt, icon="⭐"):
    ps = load()
    ps.append({"id": uuid.uuid4().hex, "title": title,
                "icon": icon, "prompt": prompt})
    save(ps)


def remove(title):
    save([p for p in load() if p.get("title") != title])


def remove_by_id(pid):
    save([p for p in load() if p.get("id") != pid])
