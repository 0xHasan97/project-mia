<div align="center">

# 🤖 Project Mia

**A personal AI assistant with a face, a voice and a memory.**
Chat, talk, look at things, and watch her think.

[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.67-red.svg)](https://streamlit.io/)
[![LangChain](https://img.shields.io/badge/langchain-1.x-teal.svg)](https://python.langchain.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## What it is

Mia is a local AI assistant.  Everything runs on your own machine except
the model itself, which is a cloud API (Gemini, Groq, OpenAI, or any
OpenAI-compatible endpoint).

She is not just a text box:

| | |
|---|---|
| 💬 **Chat** | a normal conversation, with her 3D avatar in the corner |
| 🎧 **Live Call** | a real voice call with lip sync and a 3D avatar |
| 🎤 **Voices** | eight Gemini voices to try out |
| 🔍 **DeepSearch** | multi-hop research |
| 📷 **Camera / 🖥️ Screen** | she looks at what you show her |
| 🧠 **Memory** | she remembers what you told her |
| 🧰 **Skills** | around sixty skills you can switch on per chat |
| 👤 **Mia's look** | she wears a 3D model - switch or upload your own |
| 📊 **Insights** | how long the answers took, which model answered, what failed |
| 💾 **Backup** | your chats, your memory and your projects in one ZIP |

## Install

You need **Python 3.12 or newer** ([download](https://www.python.org/downloads/))
and a **Gemini API key** ([get one](https://aistudio.google.com/apikey)).

```bat
git clone https://github.com/0xHasan97/project-mia.git
cd project-mia
Setup Mia.bat
Run Mia.bat
```

`Setup Mia.bat` finds a usable Python, creates the virtual environment,
installs the pinned packages and checks that Mia imports.  `Run Mia.bat`
starts her on <http://localhost:8501> and opens the browser.

On macOS or Linux:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mia.py
```

Put your key in `.env` (copy `.env.template`) or set it in the Settings
page.  More details in [INSTALL.md](INSTALL.md).

## The 3D avatar

Mia has a face, drawn with three.js directly in the page.  She can wear
an **MMD model** (`.pmx`), a **VRM model** or a **glTF model**, and the
model can be turned with the mouse right in the page.

The models themselves are **not** in this repository - their licences
allow personal use only.  Drop them into `models/avatars/<name>/` and
Mia finds them.  Without them she uses her built-in procedural
character, which needs nothing at all.

## Your data stays yours

* The chats are saved in `data/conversations.json` - they survive a
  restart, and they are never sent anywhere but the model API.
* `data/providers.json` and `.env` hold the keys.  Both are in
  `.gitignore`.
* **Backup** makes a ZIP with your chats, memory, projects and
  automations.  The keys are **not** in it.
* The measurements of the answers (`data/insights.jsonl`) stay on your
  machine too.

## The tests

```bash
.venv\Scripts\python.exe test_suite.py          # 271 checks, offline
.venv\Scripts\python.exe tests\verify_all.py     # everything, in a browser
```

The offline suite covers the skills, the memory, the avatar catalogue,
the backup, the command palette and the layout of the sidebar.  The
browser suite drives the real pages with Playwright.

## The folders

| | |
|---|---|
| `core/` | the brain, the agent, the memory, the state, the voice, the skills |
| `ui/` | the pages |
| `handlers/`, `integrations/` | PDF, email, web pages, YouTube |
| `voice/` | the wake word |
| `plugins/` | your own plugins (put them here) |
| `tools/` | `prepare_avatars.py` (models), `build_source_code.py` (this folder) |
| `tests/` | the browser tests |
| `rea/` | the vendored reverse engineering server (Node.js) |
| `data/` | your chats, your memory, your keys |

## Third-party parts

* [Streamlit](https://streamlit.io/) - the UI
* [LangChain](https://python.langchain.com/) / [LangGraph](https://langchain-ai.github.io/langgraph/) - the agent
* [three.js](https://threejs.org/) - the 3D avatar
* [Google Generative AI](https://ai.google.dev/) - the Gemini models
* The reverse engineering server in `rea/` keeps its own licence and
  third-party notices.

## Licence

Mia's own code is under the [MIT licence](LICENSE).  The models of the
avatar are **not** part of this repository.

```
MIT License

Copyright (c) 2026 0xHasan97

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
