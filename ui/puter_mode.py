"""The Puter page — 500+ models, pictures, voice, files and the account.

Puter.js lives in the browser, so the tools are a component.  The
server side of Puter (the OpenAI compatible API) needs a token; with
that token Mia can use Puter as her brain, exactly like every other
provider.

Everything here comes from https://docs.puter.com/
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from core import config as config_mod
from core import puter as puter_mod

_HTML = Path(__file__).parent / "puter_app.html"
_CSS = Path(__file__).parent / "puter_app.css"
_JS = Path(__file__).parent / "puter_app.js"


def _assets() -> dict:
    """The files of the component.

    They are read on every call: a change to the JavaScript has to
    take effect without restarting Mia.
    """
    return {
        "html": _HTML.read_text(encoding="utf-8"),
        "css": _CSS.read_text(encoding="utf-8"),
        "js": _JS.read_text(encoding="utf-8"),
    }


@st.cache_resource(show_spinner=False)
def _register(html: str, css: str, js: str):
    """Register the CCv2 component."""
    return st.components.v2.component(
        "mia_puter_app", html=html, css=css, js=js)


def _mount():
    """Register and mount the Puter tools."""
    assets = _assets()
    renderer = _register(assets["html"], assets["css"], assets["js"])
    return renderer(key="mia_puter_app", height=620,
                    data={"sdk": puter_mod.SDK_URL,
                          "poll": "/_puter/poll",
                          "result": "/_puter/result"})


def _brain_box():
    """Let Puter be the brain of Mia."""
    st.subheader("🧠 Puter as Mia's brain")
    st.caption(
        "With a Puter token Mia answers with the models of Puter — "
        "Claude, GPT, Gemini, DeepSeek, Grok and 580 more. The account "
        "of the user pays for the use, so no key is needed for Mia "
        "herself.")

    cfg = config_mod.load()
    info = (cfg.get("providers") or {}).get("puter") or {}
    stored = puter_mod.token()

    col1, col2 = st.columns([2, 1])
    with col1:
        key = st.text_input(
            "Puter token", value="", type="password",
            placeholder="paste the token here",
            help=puter_mod.install_hint())
    with col2:
        st.markdown(
            "<div style='padding-top:2.1rem'><a class='mia-link' "
            "target='_blank' href='%s'>Where do I get the token?</a>"
            "</div>" % puter_mod.TOKEN_HELP,
            unsafe_allow_html=True)

    models = st.multiselect(
        "The models Mia may use",
        puter_mod.known_models(),
        default=[m for m in (info.get("models") or []) if m in
                 puter_mod.known_models()] or [puter_mod.DEFAULT_MODELS[0]],
        help="Every model of Puter can be used — these are the ones that "
             "are offered by default.")

    if st.button("💾 Save Puter", type="primary", width="stretch"):
        if not key.strip():
            st.warning("Paste the token first.")
        else:
            config_mod.add_provider("puter", key.strip(),
                                     models=list(models) or None)
            st.success("Puter is ready. Mia can use it now.")

    if stored:
        st.success("✅ Puter is set up — the token is stored in "
                   "`data/providers.json`.")
        st.caption(
            f"The models of the account: {len(puter_mod.known_models())} "
            "at the moment. Puter lists 590 in its directory.")
    else:
        st.info("Puter is not set up yet. The tools on top work without "
                "a token — the user signs in with Puter in the browser.")


def _link_box():
    """What else Puter can do — the parts Mia does not use yet."""
    st.subheader("📚 What Puter can do")
    st.markdown(
        """
| | |
|---|---|
| **chat()** | 590 models, streaming, tool calls, images and video as input |
| **txt2img()** | pictures, image-to-image, saved to the Puter files |
| **img2txt()** | OCR — reads the text of a picture |
| **txt2speech()** | AWS Polly, OpenAI, Gemini, ElevenLabs, xAI |
| **speech2txt()** | Whisper, Grok or Gemini transcribe a recording |
| **txt2vid()** | Wan, Veo, Kling, Seedance and other video models |
| **speech2speech()** | puts a recording into another voice |
| **realtime()** | a live voice conversation, like Mia's live call |
| **key-value store** | a small store that follows the user to every device |
| **cloud storage** | files in the account of the user |
| **permissions** | ask the user for folders, apps or their address |
""")
    st.caption(f"The documentation: {puter_mod.DOCS}")


def render() -> None:
    """Render the Puter page."""
    # The heading is raw HTML on purpose.  Streamlit gives a markdown
    # heading the id "puter" (the slug of the text) - and an element
    # with that id becomes the global ``window.puter`` (DOM named
    # access).  That would take the global away from the Puter SDK,
    # which is called ``window.puter`` - the SDK would then load and
    # be useless.  A raw heading has no id.
    st.markdown('<h3 class="mia-page-title">☁️ Puter</h3>',
                unsafe_allow_html=True)
    st.caption("590 models, pictures, voice, video and storage — without "
               "a key of your own.")

    _mount()

    st.divider()
    _brain_box()
    _link_box()
