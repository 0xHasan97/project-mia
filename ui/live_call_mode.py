"""Live Call mode — real-time voice conversation with Gemini.

The call runs client-side: the browser holds a WebSocket to Mia's own
server (``/_mia/live_ws``), captures the microphone, and plays the model's
audio. Mia proxies that socket to Gemini with the API key attached
server-side, so the key never reaches the page and there is no rerun per
audio frame.

That route lives in :mod:`mia_app`, which is why calls require starting Mia
via ``python mia_app.py``.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core import live_call, memory as memory_mod
from ui import avatar as avatar_mod

_CSS = """
/* The component lives in a shadow root - the glass of the page cannot
   reach it, so it needs its own rules. */
.mia-call { font-family: 'Inter', -apple-system, sans-serif; color: #ECECEC; }
.mia-call .head { display: flex; align-items: center; gap: 14px;
  margin-bottom: 14px; }
.mia-call .ring { width: 56px; height: 56px; border-radius: 50%;
  background: linear-gradient(160deg, rgba(255,255,255,.14),
    rgba(255,255,255,.05));
  border: 1px solid rgba(255,255,255,.12);
  box-shadow: 0 1px 0 rgba(255,255,255,.18) inset,
    0 8px 20px -10px rgba(0,0,0,.8);
  display: flex; align-items: center;
  justify-content: center; font-size: 23px; flex: 0 0 auto; }
.mia-call .ring.live { background: linear-gradient(160deg, #7d9bff, #4D6BFE);
  border-color: rgba(163,187,255,.5);
  animation: mia-call-pulse 1.6s ease-out infinite; }
@keyframes mia-call-pulse {
  0%   { box-shadow: 0 0 0 0 rgba(77,107,254,.65); }
  70%  { box-shadow: 0 0 0 18px rgba(77,107,254,0); }
  100% { box-shadow: 0 0 0 0 rgba(77,107,254,0); }
}
.mia-call .title { font-size: 15px; font-weight: 600; }
.mia-call .sub { font-size: 12px; color: #8b8b91; margin-top: 2px; }
.mia-call .controls { display: flex; align-items: center; gap: 12px;
  margin-bottom: 12px; }
.mia-call .meter { flex: 1; height: 6px; border-radius: 3px;
  background: rgba(255,255,255,.10); overflow: hidden;
  border: 1px solid rgba(255,255,255,.08); }
.mia-call .meter > i { display: block; height: 100%; width: 0%;
  background: linear-gradient(90deg,#4D6BFE,#8C9CFF); transition: width .07s; }
.mia-call button { background: linear-gradient(180deg, #7d9bff, #4D6BFE);
  color: #fff; border: 1px solid rgba(163,187,255,.45);
  box-shadow: 0 1px 0 rgba(255,255,255,.30) inset,
    0 8px 22px -10px rgba(77,107,254,.65);
  border-radius: 10px; padding: 10px 18px; font-size: 13px; font-weight: 600;
  cursor: pointer; font-family: inherit; white-space: nowrap;
  transition: transform .15s, box-shadow .2s; }
.mia-call button:hover { transform: translateY(-1px);
  box-shadow: 0 1px 0 rgba(255,255,255,.35) inset,
    0 10px 26px -10px rgba(77,107,254,.85); }
.mia-call button.stop { background: linear-gradient(180deg, #f87171, #dc2626);
  border-color: rgba(255,180,180,.45); }
.mia-call button.stop:hover {
  box-shadow: 0 1px 0 rgba(255,255,255,.30) inset,
    0 10px 26px -10px rgba(220,38,38,.85); }
.mia-call button:disabled { background: rgba(255,255,255,.06);
  color: #6b6b70; border-color: rgba(255,255,255,.08);
  box-shadow: none; cursor: not-allowed; transform: none; }
.mia-call .status { font-size: 12px; color: #8b8b91; min-height: 17px;
  margin-bottom: 12px; }
.mia-call .status.live { color: #6ee7a8; }
.mia-call .status.err { color: #f87171; }
.mia-call .log { display: flex; flex-direction: column; gap: 8px;
  max-height: 300px; overflow-y: auto; padding-right: 4px; }
.mia-call .turn { font-size: 13.5px; line-height: 1.5; padding: 9px 13px;
  border-radius: 14px; max-width: 85%;
  border: 1px solid rgba(255,255,255,.09);
  box-shadow: 0 1px 0 rgba(255,255,255,.08) inset,
    0 10px 24px -16px rgba(0,0,0,.8);
  backdrop-filter: blur(14px) saturate(150%);
  -webkit-backdrop-filter: blur(14px) saturate(150%); }
.mia-call .turn.you { background: linear-gradient(160deg,
    rgba(255,255,255,.075), rgba(255,255,255,.03));
  color: #c9c9cf; align-self: flex-start; border-bottom-left-radius: 5px; }
.mia-call .turn.mia { background: linear-gradient(160deg,
    rgba(90,120,240,.30), rgba(77,107,254,.16));
  color: #eaf0f0; align-self: flex-end; border-bottom-right-radius: 5px; }
.mia-call .empty { font-size: 12.5px; color: #6b6b70; text-align: center;
  padding: 22px 10px; line-height: 1.6; }
.mia-call .mia-call-grid { display: grid; grid-template-columns: 240px 1fr;
  gap: 16px; align-items: start; }
.mia-call .stage { display: flex; flex-direction: column; gap: 10px;
  align-items: center; }
.mia-call .avatar-stage { position: relative; width: 232px; height: 232px; }
.mia-call .avatar-stage canvas { width: 232px; height: 232px; display: block; }
.mia-call #mia-avatar-label { position: absolute; left: 50%; bottom: 2px;
  transform: translateX(-50%); font: 600 10px/1 -apple-system, 'Segoe UI',
  sans-serif; letter-spacing: .4px; text-transform: uppercase; color: #9fb0ff;
  background: rgba(20,24,48,.55); border: 1px solid rgba(120,150,255,.28);
  border-radius: 999px; padding: 4px 9px; white-space: nowrap;
  backdrop-filter: blur(12px) saturate(150%);
  -webkit-backdrop-filter: blur(12px) saturate(150%); }
.mia-call .right { display: flex; flex-direction: column; min-width: 0; }
.mia-call .say { display: flex; gap: 8px; margin-bottom: 12px; }
.mia-call .say input { flex: 1; background: rgba(255,255,255,.055);
  color: #ECECEC;
  border: 1px solid rgba(255,255,255,.10); border-radius: 10px;
  padding: 9px 12px;
  font: 13px/1.2 inherit; font-family: inherit;
  backdrop-filter: blur(12px) saturate(150%);
  -webkit-backdrop-filter: blur(12px) saturate(150%); }
.mia-call .say input:focus { outline: none;
  border-color: rgba(140,165,255,.55);
  box-shadow: 0 0 0 3px rgba(77,107,254,.20); }
.mia-call .say .say-btn { background: linear-gradient(160deg,
    rgba(90,120,240,.42), rgba(77,107,254,.22));
  color: #dfe6ff; padding: 9px 16px;
  border-color: rgba(140,170,255,.40); }
.mia-call .say .say-btn:hover { background: linear-gradient(160deg,
    rgba(110,140,255,.55), rgba(77,107,254,.30)); }
@media (max-width: 760px) {
  .mia-call .mia-call-grid { grid-template-columns: 1fr; }
  .mia-call .avatar-stage, .mia-call .avatar-stage canvas { width: 180px;
    height: 180px; }
}
"""

_HTML = """
<div class="mia-call">
  <div class="head">
    <div class="ring" id="ring">🎧</div>
    <div>
      <div class="title">Live call</div>
      <div class="sub">Gemini Live · real-time voice</div>
    </div>
  </div>
  <div class="mia-call-grid">
    <div class="stage">
      <div class="avatar-stage">
        <canvas id="mia-avatar-canvas" data-mia-avatar="1"></canvas>
        <div id="mia-avatar-label">Mia</div>
      </div>
      <div class="status" id="status">Ready</div>
    </div>
    <div class="right">
      <div class="controls">
        <div class="meter"><i id="meterBar"></i></div>
        <button id="startBtn">Start call</button>
      </div>
      <div class="say">
        <input id="sayInput" type="text" placeholder="Type to Mia…"
          maxlength="400" />
        <button id="sayBtn" class="say-btn">Send</button>
      </div>
      <div class="log" id="log">
        <div class="empty" id="empty">
          Press <b>Start call</b> and allow the microphone.<br />
          Mia hears you as you speak and replies out loud.
        </div>
      </div>
    </div>
  </div>
</div>
"""

_JS_PATH = Path(__file__).parent / "live_call_client.js"


def _voices() -> list[str]:
    """Gemini voice names, in display order."""
    from core.tts import VOICES
    return list(VOICES.values())


def _labels() -> list[str]:
    """Human-readable labels corresponding to :func:`_voices`."""
    from core.tts import VOICES
    return list(VOICES.keys())


def _call_assets():
    """The component's files.

    Read on every call - a change to the JavaScript has to take effect
    without restarting Mia.  (They used to be read inside the cached
    registration, so an edited file was ignored until a restart.)
    """
    js = _JS_PATH.read_text(encoding="utf-8")
    # The 3D avatar is drawn inside the component, so the scene code
    # travels with it.  The import map makes the component and the page
    # share one three.js - two instances break the toon material.
    prelude = (
        "window.MIA_AVATAR_OPTIONS = { canvasId: \"mia-avatar-canvas\","
        " labelId: \"mia-avatar-label\","
        " state: \"idle\", poll: false, model: \""
        + avatar_mod.current_model_url() + "\""
        + ", modelKind: \"" + avatar_mod.current_model_kind() + "\" };\n"
        + "window.MIA_THREE_URL = \"" + avatar_mod.THREE_URL + "\";\n"
        + "window.MIA_THREE_ADDONS = \"" + avatar_mod.THREE_ADDONS + "\";\n"
        + "window.MIA_MMD_URL = \"" + avatar_mod.MMD_LOADER_URL + "\";\n"
        + "window.MIA_GLTF_URL = \"" + avatar_mod.GLTF_LOADER_URL + "\";\n"
        + "window.MIA_VRM_URL = \"" + avatar_mod.VRM_LOADER_URL + "\";\n"
        + avatar_mod.scene_js()
        + "\n"
    )
    return {"html": _HTML, "css": _CSS, "js": prelude + js}


@st.cache_resource(show_spinner=False)
def _register(html: str, css: str, js: str):
    """Register the CCv2 component.

    The registration is cached per process: a cached registration
    belongs to the runtime that created it, and a later session would
    then never receive the component's HTML/JS.  The assets are
    arguments, so a changed file produces a new registration.
    """
    return st.components.v2.component(
        "mia_live_call_ui", html=html, css=css, js=js)


def _mount(voice: str = ""):
    """Register and mount the call component for this session."""
    assets = _call_assets()
    renderer = _register(assets["html"], assets["css"], assets["js"])
    return renderer(key="mia_live_call", height=560,
                    data={"model": live_call.LIVE_MODEL,
                          "voice": voice or "",
                          "instruction": live_call.system_instruction(voice)})


def render(agent=None) -> None:
    """Render Live Call mode."""
    # The call panel draws Mia's 3D avatar inside its own iframe; the
    # iframe borrows three.js from this page.
    avatar_mod.load_three()

    st.markdown("### 🎧 Live Call")
    st.caption("Real-time voice conversation — Mia listens and replies aloud "
               f"using `{live_call.LIVE_MODEL}`.")

    if not live_call.is_available():
        st.warning(
            "Live calls need a **Gemini API key**.\n\n"
            "Add `GEMINI_API_KEY` in **Settings → Providers** or in `.env`, "
            "then reload.")
        return

    mem = memory_mod.load()
    raw_names = _voices()
    labels = _labels()

    stored = mem.get("tts_voice", live_call.DEFAULT_VOICE)
    # Accept either a raw name ("Kore") or a legacy label ("Kore (US F)").
    if stored not in raw_names:
        if stored in labels:
            stored = raw_names[labels.index(stored)]
        else:
            stored = live_call.DEFAULT_VOICE

    c1, c2 = st.columns([1, 2])
    with c1:
        idx = st.selectbox(
            "Voice", range(len(labels)),
            index=raw_names.index(stored),
            format_func=lambda i: labels[i],
            # The key follows the stored voice.  With a fixed key the
            # widget would keep an old selection and write it back -
            # the voice chosen in the Voices page would be undone here.
            key="live_call_voice_" + stored,
            help="Prebuilt Gemini voice for this call.")
    with c2:
        st.caption(f"Model · `{live_call.LIVE_MODEL}`")

    voice = raw_names[idx]
    if voice != mem.get("tts_voice"):
        mem["tts_voice"] = voice
        memory_mod.save(mem)

    comp = _mount(voice)

    st.caption(
        "Calls need Mia started via `python mia_app.py` — that serves the "
        "WebSocket proxy the browser uses. The API key stays on the server.")
