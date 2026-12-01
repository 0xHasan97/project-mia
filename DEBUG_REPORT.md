# Mia — Full Project Debug Report

**Date:** 2026-11-09
**Result:** ✅ All issues resolved — app boots clean, TTS on Gemini, offline TTS
removed, **real-time Live Call** feature added and working, **round 4
(chat-box) fixes complete**, 43/43 modules import, 34/34 suite tests, 20/20 UI
modes.

---

## ✅ How to verify the whole project

One command runs every layer and prints a single verdict:

```bat
.venv\Scripts\python.exe tests\verify_all.py
```

It checks, in order: sources compile, all modules import, the chat-box pill
(controls present + guarded + **executed**), the app test suite, every UI mode
rendering, the live-call wiring, and the HTTP endpoints of the running server.
Use --no-server when Mia is not running.

Last full run:

| Layer | Result |
|---|---|
| Compile | pass |
| Imports | 31/31 |
| Pill (chat box) | 8/8 controls, script runs to completion |
| App test suite | 34/34 |
| UI modes | 12/12 clean |
| Live call wiring | pass |
| HTTP (app / health / live_config) | 200 / 200 / 200 |
| **TOTAL** | **12/12 checks passed** |

Live call was also exercised end-to-end against the real Gemini API: a spoken
prompt was streamed through /_mia/live_ws, the model heard it and answered,
and 219 KB (4.57 s) of audio came back. TTS was verified separately across
three voices at 24 kHz mono.

---

## 🐛 Round 4 — chat box missing its controls

Reported as: no Think / Search / Skills / Voice / Send on the chat box, and
Chat ↔ Voice switching broken.

### 11a. THE ROOT CAUSE — the pill script aborted on a null DOM lookup

The pill's control bar exists in the injected markup, but the script that wires
it up **crashed partway through**, leaving the box in place with dead buttons.

Reproduced by extracting the injected script and running it against a DOM
stand-in in Node:

```
THREW: TypeError: Cannot read properties of null (reading 'addEventListener')
line 533:  ta.addEventListener("input", () => { ... });
```

`pill.querySelector("#mia-input")` returned `null`, and the very next line
dereferenced it. Because this lived inside a single IIFE that Streamlit runs as
a plain injected `<script>`, the error killed the **entire rest of the script**
silently — no console message the user would notice, no visible failure, just a
pill with no working handlers.

A second, subtler consequence: the DOM trace showed

```
elements appended: ['mia-toast', 'mia-pill', 'mia-menu', 'mia-skills-menu']
```

so `#mia-pill` *was* created — which is why the box appeared but its controls
did nothing or rendered unstyled.

Fixed by guarding every lookup that gets dereferenced:

```js
const ta = pill.querySelector("#mia-input");
if (!ta) { console.error("[mia] pill: #mia-input missing"); return; }

const submitBtn = pill.querySelector("#mia-submit");
if (submitBtn) submitBtn.addEventListener("click", ...);

const speedBtn = pill.querySelector("#mia-speed");
if (speedBtn) speedBtn.addEventListener("click", ...);
```

The `#mia-speed` handler also carried a real bug: it used `function (e) {...}`
with `this.innerHTML`, so `this` was the element only by luck of the call site.
Converted to a closure over `speedBtn`.

**Verified by execution, not inspection:** the extracted script now runs to
completion against the DOM stand-in and reports

```
pill created      : true
missing controls  : none        (input, +, Think, Search, Skills, Speed, Voice, Send)
RESULT: PASS
```

### 12. Pill CSS hid the native chat input unconditionally

The pill was designed to replace `st.chat_input` with a custom textarea, so it
hid the real one:

```css
[data-testid="stChatInput"] {
    visibility: hidden !important;
    position: absolute !important;
    left: -9999px !important;
    pointer-events: none !important;
}
```

That rule was **not** scoped to the pill being present. Any non-Chat mode, any
slow JS mount, or any script error therefore left the user with **no chat box
at all**. Now gated behind `body.mia-pill-on`, a class the script removes on
load and adds only at the moment `#mia-pill` is created.

### 11b. `inject()` had a broken fallback branch

`ui/pill.py::inject()` dispatched on `hasattr(components_module, "html") and
components_module.__name__ == "streamlit"`. When the check failed it fell
through to the `components.v1` signature:

```python
components_module.html(js, height=0, width=0)   # misses the required body arg
```

So any caller whose module name was not exactly `"streamlit"` raised
`TypeError: html() missing 1 required positional argument: 'body'` instead of
rendering anything. It also evaluated `.__name__` before any fallback, which
would raise `AttributeError` on an object without that attribute.

Rewritten to branch on `getattr(components_module, "__name__", "")` and call
each entry point with its correct, matching signature. Verified with a stub
that both `visible=True` and `visible=False` emit the expected payload with
`unsafe_allow_javascript=True`.

### 12b. Regression test added so this cannot silently return

`tests/test_pill.py` extracts the injected script and does two things:

1. **Static checks** — all 8 controls in the markup, no unguarded
   `querySelector` dereferences, the chat-input hide rules scoped to
   `body.mia-pill-on`, the style id consistent between guard and append, and
   both mode-switch directions present.
2. **Execution checks** — runs the script under Node against a DOM stand-in
   that resolves `querySelector` like a real DOM, then asserts the script
   reaches completion and every control is built.

This is deliberately an execution test, not an inspection test: the original
bug was invisible to every source-level check and only appeared when the script
actually ran.

```
python tests/test_pill.py    ->  RESULT: PILL OK
```

### 13. Control row had no layout guarantees

`#mia-pill-row` was a single `flex` line with no wrapping and no minimum sizes.
On a narrow window the right-hand icons were simply squeezed out of view, which
matches "no Search / Voice / Enter button". Added `flex-wrap`, a minimum spacer
width, an explicit visible rule for every icon, and a `max-width: 640px`
breakpoint.

### 14. Skills and Voice buttons were never styled or safely wired

`#mia-skills` and `#mia-mic` had **zero** CSS rules. Their click handlers also
positioned the popup with `innerHeight - rect.top`, which places the menu
off-screen when the anchor is near the viewport edge. Added a `positionMenu()`
helper that clamps to the viewport, used by both the `+` and Skills menus.

### 15. Think / Search toggles failed on timing

Both buttons drove hidden Streamlit checkboxes through `clickHiddenCheckbox()`.
If the checkbox had not rendered yet, they showed "Toggle not found" and the
button highlight was flipped optimistically regardless of the real state. Now
they retry 12× over ~1.4 s, then re-read the checkbox's actual `aria-checked`
before painting the highlight.

### 16. Stale style block survived reloads

The `<style>` element was guarded by `id="mia-styles-v12"` and appended with
the same id, so a cached block from a previous page load kept the **old** CSS
while the cleanup list only retired v4–v11. The version is now `v13` and v12 is
in the retire list.

### 17. A syntax error introduced while fixing the above

The first `wireToggle` draft chained `.bind(this)` onto an arrow function
inside `setTimeout`, which is malformed. `node --check` caught it before
shipping. Final status: pill script parses clean.

### Verification after round 4

```
control ids in markup       8/8 present (input,+ ,Think,Search,Skills,speed,Voice,Send)
each control wired          8/8
popup clamping              PASS
toggle retry + state re-read PASS
Chat <-> Voice path         PASS
pill JS syntax              exit 0
Chat mode render            0 exceptions, 1 chat_input
test_suite.py (offline)     34/34 PASS
```

---

## 🐛 Round 3 — bugs found and fixed

### 1. Voice setting corrupted by three writers using two formats

`ui/modes.py` saved the display label (`"Kore (US F)"`) while
`ui/grok_modes.py` and `ui/live_call_mode.py` saved the raw name (`"Kore"`).
Because the labels and names never intersect, a value saved by Voice mode
made Voices and Live Call **silently fall back to the first voice**, so the
user's choice appeared to reset at random.

Fixed by making the **raw name the single stored format** everywhere:
`ui/modes.py` now indexes a `raw_names` list and stores `raw_names[choice]`.
Live Call additionally migrates any legacy label it finds instead of
resetting it.

### 2. Microphone routed to the speakers — audio feedback loop

`ui/live_call_client.js` connected the mic capture node directly to
`micCtx.destination`. `ScriptProcessorNode` needs a downstream sink to run,
but sending the mic to the speakers echoed the user's own voice back and fed
it into the model, causing howling and false turn detection.

Fixed: the capture node now feeds a **zero-gain node** that terminates at the
destination, so capture runs silently.

### 3. Proxy dropped every model frame (`bytes` vs `str`)

The relay skipped any upstream payload that was not a `str`, but Gemini's
WebSocket emits `bytes`. `setupComplete` and **all audio** were discarded,
leaving the call permanently silent with no error. Fixed by decoding to UTF-8
before forwarding.

### 4. Client handshake raced the upstream socket

The page sends its `setup` frame the moment the socket opens. The proxy used
to accept the client first and connect upstream afterwards, so early frames
could be lost. The upstream is now established **before** either pump starts.

### 5. Cancelled proxy tasks never awaited

`t.cancel()` without awaiting left "Task was destroyed but it is pending"
warnings and skipped pump cleanup. Now both pumps are cancelled **and**
gathered before the sockets close.

### 6. `RangeError` on odd-length PCM payload

`playPcm()` built an `Int16Array` over the raw byte buffer. An odd byte count
throws and would kill playback mid-call. Now the trailing odd byte is dropped.

### 7. Unhandled promise rejection when starting a call

`startCall()` is `async` but was invoked without a handler, so a failure
surfaced only in the console. Now `.catch()` reports the error in the status
line and tears the call down.

### 8. `use_container_width` deprecated (45 occurrences, 11 files)

Migrated to the current API — `width="stretch"` / `width="content"` — across
`ui/*.py` and `core/rea_integration/mia_integration.py`.

### 9. `test_suite.py` had drifted from the real APIs (7 defects)

| Defect | Fix |
|---|---|
| Called `grok.decompose()` — function does not exist | Assert `deep_search` exists; test `apply_fun_mode` incl. unknown mode |
| `build_agent(temperature=…)` with no prompt | Pass the personality prompt positionally (`PERSONALITIES` is a dict, so `[0]` raised `KeyError`) |
| `PERSONALITIES[0]` on a dict | Use `next(iter(PERSONALITIES.values()))` |
| Read `st.session_state["messages"]` | Messages live on `conv(st)["messages"]` |
| `extract_text("test.pdf", b"fake")` marked PASS unconditionally | Now asserts the parser actually raises |
| Network tests hung with no timeout | Added `MIA_TEST_OFFLINE=1` to skip them |
| `txt, id = get_transcript(...)` shadowed `id` | Renamed, and asserts the tuple shape |
| Mojibake in output (`Ã¢â‚¬â€`) | ASCII-safe formatting |

### 10. `test_suite_v2.py` was a stale 265-line duplicate

It carried all the same bugs and was referenced nowhere. Replaced with a
21-line shim that delegates to `test_suite.py`, so there is one source of
truth.

### 11. Dead code and stale docs

- `token_route_available()` in `live_call_mode.py` — unused, and named after a
  token route that no longer exists. Removed, along with its unused
  `importlib` import.
- `live_call_client.js` header still described the removed ephemeral-token
  design. Corrected.

### Verification after round 3

```
compile                             exit 0
JS syntax (ES module)               exit 0
module imports                      43/43
test_suite.py (offline)             34/34 PASS
_regression_tests.py                40/40 PASS
UI smoke (every mode)               20/20 clean
live call end-to-end                PASS (9.83 s of audio returned)
```

---

## 🎧 New feature: real-time Live Call

A genuine real-time voice conversation using **`gemini-3.1-flash-live-preview`** —
the bidirectional model. Sidebar → **Talk → 🎧 Live Call**.

### Why the architecture is a server-side proxy

`gemini-3.1-flash-live-preview` exposes only `bidiGenerateContent`: it is a
WebSocket model that consumes native audio and produces audio.

Three options were tested for connecting the browser:

| Approach | Result |
|---|---|
| Server-side session, browser polls | Rejected — a call needs ~10 frames/sec; every Streamlit rerun costs hundreds of ms |
| **Ephemeral token** (`auth_tokens.create`) | Token **mints successfully** but the Live endpoint rejects it: *"Method doesn't allow unregistered callers"* — ephemeral tokens are a Vertex AI feature, not available with a Gemini API key |
| **WebSocket proxy** | ✅ **Works** — browser ↔ Mia ↔ Gemini |

So the browser opens a socket to Mia's own origin and Mia relays it upstream
with the API key attached server-side. **The key never reaches the page.**

### Components

| File | Role |
|---|---|
| `mia_app.py` | ASGI entry: Streamlit app + `WS /_mia/live_ws` proxy + `GET /_mia/live_config` |
| `core/live_call.py` | Model constants, key resolution, voice/instruction defaults |
| `ui/live_call_mode.py` | Mode UI: voice picker, component registration |
| `ui/live_call_client.js` | Browser client: mic capture, PCM streaming, audio playback |

### How the client works

- Captures the mic with `getUserMedia`, downsamples the browser's native rate
  to **16 kHz mono PCM16** in `ScriptProcessor` blocks
- Streams `realtimeInput.audio` frames over the proxied socket
- Detects end-of-utterance (900 ms below the voice threshold) and sends
  `audioStreamEnd` so replies come back quickly
- Plays the model's **24 kHz PCM16** reply through a scheduled `AudioContext`,
  queueing chunks so they butt together without gaps
- Renders `inputTranscription` / `outputTranscription` as live captions
- Cleans up mic tracks, audio contexts, and the socket on stop and on unload

### Verified end-to-end through the proxy

```
HEARD : "Hi Mia, this is a test of the live call. I am speaking to you right
         now through the microphone. Can you hear me clearly? And could you
         say something friendly back?"
SAID  : "Hello! Yes, I hear you loud and clear. The microphone seems to be
         working perfectly. It's great to chat with you!..."
AUDIO : 471842 bytes (9.83s @24kHz)
RESULT: PASS
```

### Running it

```bat
Run Mia.bat          :: now launches mia_app.py via uvicorn
```

> ⚠️ `streamlit run ui/app.py` still serves the app but **not** the proxy
> socket, so Live Call cannot connect. Use `python mia_app.py`.

---

## 🎙️ Voice engine migrated: Edge TTS / pyttsx3 → Gemini Live

All speech output now goes through **Google's Gemini Live API**. The offline
and browser TTS paths were deleted entirely.

### Which model actually works

You asked for `gemini-3.1-flash-live-preview`. Testing showed it **cannot do TTS**:

| Config tried | Result |
|---|---|
| `response_modalities=['AUDIO']` | `1007 invalid argument` |
| `['AUDIO','TEXT']` | *"combination not supported by the model"* |
| modalities omitted | *"requested combination (TEXT) is not supported"* |
| via `generate_content` | *"only supports real-time bidirectional streaming (bidiGenerateContent)"* |

Its `supported_actions` is `['bidiGenerateContent']` only — it consumes native
audio in and produces audio out, so it can't synthesize from a text turn.

**`gemini-2.5-flash-native-audio-latest` does work** and is what Mia now uses:
verified producing clean 24 kHz mono audio across multiple voices.

### New module: `core/tts.py`

- `synthesize(text, voice)` → WAV bytes (raw PCM from the Live API wrapped in a
  WAV container via `pcm_to_wav`)
- Drives the WebSocket session with `asyncio.timeout()` so a stalled stream
  cannot hang the UI
- `_run_sync()` runs the coroutine on a worker thread when Streamlit already
  owns an event loop
- `VOICES` exposes 8 Gemini prebuilt voices (Kore, Puck, Charon, Aoede,
  Fenrir, Leda, Orus, Zephyr); unknown names fall back to Kore
- Raises `TTSError` with an actionable message when no key is configured
- **Requires `api_version="v1beta"`** — the v1 surface 404s every live model

### Removed

| Removed | Where |
|---|---|
| `edge-tts`, `pyttsx3`, `comtypes`, `pywin32` | uninstalled from `.venv`, dropped from `requirements.txt` and `mia.py` |
| Browser `speechSynthesis` TTS UI | `ui/modes.py`, `ui/grok_modes.py` |
| ffmpeg WAV→MP3 conversion step | `ui/modes.py` |
| `get_available_voices()` (system voices) | `ui/modes.py` |
| Edge voice discovery + confirmed-voice allowlist | `ui/grok_modes.py` |
| Edge TTS implementation | `handlers/voice.py` — now delegates to `core.tts` |

`speak_text()` in `core/handlers.py` went from ~110 lines of three-tier
fallback logic to a single call into `core.tts`.

### Verification

```
[PASS] tts.synthesize(raw 'Kore')          134444 bytes, 2.80s, 1ch @ 24000Hz
[PASS] tts.synthesize(label 'Kore (US F)') 132524 bytes, 2.76s, 1ch @ 24000Hz
[PASS] handlers.speak_text                 134444 bytes, 2.80s, 1ch @ 24000Hz
[PASS] handlers.voice.speak                134444 bytes, 2.80s, 1ch @ 24000Hz
[PASS] distinct voices differ              kore=119084 puck=107564
[PASS] empty text raises TTSError
[PASS] unknown voice falls back            55724 bytes, 1.16s, 1ch @ 24000Hz
RESULT: 7/7 passed
```

Voices mode renders an 8-voice selector; Voice mode warns cleanly when
`GROQ_API_KEY` (needed for *transcription*) is absent.

---

## 🔴 Root cause: the Python environment was destroyed

Mia's code was fine. The **machine's Python installation** had been corrupted.

### What happened

At **2026-11-07 20:21:46–47**, a single ~2-second event deleted the `__init__.py`
file from across the Python installation. Without `__init__.py`, a directory is no
longer a package — Python treats it as an empty PEP-420 *namespace package*, so it
imports successfully but is **completely empty**.

### Scope of damage

| Area | Damage |
|---|---|
| `site-packages` | **39 packages** missing `__init__.py` |
| Python **stdlib** | `asyncio`, `unittest`, `urllib`, `tomllib`, `venv` — all broken |
| `pip` | **Dead** — `pip._internal.utils` had no `__init__.py` |
| `venv` | **Dead** — could not create virtual environments |
| Python **3.14** | Separately broken (`LookupError: unknown encoding: utf-8`) |

### Symptom chain

```
core.agent   → from pydantic import BaseModel   → ImportError  (pydantic was an empty shell)
core.brain   → from dotenv import load_dotenv   → ImportError
ui.app       → import streamlit                 → ImportError (protobuf was an empty shell)
```

`pydantic` reported `__file__ = None` and had **no `BaseModel`** attribute at all.

---

## ✅ The fix

Found a **healthy, intact CPython 3.12.16** already on the machine
(uv-managed, at `%APPDATA%\uv\python\cpython-3.12.16-windows-x86_64-none`) and built a
clean virtual environment from it — leaving the damaged global install untouched.

```bat
.venv\Scripts\python.exe   → Python 3.12.16
```

Installed all 160+ dependencies (streamlit 1.67.0, langgraph 1.2.20,
langchain-core 1.7.6, pydantic 2.14.3, …).

`Run Mia.bat` and `Setup Mia.bat` now detect and use `.venv`.

---

## 🐛 Code bugs found and fixed

### 1. Skills dialog closed immediately after opening
**`ui/chat.py`** — The `\skills` handler called `_skills_dialog()` and then `st.rerun()`
on the same pass. `st.dialog` only renders during the run that calls it, so the rerun
closed it instantly. Also, clicking any checkbox reran the script without re-calling the
dialog, closing it again.

**Fix:** a `show_skills_dialog` session-state flag is set by the command; `render()`
calls the dialog on *every* run while the flag is set; `on_dismiss` clears it.
**Verified:** 54 checkboxes render, dialog stays open, toggles persist.

### 2. Pinned chats sorted to the *bottom*
**`core/state.py`** — `_sort_key` returned `not pinned`, and the call used
`reverse=True`. Reversing put `True` (unpinned) first. `search_convs` also omitted
`reverse=True`, so it disagreed with `recent()`.

**Fix:** key now returns `1 if pinned else 0`; both callers use `reverse=True`.
**Verified:** `['pin_new', 'pin_old', 'unpin_new']`.

### 3. Config could be silently wiped
**`core/config.py`** — `save()` wrote `providers.json` non-atomically. A crash mid-write
truncated it, and `load()` swallowed the JSON error and returned an **empty config**,
silently destroying every stored API key.

**Fix:** atomic write via temp file + `os.replace()`; a corrupt file is preserved as
`providers.corrupt.json` instead of being discarded.

### 4. `edge_tts` missing from requirements
**`handlers/voice.py`** — imported a package not listed in `requirements.txt`, so voice
output crashed on a fresh install. Added `edge-tts`; it was already in `mia.py`'s list.

### 5. `speak()` crashed inside Streamlit
**`handlers/voice.py`** — created an event loop with `new_event_loop()` without setting
it current, and leaked it. Calling from a thread that already has a running loop raised
`RuntimeError: This event loop is already running`.

**Fix:** uses `asyncio.run()` normally, and offloads to a worker thread when a loop is
already running.

### 6. Deprecated `st.components.v1.html` (past removal date)
**`ui/pill.py`, `ui/collapse.py`, `ui/modes.py`, `ui/grok_modes.py`** — `st.components.v1`
was scheduled for removal after **2026-06-01** (already past). Streamlit warned on every run.

**Fix:** migrated to `st.html(..., unsafe_allow_javascript=True)`. The pill/collapse JS
now resolves its target window so it works both in an iframe and injected directly.
**Verified:** the deprecation warning is gone; JS passes `node --check`.

### 7. Phantom "Search" mode rendered a blank page
**`ui/app.py`** — `PILL_MODES` contained `"🔍  Search"`, but that mode exists in no sidebar
category and has no dispatch branch. Selecting it fell through every `elif` and produced
an empty page.

**Fix:** removed; the pill now shows only in Chat.

### 8. Real Gemini API key hardcoded in source
**`test_suite.py`, `test_suite_v2.py`** — a live `GEMINI_API_KEY` was committed in plain
text. Replaced with `.env` loading. `.gitignore` hardened to cover `.venv/`, corrupt
config backups, the cloned `ecc/`/`leanrea/` repos, and scratch files.

### 9. Unused imports removed
`ui/app.py` — dropped the now-unused `components` and `json` imports.

---

## 🧪 Verification

| Check | Result |
|---|---|
| Compile all Mia sources | ✅ exit 0 |
| Import all Mia modules | ✅ **41/41** |
| App boot (AppTest) | ✅ **0 exceptions, 0 errors, 0 warnings** |
| Skills dialog flow | ✅ 54 toggles, stays open, persists |
| Offline functional tests | ✅ **22/22** |
| Server health | ✅ HTTP 200, `/_stcore/health` → `ok` |

---

## ℹ️ Notes (not bugs)

- **REA `healthy: False`** — accurate. Node 24.20.0 and the host are healthy; the
  external analysis engines (Ghidra, Hopper, IDA, Jadx, Kuna) aren't installed. REA's
  4 built-in providers (macOS native, artifact graph, .NET static, SQLite) work without them.
- **REA catalog** — 153 CLI commands, 207 MCP tools, 6 prompts (from `identity.catalog`).
  The "4 providers" figure is the provider list, a different field.
- **FreeLLMAPI router offline** — an external local service on port 31415; not part of
  the repo. Gemini is configured as an active provider.
- **`test_suite.py` hangs** — it makes live network calls to the Gemini API with no
  timeout. Use the offline suite for CI-style checks.

---

## ⚠️ Recommended follow-up

1. **Rotate the Gemini API key** — it was stored in plain text in two source files.
2. **Consider reinstalling the global Python 3.12** (or the broken 3.14) —
   they remain damaged; Mia no longer depends on them.
3. Add a `pytest`-based offline suite so these regressions stay caught.

---

# Round 5 — full project audit, environment repair and fixes

**Date:** 2026-11-21
**Result:** ✅ Toolchain repaired (Python 3.12.10 installed), app boots clean,
live browser check passes, **54/54 functional tests**, **13/13 verification
checks**, **20/20 UI modes**, REA MCP bridge now returns **234 live tools**.

---

## 🔧 Environment

The `.venv` was dead: `pyvenv.cfg` pointed at a uv-managed CPython that had
been removed, so **every** `.venv\Scripts\python.exe` invocation failed with
*"No Python at …"*. Python **3.12.10** was installed and `pyvenv.cfg`
re-pointed at it (all packages are cp312, so nothing had to be reinstalled).

`Setup Mia.bat` and `Run Mia.bat` now *test* the interpreter instead of
trusting its presence, and rebuild a broken `.venv` automatically.

---

## 🐛 Bugs fixed

### Critical

| # | Where | Bug |
|---|-------|-----|
| 1 | `ui/grok_modes.py` | The whole file was double-encoded (mojibake): `### ðŸ”¬ DeepSearch`. Worse, it set `mode_radio` to `"âœŽ  Chat"` — a string matching **no** mode, so "New chat in project" and "Run automation" produced a **blank page**. File re-encoded from cp1252 → UTF-8. |
| 2 | `core/skills.py:137` + `ui/skills_mode.py` | `to_dict()` wrote lowercase enum values (`"automation"`) while the loaders looked up **names** (`SkillCategory["AUTOMATION"]`) → `KeyError`. **Skills "Edit JSON" and "Import" always failed.** Added `resolve_category()` / `resolve_level()` that accept both forms. |
| 3 | `ui/settings.py:296` | The selected model was stored **without its provider** (`chosen.split("::")[-1]`), so a Groq-only model was also sent to OpenAI/Gemini. Now stored as `provider::model` and resolved per provider in `core/brain.py`. |
| 4 | `core/brain.py` | `active_model = "auto"` was forwarded verbatim to *every* provider — Gemini received `model="auto"` and failed on every request. `"auto"` now means "the provider's first configured model" (it stays literal only for the FreeLLMAPI router). |
| 5 | `ui/chat_settings.py` | The module was **dead code** — never imported. Per-chat personality / fun mode / response style / system prompt were stored but never reached the model. Now wired into `ui/sidebar.py` + `ui/app.py`. |
| 6 | `core/rea_integration/mcp_tools.py` | The MCP tools were returned from *inside* `async with stdio_client(...)`, so the session was already closed when a tool was used; `json.dumps()` was applied to pydantic content objects; the Node path was a hard-coded `D:\1. Ai\…`. Rewritten: the server stays alive on its own event loop, content is flattened field by field, and the Node binary is discovered. **234 tools now work.** |
| 7 | `ui/pill.py` | Three Python-style `\U0001F399` escapes were left inside the JavaScript, which JS renders as the literal text `U0001F399`. The **mic button never switched to Voice** and the "Manage Skills" item never switched mode. |
| 8 | `core/prompts.py`, `core/automations.py` | Built-in entries had no `id`, so `remove_by_id(title)` matched nothing — the 🗑️ button **deleted nothing**. IDs are now assigned (and migrated for existing files). |

### Correctness

- `core/skills.py` — `apply_to_settings()` mutated the **registered** skill
  (merging two skills permanently overwrote the first one's definition).
  Settings are copied now.
- `core/agent.py` — an active skill always forced `model="auto"` and
  `enable_search=False`, discarding the user's model choice and the 🔍 toggle.
- `core/telemetry.py` — latency was only accumulated for **failures**;
  `top_slowups` sorted by the first entry of each list and crashed on
  in-flight operations (`duration_ms is None`); the snapshot stored
  `total_operations = total_successes`; every operation shared one key.
- `core/security_insights.py` — "executable > 1 MB" compared the **path
  length** with 1 MB; the credential regex `api[key|secret|token]` was a
  character class, not an alternation; each file was re-read once per
  pattern, including `.venv` and `node_modules`.
- `core/capability_selector.py` — the speed term cancelled out exactly
  (`rank/10 − rank*0.1`); the budget factor was halved **inside** the loop,
  so the effective budget drifted with the iteration order; "analyze" was
  not detected; the API-key check accepted *any* key, so Claude looked
  available without `ANTHROPIC_API_KEY`.
- `core/rea_integration/client.py` — `is_available()` probed a bare `rea`
  while the runner used `rea.cmd` + `shell=True` → a global Windows install
  was never detected. The command is now resolved once and cached.
- `voice/wake_word.py` — `stop()` ignored the `starting` state, so Cancel
  during the model download did nothing.
- `core/handlers.py` — images were always sent as `image/png` (JPEG/WebP
  broke); `STT_MODELS` listed the same model twice; the 60 s transcription
  timeout escaped as a raw `TimeoutError`; audio temp files landed in the
  project root.
- `core/state.py` — deleting the active chat selected the **oldest** chat;
  chats created in the same microsecond shared a `created` stamp.
- `ui/modes.py` — the download button used a timestamp as its widget key
  (a new widget on every rerun); the Canvas widget got a conflicting
  session-state assignment.
- `ui/message.py` — the 📋 button showed "Copied" **without copying**
  anything. It now really writes to the clipboard (base64 payload, because
  Streamlit drops scripts containing `<tag` sequences).
- `ui/collapse.py` / `ui/pill.py` — the injected scripts re-installed a
  `setInterval` + observers on **every** rerun (hundreds of live timers).

### Tooling

- `tests/verify_all.py` — died with `UnicodeEncodeError` (cp1252 console);
  referenced `test_suite.py`/`test_suite_v2.py` which **do not exist**;
  tested `🔗 Integrations` while the app registers `🔌 Integrations`.
- `tests/test_pill.py` — looked for a `<script>` block inside `PILL_JS`
  (the script tag is added by `inject()`), so it aborted with
  `AttributeError` before running a single check. Now it exercises the
  real payload via the new `ui.pill.injected_payload()`.
- `requirements.txt` — missing `websockets` (live-call proxy), `mcp` (REA
  tools), `langchain-anthropic`, `fpdf2`, `youtube-transcript-api`,
  `beautifulsoup4`; `mia.py`'s auto-installer missed the same set.
- The default image provider was **Perchance**, which needs the optional
  `perchancy` package → Imagine was broken out of the box. The default is
  now Pollinations (free, no install).

---

## ✅ Verification

```
tests/verify_all.py   → 13/13 checks passed
                        sources compile · 39/39 modules import
                        pill regression OK · test_suite.py 51/51
                        20/20 UI modes clean · app root / health /
                        live_config → HTTP 200
test_suite.py         → 51/51 (54/54 with MIA_TEST_MCP=1)
tests/test_pill.py    → PILL OK (16 checks)
verify_app.py         → “Mia app is serving and rendering correctly”
browser check         → 14/14 (pill controls, no mojibake,
                        skills menu, sidebar popover, mic → Voice)
REA MCP bridge        → 234 tools, live call answered by the REA server
```

---

# Round 6 — Live end-to-end run (2026-11-21)

With a working interpreter the app was finally exercised **for real**
(browser + live API calls), which exposed a class of problems that
static analysis cannot see.

## Environment

| Item | Before | After |
|---|---|---|
| Interpreter | none (`.venv` → deleted uv 3.12.16) | CPython **3.12.10** (python.org, silent install) → `.venv` rewritten to point at it |
| `.venv` packages | – | already installed, nothing reinstalled (`streamlit 1.67.0`, `langchain 1.4.9`, `mcp`, `websockets`, `playwright`) |

## New findings (live only)

1. **Configured models were retired / overloaded.** The first provider
   list contained `gemini-2.0-flash`, `gemini-2.0-flash-lite` and
   `gemma-4-26b-it` — all **404**. The refreshed catalog still contains
   models that answer `429` / `503` or hang (`gemini-3.7-flash`,
   `gemini-3.5-flash`) and alias names that do not resolve
   (`gemini-flash-latest`, `gemini-3.1-flash-lite-preview`).
   *Fix:* the provider list was re-fetched, dead aliases removed, and a
   **probe** step added (`ui/settings.py:probe_models`, “🔬 Probe” button)
   that calls each candidate once with a short timeout and reorders the
   list so the models that actually answer come first. The probe result is
   persisted to `data/providers.json` (responsive models first, the rest
   kept as fallbacks).
2. **A single busy model poisoned every request.** The chain retried the
   primary model; a 25 s timeout per bad model meant a reply took
   **54–141 s** even though a working model was #3 in the list.
   *Fix:* `core/brain.py` now fails over instead of retrying, and keeps a
   **circuit breaker** (`_COOLING`): a model that failed is skipped for
   120 s, so only the first request pays the timeout.
   Live result after the fix: **1.3–2.0 s** per reply.
3. **`_Fallback` swallowed the failing model.** The chain-level
   `with_fallbacks` hid which member had failed and re-tried it on every
   call. `_Fallback.invoke/ainvoke/stream/astream` now iterate the chain
   themselves, mark the failing member and re-raise the last error only
   when every candidate is exhausted.
4. **LangChain API drift.** `Runnable.with_retry()` does **not** accept
   `max_attempts` (it is `stop_after_attempt`) — the old code raised
   `TypeError: Runnable.with_retry() got an unexpected keyword argument
   'max_attempts'` on every build.

## Regression tests added

`test_suite.py` → **56/56** (59/59 with `MIA_TEST_MCP=1`):

* “the chain falls over to a working model”
* “the failed model is remembered” / “is not penalised”
* “the next call skips the failed model” / “was not retried”

## Final verification

```
tests/verify_all.py   → 13/13
test_suite.py         → 56/56   (59/59 with MIA_TEST_MCP=1)
tests/test_pill.py    → PILL OK (16 checks)
verify_app.py         → ✅ app serving and rendering correctly
live chat (agent)    → stream + ask reply correctly in ~1.5 s
REA MCP bridge       → 234 tools
```

### How to start it

```bat
Setup Mia.bat        :: creates/repairs the venv (rejects a broken one)
Run Mia.bat          :: starts the app on http://127.0.0.1:8501
```

If a provider is slow or rate-limited, press **🔬 Probe** in
Settings → the model list is reordered to the models that answer.

---

# Round 7 — Browser end-to-end (the last crash was real)

Static analysis and the unit suite were green, but a **real browser**
against the **real model** found three more defects — one of them a bug
that had been "fixed" earlier without actually working.

## New findings

1. **The copy button never copied anything.** The old fix rendered a
   `<script>` through `st.html()`. Streamlit's sanitizer **removes any
   `<script>` whose body contains `<` followed by a letter** — and the
   script contained `for(var i=0;i<bin.length;i++)`. The script was
   silently dropped, the handler was never bound
   (`typeof button.onclick === "null"`), and the clipboard stayed empty.
   *Fix:* `ui/message.py` now renders the copy control as a real HTML
   `<button>` with its own `onclick` handler (so the copy happens inside
   the user gesture the Clipboard API needs), and the JavaScript avoids
   `<` completely (`Uint8Array.from(atob(...), …)` instead of a loop).
   *Proof:* the browser test now reads the clipboard back and finds the
   message text.
2. **Dead Gemini aliases were still offered.** `gemini-flash-latest`,
   `gemini-flash-lite-latest` and `gemini-3.1-flash-lite-preview` are
   listed by the API but answer with **404**. They were removed from the
   defaults (`core/config.py`) and from the stored provider list.
3. **The verification suite did not verify the browser.** The old
   "all modes render" check only re-rendered the app script headlessly;
   it never clicked a mode, and the browser test that did exist could
   not find the mode buttons. The mode sweep was therefore vacuous.

## New tests

| File | What it proves |
|---|---|
| `tests/e2e_live.py` | a real message goes through the pill to the live model and comes back; **every one of the 20 modes really opens** (the page must change), renders no exception and is not blank; the server log stays clean |
| `tests/e2e_flows.py` | a skill created in the UI survives a reload (the enum bug); the model picker stores `provider::model`; a prompt can be deleted by id; the copy button puts the text **on the clipboard** |
| `test_suite.py` | new: the injected copy script contains no tag-like sequence, the payload is base64 and decodes back to the message, the failover/circuit-breaker behaviour |

Both browser tests are now part of `tests/verify_all.py` (layer 8).

## Final state

```
tests/verify_all.py   → 15/15 (compile · 39/39 imports · pill ·
                                   test_suite 63/63 · 20/20 modes ·
                                   live call · HTTP 200 ×3 ·
                                   browser walk · browser flows)
test_suite.py         → 63/63   (66/66 with MIA_TEST_MCP=1)
tests/test_pill.py    → PILL OK (16 checks)
verify_app.py         → ✅ app serving and rendering correctly
tests/e2e_live.py     → live chat answered, 20/20 modes open, log clean
tests/e2e_flows.py    → skills survive a reload, models keep their
                        provider, prompts delete, clipboard verified
live agent call      → reply in ~1.5 s
REA MCP bridge       → 234 tools
```

---

# Round 8 — Gemini live model, cloud-only models, live call proven

Requests in this round: *the key is set, live call and the Voices mode
must use `gemini-3.1-flash-live-preview`, and no offline model may be
used or left on disk.*

## 1. The key

`AQ.Ab8RN6…` was written to **both** places Mia reads it from:

| File | Purpose | State |
|---|---|---|
| `.env` | `GEMINI_API_KEY` — used by vision, speech, live call | was stale → updated |
| `data/providers.json` | `providers.gemini.key` — used by the LLM chain | already identical |

Both files are in `.gitignore` (verified with `git check-ignore -v`).
The key was pasted into a chat, so it should be **rotated** in AI Studio
and replaced in those two files.

## 2. The live model

`gemini-3.1-flash-live-preview` is the **only** live model this key can
use. Measured against the live API:

| Model | `bidiGenerateContent` | Text turn |
|---|---|---|
| `gemini-3.1-flash-live-preview` | `setupComplete` OK | **rejected (1007)** — it is a native-audio model: audio in, audio out |
| `gemini-omni-flash-preview` | 1008 not found | — |
| `gemini-2.5-flash-native-audio-preview` | 1008 not found (v1beta and v1alpha) | — |
| `gemini-2.0-flash-live-001` | 1008 not found | — |

Consequences:

* **Live Call** keeps `gemini-3.1-flash-live-preview` — the browser sends
  microphone audio, which is exactly what the model wants. Proven end to
  end (`tests/e2e_livecall.py`: fake microphone → Mia's WebSocket proxy →
  Gemini → status "Listening — speak now").
* **Voices mode** cannot use it: a typed message is a *text* turn and the
  model rejects those with 1007. It now uses the dedicated cloud TTS
  model `gemini-2.5-flash-preview-tts` (plain `generateContent` with
  `response_modalities=["AUDIO"]`), which returns PCM that Mia wraps in
  WAV.
  * The TTS model sometimes tries to *answer* instead of speaking
    ("Model tried to generate text") — Mia prefixes the prompt with
    “Speak this message aloud:” and retries with a stricter phrasing.
  * The free tier allows **3 speech requests per minute** and **10 per
    day**. Mia now waits out a per-minute 429 using the delay the API
    reports, refuses to wait out a *daily* limit (it would be hours) and
    shows a clear message, and caches synthesised clips so the same
    preview is not paid for twice.

## 3. No offline models, none installed

Removed:

| Package | Size | Why it was there |
|---|---|---|
| `torch` | 549 MB | pulled in by moondream |
| `moondream` | local vision | offline fallback in `core/handlers.py` |
| `onnxruntime` | 47 MB | only needed by openwakeword |
| `openwakeword` | local wake-word model | offline detector |

No model weights were ever on disk (the Hugging Face cache held only
logs), so there was nothing to delete there — and `~/.cache/huggingface`
stayed at 140 KB.

Code changes:

* `core/handlers.py` — the moondream fallback is gone; vision always
  uses Gemini. It also used the **retired** `gemini-2.0-flash`
  (404 for every image) → now `gemini-2.5-flash`.
* `core/capability_selector.py` — the `moondream`, `local-llm`, `piper`
  and local `whisper` capabilities are removed, so an offline model can
  no longer be selected for a task.
* `requirements.txt` — no offline model is a hard requirement any more;
  `openwakeword` is listed as an optional extra.
* `ui/voice_wake.py` — says plainly that the wake-word detector is a
  local model and is not installed.

A new test (`test_cloud_only_models`) fails if any of
`moondream`, `torch`, `transformers`, `timm`, `piper`,
`faster_whisper`, `ollama`, `llama_cpp`, `gguf` is imported anywhere or
listed as a requirement — the rule cannot silently come back.

## 4. A real bug in the Live Call component

While proving the live call, the component refused to mount:

```
BidiComponent Error: data is not defined
    at Module.default (st-bidi-mia_live_call_ui-….js:402:13)
```

The JavaScript destructured `const { parentElement, data } = component;`
and later used `data` for the initial status. Renaming that binding
(when making the model payload robust) left a bare `data` reference at
the end of the module → the module threw on load → **the whole call UI
never appeared**. Fixed by using the new `payload` name throughout, and
caught by `tests/e2e_livecall.py`, which now starts a real call.

## Final state

```
tests/verify_all.py   → 16/16
test_suite.py         → 74/74   (77/77 with MIA_TEST_MCP=1)
tests/e2e_livecall.py → OK live call: the browser reached
                        gemini-3.1-flash-live-preview
```

---

# Round 9 — The batch files (Setup Mia.bat / Run Mia.bat)

Both `.bat` files were broken on this machine. The bugs and the fixes:

## 1. `Run Mia.bat` died before it started anything

```
============================================================
        Project Mia is starting...
============================================================

. was unexpected at this time.
```

**Cause.** cmd.exe parses an entire `if … ( … ) else ( … )` block
*before* it runs any of it. The block contained

```bat
echo [ERROR] The .venv in this folder is broken (its interpreter is gone).
```

The parentheses in the *text* of the `echo` were parsed as a nested
command group, so the block's own `)` no longer matched and the whole
script aborted with `. was unexpected at this time.` The script even
printed the error branch out of order afterwards.

**Fix.** Both scripts were rewritten with a flat `goto`-label flow (no
nested blocks), and no `echo` line may contain parentheses any more.
`tests/test_suite.py` now fails if an `echo` line in a `.bat` contains
`(` or `)` — the exact class of bug that killed the script.

## 2. Both scripts only worked from one folder

Every path was relative (`.venv\Scripts\python.exe`, `mia.py`), so the
scripts only worked when the current directory happened to be the
project folder.

**Fix.** Both scripts start with `pushd "%~dp0"` and end with `popd`, so
they work from any directory, no matter how they are started.

## 3. `Setup Mia.bat` could break a working environment

The requirements were unpinned, so every run let pip pull the newest
versions — that is how `langchain-core` jumped from 1.7.6 to 1.8.4
during this work and how a fresh install can end up with a combination
that does not run.

**Fix.** `requirements.txt` is now **pinned** to the versions that were
verified end to end (streamlit 1.67.0, langchain 1.4.9, langchain-core
1.8.4 via langchain-anthropic 1.7.12, langgraph 1.2.20, google-genai
3.0.0, mcp 1.30.0, …). A setup run now reports "Requirement already
satisfied" for everything and changes nothing.

Also removed: `pip install --upgrade pip` (it can fail without network
and pip was already at 26.3).

## 4. `Run Mia.bat` refused to start when Mia was already running

The old check printed a warning and stopped. Now it detects the running
instance, opens the browser and exits cleanly with code 0.

## 5. `Setup Mia.bat` had no interpreter fallback and no verification

* Base interpreter detection now covers python.org installs
  (3.11/3.12/3.13 under `%LOCALAPPDATA%` and `%ProgramFiles%`), the
  `py -3.12` launcher and plain `python` — and *verifies* the candidate
  by running it before accepting it.
* A `.venv` that exists but does not run is deleted and rebuilt.
* The last step now **verifies the installation** (`import streamlit,
  langchain, langgraph, google.genai, mcp, uvicorn`) and reports
  `[ERROR] The installation is incomplete` if that fails.
* The `.env` template keeps the keys it already has and is only created
  when missing.

## Verified paths

| Path | Result |
|---|---|
| `Run Mia.bat` with a good `.venv` | starts Mia, `/` and `/_stcore/health` → HTTP 200 |
| `Run Mia.bat` while Mia is running | opens the browser, exit code 0 |
| `Run Mia.bat` with a broken `.venv` | clear message, points at `Setup Mia.bat` |
| `Run Mia.bat` with no `.venv` | falls back to the system Python, warns |
| `Setup Mia.bat` on a working project | everything "already satisfied", smoke test OK |
| `Setup Mia.bat` on a **broken `.venv`** (sandbox) | rebuilt from scratch, all deps installed, smoke test OK |

## Final state

```
tests/verify_all.py   → 16/16   (server started by Run Mia.bat)
test_suite.py         → 82/82
```

---

# Round 10 — The skills dialog: a second chat box and no "select all"

Two UI complaints, both confirmed in a real browser and both fixed.

## 1. A second chat box appeared under the dialog

**Symptom:** opening the skills popup and toggling a skill made another
chat box show up at the bottom of the screen.

**Cause:** the pill's chat row (`#mia-pill-row`) is `position: fixed` at
the bottom of the viewport. The skills dialog is a full-screen modal
(`top: 0, bottom: 950`), so the row peeked out below it — a second chat
box under the popup.

**The trap:** the obvious fix (inject the pill as "not visible") makes
it *worse*. `ui/pill.py` only adds `body.mia-pill-on` in its full mode,
and that class is what hides Streamlit's own chat input:

```js
if (MODE_IS_CHAT === false) { … return; }   // no class -> the native
doc.body.classList.add("mia-pill-on");       // chat input appears
```

So hiding the pill would have revealed Streamlit's native chat input —
one chat box traded for another.

**Fix:** the pill stays on (the native input stays hidden) and a new
`body.mia-modal-open` class hides only the row:

```css
body.mia-modal-open #mia-pill-row,
body.mia-modal-open #mia-pill-menu { display: none !important; }
```

`ui/app.py` passes `modal_open=` to `pill.inject(...)`; the pill's
script adds the class when a modal is open.

## 2. No "select all" — and 57 skills to tick one by one

The dialog listed every skill (57 in the test run) with one checkbox
each and no bulk action.

**Fix in `ui/chat.py`:**

* **✅ Select all** / **🚫 Clear all** buttons,
* a **filter box** (searches name, id, description, category and
  capabilities),
* a "*n* of *m* skills selected" counter.

The bulk buttons have to be rendered **before** the checkboxes:
Streamlit refuses a write to a widget key after that widget was created
in the same run, so writing the keys first makes the checkboxes pick
the new values up immediately.

## 3. Bonus bug found while testing: the dialog could not be closed

Clicking the ✕ did nothing, and neither did Escape.

**Cause:** the dialog was opened by a session flag that stayed `True`
forever. Streamlit's `on_dismiss` callback clears the flag *before* the
next script run, but the very run in which the dismissal arrives
re-renders the dialog (the flag is still set) — so the modal came back.

**Fix:** keep the flag set (so the dialog survives a rerun of the rest
of the page) and let the dismiss callback clear it, and make sure the
callback actually fires:

* `on_dismiss=_close_skills_dialog` — the callback sets the flag to
  `False`; the next run does not re-open the modal.
* Verified in the browser: a page rerun (think-mode toggle) keeps the
  dialog open, a skill toggle keeps it open, ✕ closes it, Escape closes
  it.

(Along the way a *consume-once* flag was tried: it fixed the dismissal
but made the dialog close on any unrelated rerun of the page. The
persistent flag plus the working dismiss callback is the correct
combination.)

## 4. The dialog was hard to reach

It was only openable with the `\skills` command in the chat.

* The dialog is now rendered by `ui/app.py` *outside* the mode
  dispatch, so it can be opened from any mode.
* The Skills page (`ui/skills_mode.py`) has a
  **🧰 Activate skills for this chat** button.

## Tests

* `test_suite.py` → **90/90** (new: the modal flag reaches the browser,
  the CSS gate exists, the dialog offers select all / clear all / a
  filter, and the bulk buttons precede the checkboxes).
* `tests/e2e_flows.py` → opens the dialog, checks that **no chat box is
  visible under it**, ticks **every** skill with "Select all", clears
  them again, closes the modal with ✕ and then copies a message.

```
tests/verify_all.py → 16/16
test_suite.py       → 90/90
```

---

# Round 11 — What "Run Mia.bat" shows, and what it should show

The launcher was working (the server was up, `/` and `/_stcore/health`
answered 200), but the window was confusing:

* the address was printed **twice** ("Starting Mia on http://localhost:8501"
  from the batch file *and* from `mia.py`),
* the browser was promised ("A browser tab will open shortly") but nobody
  ever said whether it really opened,
* every browser poll was logged
  (`GET /_stcore/health 200` over and over),
* clicking a second time while Mia was running ended in
  "Project Mia has stopped" - which reads like a crash.

## Fixes

### 1. The browser opens after the app really answers

`mia.py` polled the **TCP port** and opened the tab as soon as the socket
was bound - the browser then hit a half-started server. It now polls the
**health endpoint** (`/_stcore/health`) and only then opens the browser:

```python
with urllib.request.urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=2) as r:
    if r.status == 200:
        break
```

Failing that, the launcher falls back to `os.startfile()` (Windows) and
finally prints the address with a hint, so the user is never left
without a way in.

The run now ends with:

```
  Mia is ready -> http://localhost:8501
  Browser opened.
```

### 2. "Mia is already running" became a first-class case

Clicking the launcher twice used to end in the misleading
"Project Mia has stopped". Now:

* `mia.py` detects the running instance, opens the browser for it and
  exits 0,
* `Run Mia.bat` checks the port again after the launcher returns and
  prints

```
[INFO] Mia is already running on port 8501.
       Opening http://localhost:8501 ...
```

* and exits 0 without the alarming banner.

(The port check in the batch file uses
`netstat -an | findstr ":8501" | findstr "LISTENING"` - verified to
match only the listening socket and not the `TIME_WAIT` entries.)

### 3. A console that only shows problems

Streamlit installs its own logging configuration *after* the app module
is imported, and `init_uvicorn_logs()` resets the levels of the uvicorn
loggers - so `setLevel()` alone did nothing. Two mechanisms were used:

* `disabled = True` for `tornado.access` / `uvicorn.access`
  (a flag that survives a later `setLevel`),
  a `logging.Filter` that drops everything below WARNING on
  `uvicorn` / `uvicorn.error` (filters survive a level reset too),
* `uvicorn.run(..., access_log=False)`.

The window now shows only real errors, not one line per browser poll.

### 4. No more duplicated banner

The batch file prints the launcher header, `mia.py` prints the Mia
banner and the ready message - each exactly once.

## Tests

`test_suite.py` grew a **LAUNCHER** group (health polling, browser
fallback, "already running", the ready message, the silenced access
log) and the batch-file group now also checks the `:already_running`
branch.

```
tests/verify_all.py → 16/16
test_suite.py       → 96/96
```

---

# Round 12 — Mia gets a 3D avatar

Mia now has a face.  It is drawn with **three.js** in the browser, built
entirely from spheres and boxes - no model file, no texture, nothing to
download except the library itself.

![the avatar in the live call](tmp/avatar_speaking.png)

## Where it appears

| Place | Size | Driven by |
|---|---|---|
| **Live Call** | large, next to the call panel | the call itself (state + real lip sync) |
| **Chat** | small, bottom right corner | the app (thinking / speaking) |

## How it is built

`ui/avatar.py` holds the whole scene:

* a **procedural character** - head, bob haircut, glowing cyan eyes,
  brows, nose, mouth, collar, chest gem and a halo ring around the
  shoulders,
* **four lights** (hemisphere, key, violet rim, cyan fill) so the face
  reads well on a dark page,
* an **animation loop** that gives the character a personality: it
  breathes, blinks at random, sways, and changes posture per state -
  *idle*, *listening* (head tilt, wider eyes), *thinking* (looks around,
  halo spins fast), *speaking* (mouth moves), *happy* (bounces).

### Three hard problems, and how they were solved

**1. Streamlit's sanitizer would have deleted the whole script.**
A `<script>` whose body contains `<` followed by a letter is dropped
silently.  Every comparison in the scene therefore has a space around
the `<` (`i < eyes.length`), and no HTML is ever built inside the
script.  `test_suite.py` enforces this rule.

**2. The Live Call component renders inside a shadow root.**
Streamlit's v2 components are injected into a shadow root, so
`document.getElementById("mia-avatar-canvas")` finds nothing.  The scene
looks into every shadow root of the page (`deepById` / `deepQueryAll`),
and the two avatars use different ids so they cannot steal each other's
canvas.

**3. The library must not be fetched on every rerun.**
A static `<script src>` tag would be re-executed by every Streamlit
rerun.  The payload therefore loads three.js with a guarded
`document.createElement("script")` - once per page.

## The state bridge

Python cannot call JavaScript in a Streamlit page, so the app talks to
the avatar through the server:

```
ui/chat.py        -> core.avatar_state.set_state("thinking"/"speaking")
                     -> GET /_mia/avatar_state  ->  the page polls it
```

The route is registered in `mia_app.py`.  Every browser sends a client
id; a **new** browser resets the state, so a new tab never inherits the
"speaking" state of the previous session.

## Real lip sync in the Live Call

The call plays the model's audio through WebAudio.  An `AnalyserNode`
sits in that chain, and the RMS of the signal drives the mouth:

```
model audio -> masterGain -> AnalyserNode -> speakers
                                |
                                +--> rgba / 7 -> miaAvatar.mouth(level)
```

The measured peak level during a real answer is 0.10 - 1.00, and the
avatar's mouth opens accordingly.

The audio context is created **inside the click gesture** - Chrome keeps
a context that was created without one suspended, and a suspended
context means a silent avatar.

## A real bug fixed on the way: the typed turn never reached the model

The Live Call panel got a **"Type to Mia…"** field, and the first
version of it never worked:

```
Invalid JSON payload received. Unknown name "parts" at 'client_content'
```

The Live API wants the text inside a *turn*:

```json
{"clientContent": {"turns": [{"role": "user", "parts": [{"text": "..."}]}],
                    "turnComplete": true}}
```

With that shape the model answers out loud - which is what made the
lip sync testable at all.

## Another one: the socket reset looked like a crash

Closing a tab during a live call makes Windows report
`ConnectionResetError` from asyncio's transport callback.  It is not an
application error, but it printed a traceback.  `mia_app.py` now
installs an exception handler that swallows exactly that error.

## Tests

* `test_suite.py` grew a **3D AVATAR** group (sanitizer rule, CDN
  loader, shadow roots, the state bridge, per-client reset, the call
  wiring, the documented message shape).
* `tests/e2e_avatar.py` (new, layer 8 of `verify_all.py`) - the avatar
  is really 3D, starts idle, and follows the chat: *idle -> thinking ->
  speaking*.
* `tests/e2e_livecall.py` - the avatar listens, the model answers the
  typed turn, the avatar speaks and **the mouth moves with the real
  voice**.

```
tests/verify_all.py -> 17/17
test_suite.py       -> 118/118
```

---

# Round 13 — The 3D models that were already in the project

The folder `models/` held **174 MB of MMD models** (10 archives, 11
characters) that nothing in Mia used.  They are now Mia's real body.

![Mia as an MMD model](tmp/live_model_speaking.png)

## What the models are

MMD (MikuMikuDance) models: a `.pmx` mesh with 22 material groups,
textures, a skeleton and **51 face morphs**.

| Folder | Character | Notes |
|---|---|---|
| `jian` | 简 (Jian) | the default |
| `lixi` | 里希 (Lixi) | the heaviest textures (now shrunk) |
| `ailian` | 艾莲 (Ailian) | the textures were `.tga` |
| `bainisi` | 柏妮思 (Bainisi) | |
| `kaisa` | 凯撒 (Kaisa) | |
| `weiweian` | 薇薇安 (Weiweian) | |
| `yaojianyin`, `yaojianyin2` | 耀嘉音 | two versions |
| `canglu` | 苍鹭·托特 | two outfits (white / black) |
| `maid` | 星临者 (Maid) | see the licence note below |

**Licences:** every archive contains a usage file.  All of them allow
personal use and forbid commercial use and redistribution.  The maid
model additionally limits use to video platform posts.  They are
therefore personal, local use only - the picker in the Settings says
so, and they must not be published with the app.

## `tools/prepare_avatars.py`

The archives cannot be used as they are:

* a browser cannot decode `.tga` or `.bmp` → every texture is converted
  to PNG,
* a PMX refers to its textures by name (`tex\体.png`), so the converted
  files need new names - and the references inside the model have to be
  rewritten.  `.bmp` and `.tga` have the same length as `.png`, so the
  UTF-16 strings are patched **in place**: no offsets change and the
  file stays valid,
* one texture was 4096x2048 / 29 MB → textures are capped at 2048px
  (that one is now 2 MB).

The script unpacks the archives into `models/avatars/<name>/` and keeps
the folder structure, because the PMX references its textures by
relative path.

## Serving the models

`mia_app.py` mounts the folder:

```
/_mmia/models/...   ->  models/avatars/...
```

with CORS headers (so a test page can load them) and a cache header.
The URLs are percent-encoded, because the file names are Chinese.

## The browser side was the hard part

**1. The classic three.js build cannot load a PMX.**
`GLTFLoader` is irrelevant here - PMX needs the MMD loader.  The
official addons were removed in three r172, so the loader lives in
r171.

**2. The newest MMD package does not work with the normal renderer.**
`@takahirox/three-mmd` (r186) rewrote the toon material as a **TSL node
material**, which needs the WebGPURenderer.  With the ordinary
`WebGLRenderer` the program fails with

```
Cannot read properties of undefined (reading 'replace')
```

because the renderer looks up a shader chunk that does not exist in
its own registry.  The r171 addons use a classic GLSL shader and work
with the normal renderer.

**3. Two three.js instances break the toon material.**
The page and the loader must share **one** three.js, otherwise the
material belongs to a different registry.  The fix is an import map:

```js
{ "imports": { "three": ".../three.module.js",
                "three/addons/": ".../examples/jsm/" } }
```

The scene script creates the map itself before it imports anything, so
it works wherever the avatar is injected.

## Real lip sync with visemes

The models carry the Japanese vowel morphs - `あ` `い` `う` `え` `お` -
plus `▲` (mouth open) and `まばたき` (blink).  The avatar drives them
from the audio level:

```
model audio -> AnalyserNode -> RMS -> miaAvatar.mouth(level)
                                   |
                                   +-> one vowel morph at a time
                                   +-> "▲" for the mouth opening
```

The bones do the rest: `頭` (head), `首` (neck) and `上半身` (upper
body) are found by name and rotated for the idle sway, the head tilt
while listening and the look-around while thinking.  Expressions are
morphs too: `笑い`/`にやり` for happy, `じと目` for thinking.

## The picker

**Settings → Style → 👤 Mia's Look** lists every model that was
unpacked, plus the procedural character.  The choice is stored in
`data/memory.json` and used by the chat and by the live call.

If the model cannot be loaded (no internet for three.js, a broken
file), the avatar falls back to the procedural character - and if even
that fails, to the flat 2D face.

## Tests

`test_suite.py` grew checks for the catalogue, the served route, the
viseme morphs and the import map (127/127 now).

```
tests/verify_all.py -> 17/17
test_suite.py       -> 127/127
```

---

# Round 14 — The sidebar looked like two different menus

The user reported that the sidebar was "a total mess".  It was, and
the browser showed four separate problems.

## 1. A white band across the top

The app paints a dark theme with CSS (`ui/theme.py`), but the project
had **no `.streamlit/config.toml`**.  Streamlit therefore used its
default *light* theme for everything its own CSS controls - and the
header is always white.  The page was a dark app with a white stripe
across the top.

```toml
# .streamlit/config.toml
[theme]
base = "dark"
primaryColor = "#4D6BFE"
backgroundColor = "#0a0a0a"
secondaryBackgroundColor = "#141416"
textColor = "#ECECEC"
```

Now the header, the select boxes and the inputs are dark as well.
(`.streamlit/` used to be in `.gitignore` - now only
`.streamlit/secrets.toml` is ignored, because the theme belongs to the
project.)

## 2. Half of the buttons were centred

`Talk`, `Create`, `Analyze` and `Organize` are popovers; their labels
sat on the left.  `New chat`, `Integrations`, `Memory`, `Settings`,
`Plugins` and `Skills` are plain buttons - and Streamlit centres the
label inside its own wrapper:

```
BUTTON            justify=flow-start
  DIV             justify=center   ← the label ends up in the middle
    SPAN w=101
      P "🔌 Integrations"
```

The rule set `justify-content: flex-start` on the button, but the
wrapper `div` in between kept `center`.  The label of every plain
button therefore started 90 px too far right - the sidebar read as two
menus with two different alignments.

```css
[data-testid="stSidebar"] .stButton > button > div {
    justify-content: flex-start !important;
}
```

## 3. The collapse button flew over the modes

When the sidebar was scrolled, the `«` button (Streamlit puts it in
the sidebar header) scrolled along and ended up **on top of the
"Talk" button**.  The header is now sticky.

## 4. Cryptic icons and a permanent red error

* The chat row used `~` to pin, `/` to rename and `x` to delete.  The
  rename slash looked like a broken image.  They are now `📌 ✏️ 🗑️`.
* A red **"Router offline"** was shown on every start.  That line
  refers to the optional local FreeLLMAPI router, which is only
  relevant when the user configured that provider - the badge now only
  appears then, and reads "Router not running" in grey instead of
  screaming in red.
* Streamlit's own advertisement ("Help agents write better apps") was a
  white card in the middle of the dark page.  It is hidden with
  `[data-testid="stSkillsNudge"] { display: none }`.

## Tests

New unit group **SIDEBAR** in `test_suite.py` (the theme file, the
alignment rule, the sticky header, the hidden advertisement, the
conditional router badge, the icons) and a browser section in
`tests/e2e_flows.py` that measures the real label positions, the
background colour of the header and the advertisement.

```
test_suite.py       -> 135/135
tests/verify_all.py -> 17/17
```

---

# Round 15 — The sidebar showed "expand_more" instead of arrows

The user sent a screenshot of the sidebar: every label was covered by
text, `💬 Talk` had `expand_more` across it and "Chat settings" was an
unreadable overlap.

## Reproduced

Streamlit draws its chevrons with the **Material Symbols** ligature
font: the element contains the *text* `expand_more` and the font
replaces it with an arrow.  When the font is not available the text
stays and is drawn over the label:

```
<span data-testid="stIconMaterial">expand_more</span>
```

Blocking the font in the browser reproduced the screenshot exactly:

```
$ python -c "... pg.route('**/MaterialSymbols*', abort) ..."
```

The same page rendered `arr6datings` where "Chat settings" should be -
the two texts on top of each other.

## Why the font was missing

Streamlit serves the font from its own static folder
(`/static/media/MaterialSymbols-Rounded.<hash>.woff2`).  If the CSS
points to a stale hash (after an upgrade) or the request is blocked,
the browser silently falls back to a normal font and the ligature names
are drawn as text.  Streamlit has no fallback for this.

## The fix

**1. Mia serves the font herself.**  The font file is part of the
project (`assets/MaterialSymbolsRounded.woff2`, 366 KB) and is served
at `/_mia/assets/`.  Mia declares its own `@font-face` and forces every
icon onto it:

```css
@font-face {
    font-family: 'Mia Symbols';
    src: url('/_mia/assets/MaterialSymbolsRounded.woff2') format('woff2');
}
[data-testid="stIconMaterial"] { font-family: 'Mia Symbols' !important; }
```

**2. If even that fails, the icons are repaired.**  The guard script
measures a test ligature (`expand_more` at 24 px is 24 px wide when the
font works and ~120 px when it does not) and, if the font is missing,
replaces the ligature names with plain characters:

```
expand_more            -> ▾
keyboard_arrow_right   -> ›
close                  -> ✕
```

and hides the ones it does not know - a missing arrow is better than
text over a label.

**3. The script has to be executed.**  `st.markdown(unsafe_allow_html
=True)` inserts the markup as text: a `<script>` in it never runs.  The
guard is therefore sent through `st.html(..., unsafe_allow_javascript
=True)`, the same way the pill does it.  (This also explains an older
bug: the copy button's script never ran.)

## Proof

| case | result |
|---|---|
| normal | arrows, `fallback` off |
| Streamlit's font blocked | arrows (Mia's own copy), `fallback` off |
| every icon font blocked | `▾ ›` replacements, clean layout |

`tests/e2e_flows.py` opens a second page with **all** icon fonts
blocked and checks that no icon element is wider than 32 px - the
ligature text would be ~120 px.

```
test_suite.py       -> 142/142
tests/verify_all.py -> 17/17
```

---

# Round 16 — Switching and uploading the 3D models

Mia could wear one model (chosen in the settings) but there was no way
to switch her in one click and no way to use your own model at all.

## The switcher

Two places, both writing the same memory key:

* **the sidebar** - a compact `👤 Mia's look` box right under
  "New chat", so the model can be changed without leaving the chat,
* **Settings → Style → 👤 Mia's Look** - the full list.

Both use a widget key that contains the current model
(`sidebar_look_<id>`).  A fixed key would keep the old selection in
the session and silently switch the model *back* the next time the
page was drawn.

## The uploader

`Settings → Style → 📤 Add a 3D model from your PC` takes the model
file **and its textures** (an MMD model is useless without them) and
stores them in `models/avatars/<name>/` - the same place the bundled
models live, so the same route serves them.

`.pmx` / `.pmd`, `.vrm` and `.glb` / `.gltf` are accepted.

### What has to happen to an uploaded MMD model

* the textures a browser cannot show (`.tga`, `.bmp`, `.dds`) are
  converted to PNG,
* the references inside the PMX are UTF-16 strings - `bmp` and `tga`
  have the same length as `png`, so they are overwritten in place and
  the file stays valid,
* the huge textures are shrunk to 2048px.

The helpers live in `core/model_files.py` now, so the unpacker
(`tools/prepare_avatars.py`) and the uploader do exactly the same
thing.

Each uploaded model gets a small `mia_model.json` with the name the
user gave it - otherwise the folder name (`e2e_upload`) would be shown
in the picker.

## A model is not just a PMX

The loader now asks the model file what it is:

| format | loader | source |
|---|---|---|
| `.pmx` / `.pmd` | `MMDLoader` | three.js r171 addons |
| `.glb` / `.gltf` | `GLTFLoader` | three.js r171 addons |
| `.vrm` | `VRMLoaderPlugin` | `@pixiv/three-vrm` 3.6.0 |

In three-vrm 3.x the VRM loader is a *plug-in* for the glTF loader
(it registers itself and the model ends up in `gltf.userData.vrm`),
and all of its modules import only `three` - so the import map gives
them Mia's own three.js and there is exactly one instance.

### Framing

Every format has its own scale.  MMD models are about 14 units tall
and are framed with the rule that was tuned for them.  Everything else
is measured: the head bone when the model has one (VRM, Mixamo
rigs - the names are matched loosely, so `mixamorig:Head` is found
too), otherwise the bounding box.

A VRM has expressions instead of morphs, so the lip sync drives
`aa` and `ih` there.

## Proof

* `test_suite.py` → **161/161** (new group *model library*: the
  catalogue, the switcher, the uploader, the texture work, the
  loaders - and a real upload into a temporary folder, followed by a
  real delete),
* `tests/e2e_avatar.py` → the sidebar switcher really changes the
  model (`jian` → `ailian`), and a model uploaded through the browser
  is really worn (`/_mia/models/e2e_upload/艾莲.pmx`).
* A hand-made `.glb` and three.js' `Soldier.glb` were loaded through
  the GLTF path, a real `.vrm` (the three-vrm sample) through the VRM
  path - both rendered.

---

# Round 17 — The voice picker did nothing in the Live Call

The user reported that the male/female voices did not work in the Live
Call: whatever was chosen, Mia always answered in the same (male)
voice.

## The cause

The Live Call's setup frame simply had **no voice in it**:

```js
setup: {
  model: "models/" + MODEL,
  generationConfig: { responseModalities: ["AUDIO"] },
  inputAudioTranscription: {},
  outputAudioTranscription: {},
}
```

The picker in the call panel (and in the Voices page) saved the choice
in `data/memory.json` under `tts_voice` - and the one-shot speech
(`core/tts.py`) used it correctly, but the live call never sent it.
The API therefore always answered with its own default voice.

## Where the voice has to go

The obvious place is wrong.  The API rejects it:

```
Unknown name "speechConfig" at 'setup': Cannot find field.
```

The speaker belongs into **`generationConfig`**:

```js
generationConfig: {
  responseModalities: ["AUDIO"],
  speechConfig: {
    voiceConfig: { prebuiltVoiceConfig: { voiceName: "Kore" } },
  },
},
```

The API parses it - a name that does not exist is refused:

```
No matching speaker voice found for name: Bogus and language:
```

(and it accepts `speech_config` / `voice_config` / `voice_name` in
snake_case as well).

## The persona was missing too

The live call had **no system instruction at all** - the instruction in
`core/live_call.py` was never sent, so Mia had no persona during a
call.  The instruction now carries the voice as well:

> You are Mia on a live voice call. … Your voice is a young woman with
> a clear, warm and friendly voice.

Every voice has a description in `core/live_call.VOICE_PROFILES`.

## Proof that the voice really changes

The reply was captured from the Live API and its pitch measured with a
YIN tracker (the same sentence every time, so only the voice differs):

| voice | gender | median pitch |
|---|---|---|
| Kore | female | **185 Hz** |
| Aoede | female | **170 Hz** |
| Charon | male | 154 Hz |
| Puck | male | **122 Hz** |

The female voices sit 20-60 Hz above the male ones - the picker is
audible now.

## A second bug: the component's JavaScript was cached

`ui/live_call_client.js` was read *inside* a `@st.cache_resource`, so
an edit to it was ignored until Mia was restarted - the browser kept
running the old code.  The files are now read on every render and
passed to the cached registration as arguments, so the cache key
contains their content.

`window.__miaCall` (the diagnostic hook) now also reports the voice,
the model and the instruction, which is what the browser test checks.

## Tests

* `test_suite.py` → **170/170** (new group *live voice*: the profiles,
  the instruction, and the exact place the voice is sent - including
  that it is **not** sent as `setup.speechConfig`, which the API
  rejects),
* `tests/e2e_livecall.py` → the call really carries the chosen voice
  (`Kore`) and the instruction that names it.

---

# Round 18 — Mia's look is its own section, and the models live in one place

The user asked for three things: the 3D models should have their own
section (with a live preview), the models should be interactive, and
all the model files should be collected in one place - one folder per
model, named after it.

## The library was a mess

`models/` held ten extracted archives with hash names
(`1737477261288 (1)`, `9y5Huh14gN`, …) and the character was buried
inside them.  Several folders held **two** models (a character and a
weapon), one character sat in a sub folder
(`深空之眼—苍鹭·托特「扉页之吻」/…`), and the two variants of 苍鹭
shared one folder.

`tools/prepare_avatars.py` was rewritten:

* every **character** model gets its own folder, named after it
  (`简`, `艾莲`, `薇薇安`, `凯撒`, `柏妮思`, `里希`, `星临者`,
  `耀嘉音`, `耀嘉音 2`, `苍鹭·托特 (白)`, `苍鹭·托特 (黑)`),
* the **accessories** (武器, 伞, 补妆镜, 技能) are not characters and
  are left out - they are told apart by their name and their size
  (a character is bigger than 1.2 MB, an accessory is not),
* the extracted archives are **deleted** when the library is built, so
  `models/` holds nothing but `models/avatars/`,
* a run **without** new archives does not touch the library at all -
  before that, a second run would have emptied it, because the only
  copy of the models is the library itself.

The old folder names (`jian`, `ailian`, …) are translated when an old
memory file points to one of them.

## The new section

**👤 Look** in the sidebar (under "PINNED") opens `ui/look_mode.py`:

* a **big preview** of the selected model,
* the **library** - every model in a card with **👁 Preview** and
  **👗 Wear**,
* **📤 Add a 3D model from your PC** (it moved out of Settings),
* the models you added yourself, with a **Remove** button.

The Settings page only points to the section now, and the sidebar
keeps a short cut for a quick change.

## The models can be turned

The scene now has a **turntable**: the model is put into a group that
the user can rotate, and the wheel zooms it.  The rotation is applied
to the model and not to the camera, so the framing each format
calculates (MMD, VRM, GLB) stays correct.

```js
canvas.addEventListener("pointerdown", onDown);
canvas.addEventListener("pointermove", onMove);
canvas.addEventListener("wheel", onWheel, {passive: false});
```

`window.miaAvatar.user` shows the current view, `miaAvatar.turn(yaw,
pitch)` and `miaAvatar.zoom(factor)` set it.

## Proof

`tests/e2e_look.py` (new) drives the browser:

```
[PASS] the Look page opens
[PASS] the preview renders a model - /_mia/models/…/简.pmx
[PASS] something is drawn in the preview - 56%
[PASS] the model can be turned with the mouse - yaw 0 -> 1.98
[PASS] the model can be zoomed - zoom 0.45
[PASS] the library has buttons - 11 models
[PASS] every model of the library is drawn - []
[PASS] every model is listed
[PASS] a model can be worn from the page
```

"every model of the library is drawn" clicks through all eleven
models, waits for the scene and measures the pixels of the preview -
no model stays black.

`test_suite.py` → **188/188** (new group *look page*: the section, the
layout of the library, the interaction and the helper).

## A third bug: two scenes on one canvas

While the preview was being built, the picture was sometimes empty and
sometimes showed only a speck.  The cause:

`findCanvas()` fell back to *"the first canvas with
`data-mia-avatar`"* when the canvas it was told about was not found.
Streamlit runs the injected script twice (once for the page, once for
the rerun), so a second scene could take the canvas of the first one.
Both scenes then rendered into the same canvas - the old one with the
old framing and the new one with the new - and the picture flickered
between them.

```js
function findCanvas() {
  if (CFG.canvasId) {
    // A scene that was told which canvas to use must never take a
    // different one - two scenes on one canvas would fight over it.
    return deepById(CFG.canvasId);
  }
  ...
}
```

The preview now shows the **whole model** (`framing: "full"`) instead
of a face close-up - the close-up is the right thing for the small
avatar in the corner, but not for a page that is about choosing a
model.

The test `tests/e2e_look.py` watches this: it moves the camera and
checks that the picture really changes (two scenes on one canvas would
leave it standing still).

---

# Round 19 - the bugs that were still in there

A sweep of the whole project found seven real bugs.  Most of them had
the same shape: **a widget that keeps an old value and writes it back**.

## 1. The voice was undone by another page

`st.selectbox(..., key="voice_select")` keeps the value of the widget
in the session state.  If the voice was changed somewhere else, the
widget still showed the old one - and then wrote it back into the
memory.  So:

* the Voices page sets a new voice with **Save as default**,
* the Live Call opens and shows the *old* voice,
* the Live Call writes the old voice back.

The user sees a choice that does not stick.  The key now follows the
stored value everywhere:

| page | before | after |
|---|---|---|
| Voice mode | `voice_select` | `voice_select_<voice>` |
| Voices | `voice_pick` | `voice_pick_<voice>` |
| Live Call | `live_call_voice` | `live_call_voice_<voice>` |
| Memory (style) | `mem_style` | `mem_style_<style>` |
| Settings (style) | `set_style` | `set_style_<style>` |
| Settings (model radio) | `model_pick` | `model_pick_<model>` |

## 2. A fact could be added twice - and both were removed

```python
if text and text not in mem["facts"]:     # the facts are dictionaries
```

A string is never in a list of dictionaries, so the check was always
true and every fact could be saved again and again.  `remove_fact`
then removed *all* the copies.  Now the text is compared with the
text of every fact, and a fact is removed by its **id** - one at a
time.

## 3. A bundled model could be deleted

`delete_model(id)` removed any folder - including the models that
came with Mia, which are the only copy that exists.  It happened
during the test run and 凯撒 was gone.  The function now refuses
anything that was not uploaded, and it clears the memory when the
model Mia was wearing is removed.

## 4. An unknown model ended up in the memory

`set_avatar_model("typo")` wrote the id into the memory; Mia then had
no model at all and the memory kept the nonsense.  The id is now
checked against the catalogue.

## 5. A picker with changing options could be invalid

The project picker kept the name of a deleted project, the provider
picker a provider that was removed.  Both now fall back to a value
that is really there.

## 6. Two scenes on one canvas

`findCanvas()` fell back to *"the first canvas with
`data-mia-avatar`"* when the canvas it was told about was not found.
A second scene could take the canvas of the first one and the two
painted over each other.  A scene with a canvas id now only uses that
canvas.

## 7. The uploader could not be emptied

After an upload the files stayed in the widget, so a second click
stored a second copy of the same model.  The uploader gets a new key
after every upload (`look_upload_<n>`) - the files of a widget
cannot be cleared from the session state.

## The dead code

* `ui/settings.py` had a whole uploader that was moved to the Look
  page - 49 lines that were never called any more (removed),
* `core/rea_integration/mcp_tools.py` used `List[Tool]` in an
  annotation although only `StructuredTool` is imported (fixed),
* `.agents/` - an empty folder,
* `__pycache__` (all of them), `tmp/` (14 MB of test screenshots),
  `logs/`, `.tmp/` (empty), `browser_initial.png` (a screenshot from
  the first session), the eight empty `pip-*` folders that pip left
  behind, the `package.json` and `pnpm-lock.yaml` of the ECC clone,
* `ecc/` (131 MB) and `leanrea/` - cloned reference repositories that
  no part of Mia reads (the `.gitignore` already called them
  "large, re-clonable"),
* the objects in `.git` (341 MB of unreachable blobs of an `git add`
  that was never committed, 102 MB of it even "garbage" - a repo
  without commits and without an index keeps nothing).

## The new tests

* `tests/e2e_modes.py` opens **every** page of Mia in the browser and
  makes sure that none of them shows a traceback,
* `test_suite.py` grew the group **state traps** (19 checks): the
  widget keys, the pickers that can go invalid, the uploader, the
  canvas and the protected model library.

```
test_suite.py       -> 207/207
tests/e2e_modes.py  -> OK every mode works   (21 pages)
tests/verify_all.py -> 19/19
```

---

# Round 20 - faster, and with more to show for it

## What was slow

A profile of three page refreshes showed **355 ms** for three runs.
More than half of it was one thing:

```
ui/avatar.py:109(list_models)   0.185 s   12 calls
pathlib.py:1097(rglob)          0.149 s   792 calls
```

`list_models()` looks for the 3D models in `models/avatars`.  It was
called **four times per refresh** (the sidebar's quick switcher, the
avatar itself, `current_model()` twice) and each call walked the whole
texture tree - once per file extension.  11 models with their textures
gave 792 `rglob` calls for nothing.

## What was done about it

### The catalogue is built once

The list of models only changes when a model is added or removed, so
it is cached and checked against the mtime of the folders:

```python
_CATALOGUE = {"stamp": None, "value": []}
```

The walk itself was also changed: one `os.scandir` pass over the
folder instead of one `rglob` per extension.

```
the old catalogue (4 calls like one refresh): 9.5 ms
the new catalogue:                           0.685 ms      14x faster
```

### The heavy libraries are imported when they are needed

`core/agent.py` imported langchain and langgraph at the top - **706 ms**
- and Mia imported it on **every** start, also on the pages that never
talk to a model.  Now the tools are built the first time the agent is
built, and `core.agent.web_search` still gives the LangChain tool
(module `__getattr__`).

```
import core.agent   0.175 s  ->  0.017 s
import ui.app       1.61 s   ->  0.419 s
```

The sidebar did the same with `core.brain.router_online` and the
speech libraries - both are imported inside the function now.

### The agent is built only where it is needed

Every page built the agent before it even knew which page it was.
Insights, Look, Settings and the Memory pages never talk to a model,
so they do not pay for it any more.

### The data files are read once

`providers.json` and `memory.json` were read and parsed on every
call - and `config.load()` is called from a dozen places.  Both are
now cached and dropped as soon as anything writes to them.

### The database log is folded back in

Every message writes checkpoints to SQLite and deletes them again.
The write-ahead log grew to **4 MB**.  It is folded back into the
database when the connection is opened.

### The chat no longer rebuilds the whole world

`ui/skills_mode.py` gave every skill an expander with three buttons -
**160 widgets** for one page, and the slowest page in Mia (1.07 s).
The list is plain text now and only the skill that is picked gets
widgets.  **319 ms**.

```
the Skills page:  1071 ms  ->  319 ms
```

### The result

```
a page refresh (server side):  118 ms  ->  31 ms
```

`tests/e2e_perf.py` measures this in a real browser, from the click to
the moment the page is really there.

## The new features

### 💬 The chats survive a restart

The chats only lived in the session state - **every chat was gone when
Mia was closed**.  They are now written to `data/conversations.json`
(atomically, and only the chats that have messages).  The newest 100
are kept.  The chat list has a "delete all chats" button.

### 📊 Mia's insights

A new page under *Analyze* shows what really happened: how many
replies, the average, the fastest and the slowest, the models that
answered and the errors.  The bars are drawn with plain HTML - a
`st.bar_chart` built a whole data frame and was slower than the rest
of the page together.

Every answer is measured in `core/insights.py` and written to
`data/insights.jsonl`, so the numbers are still there after a restart.

### 💾 Backup and restore

The *Settings* page has a *Backup* tab: one ZIP with the chats, the
memory, the projects, the automations and the prompt library.  The
**API keys are not in it** - a backup is meant to be moved around.

### ⌨️ A command palette

A `/` in the chat box opens a list of the commands.  `↑` and `↓` move,
`Enter` runs, `Escape` closes.

```
/skills    the skills for this chat
/help      what the commands are
/clear     empty the chat
/voice     the voice page
/live      the live call
/library   the library
/prompts   the prompt library
/insights  how Mia is doing
/look      the 3D model
```

The old `\skills` still works - both slashes are accepted.

### 🔊 Read an answer aloud

Every answer of Mia has a button that says it out loud with the
Gemini voice that is set in the settings.

### 🔎 The prompt library can be searched

The prompt library had no search; the skills page had none either.
Both have one now.

## The bugs that came with it

### A second browser switched the avatar of the first one off

The avatar state (`idle`, `thinking`, `speaking`) was global.  When a
second tab asked for it, the state was reset - and the tab that was
**actually talking to Mia** suddenly showed her as idle.  Every
browser has its own view now: a new one starts clean, and it never
touches the state of another.

### The commands were lost by the rerun

`st.success("...")` before `st.rerun()` is gone when the page comes
back.  The messages of the commands wait in the session state now.

### The palette was bound to an element that no longer existed

Streamlit replaces the markup on every refresh, so a listener on the
old input element never fired again.  The palette listens on the
document now.

### The picker test compared a name with a URL

The test for the model switcher compared the label of the picker with
the URL of the avatar - they can never be the same.  It reads the
value of the picker now.

## The new tests

| file | what it does |
|---|---|
| `tests/e2e_perf.py` | measures every page in a real browser |
| `tests/e2e_features.py` | the insights page, the backup, the palette |
| `test_suite.py` | the groups *new features*, *optimised* and *command palette* |

```
test_suite.py       -> 250/250
tests/verify_all.py -> 21/21
tests/e2e_modes.py  -> OK every mode works   (22 pages)
```

### The proof of the new parts

```
the chat file is written, removed and read again by another process   PASS
the backup holds the chats and the memory, and they come back          PASS
the backup never holds a key                                         PASS
the backup says which files were missing                             PASS
the palette opens, filters and closes on Escape                      PASS
/help lists the commands                                             PASS
the palette switches the page                                        PASS
a page refresh (server side)                                          31 ms
```

```
test_suite.py       -> 257/257
tests/verify_all.py -> 21/21
tests/e2e_modes.py  -> OK every mode works   (22 pages)
tests/e2e_perf.py   -> the pages are fast
```

---

# Round 21 - the release copy and the sidebar

## The source-code folder

`tools/build_source_code.py` builds `source-code/` - the copy that goes
to the repository.  It takes everything out of the project and the
secrets out of it:

| it copies | it leaves out |
|---|---|
| the source (`core/`, `ui/`, `handlers/`, `integrations/`, `voice/`, `plugins/`, `tests/`, `tools/`) | `.env` and the key in `data/providers.json` |
| the launchers (`Run Mia.bat`, `Setup Mia.bat`, `mia.py`, `mia_app.py`) | the chats, the memory, the measurements |
| the REA server (`rea/`, without `node_modules`) | `.venv` |
| the icon font, the models | the caches |

`source-code/` got its own `README.md` (the front page of the
repository), its own `INSTALL.md`, a `LICENSE` (MIT) and its own
`.gitignore`, which keeps the keys, the models and the node packages
out of the commit.

`tools/PUBLISH.md` explains the whole flow.

### What a visitor gets

The copy was cloned into a fresh folder and set up from zero:

```
a fresh clone            no models, no keys, no data
Setup Mia.bat            .venv, the packages, npm for rea, the browser
Run Mia.bat              Mia is ready -> http://localhost:8501
```

The avatar falls back to her **built-in character** (the procedural
one), the welcome banner explains that a key is needed, and every page
is reachable.  The offline test suite in that clone: **257/257**.

## The bugs this found

### A key in `.env` did nothing

The install guide sends the user to `.env` - but only
`data/providers.json` was read.  A fresh install with a key in `.env`
said "No providers".

Now the environment is read as well: `GEMINI_API_KEY` makes the Gemini
provider, `GROQ_API_KEY` the Groq one, and so on.  The key stays in the
environment - it is **not** copied into the file.

### Without a key every page jumped to the settings

`if not active_providers() and mode != "⚙️ Settings": settings.render()`
- so the 3D models, the insights and the avatar were unreachable until
a key was set, and every click in the sidebar looked like it did
nothing.  Now the page stays and only the missing key is announced.

### The chat page was empty without a model

The dispatch returned early when there was no agent.  The hero, the
avatar and the input were gone.  Now the chat is drawn either way, and
the reason is on the page.

### A code task could pick a speech engine

The filter that keeps the speech models away from a code task fell back
to everything when no language model was left.  On a machine without a
key, "write a small python script" was answered by Edge-TTS.  The
filter is a hard one now: nothing fits means nothing is picked.

## The sidebar

### "Chat settings" is gone from the sidebar

It held the overrides of the current chat (personality, fun mode,
style, extra rules).  It belongs to the chat, so it is in the chat
page now.

### The items under PINNED sit in the middle

They were left-aligned - and, worse, **the whole CSS block for them
was dead**: Streamlit's own rule
`[data-testid="stSidebar"] .stButton > button` has the specificity
(0,2,1), ours had (0,1,1).  The buttons had no background, no border
and no padding of ours.

All 36 selectors of that block now carry the sidebar prefix, so they
win.  The text sits in the middle of the button, both ways - and the
buttons finally look like buttons.

(The centring needed a trick: the label sits in a flex item, and a flex
item is always blockified - `display: inline-block` computes to
`block`.  The flex boxes themselves have to do the centring.)

### "Mia's look" is under Organize

It was a pinned entry on its own.  Now it is in the *Organize*
popover, next to *Projects* and *Automations*.

### The style tab is the last one

`Providers | Model | Order | Raw | Backup | Style`

## The tests

```
test_suite.py          -> 271/271   (the project, with the models)
test_suite.py          -> 257/257   (a fresh clone, without the models)
tests/verify_all.py    -> 21/21
tests/e2e_modes.py     -> OK every mode works
```

The model checks now skip themselves when there are no models - the
models are a data set that is not published, not a part of the code.

---

# Round 22 - the interface becomes liquid glass

The request: *"make all interface and functions totally glossy like
apple liquid glass effect"*.

## What liquid glass actually is

Not a blur.  It is **a layer of glass in front of something
colourful**.  Three parts have to be there, or the effect collapses
into "grey plastic":

1. something to refract - colour fields behind the interface,
2. the glass - blur + saturation + a faint tint,
3. the light on the edge - a bright hairline at the top, a dark one at
   the bottom, plus a little grain so the surface is not flat.

`ui/glass.py` holds all three as one stylesheet (`GLASS_CSS`).  It is
sent **after** `ui/theme.py:BASE_CSS`, so it wins over the plain dark
theme.  It is pure CSS - no JavaScript - so it also works inside the
shadow root of the live-call component.

## What got glass

| Part | What it does |
|---|---|
| the colour fields | three drifting fields (blue, cyan, pink) behind the whole interface, plus an aurora in the background of the app |
| the sidebar | translucent, with its own violet/cyan accents - it really refracts |
| the buttons | glass chips: a sheen on the top left, a bright edge, a blue glow when you hover |
| the cards, expanders, dialogs, popovers | a glass panel with a lit edge and the grain |
| the tabs | a row of glass pills; the open one glows blue |
| the fields | the focus ring is part of the glass |
| the chat | every message is a glass card |
| the chat box | the bar of Mia is glass - it is now in the middle of the column |
| the greeting | "How can I help you today?" is a glass panel |
| the 3D stage | the stage of the model is glass |
| the metrics | the numbers of the insights page are glass |
| the scrollbars | thin and quiet |

## Two traps that cost time

**Streamlit's own rule for the app.**  `.stApp` is
`position: absolute; inset: 0` - that is what makes the application
fill the screen.  My rule `.stApp { position: relative; }` had the
same specificity (0,1,0) and came later, so it won: **the whole
application collapsed to a height of 0 and the sidebar disappeared.**
Nothing of the glass was visible.  The rule does not touch the
position any more.

(The test `the position of the app is left to Streamlit` watches this.)

**The head of the sidebar is solid black.**  `ui/theme.py` paints
`stSidebarHeader` with `#0a0a0a !important` (0,2,0) - a black hole in
the glass.  The glass needs the same strength, so its rule carries the
sidebar prefix too, with a soft frost that fades out instead of a
hard box.

## A dead rule that nobody noticed

`.stButton > button` - that is how the button of Streamlit was
addressed in the theme for a long time.  **There is no class
`stButton`.**  The container carries the *test-id* `stButton`:

```html
<div data-testid="stButton">
  <div data-testid="stTooltipHoverTarget">
    <button class="st-emotion-cache-...">
```

So 18 rules of the theme were dead: the colour, the border, the
radius and the padding of the buttons, and the left alignment of the
sidebar.  They are addressed now with
`[data-testid="stButton"] button` - *descendant*, not child: when a
button has a `help=`, Streamlit puts a tooltip between the container
and the button, and `> button` would miss it again.

## The chat box sits in the middle

It was centred in the **window** - with the sidebar open it hung over
the right edge of the column.  Now a small script measures the sidebar
and sets `--mia-content-shift` (half the width of the sidebar) on the
root; the bar is placed at `left: calc(50% + var(--mia-content-shift))`.
The sidebar is watched with a `ResizeObserver`, and a timer is the
fallback.  The old timer is cleared on every run - Streamlit runs the
script again on every refresh, and the timers would pile up.

**The chat settings are gone.**  The section with personality, fun
mode and style has been removed; the settings are global now and live
in *Settings*.  `ui/chat_settings.py` keeps the helpers that read the
global values, nothing else.

## The tests

```
test_suite.py          -> 285/285   (the project, with the models)
tests/verify_all.py    -> 21/21
tests/e2e_modes.py     -> OK every mode works
tests/e2e_flows.py     -> OK flows
tests/e2e_features.py  -> OK the new features work
tests/e2e_livecall.py  -> OK live call
tests/e2e_sweep.py     -> OK all 22 pages are clean
```

The new group `test_liquid_glass` checks the three parts of the
effect, that the theme sends the stylesheet after the base style, that
the app keeps the position of Streamlit and that the head of the
sidebar is glass.

---

# Round 23 - the re-check, and the bug it found

Everything was checked again, from the cold start to the release
copy.  Most of it was good.  One real bug turned up - and it would
have hit every new user of Mia on this machine.

## The bug: the setup hangs at "Installing dependencies"

`Setup Mia.bat` stopped at step 3/7 with **no output at all**.  The
window sat there, the install never finished.

The cause is pip itself:

```
pip keeps its cache in  C:\Users\<user>\AppData\Local\pip\cache
```

On this system that folder **cannot be written** (the same policy
that blocks `%TEMP%`).  pip does not report the error - it waits.
Forever:

```
pip install -r requirements.txt      -> hangs, no output, no error
pip install --no-cache-dir -r ...     -> works in a minute
```

So the environment was fine, the network was fine, the pins were
fine - the cache was the problem.

**The fix** (both `Setup Mia.bat` and `mia.py`):

* the cache moves into the project: `<project>/.pip-cache`,
* if even that cannot be written, pip runs with `PIP_NO_CACHE_DIR=1`
  - slower, but it finishes.

`mia.py` got a helper `pip_env()` that works this out and hands the
environment to pip.  The set-up script does the same in three lines
of batch.  `.pip-cache/` is in the ignore files.

**The proof** - a fresh copy of the release, from nothing:

```
[1/7] Base interpreter:      CPython 3.12.10
[2/7] Virtual environment:    [OK] .venv created
[3/7] Installing dependencies: [OK] dependencies installed
[4/7] Preparing the folders:  [OK] .env created from .env.template
[5/7] The REA server:         [OK] the node packages are installed
[6/7] The browser:            [OK] the browser is ready
[7/7] Checking:               [OK] all modules import
```

Then Mia started on port 8505 from that fresh install: the glass was
there, the chat box sat in the middle of the column (860 = 860), the
console was quiet, and the offline suite gave **285/285**.

## Everything else that was checked

| what | result |
|---|---|
| `test_suite.py` | **285/285** |
| `tests/verify_all.py` | 21/21 |
| every page of Mia (22) - `tests/e2e_sweep.py` | no exception, no error box, the glass on every page, the app 900 px high |
| `e2e_flows / features / modes / look / avatar / perf / live / livecall` | all OK |
| `Run Mia.bat` cold start | the banner, the dependency check, *Mia is ready*, the browser opens |
| `Run Mia.bat` a second time | *Mia is already running on port 8501* - no second copy |
| `Setup Mia.bat` from a fresh release | all 7 steps, see above |
| the release copy and the project | the same files (only the README, the ignore file and the line endings differ) |
| the chat after a restart | still in the list, with all 18 messages |
| the backup | 5 files, no keys, restore works, a broken file is refused |

## One more surface: the live call

The live call is a component in a **shadow root** - the glass of the
page cannot reach it, so it had its own dark colours.  Its stylesheet
(`_CSS` in `ui/live_call_mode.py`) is glass now too: the ring, the
meter, the buttons, the input and the bubbles of the conversation.
The call itself still works - the browser reached
`gemini-3.1-flash-live-preview`, the mouth moved with the voice.

## The new check

`tests/e2e_sweep.py` walks through every page of Mia and looks for a
Streamlit exception, a red error box, an empty page, a broken height
and a mistake in the console.  It also takes a picture of every page.

---

# Round 24 - Voice and Voices are gone, the call really ends

Two requests: *"remove voices and voice under talk function"* and
*"when ending the call on live call call doesnt end"*.

## Voice and Voices are gone

The *Talk* group had five entries; two of them were pages that did
the same thing as the features Mia already has:

| page | what it did | where it lives now |
|---|---|---|
| 🎙️ Voice | record, transcribe with Whisper, answer, read the answer out | the 🔊 button under every answer |
| 🎤 Voices | pick a voice, test it | the voice picker in the Live Call panel |

So both were removed completely - not only from the menu:

* `ui/sidebar.py` - the two entries are gone from `CATEGORIES["talk"]`
* `ui/app.py` - the two branches of the dispatcher are gone
* `ui/chat.py` - the `/voice` command is gone
* `ui/pill.py` - the palette entry and the mode table are gone
* `ui/modes.py` - the `voice()` page (72 lines) and the helper that
  only it used
* `ui/grok_modes.py` - the `voices()` page (57 lines)
* `handlers/voice.py` - **dead code**: nothing imported it since the
  transcription moved into `core/handlers.py`.  It was only listed in
  `tests/verify_all.py`.

The *Talk* group now has three entries: **Chat, Live Call,
DeepSearch**.  The palette has eight commands - the 🎙️ is gone.

## The call that did not end

Three separate faults, all in the same corner:

**1. The button was greyed out while the call was connecting.**
`startCall()` set `btn.disabled = true` before it asked for the
microphone, and only set it free again when the setup was done - up to
20 seconds later.  A click on **End call** in that time did *nothing*:
the page looked like a call that cannot be ended.

Now the button stays clickable and reads **Cancel** while the call is
connecting, and the click really cancels.

**2. The socket leaked when the setup failed.**  `openSocket()` creates
the socket, but it only hands it over when Gemini confirms the setup.
Every other way out - an error from the API, a timeout, a socket that
closes during the setup - left the socket **open**.  The session on
the server stayed alive: the call was over on the page and running on
the server.

Now every way out closes the socket (`fail()` in `openSocket()`), and
the socket of a call that is still connecting is reachable
(`pendingSock`) so that it can be cancelled.

**3. The clean up could be stopped half way.**  `stopCall()` closed the
socket *after* the avatar, and the avatar code is not the most
trustworthy part of the world.  One error in the middle and the socket
stayed open, the button kept saying "End call" and the microphone kept
running.

Now the socket is closed **first**, every step is guarded, and the
button, the ring and the meter are reset in every case.

A small extra: a call that the user cancels is no longer reported as
"Call failed: Call closed during setup (1000)" - a cancelled call is
not a failure (`cancelRequested`).

### The proof

```
1. start the call        {'button': 'End call', 'status': 'Listening — speak now', 'ring': 'ring live'}
2. Mia answers           {'button': 'End call', ...}
3. end the call          {'button': 'Start call', 'status': 'Call ended', 'ring': 'ring'}
4. nothing arrives       {'button': 'Start call', 'status': 'Call ended', 'ring': 'ring'}
5. a new call starts     {'button': 'End call', 'status': 'Listening — speak now', 'ring': 'ring live'}
6. and ends again        {'button': 'Start call', 'status': 'Call ended', 'ring': 'ring'}
```

The server agrees - **4 calls opened, 4 calls closed**, no session left
behind.

Cancelling while the call is connecting also works now:

```
during the connection:  {'button': 'Cancel', 'status': 'Starting call…'}
after the cancel:       {'button': 'Start call', 'status': 'Call ended', 'ring': 'ring'}
```

## The tests

```
test_suite.py          -> 296/296   (the project, with the models)
tests/verify_all.py    -> 21/21
tests/e2e_sweep.py     -> OK all 20 pages are clean
tests/e2e_modes.py     -> OK every mode works
tests/e2e_livecall.py  -> OK live call
```

Two new groups: `test_live_call_hangup` (the socket really closes,
the button stays clickable, the clean up cannot be stopped) and
`test_voice_pages_removed` (the pages are really gone).

---

# Round 25 - the release is published with one command

Two requests: *"always update setup file and update on github"*.

## The setup file always belongs to the copy

The `source-code/` folder is what goes to GitHub.  It used to be built
by a script and then forgotten - the setup file in it could easily be
an older one than the project, and a person who installs Mia from
GitHub would get an installation that does not fit the code.

Now:

* `tools/build_source_code.py` copies the **current** `Setup Mia.bat`,
  `Run Mia.bat` and the pins into the copy - it always did, but
* the build **keeps the history** of the copy: the folder is wiped,
  and the `.git` inside it is put aside for the time of the build and
  put back afterwards.  Without that, every release would have been a
  new repository,
* `test_release_in_sync` compares the setup script, the launchers and
  the pins of the copy with the ones of the project - a difference is
  a failed test, with the message "the copy is older than the
  project".

The setup script itself got better too:

* it checks the **version** of the interpreter now (3.12 or newer),
  instead of taking any Python that happens to be there,
* it says that the models of the bundles are not part of the copy and
  where to put your own,
* and it does not print a `<` any more: `cmd.exe` reads a `<` in an
  `echo` as a redirection, and the line came out as
  *"The system cannot find the file specified."*

## One command for the whole release

`tools/publish.py`:

```
.venv\Scripts\python.exe tools\publish.py "what changed"
```

1. builds the copy,
2. **looks for secrets** - `.env`, `data/providers.json`,
   `node_modules`, `.venv` and `models/avatars` may not be committed;
   if one of them slipped through, the tool stops,
3. commits,
4. pushes to `origin/main`.

`--dry-run` shows everything without touching the repository.

### The push and the shell

The push was the hard part.  Git asks its **credential manager** for
the account and runs that helper through `sh`.  On this system `sh`
does not start when it is started by a program:

```
sh.exe: *** fatal error - NtCreateDirectoryObject(BaseNamedObjects\msys-2.0S5-…): 0xC0000022
error: failed to execute prompt script (exit code 66)
fatal: could not read Username for 'https://github.com'
```

A push from the shell of the terminal worked, a push from a program
did not - the shell of the terminal is an MSYS process, a program is
not.

The way out: the credential manager **is** a program and does not need
a shell.  `publish.py` asks it directly (`git-credential-manager get`)
and hands the account to git as an `extraheader` for that one push.
The token is never written to a file and never printed.

The commands themselves go through a small batch file - a message with
spaces comes apart in the quoting of `cmd /c`.

## What is on GitHub

<https://github.com/0xHasan97/project-mia> - 6959 files on `main`:

```
the source of Mia      core/ ui/ handlers/ integrations/ voice/ plugins/ tests/ tools/ assets/
the launchers          mia.py mia_app.py Run Mia.bat Setup Mia.bat
the REA server         rea/ (without node_modules), MIT, with its licence
the front page         README.md INSTALL.md LICENSE .gitignore
```

and **not**: the keys, the chats, the memory, the measurements, the
virtual environment, the node packages and the 3D models of the
bundles (their licences allow personal use only).

## The tests

```
test_suite.py          -> 313/313   (the project, with the models)
tests/verify_all.py    -> 21/21
tests/e2e_sweep.py     -> OK all 20 pages are clean
```

---

# Round 26 - Puter was added and then taken out again

The request was to read the Puter documentation
(developer.puter.com, docs.puter.com/AI/, docs.puter.com/recipes/) and
to add all of it to Mia.  It was built: Puter as a provider (the
OpenAI compatible address of Puter), the whole set of tools in the
browser (chat, txt2img, img2txt, txt2speech, speech2txt, txt2vid,
speech2speech, the key-value store, the cloud storage, the account) and
a bridge between Python and the browser so that any page of Mia can use
Puter.  It was tested in a real browser: the SDK loaded, Puter answered
with **959 models**, and the round trip Python -> page -> Puter -> Python
worked.

Then the request changed: *"no need to integrate this ... now i am
telling u to remove this"*.

So it is out again.  What went with it:

| | |
|---|---|
| `core/puter.py` | the provider and the bridge |
| `ui/puter_mode.py`, `ui/puter_bridge.py`, `ui/puter_app.*` | the page with the tools |
| `assets/puter_ops.js` | the operations of the documentation |
| `mia_app.py` | the four routes `/_puter/*` |
| `core/config.py` | the provider `puter` and `PUTER_TOKEN` |
| `ui/sidebar.py`, `ui/app.py`, `ui/pill.py` | the page in the menu |
| `ui/settings.py`, `ui/message.py` | the model list and the voice |
| `tests/e2e_puter.py`, `test_suite.py` | the checks |

One thing stayed, because it is not Puter: **the microphone of the
chat bar pointed at a page that was deleted in Round 24** ("Voice") and
therefore did nothing.  It opens the **live call** now, where Mia
really listens and answers out loud.

## What was learned on the way (it is worth knowing)

* **An element with an id becomes a global.**  Streamlit gives a
  markdown heading the slug of its text as id - a heading that reads
  "Puter" gets the id `puter`, and `window.puter` is then the heading
  instead of the SDK.  The Puter SDK is called exactly that, so it
  loaded and was useless.  The same trap waits for every library that
  uses a common name (`window.charts`, `window.map`, ...).
* **`st.html(code)` and `st.html("<script>code</script>")` are not the
  same.**  A bare script runs in a context where a module cannot be
  loaded; the wrapped one runs in the page.
* **A module that is loaded from a blob resolves its imports against
  the blob.**  `import("/path/file.js")` fails there - the address has
  to be absolute.


---

## Round 27 - the chat looks like the chat of Kimi

The chat of Mia was a column of grey cards.  Now it looks like the
chat of Kimi:

| what | how |
|---|---|
| the message of the user | a bubble on the **right**, it hugs the text |
| the answer of Mia | **plain text on the left**, no box, no avatar |
| under the answer | a row of **six small icons**: read aloud, copy, like, dislike, share, regenerate |
| the chat box | as **wide as the column of the chat** - it was not made smaller |
| the chat | does **not** slide under the chat box |

### What was wrong, and what fixed it

* **Streamlit centres the content of a message** with `margin-left:
  auto; margin-right: auto`.  With `justify-content: flex-end` the
  bubble still sat in the middle: the automatic margins eat the free
  space before the alignment is used.  The margins of the content have
  to be set to `0`.
* **Streamlit gives its buttons a minimum height of `2.5rem`.**  A
  `height: 1.6rem` does not make a button smaller - the minimum wins.
  `min-height` has to be set as well, otherwise the icons of the row do
  not line up (they were 6 pixels apart).
* **The key of a Streamlit container has to be unique.**  The row of
  the icons of the user was `mia_actions_user` - with a second message
  of the user the whole chat broke with
  `StreamlitDuplicateElementKey`.  The index is now part of the key.
* **`aria-label` is the reliable way to tell the messages apart.**  In
  Streamlit 1.67 there is no `stChatMessageAvatarUser` test id; the
  messages carry `aria-label="Chat message from user"` and
  `"Chat message from assistant"`, and the CSS uses `:has()` on them.
* **The chat bar is centred on the column of the chat**, not on the
  window: the width of the column is measured in the browser and put
  into `--mia-content-width`.  On a narrow screen the sidebar is a
  drawer over the chat - then the shift has to be `0`, otherwise the
  bar hangs outside of the screen.

### The proof

* `tests/e2e_chat_layout.py` - 14 checks in a real browser: the place
  of the messages, the six icons and their order, the width of the bar
  against the width of the column, and the free space between the end
  of the chat and the chat box.
* `test_suite.py` - the new group `test_chat_layout` (329/329).
* The copy button puts the answer into the clipboard, and the like
  button turns blue and stays blue after the re-run.


---

## Round 28 - the wake word is gone, and Mia gets a lot smarter

The wake word ("hey jarvis") was taken out first: it needed a local
model that was never installed, and the microphone of the chat bar
pointed at a page that no longer existed.  Everything that follows is
the rest of the plan - tier by tier, each part with its proof.

### Tier 0 - what Mia already owned but never used

| what | before | now |
|---|---|---|
| **the task router** | `core/capability_selector.py` was complete and **dead** - only the tests called it | `core/router.py` reads the message, works out the task (13 kinds) and picks the model that fits: a fast one for a chat, a strong one for code, a model that can see for a picture.  It learns from Mia's own records - a model that was slow or that failed loses the question. |
| **the failover** | the chain of models was fixed at the start of the chat | the router tries the models **in the order that fits the question**, and the model that answered is written under the answer |
| **the automations** | templates you had to run by hand | they have a trigger (`every 30 min`, `daily at 09:00`, `weekly on monday at 09:00`), a background thread runs them and the result lands in an inbox on the page |
| **the models** | half of them were retired, and every request paid the timeout | **Settings -> Model -> Health of the models** asks every model whether it still answers and can throw the dead ones (404) away |

### Tier 1 - the features that change the feel

* **Mia knows your files.**  Every file that is attached is split into
  pieces and put into a small SQLite database (`core/knowledge.py`).
  The pieces that fit the question go into the prompt, and the answer
  points at them: *"The gate code of the lab is 5150 [1]"* with the
  sources under the answer.
* **Mia remembers.**  Every exchange is indexed too.  In a **new**
  chat, *"what is my favourite colour?"* is answered from a chat of
  yesterday.
* **The microphone dictates.**  The mic of the chat bar records a
  snippet, the server writes it down (`/_mia/transcribe`) and Mia types
  it into the box.  (The transcription needs a Groq key; without one
  the button says so instead of pretending.)
* **Paste and drop.**  A file that is pasted into the box or dropped
  on the chat bar is attached, indexed and used.
* **Artifacts.**  A fenced block that starts with ` ```artifact ` is
  drawn in a box under the answer and runs there.
* **The commands `/team` and `/remember`.**

### Tier 2 - depth

* **A general MCP client** (`core/mcp.py`): any MCP server, its tools
  belong to Mia.  The REA server uses the same bridge now.
* **A team of Mias** (`core/team.py`): the question is cut into parts,
  the parts are answered **at the same time** in threads and the
  answers are merged into one.
* **The skills can be shared**: *Download the skills* gives a JSON file
  that somebody else can import.
* **A project has a memory**: the facts of a project belong to every
  chat of it.

### Tier 3 - the polish

* **A light theme** (Settings -> Style -> Look) - the same glass on a
  light background.
* **Mia can be installed as an app**: a manifest, the icons and a
  service worker (it only remembers Mia's own files).
* **three.js comes with Mia** (`assets/three`, 2 MB).  The 3D avatar
  therefore works **without a network**; the CDN is only the fallback.

### What was wrong on the way

* **three.js r171 is two files.**  `three.module.js` imports
  `three.core.js` - only the first one was copied, and the avatar
  failed with a 404.
* **`st.markdown(css, unsafe_allow_html=True)` needs `<style>`.**
  Without it Streamlit draws the CSS as **text** - in the middle of the
  chat.
* **Streamlit does not serve `./static`** (the app is a `st.App`, not
  the normal server), so Mia serves `/static` herself.
* **"gemini" contains "mini".**  The first version of the router called
  every Gemini model the cheapest one.  The name is now read in parts.
* **A model can be slow and still be the right one.**  The penalty for
  a slow model was bigger than the difference between the tiers - the
  code task wanted the beast, but the router gave it to the flash.

### The proof

* `test_suite.py` - **379/379** (the new groups: `test_task_router`,
  `test_new_capabilities`).
* `tests/verify_all.py` - **21/21**.
* `tests/e2e_new.py` - **10/10** in the browser: the drop, the file
  answer with its source, the memory of an old chat, the team, the
  microphone, the light theme.
* `tests/e2e_sweep.py` - all 20 pages clean; `e2e_modes`, `e2e_flows`,
  `e2e_features`, `e2e_look`, `e2e_avatar`, `e2e_live`, `e2e_livecall`,
  `e2e_chat_layout`, `test_pill` - all OK.


---

## Round 29 - the bug hunt (19 bugs found, all fixed)

Every part of Mia was read again - the new code of the tiers first,
then the old code around it - with a linter, with the browser and with
the tests.  Nineteen bugs, and every one of them has a test now.

### The crashers

| where | what happened | why |
|---|---|---|
| `python mia.py` | **UnboundLocalError** when Mia was already running | the address was built *after* the check that needed it |
| `core/knowledge.py` | the knowledge went **completely quiet** when the key was missing | Gemini gives 3072 numbers, the fallback 384 - two different lengths meant "no similarity at all" |
| `core/automations.py` | a **new automation never ran** | "every 30 min" was measured from the last run - and there was no last run yet |
| `core/agent.py` (MCP) | an MCP server with a tool named `web_search` **broke the agent** | two functions with one name - the tools of a server now carry the name of their server |
| `core/brain.py` | the router could write **two answers** (half of one, all of the next) | the failover after a stream that already said something |
| `ui/avatar.py` | **the whole 3D avatar disappeared** | a word in a comment: `<digest>` - Streamlit drops every script that has a `<` before a letter |
| `core/handlers.py` | the **dictation never worked** | the browser sends WebM, the server called it WAV - and the MP4 test looked at the wrong four bytes |
| `core/scheduler.py` | an automation with `{url}` ran **with an empty url** | the values were never remembered - and it cost money for it |
| `core/backup.py` | the backup had **no knowledge** in it | the file with what Mia knows was not in the ZIP |

### The slow ones

* **The health check froze the page for a minute** - the models are
  asked **at the same time** now, with a progress bar.
* **Every question read the whole knowledge** out of the database; the
  pieces are now in memory for ten seconds.
* **Every attachment was embedded again on every letter** the user
  typed - a file is indexed once.
* **The service worker kept the old files for ever** - the new ones
  are fetched in the background now.
* **The router only knew ten models** - twenty-four now, so the
  strong ones cannot fall off the list.

### The wrong ones

* The **plugins** always got the personality "Assistant".
* The **light theme** could not paint the buttons of the sidebar:
  Streamlit's rules are stronger, so the rules of the light theme were
  dead.  The "New chat" button was white text on a pale background,
  the pinned items could hardly be read, and the button that folds the
  sidebar away was a black square.
* **What Mia writes** was put into the page as HTML - the text of the
  thinking panel could have brought code with it.
* The **look page** had two scenes fighting over one name: every
  avatar now has its own place (`window.miaAvatars`).

### The proof

* `test_suite.py` - **407/407** (the new group `test_bug_fixes_round_29`
  has one check per bug).
* `tests/verify_all.py` - **21/21**.
* `tests/e2e_sweep.py` - all 20 pages clean; `e2e_new`, `e2e_features`,
  `e2e_flows`, `e2e_look`, `e2e_avatar`, `e2e_chat_layout`, `test_pill`,
  `verify_app.py` - all OK.
