"""Helpers for the 3D models Mia can wear.

The models are MMD (``.pmx``) files with textures, or the newer
``.vrm`` / ``.glb`` formats.  A browser cannot show two of the texture
formats MMD uses and a PMX refers to its textures by name, so both the
textures and the references inside the model have to be fixed:

* ``.tga`` / ``.bmp`` / ``.dds`` are converted to PNG,
* the PMX is patched in place - ``.bmp`` and ``.tga`` have the same
  length as ``.png``, so the UTF-16 strings can be overwritten without
  moving a single offset,
* textures that are bigger than :data:`MAX_TEXTURE` are shrunk.

The same helpers are used by ``tools/prepare_avatars.py`` (for the
archives that ship with Mia) and by the uploader in the settings.
"""

from __future__ import annotations

from pathlib import Path

#: Textures a browser cannot show.
CONVERT = {".tga", ".bmp", ".dds"}

#: Textures bigger than this are shrunk - a 4096px texture is 29 MB
#: and slows every page load down.
MAX_TEXTURE = 2048

#: The model formats Mia understands.
MODEL_SUFFIXES = (".pmx", ".pmd", ".vrm", ".glb", ".gltf")

#: Files that belong to a model but are not a model.
TEXTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".tga", ".bmp", ".dds", ".spa",
                    ".sph")


def _pil():
    """The Pillow module, or None when it is not installed."""
    try:
        from PIL import Image  # noqa: PLC0415
        return Image
    except Exception:  # noqa: BLE001
        return None


def convert_texture(path: Path) -> bool:
    """Convert a texture to PNG next to the original. True on success."""
    Image = _pil()
    if Image is None:
        return False
    try:
        with Image.open(path) as img:
            img = img.convert("RGBA") if img.mode in ("P", "LA", "RGBA") \
                else img.convert("RGB")
            out = path.with_suffix(".png")
            img.save(out, "PNG", optimize=True)
    except Exception:  # noqa: BLE001
        return False
    try:
        path.unlink()
    except OSError:
        pass
    return True


def shrink_texture(path: Path) -> bool:
    """Shrink a texture that is larger than :data:`MAX_TEXTURE`."""
    Image = _pil()
    if Image is None:
        return False
    try:
        with Image.open(path) as img:
            w, h = img.size
            if max(w, h) <= MAX_TEXTURE:
                return False
            ratio = MAX_TEXTURE / max(w, h)
            new = (max(1, int(w * ratio)), max(1, int(h * ratio)))
            img = img.convert("RGBA") if img.mode in ("P", "LA", "RGBA") \
                else img.convert("RGB")
            img = img.resize(new, Image.LANCZOS)
            img.save(path, "PNG", optimize=True)
    except Exception:  # noqa: BLE001
        return False
    return True


def patch_pmx_references(folder: Path) -> int:
    """Point the models of a folder at the converted textures.

    A PMX stores its texture names as UTF-16 strings.  ``bmp`` and
    ``tga`` have the same length as ``png``, so the references can be
    rewritten in place - no offset changes, the file stays valid.
    """
    patched = 0
    for pmx in list(folder.rglob("*.pmx")) + list(folder.rglob("*.pmd")):
        try:
            data = bytearray(pmx.read_bytes())
        except OSError:
            continue
        changed = False
        for old, new in ((b"b\x00m\x00p\x00", b"p\x00n\x00g\x00"),
                         (b"t\x00g\x00a\x00", b"p\x00n\x00g\x00"),
                         (b"d\x00d\x00s\x00", b"p\x00n\x00g\x00")):
            index = data.find(old)
            while index != -1:
                data[index:index + 6] = new
                changed = True
                patched += 1
                index = data.find(old, index + 6)
        if changed:
            pmx.write_bytes(bytes(data))
    return patched


def prepare_folder(folder: Path) -> dict:
    """Make a folder of model files usable in the browser.

    Converts the textures a browser cannot show, shrinks the huge ones
    and repairs the texture references inside the model.
    """
    folder = Path(folder)
    converted = 0
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in CONVERT:
            if convert_texture(path):
                converted += 1
    shrunk = 0
    for path in sorted(folder.rglob("*.png")):
        if shrink_texture(path):
            shrunk += 1
    patched = patch_pmx_references(folder)
    return {"converted": converted, "shrunk": shrunk, "patched": patched}


def kind_of(path: Path) -> str:
    """The loader family a model file needs."""
    suffix = Path(path).suffix.lower()
    if suffix in (".pmx", ".pmd"):
        return "mmd"
    if suffix == ".vrm":
        return "vrm"
    if suffix in (".glb", ".gltf"):
        return "gltf"
    return ""
