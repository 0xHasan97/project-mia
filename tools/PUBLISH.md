# Publishing to GitHub

The `source-code/` folder is the copy that goes to the repository.  It
is built by `tools/build_source_code.py` and it is what
<https://github.com/0xHasan97/project-mia> contains.

## One command does everything

```bat
.venv\Scripts\python.exe tools\publish.py "what changed"
```

It

1. **builds** the `source-code/` folder - the setup file, the
   launchers and the whole source are always the current ones,
2. **looks for secrets** - nothing of `.env`, `data/providers.json`,
   `node_modules`, `.venv` or `models/avatars` may be committed; if
   something slipped through, the tool stops,
3. **commits** the changes,
4. **pushes** them to `origin/main`.

`--dry-run` shows what would happen without touching the repository.

## The steps behind it

### 1. Build the copy

```bat
.venv\Scripts\python.exe tools\build_source_code.py
```

It takes everything out of the project, takes the secrets out, and
writes a clean folder:

| it does | |
|---|---|
| copies the source | `core/`, `ui/`, `handlers/`, `integrations/`, `voice/`, `plugins/`, `tests/`, `tools/`, `assets/` |
| copies the launchers | `Run Mia.bat`, `Setup Mia.bat`, `mia.py`, `mia_app.py` |
| copies the REA server | `rea/` - without `node_modules` (the setup installs them) |
| copies the 3D models | `models/avatars/` - they stay local, see below |
| **takes the secrets out** | no `.env`, no key in `data/providers.json` |
| **takes the history out** | no chats, no memory, no measurements |
| writes the front page | `README.md`, `INSTALL.md`, `LICENSE`, `.gitignore` |
| **keeps the history** | the `.git` of the folder survives the build |

The last point matters: the folder is a repository of its own.  The
build wipes the folder, so the history is put aside for the time of
the build and put back afterwards - otherwise every release would
start a new repository.

### 2. Check it

```bat
cd source-code
Setup Mia.bat
Run Mia.bat
```

Then, with Mia running:

```bat
.venv\Scripts\python.exe tests\verify_all.py
```

### 3. Publish it

`tools/publish.py` does it.  If you prefer to do it by hand:

```bash
cd source-code
git add -A
git commit -m "what changed"
git push origin main
```

### What ends up in the commit

```
the source of Mia      ~100 files
the REA server         ~6900 files (MIT, with its licence)
the icon font
the front page, the install guide, the licence
```

### What stays out

| | why |
|---|---|
| `.env` and the keys in `data/providers.json` | a key must never travel |
| `models/avatars/` | the licences allow personal use only |
| `rea/node_modules/` | 252 MB, the setup installs it |
| `.venv/` | the setup builds it |
| the chats, the memory, the measurements | personal |

## The credentials

Git asks its *credential manager* for the account, and that helper is
started through `sh`.  On a locked down system `sh` does not start,
and the push stops at a password that nobody can type.

`tools/publish.py` asks the credential manager **directly** (it is a
program, it does not need a shell) and hands the account to git as an
`extraheader` for the push.  The token is never written to a file and
never printed.

## After every change

Build the copy and publish it - one command:

```bat
.venv\Scripts\python.exe tools\publish.py "what changed"
```

The **setup file is part of the copy**, so the installation on a new
machine always matches the code that is published.  The tests check
that: `test_release_in_sync` compares the setup script, the launchers
and the pins of the copy with the ones of the project.

## Keeping the project itself safe

The `.gitignore` of the project root ignores `source-code/` - the
release copy is a build result, not part of the project.  The project
root has **no commits yet**, so nothing can leak by accident.

The key that was pasted into a chat should be rotated.  It is in
`.env` and in `data/providers.json` - both are ignored by git.

## The models

The characters of the avatar are not published.  Their licences allow
personal use only.  A person who wants them drops them into

```
models/avatars/<name>/<model>.pmx
```

and Mia finds them.  Without them she uses her built-in character,
which needs nothing at all.

The setup script says the same thing at the end of the installation.
