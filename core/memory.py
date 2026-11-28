"""Persistent user memory."""

import json, uuid
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
DATA.mkdir(exist_ok=True)
MEM_FILE = DATA / "memory.json"


def _default():
    return {
        "user_name": "",
        "custom_instructions": "",
        "facts": [],
        "default_style": "Balanced",
        "default_personality": "Assistant",
        "fun_mode": "Normal",
        "tts_voice": "Kore",
        # Pollinations is free and needs no extra install; Perchance
        # requires the optional 'perchancy' package.
        "image_provider": "pollinations",
    }


#: The parsed memory is cached; it is read on nearly every page.
#: The cache key is the mtime of the file, so a change from another
#: process is picked up as well.
_CACHE: dict = {"key": None, "value": None}


def _stamp():
    try:
        return MEM_FILE.stat().st_mtime_ns
    except OSError:
        return None


def load():
    stamp = _stamp()
    if _CACHE["value"] is not None and _CACHE["key"] == stamp:
        return _CACHE["value"]
    if not MEM_FILE.exists():
        mem = _default()
        _CACHE["key"] = stamp
        _CACHE["value"] = mem
        return mem
    try:
        d = _default()
        d.update(json.loads(MEM_FILE.read_text(encoding="utf-8")))
    except Exception:
        d = _default()
    _CACHE["key"] = _stamp()
    _CACHE["value"] = d
    return d


def save(mem):
    MEM_FILE.write_text(json.dumps(mem, indent=2), encoding="utf-8")
    _CACHE["key"] = None
    _CACHE["value"] = None


def add_fact(text):
    mem = load()
    text = text.strip()
    if not text:
        return
    # The facts are dictionaries, so the text has to be compared with
    # the text of every fact - "text not in mem['facts']" never was
    # true and every fact could be added again and again.
    if any(isinstance(f, dict) and f.get("text") == text
           for f in mem["facts"]):
        return
    mem["facts"].append({"id": uuid.uuid4().hex, "text": text})
    save(mem)


def remove_fact(fact_id_or_text):
    """Remove one fact.

    The id is used when there is one, otherwise the text.  Only the
    first match is removed, so a fact that was added twice stays once.
    """
    mem = load()
    facts = []
    removed = False
    for f in mem["facts"]:
        if not removed:
            if isinstance(f, dict):
                if (f.get("id") == fact_id_or_text
                        or f.get("text") == fact_id_or_text):
                    removed = True
                    continue
            elif f == fact_id_or_text:
                removed = True
                continue
        facts.append(f)
    mem["facts"] = facts
    save(mem)


def build_memory_prefix():
    mem = load()
    parts = []
    if mem["user_name"]:
        parts.append(f"The user's name is {mem['user_name']}.")
    if mem["custom_instructions"]:
        parts.append(f"User instructions: {mem['custom_instructions']}")
    if mem["facts"]:
        parts.append("Facts to remember about the user:")
        for f in mem["facts"]:
            txt = f.get("text", f) if isinstance(f, dict) else f
            parts.append(f"  - {txt}")
    return "\n".join(parts)
