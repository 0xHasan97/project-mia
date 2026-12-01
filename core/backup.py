"""Backup and restore of Mia's data.

A backup is one ZIP file with the chats, the memory, the projects, the
automations, the prompt library and the **knowledge** (what Mia knows
about the files and the chats).  The API keys are **not** in it -
a backup is meant to be moved around, and a key should never travel
by accident.  The keys stay in ``data/providers.json`` and ``.env``.
"""

import io
import json
import os
import sqlite3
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
    "mcp_servers.json": DATA / "mcp_servers.json",
}

#: The files that are not JSON but belong to the backup as well.
#: The knowledge is Mia's memory - without it she forgets the files.
BINARY = {
    "knowledge.db": DATA / "knowledge.db",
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


def _checkpoint_db(path: Path) -> bool:
    """Write the pages of the database into the file itself.

    SQLite works in the WAL mode: the last changes are still in the
    side files.  A copy of the database without them would be missing
    the newest pieces.
    """
    try:
        if not path.exists():
            return False
        con = sqlite3.connect(str(path), timeout=10)
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            con.commit()
        finally:
            con.close()
        return True
    except Exception:
        return False


def export_bytes() -> bytes:
    """A ZIP file with everything worth keeping."""
    from datetime import datetime
    buf = io.BytesIO()
    included, missing = [], []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, path in FILES.items():
            data = _read_json(path)
            if data is None:
                if path.exists():
                    # The file is there but not readable as JSON -
                    # it is better than nothing.
                    zf.writestr(name, path.read_text(encoding="utf-8"))
                    included.append(name)
                else:
                    missing.append(name)
                continue
            zf.writestr(name, json.dumps(data, indent=2, ensure_ascii=False))
            included.append(name)
        for name, path in BINARY.items():
            if not _checkpoint_db(path):
                missing.append(name)
                continue
            try:
                zf.writestr(name, path.read_bytes())
                included.append(name)
            except Exception:
                missing.append(name)
        info = {
            "app": "Project Mia",
            "created": datetime.now().isoformat(timespec="seconds"),
            "version": 2,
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
            for name in BINARY:
                if name not in names:
                    continue
                target = BINARY[name]
                tmp = target.with_suffix(".tmp")
                tmp.write_bytes(zf.read(name))
                os.replace(tmp, target)
                # The side files of SQLite belong to the old
                # database - they would only confuse it.
                for extra in (target.with_name(target.name + "-wal"),
                              target.with_name(target.name + "-shm")):
                    try:
                        if extra.exists():
                            extra.unlink()
                    except Exception:
                        pass
                result["restored"].append(name)
    except zipfile.BadZipFile:
        result["error"] = "That is not a ZIP file."
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        result["restored"] = []
    return result
