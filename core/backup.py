"""Backup and restore of Mia's data.

A backup is one ZIP file with the chats, the memory, the projects, the
automations and the prompt library.  The API keys are **not** in it -
a backup is meant to be moved around, and a key should never travel
by accident.  The keys stay in ``data/providers.json`` and ``.env``.
"""

import io
import json
import os
import zipfile
from pathlib import Path

from core import state as state_mod
from core import memory as memory_mod

DATA = Path(__file__).parent.parent / "data"

#: The files that go into a backup.
FILES = {
    "conversations.json": state_mod.CHAT_FILE,
    "memory.json": memory_mod.MEM_FILE,
    "projects.json": DATA / "projects.json",
    "automations.json": DATA / "automations.json",
    "prompts.json": DATA / "prompts.json",
}

#: The name of the file inside the ZIP that says what the backup is.
INFO = "mia-backup.json"


def _read_json(path: Path):
    try:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def export_bytes() -> bytes:
    """A ZIP file with everything worth keeping."""
    from datetime import datetime
    buf = io.BytesIO()
    included, missing = [], []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, path in FILES.items():
            data = _read_json(path)
            if data is None:
                missing.append(name)
                continue
            zf.writestr(name, json.dumps(data, indent=2, ensure_ascii=False))
            included.append(name)
        info = {
            "app": "Project Mia",
            "created": datetime.now().isoformat(timespec="seconds"),
            "version": 1,
            "files": sorted(included),
            "missing": sorted(missing),
            "note": "The API keys are not part of a backup.",
        }
        zf.writestr(INFO, json.dumps(info, indent=2))
    return buf.getvalue()


def describe(data: bytes) -> dict:
    """What is inside the ZIP (without writing anything)."""
    out = {"ok": False, "files": [], "info": {}, "error": ""}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            out["files"] = [n for n in names if n != INFO]
            try:
                out["info"] = json.loads(zf.read(INFO).decode("utf-8"))
            except Exception:
                out["info"] = {}
            out["ok"] = bool(out["files"])
            if not out["ok"]:
                out["error"] = "The file has nothing of Mia in it."
            missing = out["info"].get("missing") or []
            if missing and out["ok"]:
                out["error"] = ("Some files were not in the backup: "
                                 + ", ".join(missing))
    except zipfile.BadZipFile:
        out["error"] = "That is not a ZIP file."
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def restore(data: bytes, keep_keys: bool = True) -> dict:
    """Write the contents of the ZIP back into the data folder.

    The API keys of ``providers.json`` are kept - a backup does not
    contain them.
    """
    result = {"restored": [], "error": "", "info": {}}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            try:
                result["info"] = json.loads(zf.read(INFO).decode("utf-8"))
            except Exception:
                result["info"] = {}
            for name in FILES:
                if name not in names:
                    continue
                payload = zf.read(name).decode("utf-8")
                json.loads(payload)          # must be valid JSON
                target = FILES[name]
                tmp = target.with_suffix(".tmp")
                tmp.write_text(payload, encoding="utf-8")
                os.replace(tmp, target)
                result["restored"].append(name)
    except zipfile.BadZipFile:
        result["error"] = "That is not a ZIP file."
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["restored"] = []
    return result
