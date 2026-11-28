"""Projects — group chats + shared files."""

import json
from pathlib import Path
from datetime import datetime

DATA = Path(__file__).parent.parent / "data"
DATA.mkdir(exist_ok=True)
FILE = DATA / "projects.json"


def load():
    if not FILE.exists():
        return {}
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(data):
    FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def create(name):
    data = load()
    if name not in data:
        data[name] = {"chats": [], "files": [],
                      "created": datetime.now().isoformat()}
        save(data)


def delete(name):
    data = load()
    data.pop(name, None)
    save(data)


def add_chat(project, cid):
    data = load()
    if project in data and cid not in data[project]["chats"]:
        data[project]["chats"].append(cid)
        save(data)


def add_file(project, name, content):
    data = load()
    if project in data:
        data[project]["files"].append({
            "name": name, "content": content[:8000],
            "added": datetime.now().isoformat(),
        })
        save(data)


def remove_file(project, name):
    data = load()
    if project in data:
        data[project]["files"] = [
            f for f in data[project]["files"] if f["name"] != name]
        save(data)


def context_block(project):
    data = load()
    if project not in data:
        return ""
    files = data[project].get("files", [])
    if not files:
        return ""
    parts = [f"# Project: {project}", "Reference files:"]
    for f in files:
        parts.append(f"\n## {f['name']}\n{f['content']}")
    return "\n".join(parts)
