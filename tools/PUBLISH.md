# Publishing to GitHub

The `source-code/` folder is the copy that goes to the repository.  It
is built by `tools/build_source_code.py` and it is what
<https://github.com/0xHasan97/project-mia> should contain.

## 1. Build the copy

```bat
.venv\Scripts\python.exe tools\build_source_code.py
```

It takes everything out of the project, takes the secrets out, and
writes a clean folder:

| it does | |
|---|---|
| copies the source | `core/`, `ui/`, `handlers/`, `integrations/`, `voice/`, `plugins/`, `tests/`, `tools/`, `assets/`, `tools/` |
| copies the launchers | `Run Mia.bat`, `Setup Mia.bat`, `mia.py`, `mia_app.py` |
| copies the REA server | `rea/` - without `node_modules` (the setup installs them) |
| copies the 3D models | `models/avatars/` - they stay local, see below |
| **takes the secrets out** | no `.env`, no key in `data/providers.json` |
| **takes the history out** | no chats, no memory, no measurements |
| writes the front page | `README.md`, `INSTALL.md`, `LICENSE`, `.gitignore` |

## 2. Check it

```bat
cd source-code
Setup Mia.bat
Run Mia.bat
```

Then, with Mia running:

```bat
.venv\Scripts\python.exe tests\verify_all.py
```

## 3. Publish it

The folder is already a repository of its own - it has its own
`.gitignore`, which keeps the secrets, the models and the node packages
out of the commit.

```bash
cd source-code
git init
git add -A
git commit -m "Project Mia"
git remote add origin https://github.com/0xHasan97/project-mia.git
git branch -M main
git push -u origin main
```

### What ends up in the commit

```
the source of Mia      ~95 files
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

## 4. After every change

Build the copy again and publish it again:

```bat
.venv\Scripts\python.exe tools\build_source_code.py
cd source-code
git add -A
git commit -m "what changed"
git push
```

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
