"""Conversations with pinning, per-chat settings, and search.

The chats are written to ``data/conversations.json``, so they are
still there after a restart.  Before, every chat was lost as soon as
Mia was closed.
"""

import json
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path


def _ss(st):
    """Get session_state, creating if needed. Supports both dict and SessionStateProxy."""
    if not hasattr(st, "session_state"):
        st.session_state = {}
    ss = st.session_state
    if not isinstance(ss, dict):
        # Streamlit SessionStateProxy - use attribute access
        return ss
    return ss


def _get(ss, key, default=None):
    """Get value from session_state (dict or proxy)."""
    if isinstance(ss, dict):
        return ss.get(key, default)
    return getattr(ss, key, default)


def _set(ss, key, value):
    """Set value in session_state (dict or proxy)."""
    if isinstance(ss, dict):
        ss[key] = value
    else:
        setattr(ss, key, value)


DATA = Path(__file__).parent.parent / "data"
CHAT_FILE = DATA / "conversations.json"
_DATA_READY = False

#: How many chats are kept on the disk.
MAX_CHATS = 100


def load_saved() -> dict:
    """The conversations of the last run ({} when there are none)."""
    global _DATA_READY
    if not _DATA_READY:
        try:
            DATA.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        _DATA_READY = True
    if not CHAT_FILE.exists():
        return {}
    try:
        data = json.loads(CHAT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    # Only the chats that still make sense are kept.
    return {cid: c for cid, c in data.items()
            if isinstance(c, dict) and isinstance(c.get("messages"), list)}


def save_all(st) -> bool:
    """Write the conversations to disk.

    Only the chats that have messages are written - Mia starts a new
    empty chat in every session, and those would pile up on the disk.

    The file is written to a temporary name first and then moved over
    the old one, so a crash cannot leave a half written file behind.
    """
    conversations = _get(_ss(st), "conversations", {})
    if not isinstance(conversations, dict):
        return False
    clean = {cid: c for cid, c in conversations.items()
             if isinstance(c, dict) and c.get("messages")}
    # Only the newest chats are kept, so the file cannot grow forever.
    if len(clean) > MAX_CHATS:
        newest = sorted(clean.items(),
                        key=lambda item: item[1].get("created", ""),
                        reverse=True)
        clean = dict(newest[:MAX_CHATS])
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        if not clean:
            # nothing worth keeping - the old file goes away as well
            if CHAT_FILE.exists():
                CHAT_FILE.unlink()
            return True
        tmp = CHAT_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(clean, indent=1,
                                  ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, CHAT_FILE)
        return True
    except Exception:
        return False


def init(st):
    ss = _ss(st)
    if not _get(ss, "conversations"):
        saved = load_saved()
        if saved:
            _set(ss, "conversations", saved)
            newest = sorted(saved.items(),
                            key=lambda item: item[1].get("created", ""),
                            reverse=True)
            _set(ss, "current_conv", newest[0][0] if newest else None)
    if not _get(ss, "conversations"):
        _set(ss, "conversations", {})
    if not _get(ss, "current_conv"):
        new_conv(st)
    if not _get(ss, "conv_search"):
        _set(ss, "conv_search", "")
    if not _get(ss, "renaming_cid"):
        _set(ss, "renaming_cid", None)


def conv(st):
    ss = _ss(st)
    current = _get(ss, "current_conv")
    conversations = _get(ss, "conversations", {})
    return conversations.get(current, {})


def _created_stamp(conversations) -> str:
    """A strictly increasing ISO timestamp used to order chats.

    Two chats created inside the same microsecond used to get the same
    ``created`` value, which made "pick the newest remaining chat"
    ambiguous.
    """
    now = datetime.now()
    stamps = [c.get("created", "") for c in conversations.values()
              if isinstance(c, dict)]
    if stamps:
        latest = max(stamps)
        if latest:
            try:
                if now.isoformat() <= latest:
                    now = datetime.fromisoformat(latest) + timedelta(microseconds=1)
            except ValueError:
                pass
    return now.isoformat()


def new_conv(st):
    ss = _ss(st)
    cid = str(uuid.uuid4())
    conversations = _get(ss, "conversations", {})
    conversations[cid] = {
        "title": "New chat",
        "messages": [],
        "thread_id": cid,
        "created": _created_stamp(conversations),
        "pinned": False,
        "personality": None,
        "fun_mode": None,
        "response_style": None,
        "system_prompt": "",
        "model": None,
    }
    _set(ss, "conversations", conversations)
    _set(ss, "current_conv", cid)
    save_all(st)
    return cid


def delete_conv(st, cid):
    ss = _ss(st)
    conversations = _get(ss, "conversations", {})
    conversations.pop(cid, None)
    _set(ss, "conversations", conversations)
    save_all(st)
    if not conversations:
        new_conv(st)
    elif cid == _get(ss, "current_conv"):
        # Pick the most recent remaining chat, not the oldest one.
        remaining = sorted(conversations.items(),
                           key=lambda item: item[1].get("created", ""),
                           reverse=True)
        _set(ss, "current_conv", remaining[0][0] if remaining else None)


def rename_conv(st, cid, new_title):
    ss = _ss(st)
    conversations = _get(ss, "conversations", {})
    if cid in conversations:
        conversations[cid]["title"] = new_title[:60]
        _set(ss, "conversations", conversations)
        save_all(st)


def toggle_pin(st, cid):
    ss = _ss(st)
    conversations = _get(ss, "conversations", {})
    if cid in conversations:
        conversations[cid]["pinned"] = not conversations[cid].get("pinned", False)
        _set(ss, "conversations", conversations)
        save_all(st)


def set_conv_setting(st, cid, key, value):
    ss = _ss(st)
    conversations = _get(ss, "conversations", {})
    if cid in conversations:
        conversations[cid][key] = value
        _set(ss, "conversations", conversations)


def add_msg(st, role, text, meta=None):
    ss = _ss(st)
    c = conv(st)
    if not c:
        # Initialize if needed
        new_conv(st)
        c = conv(st)
    c["messages"].append({"role": role, "text": text, "meta": meta or {}})
    if c["title"] == "New chat" and role == "user":
        t = text.strip().replace("\n", " ")[:32]
        c["title"] = t + ("..." if len(t) >= 32 else "")
    # Save back
    conversations = _get(ss, "conversations", {})
    current = _get(ss, "current_conv")
    conversations[current] = c
    _set(ss, "conversations", conversations)
    save_all(st)


def delete_msg(st, index):
    ss = _ss(st)
    c = conv(st)
    msgs = c.get("messages", [])
    if 0 <= index < len(msgs):
        msgs.pop(index)
        c["messages"] = msgs
        conversations = _get(ss, "conversations", {})
        current = _get(ss, "current_conv")
        conversations[current] = c
        _set(ss, "conversations", conversations)
        save_all(st)


def _sort_key(item):
    """Sort pinned chats first, then newest first within each group.

    Sorting is done with reverse=True, so the key must put pinned chats
    *later* under plain ascending order: pinned -> 1, unpinned -> 0.
    Reversing then yields pinned first, and the ISO date string breaks
    ties newest-first.
    """
    _, c = item
    return (1 if c.get("pinned") else 0, c.get("created", ""))


def recent(st, n=20):
    ss = _ss(st)
    conversations = _get(ss, "conversations", {})
    items = sorted(conversations.items(), key=_sort_key, reverse=True)
    return items[:n]


def search_convs(st, query):
    if not query.strip():
        return recent(st, 20)
    ss = _ss(st)
    q = query.lower().strip()
    matches = []
    conversations = _get(ss, "conversations", {})
    for cid, c in conversations.items():
        in_title = q in c["title"].lower()
        in_messages = any(q in m["text"].lower()
                          for m in c.get("messages", [])[:50])
        if in_title or in_messages:
            matches.append((cid, c))
    matches.sort(key=_sort_key, reverse=True)
    return matches


def export_markdown(st):
    c = conv(st)
    if not c:
        return ""
    lines = [f"# {c['title']}\n",
             f"_Exported {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n"]
    for m in c.get("messages", []):
        who = ("🧑 You" if m["role"] == "user"
               else "🧠 Thinking" if m["role"] == "think"
               else "🤖 Mia")
        lines.append(f"\n### {who}\n\n{m['text']}\n")
    return "\n".join(lines)
