# Installing Project Mia from this folder

This folder is a complete copy of Project Mia.  Everything that is needed
to run Mia is in here - the source, the 3D models, the icon font, the
launcher and the setup script.

## 1. What you need

| | |
|---|---|
| **Python 3.12 or newer** | [python.org/downloads](https://www.python.org/downloads/) - tick *Add python.exe to PATH* |
| **Node.js 22 or newer** | only for the reverse engineering tools; Mia runs without it |
| **A Gemini API key** | [aistudio.google.com](https://aistudio.google.com/apikey) - chat, vision, speech and the live call |

## 2. Set Mia up

Double-click **`Setup Mia.bat`**.

It does the whole job:

1. finds a usable Python,
2. creates the virtual environment `.venv`,
3. installs the pinned packages from `requirements.txt`,
4. creates `.env` from `.env.template` and the folders Mia needs,
5. installs the node packages of the REA server (skipping this step
   when Node.js is not there),
6. checks that Mia herself imports.

The first run takes a few minutes - most of it is the download of the
packages.  Afterwards it takes seconds.

## 3. Put your key in

Open **`.env`** and fill in your key:

```
GEMINI_API_KEY=your-key-here
```

Save it.  You can also set the key later in Mia's *Settings* page.

> The key never travels with this folder.  `.env` and
> `data/providers.json` are the only two places where it is written,
> and both are ignored by git.

## 4. Run Mia

Double-click **`Run Mia.bat`**.

Mia starts on <http://localhost:8501> and the browser opens by itself.
Press `Ctrl+C` in the black window to stop her.

Run it a second time and Mia only opens the browser - she never starts
twice.

## 5. Check that everything works

```
.venv\Scripts\python.exe test_suite.py
```

The offline tests check the source, the skills, the memory, the avatar
catalogue, the backup and the command palette.  Nothing is sent to the
network.

With Mia running, the browser tests check the pages themselves:

```
.venv\Scripts\python.exe tests\e2e_modes.py
.venv\Scripts\python.exe tests\e2e_features.py
```

## What is in this folder

| | |
|---|---|
| `mia.py` | the entry point - `Run Mia.bat` starts it |
| `mia_app.py` | the web server, the routes for the live call and the 3D models |
| `core/` | the brain, the agent, the memory, the state, the voice, the skills |
| `ui/` | the pages of Streamlit |
| `handlers/`, `integrations/` | PDF, email, web pages, YouTube |
| `voice/` | the wake word |
| `plugins/` | the plugins - put them here, or in `plugins/_disabled` |
| `models/avatars/` | the 3D characters that Mia can wear |
| `assets/` | the icon font that Mia serves itself |
| `rea/` | the vendored reverse engineering server (Node.js) |
| `data/` | your chats, your memory and your keys - created on the first run |
| `tests/` | the browser tests |
| `tools/` | `prepare_avatars.py` prepares the models, `build_source_code.py` makes a copy like this one |
| `.env.template` | the template for your keys |

## The problem with the keys

`data/providers.json` holds the keys and is written in plain text - it
is on your own machine and nothing is sent anywhere else.  Still:

* do not put the folder in a public repository,
* do not send the folder to anyone without deleting
  `data/providers.json` and `.env` first,
* rotate a key that was pasted into a chat or a forum.

`Settings -> Backup` makes a ZIP with your chats, your memory, your
projects and your automations.  **The keys are not in it** - a backup is
made to be moved around.

## The models

`models/avatars/` holds the MMD characters.  Their licences allow
personal use only, so they stay on this machine and are not
published.  `tools/prepare_avatars.py` builds this folder from the
original archives; the prepared models are already in here, so the
script does nothing when there are no archives.

The folder is gitignored for the same reason.

## If something goes wrong

**"No usable Python found"** - install Python 3.12 from python.org and
tick *Add python.exe to PATH*, then run `Setup Mia.bat` again.

**The venv is broken** - delete the folder `.venv` and run
`Setup Mia.bat` again.

**Mia does not answer** - the key is missing or wrong.  Set it in
`.env` or in *Settings*, then check it with:

```
.venv\Scripts\python.exe mia.py --check
```

**The 3D models do not show** - open *Mia's look* in the sidebar.  If
the list is empty, `models/avatars/` was emptied; the characters are
in `models/avatars/<name>/`.
