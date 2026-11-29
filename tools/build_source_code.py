"""Build the ``source-code`` folder.

The folder holds everything that is needed to set Mia up on a new
machine - the source, the models, the icon font, the launcher and the
setup script.  What is **not** in it:

* the virtual environment (Setup Mia.bat builds it),
* ``rea/node_modules`` (the setup script installs it with npm),
* the API keys and the history of the machine that made the copy.

Usage::

    .venv\\Scripts\\python.exe tools\\build_source_code.py
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "source-code"

#: The folders of Mia that go into the copy as they are.
SOURCE_DIRS = [
    "core", "ui", "handlers", "integrations",
    "plugins", "tests", "tools", "assets", "static",
]

#: The single files of Mia that go into the copy.
SOURCE_FILES = [
    "mia.py", "mia_app.py", "verify_app.py", "test_suite.py",
    "requirements.txt", "requirements-dev.txt", "README.md",
    "DEBUG_REPORT.md", "INTEGRATION_GUIDE.md", "SETUP_COMPLETE.md",
    "Run Mia.bat", "Setup Mia.bat", "ecc-README.md",
]

#: The trees (with their .dot files) that go into the copy.
SOURCE_TREES = [".streamlit"]

#: The folders that are never copied.
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}

#: The file endings that are never copied.
SKIP_SUFFIX = {".pyc", ".pyo", ".tmp", ".log"}

#: What the vendored REA server needs at runtime.  The rest (website,
#: docs, tests, examples) is not needed to run Mia, and ``node_modules``
#: is installed by the setup script.
REA_KEEP = [
    "scripts", "dist", "src", "bridge", "native", "assets",
    "third_party", "patches", "licenses",
]
REA_FILES = [
    "package.json", "package-lock.json", "LICENSE",
    "DISCLAIMER.md", "README.md", ".npmrc", ".nvmrc",
]


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    # Some of the model files are read-only.  A copy that cannot be
    # deleted again is a trap, so every file gets the normal rights.
    try:
        os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def remove_tree(path: Path) -> None:
    """Remove a folder, also when a file is read-only."""
    def on_error(func, target, _exc):
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
            func(target)
        except OSError:
            pass

    shutil.rmtree(path, onerror=on_error)


def copy_tree(src: Path, dst: Path, skip: set[str] = SKIP_DIRS) -> None:
    """Copy a folder without the caches."""
    if not src.exists():
        return
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if any(part in skip for part in rel.parts):
            continue
        if path.is_dir() or path.suffix in SKIP_SUFFIX:
            continue
        copy_file(path, dst / rel)


def build_data() -> None:
    """The data folder: the shape, not the content.

    The chats, the memory and the keys of the machine that made the
    copy do not travel with it.
    """
    data = DEST / "data"
    for sub in ("gallery", "voices"):
        (data / sub).mkdir(parents=True, exist_ok=True)
        (data / sub / ".gitkeep").write_text("", encoding="utf-8")

    # no key, no history
    (data / "providers.json").write_text(json.dumps({
        "providers": {},
        "order": [],
        "active_model": "auto",
    }, indent=2), encoding="utf-8")
    (data / "memory.json").write_text(json.dumps({
        "user_name": "",
        "custom_instructions": "",
        "facts": [],
    }, indent=2), encoding="utf-8")
    (data / "projects.json").write_text("{}", encoding="utf-8")
    # the prompt library and the automations are made by the code
    for name in ("prompts.json", "automations.json"):
        (data / name).unlink(missing_ok=True)


def build_env_template() -> None:
    """The .env template - without any key."""
    keys = [
        ("FREELMAPI_URL", "http://127.0.0.1:31415"),
        ("FREELMAPI_KEY", ""),
        ("GROQ_API_KEY", ""),
        ("GEMINI_API_KEY", ""),
        ("HF_TOKEN", ""),
        ("TOGETHER_API_KEY", ""),
        ("OPENAI_API_KEY", ""),
        ("STABILITY_API_KEY", ""),
    ]
    lines = [
        "# Copy this file to '.env' and put your keys in it.",
        "# The keys can also be set in Mia's Settings page.",
        "",
    ]
    lines += [f"{name}={value}" for name, value in keys]
    (DEST / ".env.template").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")


def build_rea() -> None:
    """The vendored REA server - without node_modules.

    The setup script installs the node packages with
    ``npm ci --omit=dev``; that gives the same 252 MB as the full
    install and leaves out the test tools.
    """
    src = ROOT / "rea"
    if not src.exists():
        return
    dst = DEST / "rea"
    for name in REA_KEEP:
        copy_tree(src / name, dst / name)
    for name in REA_FILES:
        path = src / name
        if path.exists():
            copy_file(path, dst / name)
    (dst / "node_modules").mkdir(exist_ok=True)
    (dst / "node_modules" / ".gitkeep").write_text("", encoding="utf-8")


def build_install_guide() -> None:
    """The guide that explains how to set Mia up from this folder."""
    guide = ROOT / "tools" / "INSTALL.md"
    if guide.exists():
        copy_file(guide, DEST / "INSTALL.md")


def build_github_files() -> None:
    """The files that make the folder a repository of its own."""
    readme = ROOT / "tools" / "README_GITHUB.md"
    if readme.exists():
        copy_file(readme, DEST / "README.md")
    ignore = ROOT / "tools" / "GITIGNORE_RELEASE"
    if ignore.exists():
        copy_file(ignore, DEST / ".gitignore")
    # the licence of Mia's own code
    licence = DEST / "LICENSE"
    text = (ROOT / "tools" / "README_GITHUB.md").read_text(encoding="utf-8")
    if "MIT License" in text:
        start = text.index("MIT License")
        licence.write_text(text[start:], encoding="utf-8")


def main() -> int:
    # The copy is a repository of its own (it is what is published on
    # GitHub).  The build replaces the whole folder - the history has
    # to survive that, so it is put aside for the time of the build.
    stash = ROOT / ".source-code-git-stash"
    git_dir = DEST / ".git"
    if git_dir.exists():
        if stash.exists():
            remove_tree(stash)
        git_dir.replace(stash)

    try:
        if DEST.exists():
            remove_tree(DEST)
        DEST.mkdir(parents=True)

        for name in SOURCE_DIRS:
            copy_tree(ROOT / name, DEST / name)
        for name in SOURCE_FILES:
            path = ROOT / name
            if path.exists():
                copy_file(path, DEST / name)
        for name in SOURCE_TREES:
            copy_tree(ROOT / name, DEST / name)

        build_install_guide()
        build_github_files()

        build_data()
        build_env_template()
        build_rea()

        # the models of Mia (the 3D characters) - they are the heart of
        # the "Mia's look" page.  Their licences allow personal use
        # only, so they stay out of the repository (the .gitignore of
        # the copy takes care of that).
        models = ROOT / "models"
        if models.exists():
            copy_tree(models, DEST / "models")
    finally:
        if stash.exists():
            if (DEST / ".git").exists():
                remove_tree(DEST / ".git")
            stash.replace(DEST / ".git")

    files = sum(1 for p in DEST.rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file())
    print(f"the source-code folder is ready: {files} files, "
          f"{size / 1024 / 1024:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
