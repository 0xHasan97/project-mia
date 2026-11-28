"""Build Mia's 3D model library from the material in ``models/``.

The folder ``models/`` holds the MMD characters (archives that were
extracted, or the archives themselves).  Mia needs them in one place,
one folder per character, named after the character:

    models/avatars/<name>/<name>.pmx
    models/avatars/<name>/tex/…      (the textures the model refers to)

A browser cannot show ``.tga`` or ``.bmp`` files, so the textures are
converted to PNG, and because a PMX refers to its textures by name the
references inside the model are repaired as well.

The accessory models (a weapon, an umbrella, a mirror) are *not*
characters and are left out - they are deleted together with the
leftover source folders once the library is built.

Run it after adding a new archive::

    .venv\\Scripts\\python.exe tools\\prepare_avatars.py

The result is what the app serves at ``/_mia/models/...``.
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.model_files import (CONVERT, MAX_TEXTURE, convert_texture,  # noqa: E402
                              patch_pmx_references, shrink_texture)

MODELS = ROOT / "models"
OUT = MODELS / "avatars"

#: The model files Mia understands.
MODEL_SUFFIXES = (".pmx", ".pmd", ".vrm", ".glb")

#: Files that are not characters: a weapon, a mirror, an effect.
ACCESSORY_HINTS = ("武器", "伞", "补妆镜", "技能", "特效", "配件")

#: A character model is this big (in KB).  The accessories are much
#: smaller, so the size separates them reliably.
CHARACTER_MIN_KB = 1200

#: The readable name of a character.  The archives carry numbers and
#: hashes, so the name is taken from the folder of the archive.
KNOWN_NAMES = {
    "里希": "里希",
    "耀嘉音": "耀嘉音",
    "薇薇安": "薇薇安",
    "艾莲": "艾莲",
    "简": "简",
    "柏妮思": "柏妮思",
    "凯撒": "凯撒",
    "星临者": "星临者",
    "苍鹭": "苍鹭·托特",
}


def _is_character(path: Path) -> bool:
    """True when a model file looks like a character, not an accessory."""
    if path.suffix.lower() not in MODEL_SUFFIXES:
        return False
    if any(hint in path.stem for hint in ACCESSORY_HINTS):
        return False
    return path.stat().st_size >= CHARACTER_MIN_KB * 1024


def _clean_name(stem: str, source: str = "") -> str:
    """A folder name for a model.

    The name comes from the known list when the archive is known, so
    ``8.pmx`` from the "无限大-里希" archive becomes "里希" and not "8".
    """
    for key, name in KNOWN_NAMES.items():
        if key in source:
            return name
    name = stem.strip()
    for junk in ("v1.0", "v1.2", "1.0", "v1", "固定"):
        name = name.replace(junk, "")
    name = name.strip(" _-·「」『』（）()【】")
    return name or "model"


def _sources() -> list[Path]:
    """Every source folder in ``models/`` (archives and extracted ones)."""
    out = []
    for folder in sorted(MODELS.iterdir()):
        if not folder.is_dir() or folder.name in ("avatars", "_raw"):
            continue
        out.append(folder)
    return out


def _extract_archives() -> list[Path]:
    """Unpack the archives that are still zips.  Returns the folders."""
    folders = []
    for archive in sorted(MODELS.glob("*.zip")):
        target = MODELS / archive.stem
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        print(f"- unpacking {archive.name}")
        with zipfile.ZipFile(archive) as z:
            z.extractall(target)
        folders.append(target)
    return folders


def _characters(folder: Path) -> list[Path]:
    """The character models inside a source folder."""
    found = [p for p in sorted(folder.rglob("*"))
             if p.is_file() and _is_character(p)]
    return found


def _collect(source: Path, character: Path, name: str) -> Path | None:
    """Copy a character plus its textures into the library."""
    target = OUT / name
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)

    # the model itself
    shutil.copy2(character, target / character.name)

    # the textures next to it - a PMX refers to them by their relative
    # path, so the folders have to be kept
    base = character.parent
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path == character:
            continue
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".tga",
                                       ".bmp", ".dds", ".spa", ".sph"):
            continue
        # only keep what belongs to this character: the files next to it
        # and the "tex"/"spa" folders
        rel = path.relative_to(base)
        if len(rel.parts) > 1 and rel.parts[0] not in ("tex", "spa", "textures"):
            continue
        out = target / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, out)

    # a character in a sub folder (e.g. the two outfits of Canglu) also
    # uses the files of the folder above it
    if base != source:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in (".png", ".tga", ".bmp", ".dds"):
                continue
            rel = path.relative_to(source)
            out = target / rel
            if out.exists():
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, out)
    return target


def _prepare(folder: Path) -> None:
    """Make a model folder usable in the browser."""
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in CONVERT:
            convert_texture(path)
    for path in sorted(folder.rglob("*.png")):
        shrink_texture(path)
    patch_pmx_references(folder)


def main() -> int:
    if not MODELS.exists():
        print("no models folder")
        return 1

    _extract_archives()

    sources = _sources()
    if not sources:
        # Nothing new to add.  The library is never emptied in that
        # case - the models in it are the only copy that is left.
        print(f"no new archives in {MODELS}")
        print(f"the library in {OUT} stays as it is")
        for folder in sorted(OUT.iterdir()) if OUT.exists() else []:
            models = [p.name for p in folder.rglob("*")
                      if p.suffix.lower() in MODEL_SUFFIXES]
            if models:
                print(f"  {folder.name}/: {', '.join(models)}")
        return 0

    OUT.mkdir(parents=True, exist_ok=True)

    used: dict[str, int] = {}
    made = 0
    for source in sources:
        for character in _characters(source):
            name = _clean_name(character.stem, source.name)
            if "白衣" in character.stem:
                name = f"{name} (白)"
            elif "黑衣" in character.stem:
                name = f"{name} (黑)"
            used[name] = used.get(name, 0) + 1
            if used[name] > 1:
                name = f"{name} {used[name]}"
            target = _collect(source, character, name)
            if target is None:
                continue
            _prepare(target)
            made += 1
            print(f"- {name}: {character.name}")

    print(f"\n{made} models in {OUT}")
    for folder in sorted(OUT.iterdir()):
        models = [p.name for p in folder.rglob("*")
                  if p.suffix.lower() in MODEL_SUFFIXES]
        print(f"  {folder.name}/: {', '.join(models) or 'no model!'}")

    # ---- the source folders are not needed any more -------------------
    raw = MODELS / "_raw"
    raw.mkdir(exist_ok=True)
    for source in sources:
        shutil.move(str(source), str(raw / source.name))
    try:
        shutil.rmtree(raw)
    except OSError as exc:
        print(f"! {raw} could not be removed: {exc}")
        print("  close Mia and delete it by hand")
    else:
        print("\nthe leftover source folders were removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
