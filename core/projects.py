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
        data[name] = {"chats": [], "files": [], "memory": [],
                      "created": datetime.now().isoformat()}
        save(data)


def add_fact(project, text):
    """A fact of the project - it belongs to every chat of it."""
    text = (text or "").strip()
    if not text:
        return []
    data = load()
    if project not in data:
        create(project)
        data = load()
    facts = data[project].setdefault("memory", [])
    if text not in facts:
        facts.append(text)
        save(data)
    return facts


def remove_fact(project, text):
    data = load()
    if project in data:
        facts = data[project].get("memory", [])
        data[project]["memory"] = [f for f in facts if f != text]
        save(data)


def facts(project):
    """The facts of a project."""
    data = load()
    return list((data.get(project) or {}).get("memory", []))


def index_project(project):
    """Put the files and the facts of a project into the knowledge."""
    try:
        from core import knowledge
    except Exception:
        return 0
    data = load()
    item = data.get(project) or {}
    n = 0
    parts = []
    for f in item.get("files", []):
        parts.append("## " + f["name"] + "\n" + f.get("content", ""))
    for f in item.get("memory", []):
        parts.append("Fact: " + f)
    if not parts:
        return 0
    n += knowledge.index_text("project:" + project, "Project " + project,
                              "\n\n".join(parts), kind="project")
    return n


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
    """What every chat of the project knows."""
    data = load()
    if project not in data:
        return ""
    files = data[project].get("files", [])
    facts_ = data[project].get("memory", [])
    if not files and not facts_:
        return ""
    parts = [f"# Project: {project}"]
    if facts_:
        parts.append("What is known about this project:")
        for f in facts_:
            parts.append("- " + f)
    if files:
        parts.append("Reference files:")
        for f in files:
            parts.append("\n## " + f["name"] + "\n" + f["content"])
    return "\n".join(parts)
