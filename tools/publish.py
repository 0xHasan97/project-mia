"""Build the release and publish it on GitHub.

One command for the whole release:

    .venv\\Scripts\\python.exe tools\\publish.py "what changed"

It

1. builds the ``source-code`` folder - the copy that is published
   (the setup file, the launchers and the whole source are always the
   current ones),
2. makes sure that nothing secret is on its way to GitHub,
3. commits the changes,
4. pushes them to ``origin/main``.

The folder ``source-code`` is a repository of its own.  The build keeps
its history, so only the changes since the last release are pushed.

Usage::

    .venv\\Scripts\\python.exe tools\\publish.py [--dry-run] [message]
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "source-code"

#: Nothing of these may ever reach GitHub.
FORBIDDEN = (
    ".env",
    "data/providers.json",
    "data/memory.json",
    "data/conversations.json",
    "node_modules/",
    ".venv/",
    "models/avatars/",
)

#: The variables of the MSYS/Git-Bash shell.  When git is started from
#: a program that runs inside such a shell, the credential manager
#: tries to start its helper through "sh" - and that shell fails with
#: "NtCreateDirectoryObject" and the push asks for a password that
#: nobody can type.  A clean environment avoids it.
SHELL_VARS = ("MSYSTEM", "MSYS2_PATH_TYPE", "MSYS2_PATH_CONV_EXCL",
              "MSYS_NO_PATHCONV", "MSYS_CARRY", "MINGW_PREFIX",
              "ORIGINAL_PATH", "SHELL", "TERM", "MSYS_NATIVE_PATH_CONV")


def clean_env() -> dict:
    env = dict(os.environ)
    for name in SHELL_VARS:
        env.pop(name, None)
    # the helper of git has to be allowed to start a window of its own
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def run(args: list[str], cwd: Path = ROOT, check: bool = True) -> str:
    """Run a command and return its output.

    Git is started through the Windows shell.  Git runs its credential
    helper through "sh", and that shell only starts when the caller is
    a shell itself - from a program it fails with
    "NtCreateDirectoryObject" and the push stops at the password.

    The command goes into a small batch file: a message with spaces
    would be cut into pieces by the quoting of "cmd /c".
    """
    comspec = os.environ.get("COMSPEC", "cmd.exe")
    line = " ".join(f'"{a}"' if " " in a else a for a in args)
    tmp = ROOT / ".publish-cmd.cmd"
    tmp.write_text("@echo off\r\n" + line + "\r\n", encoding="utf-8")
    try:
        proc = subprocess.run([comspec, "/d", "/c", str(tmp)], cwd=str(cwd),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              env=clean_env())
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    out = (proc.stdout or "") + (proc.stderr or "")
    if check and proc.returncode != 0:
        print(out)
        raise SystemExit(f"failed: {' '.join(args)} ({proc.returncode})")
    return out


def build() -> None:
    print("=== 1. building the release ===")
    sys.path.insert(0, str(ROOT / "tools"))
    import build_source_code
    build_source_code.main()


def check_secrets() -> list[str]:
    """The files that would be committed - and nothing forbidden."""
    print("=== 2. looking for secrets ===")
    names = run(["git", "diff", "--cached", "--name-only"], cwd=DEST).split("\n")
    names = [n.strip() for n in names if n.strip()]
    bad = []
    for name in names:
        low = name.replace("\\", "/")
        for rule in FORBIDDEN:
            if low == rule or low.startswith(rule) or low.endswith("/" + rule):
                bad.append(name)
    if bad:
        print("  [FAIL] these files must not be published:")
        for b in bad[:20]:
            print("     ", b)
        raise SystemExit("the release would leak something - nothing was pushed")
    print(f"  [OK] {len(names)} file(s) are ready, none of them secret")
    return names


def commit_and_push(message: str, dry_run: bool) -> None:
    print("=== 3. committing ===")
    run(["git", "add", "-A"], cwd=DEST)
    changed = run(["git", "diff", "--cached", "--name-only"], cwd=DEST)
    if not changed.strip():
        print("  nothing changed - GitHub is up to date")
        return
    files = [f for f in changed.split("\n") if f.strip()]
    print(f"  {len(files)} file(s) changed")
    for f in files[:15]:
        print("     ", f)
    if len(files) > 15:
        print(f"      ... and {len(files) - 15} more")
    if dry_run:
        print("  [DRY RUN] nothing was committed")
        return
    run(["git", "commit", "-m", message], cwd=DEST)
    print("=== 4. pushing to GitHub ===")
    out = run(["git", "push", "origin", "main"], cwd=DEST, check=False)
    print("  " + out.strip().replace("\n", "\n  "))
    if "Everything up-to-date" not in out and "main -> main" not in out \
            and "[new branch]" not in out:
        raise SystemExit("the push did not succeed")


def main() -> int:
    args = [a for a in sys.argv[1:]]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    message = " ".join(args).strip()
    if not message:
        message = "Project Mia - the source code"

    if not (DEST / ".git").exists():
        print("=== 0. preparing the repository of the release ===")
        run(["git", "init", "-b", "main"], cwd=DEST)
        run(["git", "config", "user.name", "0xHasan97"], cwd=DEST)
        run(["git", "config", "user.email",
             "0xHasan97@users.noreply.github.com"], cwd=DEST)
        if not run(["git", "remote"], cwd=DEST).strip():
            run(["git", "remote", "add", "origin",
                 "https://github.com/0xHasan97/project-mia.git"], cwd=DEST)

    build()
    check_secrets()
    commit_and_push(message, dry)
    print()
    print("published: https://github.com/0xHasan97/project-mia")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
