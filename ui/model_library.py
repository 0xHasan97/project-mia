"""The library of 3D models Mia can wear.

Mia ships with the MMD characters from ``models/avatars``.  The user
can add their own: upload a model (``.pmx`` / ``.vrm`` / ``.glb``) plus
its textures, and it becomes part of the library.

Uploaded models are stored next to the others, in
``models/avatars/<name>/``, and are served by the same route
(``/_mia/models/...``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

from core.model_files import (MODEL_SUFFIXES, TEXTURE_SUFFIXES,
                              kind_of, prepare_folder)

#: Where the models live (see ``ui/avatar.py``).
MODELS_DIR = Path(__file__).resolve().parent.parent / "models" / "avatars"

#: What the uploader accepts.
ACCEPT = ["pmx", "pmd", "vrm", "glb", "gltf",
          "png", "jpg", "jpeg", "tga", "bmp", "spa", "sph"]

#: The biggest model Mia accepts (in bytes).
MAX_UPLOAD = 400 * 1024 * 1024


def slugify(name: str) -> str:
    """A safe folder name for a model."""
    name = (name or "").strip()
    # keep CJK and letters, drop everything that is not safe in a URL
    out = re.sub(r"[^\w\u4e00-\u9fff\-. ]+", "", name, flags=re.UNICODE)
    out = unicodedata.normalize("NFKC", out).strip()
    out = out.replace(" ", "_").replace(".", "_")
    out = re.sub(r"_+", "_", out).strip("_")
    return out.lower()[:60] or "model"


def find_model_file(folder: Path) -> Path | None:
    """The model file inside a folder (``None`` when there is none).

    One walk over the folder instead of one ``rglob`` per suffix.
    """
    found: list[Path] = []
    stack = [folder]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.name.lower().endswith(MODEL_SUFFIXES):
                    found.append(Path(entry.path))
            except OSError:
                continue
    for path in sorted(found):
        if path.is_file():
            return path
    return None


def folder_of(model_id: str) -> Path | None:
    """The folder of one model."""
    if not model_id:
        return None
    folder = MODELS_DIR / model_id
    return folder if folder.is_dir() else None


def list_folders() -> list[Path]:
    """Every model folder."""
    if not MODELS_DIR.exists():
        return []
    return sorted((f for f in MODELS_DIR.iterdir() if f.is_dir()),
                  key=lambda f: f.name)


def save_upload(files, label: str = "") -> tuple[dict | None, str]:
    """Store uploaded model files as a new model.

    ``files`` is a list of ``(name, bytes)`` tuples - the model itself
    plus its textures.  The textural formats a browser cannot show are
    converted and the references inside the model are repaired.

    Returns ``(catalogue entry, error message)``.
    """
    if not files:
        return None, "No file was uploaded."

    names = [name for name, _ in files]
    models = [n for n in names if Path(n).suffix.lower() in MODEL_SUFFIXES]
    if not models:
        return None, ("No model file found. Please upload a .pmx, .vrm or "
                      ".glb file (plus its textures).")
    if len(models) > 1:
        return None, "Please upload one model at a time."

    main_name = models[0]
    base = Path(label).stem if label else Path(main_name)
    slug = slugify(str(base))
    folder = MODELS_DIR / slug
    if folder.exists():
        # do not destroy a model that is already there
        index = 2
        while (MODELS_DIR / f"{slug}_{index}").exists():
            index += 1
        slug = f"{slug}_{index}"
        folder = MODELS_DIR / slug

    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return None, f"The folder could not be created: {exc}"

    total = 0
    for name, blob in files:
        safe = Path(str(name)).name  # no paths from the browser
        if not safe:
            continue
        suffix = Path(safe).suffix.lower()
        if suffix not in MODEL_SUFFIXES and suffix not in TEXTURE_SUFFIXES:
            continue
        try:
            (folder / safe).write_bytes(blob)
            total += len(blob)
        except OSError as exc:
            return None, f"{safe} could not be saved: {exc}"
        if total > MAX_UPLOAD:
            shutil.rmtree(folder, ignore_errors=True)
            return None, "The upload is too large (400 MB max)."

    model_file = find_model_file(folder)
    if model_file is None:
        shutil.rmtree(folder, ignore_errors=True)
        return None, "No model file was found in the upload."

    # convert the textures and point the model at them
    report = prepare_folder(folder)

    # remember the name the user gave the model
    name = (label or "").strip() or Path(main_name).stem
    try:
        (folder / "mia_model.json").write_text(
            json.dumps({"label": name, "uploaded": True,
                        "source": main_name}, ensure_ascii=False, indent=2),
            encoding="utf-8")
    except OSError:
        pass

    from ui import avatar as avatar_mod
    entry = avatar_mod.model_by_id(slug)
    if entry is None:
        shutil.rmtree(folder, ignore_errors=True)
        return None, "The model could not be added to the library."

    notes = []
    if report["converted"]:
        notes.append(f"{report['converted']} texture(s) converted")
    if report["patched"]:
        notes.append(f"{report['patched']} reference(s) fixed")
    detail = ", ".join(notes)
    return entry, detail


def delete_model(model_id: str) -> bool:
    """Remove a model that the user added.

    The models that came with Mia are **not** removable - they are the
    only copy that exists, and a stray call must not delete them.
    """
    from ui import avatar as avatar_mod
    entry = avatar_mod.model_by_id(model_id)
    if entry is None:
        return False
    if not entry.get("uploaded"):
        return False
    folder = folder_of(model_id)
    if folder is None:
        return False
    shutil.rmtree(folder, ignore_errors=True)
    if folder.exists():
        return False
    # if Mia was wearing it, she goes back to the built-in character
    from core import memory as memory_mod
    mem = memory_mod.load()
    if mem.get("avatar_model") == model_id:
        mem.pop("avatar_model", None)
        memory_mod.save(mem)
    return True


def set_avatar_model(model_id: str) -> None:
    """Make Mia wear a model ("" for the procedural character).

    An unknown id is ignored - the memory must not keep a model that
    does not exist.
    """
    from core import memory as memory_mod
    if model_id:
        from ui import avatar as avatar_mod
        if avatar_mod.model_by_id(model_id) is None:
            return
    mem = memory_mod.load()
    if model_id:
        mem["avatar_model"] = model_id
    else:
        mem.pop("avatar_model", None)
    memory_mod.save(mem)


def library_summary() -> str:
    """A short description of the library for the settings page."""
    from ui import avatar as avatar_mod
    models = avatar_mod.list_models()
    return f"{len(models)} model(s) available"
